//! Who is who. A player is a key pair kept in a file on their PC: the account number is the
//! hash of its certificate, and the encrypted handshake proves they hold the key. A server is
//! recognised the same way, so nobody can pretend to be a server you have played on before.

use crate::NetError;
use rustls::{
    client::danger::{HandshakeSignatureValid, ServerCertVerified, ServerCertVerifier},
    crypto::{verify_tls13_signature, CryptoProvider},
    pki_types::{CertificateDer, PrivateKeyDer, PrivatePkcs8KeyDer, ServerName, UnixTime},
    server::danger::{ClientCertVerified, ClientCertVerifier},
    CertificateError, DigitallySignedStruct, DistinguishedName, Error, SignatureScheme,
};
use sha2::{Digest, Sha256};
use std::{
    collections::BTreeMap,
    fmt, fs, io,
    path::{Path, PathBuf},
    sync::Arc,
};
use tl_core::AccountId;

/// Hash of a certificate. Written as 64 hex digits.
#[derive(Clone, Copy, PartialEq, Eq, Hash)]
pub struct Fingerprint(pub [u8; 32]);

impl Fingerprint {
    pub(crate) fn of(cert: &CertificateDer<'_>) -> Self {
        Fingerprint(Sha256::digest(cert.as_ref()).into())
    }
    pub fn account(&self) -> AccountId {
        AccountId(u128::from_be_bytes(self.0[..16].try_into().unwrap()))
    }
    pub fn parse(text: &str) -> Option<Self> {
        from_hex(text)?.try_into().ok().map(Fingerprint)
    }
}

impl fmt::Display for Fingerprint {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&to_hex(&self.0))
    }
}

impl fmt::Debug for Fingerprint {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        fmt::Display::fmt(self, f)
    }
}

fn to_hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

fn from_hex(text: &str) -> Option<Vec<u8>> {
    let text = text.trim().as_bytes();
    if !text.len().is_multiple_of(2) {
        return None;
    }
    let digit = |b: u8| (b as char).to_digit(16).map(|d| d as u8);
    text.chunks(2).map(|p| Some(digit(p[0])? << 4 | digit(p[1])?)).collect()
}

/// A key pair and its certificate, for a player or a server. Losing the file loses the account.
#[derive(Clone)]
pub struct Identity {
    cert: Vec<u8>,
    key: Vec<u8>,
}

impl Identity {
    pub fn generate() -> Result<Self, NetError> {
        let bad = |e: rcgen::Error| NetError::Identity(e.to_string());
        let key = rcgen::KeyPair::generate().map_err(bad)?;
        let params = rcgen::CertificateParams::new(vec![SERVER_NAME.to_string()]).map_err(bad)?;
        let cert = params.self_signed(&key).map_err(bad)?;
        Ok(Self { cert: cert.der().to_vec(), key: key.serialize_der() })
    }

    /// Reads the file, or makes a new identity if there is no file. A damaged file is an error,
    /// never silently replaced, because that would throw away the account.
    pub fn load_or_create(path: &Path) -> Result<Self, NetError> {
        match fs::read_to_string(path) {
            Ok(text) => Self::from_text(&text),
            Err(e) if e.kind() == io::ErrorKind::NotFound => {
                let made = Self::generate()?;
                write_private(path, &made.to_text())?;
                Ok(made)
            }
            Err(e) => Err(e.into()),
        }
    }

    fn to_text(&self) -> String {
        format!("tamberlight identity 1 - keep this file secret\n{}\n{}\n", to_hex(&self.cert), to_hex(&self.key))
    }

    fn from_text(text: &str) -> Result<Self, NetError> {
        let mut lines = text.lines();
        let head = lines.next().unwrap_or_default();
        let mut part = || lines.next().and_then(from_hex).filter(|p| !p.is_empty());
        match (head.starts_with("tamberlight identity 1"), part(), part()) {
            (true, Some(cert), Some(key)) => Ok(Self { cert, key }),
            _ => Err(NetError::Identity("damaged or not an identity file".into())),
        }
    }

    pub fn fingerprint(&self) -> Fingerprint {
        Fingerprint::of(&CertificateDer::from(self.cert.as_slice()))
    }
    pub fn account(&self) -> AccountId {
        self.fingerprint().account()
    }
    /// Secret bytes for one purpose, the same every time this identity is loaded.
    pub(crate) fn secret(&self, purpose: &str) -> [u8; 32] {
        let mut h = Sha256::new();
        h.update((purpose.len() as u64).to_le_bytes());
        h.update(purpose);
        h.update(&self.key);
        h.finalize().into()
    }
    pub(crate) fn chain(&self) -> Vec<CertificateDer<'static>> {
        vec![CertificateDer::from(self.cert.clone())]
    }
    pub(crate) fn private_key(&self) -> PrivateKeyDer<'static> {
        PrivatePkcs8KeyDer::from(self.key.clone()).into()
    }
}

fn write_private(path: &Path, text: &str) -> io::Result<()> {
    use io::Write;
    if let Some(dir) = path.parent() {
        fs::create_dir_all(dir)?;
    }
    let mut open = fs::OpenOptions::new();
    open.write(true).create_new(true);
    #[cfg(unix)]
    std::os::unix::fs::OpenOptionsExt::mode(&mut open, 0o600);
    let mut file = open.open(path)?;
    file.write_all(text.as_bytes())?;
    file.sync_all()
}

