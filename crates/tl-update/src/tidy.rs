//! Makes Godot's package smaller, and the same where nothing changed, without changing what anything looks like:
//! - every ship model brings its own copies of the same pictures, and one of each is enough;
//! - Godot compresses models in blocks of 4 KB, and a third goes if each is compressed whole;
//! - Godot gives the parts of a model new random numbers in every build, which made every model differ every time.

use crate::cut::{entries, HEAD};
use rayon::prelude::*;
use std::{
    collections::HashMap,
    fs::{self, File},
    io::{self, BufWriter, Read, Seek, SeekFrom, Write},
    path::{Path, PathBuf},
};

/// Where to find what an earlier package already had made smaller, because the packages for Windows and Linux hold almost
/// the same: by what it was and, for a model, its name.
#[derive(Default)]
pub struct Made(HashMap<Key, (PathBuf, u64, u64)>);
type Key = ([u8; 16], u64, Option<Vec<u8>>);

/// Rewrites the package in place. Returns its size before and after.
pub fn tidy(path: &Path, made: &mut Made) -> io::Result<(u64, u64)> {
    let mut old = File::open(path)?;
    let before = old.metadata()?.len();
    // A new Godot may need changes here.
    let list = entries(&mut old)?.ok_or_else(|| wrong("the package is not in the format that tidy knows"))?;
    let small = path.with_extension("small");
    let mut new = BufWriter::with_capacity(1 << 20, File::create(&small)?);
    let mut head = [0; HEAD];
    old.seek(SeekFrom::Start(0))?;
    old.read_exact(&mut head)?;
    new.write_all(&head)?;
    let mut at = HEAD as u64;
    // By what is in them. Models also by name, because their numbers are made from it.
    let key = |i: usize| (list[i].md5, list[i].size, model(&list[i].name).then(|| list[i].name.clone()));
    let mut kept = HashMap::new();
    let mut firsts = Vec::new();
    for i in 0..list.len() {
        kept.entry(key(i)).or_insert_with(|| {
            firsts.push(i);
            (0, 0, [0; 16])
        });
    }
    let pad = |new: &mut BufWriter<File>, at: &mut u64| {
        let gap = at.next_multiple_of(32) - *at;
        *at += gap;
        new.write_all(&[0; 32][..gap as usize])
    };
    for some in firsts.chunks(64) {
        let new_ones: Vec<io::Result<Vec<u8>>> = some
            .par_iter()
            .map(|&i| {
                let e = &list[i];
                if let Some((path, at, size)) = made.0.get(&key(i)) {
                    return read(path, *at, *size);
                }
                let data = read(path, e.at, e.size)?;
                let name = String::from_utf8_lossy(&e.name).trim_end_matches('\0').to_string();
                if md5::compute(&data).0 != e.md5 {
                    return Err(wrong(&format!("{name} is damaged")));
                }
                shrink(&name, data).map_err(|e| wrong(&format!("{name}: {e}")))
            })
            .collect();
        for (&i, data) in some.iter().zip(new_ones) {
            let data = data?;
            pad(&mut new, &mut at)?;
            kept.insert(key(i), (at - HEAD as u64, data.len() as u64, md5::compute(&data).0));
            new.write_all(&data)?;
            at += data.len() as u64;
        }
    }
    pad(&mut new, &mut at)?;
    new.write_all(&(list.len() as u32).to_le_bytes())?;
    for (i, e) in list.iter().enumerate() {
        let (at, size, md5) = kept[&key(i)];
        new.write_all(&(e.name.len() as u32).to_le_bytes())?;
        new.write_all(&e.name)?;
        new.write_all(&at.to_le_bytes())?;
        new.write_all(&size.to_le_bytes())?;
        new.write_all(&md5)?;
        new.write_all(&0u32.to_le_bytes())?;
    }
    head[32..40].copy_from_slice(&at.to_le_bytes());
    new.seek(SeekFrom::Start(0))?;
    new.write_all(&head)?;
    let new = new.into_inner().map_err(|e| e.into_error())?;
    let after = new.metadata()?.len();
    drop((old, new));
    fs::rename(&small, path)?;
    for (key, (at, size, _)) in kept {
        made.0.insert(key, (path.into(), HEAD as u64 + at, size));
    }
    Ok((before, after))
}

