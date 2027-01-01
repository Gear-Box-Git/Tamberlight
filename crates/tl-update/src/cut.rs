//! Where to cut a file into pieces, so that what did not change stays the same piece in the next release.

use std::{
    fs::File,
    io::{self, Read, Seek, SeekFrom},
};

const LARGEST: u64 = 1 << 20;
/// Small files of the game's package share a piece, because each piece costs about 60 bytes in the list.
const ENOUGH: u64 = 256 << 10;

/// One file inside Godot's package.
pub struct Entry {
    pub name: Vec<u8>,
    /// From the start of the package.
    pub at: u64,
    pub size: u64,
    pub md5: [u8; 16],
}

pub const HEAD: usize = 112;

/// What the package holds, in the order it lists them. None if this is not a package, or not in the format we know.
pub fn entries(f: &mut File) -> io::Result<Option<Vec<Entry>>> {
    let length = f.seek(SeekFrom::End(0))?;
    f.seek(SeekFrom::Start(0))?;
    let mut head = [0; HEAD];
    if length < HEAD as u64 || f.read_exact(&mut head).is_err() {
        return Ok(None);
    }
    let u32_at = |i: usize| u32::from_le_bytes(head[i..i + 4].try_into().expect("four bytes"));
    let u64_at = |i: usize| u64::from_le_bytes(head[i..i + 8].try_into().expect("eight bytes"));
    let (base, listed) = (u64_at(24), u64_at(32));
    if &head[..4] != b"GDPC" || u32_at(4) != 4 || u32_at(20) != 2 || base != HEAD as u64 || listed > length || length - listed > 1 << 28 {
        return Ok(None);
    }
    let mut list = Vec::new();
    f.seek(SeekFrom::Start(listed))?;
    f.read_to_end(&mut list)?;
    Ok(read_list(&list, base, listed))
}

fn read_list(mut list: &[u8], base: u64, end: u64) -> Option<Vec<Entry>> {
    fn take<'a>(list: &mut &'a [u8], n: usize) -> Option<&'a [u8]> {
        let (now, rest) = list.split_at_checked(n)?;
        *list = rest;
        Some(now)
    }
    let number = |list: &mut &[u8]| Some(u32::from_le_bytes(take(list, 4)?.try_into().ok()?) as usize);
    let long = |list: &mut &[u8]| Some(u64::from_le_bytes(take(list, 8)?.try_into().ok()?));
    let mut out = Vec::new();
    for _ in 0..number(&mut list)? {
        let n = number(&mut list)?;
        let name = take(&mut list, n)?.to_vec();
        let (at, size) = (base.checked_add(long(&mut list)?)?, long(&mut list)?);
        let md5 = take(&mut list, 16)?.try_into().ok()?;
        // Encrypted and removed files have flags, and we have neither.
        if number(&mut list)? != 0 || at.checked_add(size)? > end {
            return None;
        }
        out.push(Entry { name, at, size, md5 });
    }
    Some(out)
}

/// The sizes of the pieces of a file, in order.
pub fn cuts(f: &mut File) -> io::Result<Vec<u32>> {
    let length = f.metadata()?.len();
    let mut ends: Vec<(u64, u8)> = Vec::new();
    if let Some(mut list) = entries(f)? {
        list.sort_by_key(|e| e.at);
        list.dedup_by_key(|e| e.at);
        // Up to where the next begins, so that the gap between two goes with the first.
        ends = list.windows(2).map(|w| (w[1].at, w[0].md5[0])).collect();
        ends.extend(list.last().map(|e| ((e.at + e.size).next_multiple_of(32).min(length), 0)));
    }
    ends.push((length, 0));
    let (mut out, mut from, mut last) = (Vec::new(), 0, 0);
    let mut split = |from: &mut u64, to: u64| {
        while *from < to {
            let n = LARGEST.min(to - *from);
            out.push(n as u32);
            *from += n;
        }
    };
    for (end, mark) in ends {
        if end <= last {
            continue;
        }
        if end - last >= ENOUGH {
            split(&mut from, last);
        }
        // Whether to end a shared piece here depends on what is in it, not on what came before.
        if end - last >= ENOUGH || end - from >= ENOUGH || mark % 8 == 0 {
            split(&mut from, end);
        }
        last = end;
    }
    split(&mut from, length);
    Ok(out)
}
