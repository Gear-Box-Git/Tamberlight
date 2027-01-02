//! Reading from GitHub releases, and from a test server in their place.

use crate::{feed::{plain_name, Sha}, Error, Product, Result, REPOSITORY};
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, io::Read, sync::{Arc, Mutex}, time::Duration};
use ureq::{http::Response, tls::{RootCerts, TlsConfig}, Agent, Body};

/// A release that holds the product, and what the release page says about its feed.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Release {
    pub tag: String,
    /// Like 2027-01-01T10:38:39Z, so the order of the letters is the order in time.
    pub published: String,
    /// Not meant for everyone yet.
    pub test: bool,
    /// Of the feed.
    pub sha: Option<Sha>,
}

pub struct Site {
    agent: Agent,
    api: String,
    files: String,
    /// GitHub sends each download on to its file store, with an address that works for some minutes.
    moved: Mutex<HashMap<String, String>>,
    secure: bool,
}

impl Site {
    pub fn github() -> Self {
        Self::new(format!("https://api.github.com/repos/{REPOSITORY}/releases"), format!("https://github.com/{REPOSITORY}/releases/download"), true)
    }

    /// A server on this computer that answers in the same way, for tests.
    pub fn local(port: u16) -> Self {
        Self::new(format!("http://127.0.0.1:{port}/releases"), format!("http://127.0.0.1:{port}/download"), false)
    }

    fn new(api: String, files: String, secure: bool) -> Self {
        // The server needs `ring` too, and a second library for the same would confuse rustls.
        #[allow(deprecated)] // for lack of post-quantum keys, which GitHub does not need
        let ring = Arc::new(rustls::crypto::ring::default_provider());
        let tls = TlsConfig::builder().root_certs(RootCerts::PlatformVerifier).unversioned_rustls_crypto_provider(ring).build();
        let config = Agent::config_builder()
            .https_only(secure)
            .tls_config(tls)
            // Followed by hand, to check where they lead.
            .max_redirects(0)
            .max_redirects_will_error(false)
            .http_status_as_error(false)
            .timeout_connect(Some(Duration::from_secs(15)))
            .timeout_recv_response(Some(Duration::from_secs(30)))
            .user_agent("Tamberlight launcher");
        let config = if secure { config } else { config.proxy(None) };
        Self { agent: config.build().into(), api, files, moved: Mutex::default(), secure }
    }

    fn get(&self, url: &str, range: Option<(u64, u64)>, seconds: u64) -> Result<Response<Body>> {
        let mut ask = self.agent.get(url).config().timeout_recv_body(Some(Duration::from_secs(seconds))).build();
        if let Some((from, size)) = range {
            ask = ask.header("Range", format!("bytes={from}-{}", from + size - 1));
        }
        ask.call().map_err(|e| Error::Offline(reason(&e.to_string())))
    }

    /// The releases that hold this product, newest first.
    pub fn releases(&self, product: Product) -> Result<Vec<Release>> {
        #[derive(Deserialize)]
        struct Row {
            tag_name: String,
            published_at: Option<String>,
            #[serde(default)]
            prerelease: bool,
            #[serde(default)]
            draft: bool,
            #[serde(default)]
            assets: Vec<Asset>,
        }
        #[derive(Deserialize)]
        struct Asset {
            name: String,
            digest: Option<String>,
        }
        let answer = self.get(&format!("{}?per_page=30", self.api), None, 30)?;
        let status = answer.status().as_u16();
        if status == 403 || status == 429 {
            return Err(Error::TooMany);
        }
        if status != 200 {
            return Err(Error::Offline(format!("It answered with {status}.")));
        }
        let text = read(answer, 16 << 20)?;
        let rows: Vec<Row> = serde_json::from_slice(&text).map_err(|e| Error::Offline(format!("Its answer makes no sense: {e}")))?;
        let feed = product.feed_name();
        let mut out: Vec<Release> = rows
            .into_iter()
            .filter(|r| !r.draft && plain_name(&r.tag_name))
            .filter_map(|r| {
                let asset = r.assets.into_iter().find(|a| a.name == feed)?;
                let sha = asset.digest.as_deref().and_then(|d| d.strip_prefix("sha256:")).and_then(Sha::parse);
                Some(Release { tag: r.tag_name, published: r.published_at?, test: r.prerelease, sha })
            })
            .collect();
        out.sort_by(|a, b| b.published.cmp(&a.published));
        Ok(out)
    }