fn read(path: &Path, at: u64, size: u64) -> io::Result<Vec<u8>> {
    let mut f = File::open(path)?;
    f.seek(SeekFrom::Start(at))?;
    let mut data = vec![0; size as usize];
    f.read_exact(&mut data)?;
    Ok(data)
}

fn wrong(why: &str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, why)
}

/// True for a model that Godot imported. Scenes of our own are left alone, because their numbers are in git.
fn model(name: &[u8]) -> bool {
    let name = String::from_utf8_lossy(name);
    let name = name.trim_end_matches('\0');
    name.contains(".godot/imported/") && name.ends_with(".scn")
}

fn shrink(name: &str, data: Vec<u8>) -> io::Result<Vec<u8>> {
    let packed = data.starts_with(b"RSCC");
    let mut plain = if packed { open(&data)? } else { data };
    if model(name.as_bytes()) {
        number_parts(name, &mut plain);
    }
    if packed {
        close(&plain)
    } else {
        Ok(plain)
    }
}

/// Unpacks what Godot's FileAccessCompressed wrote: its name, how, the size of a block, the whole size, the packed
/// size of each block, the blocks, and its name again.
fn open(data: &[u8]) -> io::Result<Vec<u8>> {
    let number = |i: usize| {
        let four = data.get(4 * i..4 * i + 4).ok_or_else(|| wrong("cut short"))?;
        Ok::<_, io::Error>(u32::from_le_bytes(four.try_into().expect("four bytes")) as usize)
    };
    let (how, block, size) = (number(1)?, number(2)?, number(3)?);
    if how != 2 || block == 0 || size > 1 << 30 {
        return Err(wrong("compressed in a way that tidy does not know"));
    }
    let blocks = size / block + 1;
    let mut at = 16 + 4 * blocks;
    let mut out = Vec::with_capacity(size);
    let mut zstd = zstd::bulk::Decompressor::new()?;
    for i in 0..blocks {
        let n = number(4 + i)?;
        let from = data.get(at..at + n).ok_or_else(|| wrong("cut short"))?;
        let want = block.min(size - out.len());
        if want > 0 {
            out.extend(zstd.decompress(from, want)?);
        }
        at += n;
    }
    if out.len() != size || &data[at..] != b"RSCC" {
        return Err(wrong("not as long as it says"));
    }
    Ok(out)
}

/// The same as one block.
fn close(plain: &[u8]) -> io::Result<Vec<u8>> {
    let packed = zstd::bulk::compress(plain, 19)?;
    let mut out = Vec::with_capacity(packed.len() + 24);
    out.extend(b"RSCC");
    for n in [2, plain.len() + 1, plain.len(), packed.len()] {
        out.extend(u32::try_from(n).map_err(|_| wrong("too large"))?.to_le_bytes());
    }
    out.extend(packed);
    out.extend(b"RSCC");
    Ok(out)
}

