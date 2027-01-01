//! Makes the files that a release carries for `install`: packs of pieces, and one feed for each product.

use crate::{
    cut::cuts,
    feed::{Feed, FileRow, Piece, Sha, FORMAT},
};
use rayon::prelude::*;
use std::{
    collections::HashMap,
    fs::{self, File},
    io::{self, Read, Write},
    path::{Path, PathBuf},
};

/// GitHub takes files of up to 2 GB.
pub const LARGEST_PACK: u64 = 1_900_000_000;

/// One thing to install.
pub struct Build {
    /// Its feed is `update-NAME.json.zst`.
    pub name: String,
    pub folder: PathBuf,
    /// The file to start, in the folder.
    pub program: String,
    pub launcher: Option<PathBuf>,
}

/// Products share pieces: the game's package is almost the same on Windows and Linux.
pub fn publish(builds: &[Build], out: &Path, largest_pack: u64) -> io::Result<()> {
    fs::create_dir_all(out)?;
    let mut all: Vec<Piece> = Vec::new();
    let mut known: HashMap<Sha, u32> = HashMap::new();
    let mut packs: Vec<(String, File, u64)> = Vec::new();
    let mut add = |path: &Path, name: String| -> io::Result<FileRow> {
        let mut f = File::open(path)?;
        let sizes = cuts(&mut f)?;
        let mut f = File::open(path)?;
        let (mut whole, mut pieces, mut size) = (ring::digest::Context::new(&ring::digest::SHA256), Vec::new(), 0);
        for some in sizes.chunks(64) {
            let parts = some
                .iter()
                .map(|&n| {
                    let mut part = vec![0; n as usize];
                    f.read_exact(&mut part)?;
                    whole.update(&part);
                    size += u64::from(n);
                    Ok(part)
                })
                .collect::<io::Result<Vec<_>>>()?;
            let shas: Vec<Sha> = parts.par_iter().map(|p| Sha::of(p)).collect();
            let packed: Vec<Option<Vec<u8>>> = parts
                .par_iter()
                .zip(&shas)
                .map(|(p, sha)| (!known.contains_key(sha)).then(|| zstd::bulk::compress(p, 19)).transpose())
                .collect::<io::Result<_>>()?;
            for ((part, sha), packed) in parts.iter().zip(shas).zip(packed) {
                if let Some(&i) = known.get(&sha) {
                    pieces.push(i);
                    continue;
                }
                let packed = packed.filter(|p| p.len() < part.len());
                let data = packed.as_ref().unwrap_or(part);
                if packs.last().is_none_or(|(_, _, at)| at + data.len() as u64 > largest_pack) {
                    let name = format!("update-{}.pack", packs.len() + 1);
                    packs.push((name.clone(), File::create(out.join(name))?, 0));
                }
                let pack = packs.len() - 1;
                let (_, file, at) = &mut packs[pack];
                file.write_all(data)?;
                let piece = Piece { sha, size: part.len() as u32, pack: pack as u16, at: *at, packed: data.len() as u32 };
                *at += data.len() as u64;
                known.insert(sha, all.len() as u32);
                pieces.push(all.len() as u32);
                all.push(piece);
            }
        }
        let run = cfg!(unix) && runs(path)?;
        Ok(FileRow { path: name, size, sha: whole.finish().into(), run, pieces })
    };
    let mut feeds = Vec::new();
    for b in builds {
        let mut names = Vec::new();
        list(&b.folder, "", &mut names)?;
        names.sort();
        let files = names.into_iter().map(|n| add(&b.folder.join(&n), n)).collect::<io::Result<Vec<_>>>()?;
        let called = |p: &PathBuf| p.file_name().map(|n| n.to_string_lossy().to_string()).unwrap_or_default();
        let launcher = b.launcher.as_ref().map(|p| add(p, called(p))).transpose()?;
        let version = fs::read_to_string(b.folder.join("version.txt"))?.trim().to_string();
        feeds.push((b, version, files, launcher));
    }
    let packs: Vec<String> = packs.into_iter().map(|(name, file, _)| file.sync_all().map(|()| name)).collect::<io::Result<_>>()?;
    for (b, version, mut files, mut launcher) in feeds {
        // Only the pieces this one needs, numbered from 0.
        let (mut pieces, mut place) = (Vec::new(), HashMap::new());
        for i in files.iter_mut().chain(&mut launcher).flat_map(|f| &mut f.pieces) {
            *i = *place.entry(*i).or_insert_with(|| {
                pieces.push(all[*i as usize].clone());
                pieces.len() as u32 - 1
            });
        }
        let feed = Feed { format: FORMAT, version, program: b.program.clone(), packs: packs.clone(), pieces, files, launcher };
        feed.check().map_err(|e| io::Error::new(io::ErrorKind::InvalidData, format!("{}: {e}", b.name)))?;
        fs::write(out.join(format!("update-{}.json.zst", b.name)), feed.write())?;
        let whole: u64 = feed.pieces.iter().map(|p| u64::from(p.packed)).sum();
        println!("{}: {} files, {} installed, {} to download", b.name, feed.files.len(), crate::size(feed.size()), crate::size(whole));
    }
    Ok(())
}

#[cfg(unix)]
fn runs(path: &Path) -> io::Result<bool> {
    use std::os::unix::fs::PermissionsExt;
    Ok(fs::metadata(path)?.permissions().mode() & 0o100 != 0)
}

#[cfg(not(unix))]
fn runs(_: &Path) -> io::Result<bool> {
    Ok(false)
}

fn list(folder: &Path, under: &str, out: &mut Vec<String>) -> io::Result<()> {
    for e in fs::read_dir(folder.join(under))? {
        let e = e?;
        let name = e.file_name().into_string().map_err(|n| io::Error::new(io::ErrorKind::InvalidData, format!("odd name {n:?}")))?;
        let path = if under.is_empty() { name } else { format!("{under}/{name}") };
        if e.file_type()?.is_dir() {
            list(folder, &path, out)?;
        } else {
            out.push(path);
        }
    }
    Ok(())
}