/// Which server certificates to accept.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Trust {
    /// Only this one: a server you have been to before, or one given in an invitation.
    Only(Fingerprint),
    /// First visit. `ClientEvent::Connected` says what was found; remember it.
    FirstVisit,
}

/// The servers this player has been to, one `address fingerprint` per line.
pub struct KnownServers {
    path: PathBuf,
    known: BTreeMap<String, Fingerprint>,
}

impl KnownServers {
    pub fn load(path: &Path) -> io::Result<Self> {
        let text = match fs::read_to_string(path) {
            Err(e) if e.kind() != io::ErrorKind::NotFound => return Err(e),
            other => other.unwrap_or_default(),
        };
        let known = text
            .lines()
            .filter_map(|l| l.split_once(' '))
            .filter_map(|(a, f)| Some((a.to_string(), Fingerprint::parse(f)?)))
            .collect();
        Ok(Self { path: path.into(), known })
    }
    pub fn trust(&self, address: &str) -> Trust {
        self.known.get(address).map_or(Trust::FirstVisit, |f| Trust::Only(*f))
    }
    pub fn remember(&mut self, address: &str, fingerprint: Fingerprint) -> io::Result<()> {
        if self.known.insert(address.into(), fingerprint) == Some(fingerprint) {
            return Ok(());
        }
        if let Some(dir) = self.path.parent() {
            fs::create_dir_all(dir)?;
        }
        fs::write(&self.path, self.known.iter().map(|(a, f)| format!("{a} {f}\n")).collect::<String>())
    }
}

pub(crate) const SERVER_NAME: &str = "tamberlight";
pub(crate) const ALPN: &[u8] = b"tamberlight";

// Marked deprecated for lacking post-quantum key exchange. The alternative needs a C and
// assembler toolchain on Windows, and a game session is not worth storing for decades.
#[allow(deprecated)]
pub(crate) fn provider() -> Arc<CryptoProvider> {
    Arc::new(rustls::crypto::ring::default_provider())
}

#[derive(Debug)]
pub(crate) struct CheckServer {
    pub trust: Trust,
    pub provider: Arc<CryptoProvider>,
}

impl ServerCertVerifier for CheckServer {
    fn verify_server_cert(
        &self,
        cert: &CertificateDer<'_>,
        _: &[CertificateDer<'_>],
        _: &ServerName<'_>,
        _: &[u8],
        _: UnixTime,
    ) -> Result<ServerCertVerified, Error> {
        match self.trust {
            Trust::Only(f) if f != Fingerprint::of(cert) => {
                Err(Error::InvalidCertificate(CertificateError::ApplicationVerificationFailure))
            }
            _ => Ok(ServerCertVerified::assertion()),
        }
    }
    fn verify_tls12_signature(&self, _: &[u8], _: &CertificateDer<'_>, _: &DigitallySignedStruct) -> Result<HandshakeSignatureValid, Error> {
        Err(Error::General("TLS 1.3 only".into()))
    }
    fn verify_tls13_signature(&self, msg: &[u8], cert: &CertificateDer<'_>, dss: &DigitallySignedStruct) -> Result<HandshakeSignatureValid, Error> {
        verify_tls13_signature(msg, cert, dss, &self.provider.signature_verification_algorithms)
    }
    fn supported_verify_schemes(&self) -> Vec<SignatureScheme> {
        self.provider.signature_verification_algorithms.supported_schemes()
    }
}

/// Accepts any player certificate; the signature check is what proves they own the account.
#[derive(Debug)]
pub(crate) struct CheckPlayer {
    pub provider: Arc<CryptoProvider>,
}

impl ClientCertVerifier for CheckPlayer {
    fn root_hint_subjects(&self) -> &[DistinguishedName] {
        &[]
    }
    fn verify_client_cert(&self, _: &CertificateDer<'_>, _: &[CertificateDer<'_>], _: UnixTime) -> Result<ClientCertVerified, Error> {
        Ok(ClientCertVerified::assertion())
    }
    fn verify_tls12_signature(&self, _: &[u8], _: &CertificateDer<'_>, _: &DigitallySignedStruct) -> Result<HandshakeSignatureValid, Error> {
        Err(Error::General("TLS 1.3 only".into()))
    }
    fn verify_tls13_signature(&self, msg: &[u8], cert: &CertificateDer<'_>, dss: &DigitallySignedStruct) -> Result<HandshakeSignatureValid, Error> {
        verify_tls13_signature(msg, cert, dss, &self.provider.signature_verification_algorithms)
    }
    fn supported_verify_schemes(&self) -> Vec<SignatureScheme> {
        self.provider.signature_verification_algorithms.supported_schemes()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn identity_survives_the_file_and_damage_is_an_error() {
        let dir = std::env::temp_dir().join(format!("tl-id-{}", rand::random::<u64>()));
        let path = dir.join("me.key");
        let made = Identity::load_or_create(&path).unwrap();
        assert_eq!(made.account(), Identity::load_or_create(&path).unwrap().account());
        fs::write(&path, "oops").unwrap();
        assert!(Identity::load_or_create(&path).is_err());
        assert_eq!(fs::read_to_string(&path).unwrap(), "oops");

        let list = dir.join("servers");
        let mut known = KnownServers::load(&list).unwrap();
        assert_eq!(known.trust("a:1"), Trust::FirstVisit);
        known.remember("a:1", made.fingerprint()).unwrap();
        assert_eq!(KnownServers::load(&list).unwrap().trust("a:1"), Trust::Only(made.fingerprint()));
        fs::remove_dir_all(dir).unwrap();
    }
}