/// A scene gives every node a random number, and only needs them to differ from each other. This makes them from the
/// scene's name and the node's place in it.
fn number_parts(scene: &str, plain: &mut [u8]) {
    // A text with its length, then "a list of whole numbers", and how many.
    const LIST: &[u8] = b"\x09\0\0\0node_ids\0\x20\0\0\0";
    let mut from = 0;
    while let Some(found) = plain[from..].windows(LIST.len()).position(|w| w == LIST) {
        let start = from + found + LIST.len();
        from = start;
        let Some(count) = plain.get(start..start + 4) else { return };
        let count = u32::from_le_bytes(count.try_into().expect("four bytes")) as usize;
        let Some(ids) = count.checked_mul(4).and_then(|n| plain.get_mut(start + 4..)?.get_mut(..n)) else { continue };
        let mut used = std::collections::HashSet::from([0]);
        for (i, id) in ids.as_chunks_mut::<4>().0.iter_mut().enumerate() {
            let mut n = 0;
            for again in 0.. {
                let made = md5::compute(format!("{scene} {i} {again}")).0;
                n = u32::from_le_bytes(made[..4].try_into().expect("four bytes")) & 0x7fff_ffff;
                if used.insert(n) {
                    break;
                }
            }
            *id = n.to_le_bytes();
        }
        from = start + 4 + 4 * count;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// As Godot writes it.
    fn in_blocks(plain: &[u8], block: usize) -> Vec<u8> {
        let count = plain.len() / block + 1;
        let packed: Vec<_> = (0..count).map(|i| zstd::bulk::compress(&plain[(i * block).min(plain.len())..((i + 1) * block).min(plain.len())], 3).unwrap()).collect();
        let mut out = b"RSCC".to_vec();
        for n in [2, block, plain.len()].into_iter().chain(packed.iter().map(Vec::len)) {
            out.extend((n as u32).to_le_bytes());
        }
        out.extend(packed.concat());
        out.extend(b"RSCC");
        out
    }

    fn scene(ids: &[u32]) -> Vec<u8> {
        let mut out: Vec<u8> = (0..20_000u32).flat_map(|i| (i / 7).to_le_bytes()).collect();
        out.extend(b"\x09\0\0\0node_ids\0\x20\0\0\0");
        out.extend((ids.len() as u32).to_le_bytes());
        ids.iter().for_each(|i| out.extend(i.to_le_bytes()));
        out.extend(b"and the rest");
        out
    }

    fn package(files: &[(&str, Vec<u8>)]) -> Vec<u8> {
        let mut head = vec![0; HEAD];
        head[..4].copy_from_slice(b"GDPC");
        head[4] = 4;
        head[20] = 2;
        head[24] = HEAD as u8;
        let (mut out, mut list) = (head, (files.len() as u32).to_le_bytes().to_vec());
        for (name, data) in files {
            out.resize(out.len().next_multiple_of(32), 0);
            list.extend((name.len() as u32).to_le_bytes());
            list.extend(name.as_bytes());
            list.extend(((out.len() - HEAD) as u64).to_le_bytes());
            list.extend((data.len() as u64).to_le_bytes());
            list.extend(md5::compute(data).0);
            list.extend([0; 4]);
            out.extend(data);
        }
        let at = out.len() as u64;
        out[32..40].copy_from_slice(&at.to_le_bytes());
        out.extend(list);
        out
    }

    #[test]
    fn two_builds_of_the_same_thing_become_the_same_and_keep_what_is_in_them() {
        let folder = std::env::temp_dir().join(format!("tl-tidy-{}", std::process::id()));
        fs::create_dir_all(&folder).unwrap();
        let (model, own) = (".godot/imported/tern.glb-1.scn", ".godot/exported/1/boot.scn");
        let picture = vec![7; 5000];
        let mut known = Made::default();
        let made: Vec<_> = [[5, 6, 7], [8, 9, 10]]
            .iter()
            .enumerate()
            .map(|(n, ids)| {
                let path = folder.join(format!("{n}.pck"));
                let files = [(model, in_blocks(&scene(ids), 4096)), (own, in_blocks(&scene(&[5, 6, 7]), 4096)), ("a.png", picture.clone()), ("b.png", picture.clone())];
                fs::write(&path, package(&files)).unwrap();
                let (before, after) = tidy(&path, &mut known).unwrap();
                assert!(after < before);
                fs::read(path).unwrap()
            })
            .collect();
        assert!(made[0] == made[1], "the random numbers are still there");
        let path = folder.join("0.pck");
        let list = entries(&mut File::open(&path).unwrap()).unwrap().unwrap();
        let data = |i: usize| &made[0][list[i].at as usize..][..list[i].size as usize];
        assert_eq!(list[2].at, list[3].at, "the same picture is there twice");
        assert_eq!(data(2), picture);
        assert!(list.iter().enumerate().all(|(i, e)| e.at % 32 == 0 && md5::compute(data(i)).0 == e.md5));
        assert!(open(data(1)).unwrap() == scene(&[5, 6, 7]), "our own scene changed");
        let (new, old) = (open(data(0)).unwrap(), scene(&[5, 6, 7]));
        let differ: Vec<_> = (0..old.len()).filter(|&i| old[i] != new[i]).collect();
        assert!(new.len() == old.len() && differ.iter().all(|i| (old.len() - 24..old.len() - 12).contains(i)), "more than the numbers changed");
        fs::remove_dir_all(folder).unwrap();
    }

    #[test]
    fn blocks_open_whatever_the_size() {
        for n in [0, 1, 4095, 4096, 4097, 8192, 30_000] {
            let plain: Vec<u8> = (0..n).map(|i| (i % 251) as u8).collect();
            assert_eq!(open(&in_blocks(&plain, 4096)).unwrap(), plain);
            assert_eq!(open(&close(&plain).unwrap()).unwrap(), plain);
        }
        assert!(open(b"RSCC\x02\0\0\0").is_err());
    }
}