    /// A whole file of a release.
    pub fn file(&self, tag: &str, name: &str, largest: u64) -> Result<Vec<u8>> {
        let answer = self.open(tag, name, None, 120)?;
        if answer.status() != 200 {
            return Err(Error::Offline(format!("{name} of {tag} answered with {}.", answer.status())));
        }
        read(answer, largest)
    }

    /// Part of a file of a release, given to `take` as it comes in.
    pub fn part(&self, tag: &str, name: &str, from: u64, size: u64, take: &mut dyn FnMut(&[u8]) -> Result<()>) -> Result<()> {
        // At 20 KB a second it still arrives in time. A line that has gone quiet is given up after that.
        let answer = self.open(tag, name, Some((from, size)), 30 + size / 20_000)?;
        if answer.status() != 206 {
            return Err(Error::Offline(format!("{name} of {tag} answered with {}.", answer.status())));
        }
        let mut body = answer.into_body().into_reader().take(size);
        let (mut some, mut got) = (vec![0; 64 << 10], 0);
        while got < size {
            match body.read(&mut some) {
                Ok(0) => return Err(Error::Offline("The connection ended early.".into())),
                Ok(n) => {
                    got += n as u64;
                    take(&some[..n])?;
                }
                Err(e) => return Err(Error::Offline(e.to_string())),
            }
        }
        Ok(())
    }

    fn open(&self, tag: &str, name: &str, range: Option<(u64, u64)>, seconds: u64) -> Result<Response<Body>> {
        let first = format!("{}/{tag}/{name}", self.files);
        let known = self.moved.lock().unwrap_or_else(|e| e.into_inner()).get(&first).cloned();
        if let Some(url) = known {
            let answer = self.get(&url, range, seconds)?;
            if answer.status().is_success() {
                return Ok(answer);
            }
            // Its time is up. Ask for a new one.
            self.moved.lock().unwrap_or_else(|e| e.into_inner()).remove(&first);
        }
        let mut url = first.clone();
        for _ in 0..5 {
            let answer = self.get(&url, range, seconds)?;
            if !answer.status().is_redirection() {
                if url != first && answer.status().is_success() {
                    self.moved.lock().unwrap_or_else(|e| e.into_inner()).insert(first, url);
                }
                return Ok(answer);
            }
            let to = answer.headers().get("location").and_then(|l| l.to_str().ok()).unwrap_or("").to_string();
            if !self.trusted(&to) {
                return Err(Error::Offline("It sent us to a place that is not GitHub.".into()));
            }
            url = to;
        }
        Err(Error::Offline("It kept sending us elsewhere.".into()))
    }

    /// What arrives is checked anyway, so this only keeps the questions away from strangers.
    fn trusted(&self, url: &str) -> bool {
        if !self.secure {
            return url.starts_with("http://127.0.0.1:");
        }
        let host = url.strip_prefix("https://").and_then(|u| u.split(['/', '?', '#']).next()).unwrap_or("");
        host == "github.com" || (host.ends_with(".githubusercontent.com") && !host.contains(['@', ':', '\\']))
    }
}

/// A wrong clock makes every certificate look too old or too new, and is common on a PC with an old battery.
fn reason(e: &str) -> String {
    let small = e.to_lowercase();
    if small.contains("certificate") || small.contains("expired") {
        return format!("Check that the date and time of this computer are right. ({e})");
    }
    e.to_string()
}

fn read(answer: Response<Body>, largest: u64) -> Result<Vec<u8>> {
    let mut out = Vec::new();
    answer.into_body().into_reader().take(largest + 1).read_to_end(&mut out).map_err(|e| Error::Offline(e.to_string()))?;
    if out.len() as u64 > largest {
        return Err(Error::Damaged("far too long".into()));
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_github_is_trusted() {
        let site = Site::github();
        for good in ["https://release-assets.githubusercontent.com/x?y=https://z", "https://objects.githubusercontent.com/", "https://github.com/a"] {
            assert!(site.trusted(good), "{good}");
        }
        for bad in [
            "http://github.com/a", "https://github.com.evil.net/a", "https://evilgithubusercontent.com/", "https://evil.net/.githubusercontent.com", "",
            "https://evil.net#.githubusercontent.com", "https://a@evil.net:1.githubusercontent.com/", "file:///etc/passwd", "https://evil.net\\.githubusercontent.com",
        ] {
            assert!(!site.trusted(bad), "{bad}");
        }
    }
}
