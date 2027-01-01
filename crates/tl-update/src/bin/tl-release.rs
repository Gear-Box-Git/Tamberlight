//! For whoever builds a release. Players never see it.
//!
//! tl-release tidy PACKAGE.pck...                 makes Godot's packages smaller, see tidy.rs
//! tl-release publish OUT NAME=FOLDER=PROGRAM[=LAUNCHER]...   makes what the launcher downloads

use std::{path::Path, process::ExitCode};
use tl_update::{
    publish::{publish, Build, LARGEST_PACK},
    size,
    tidy::{tidy, Made},
};

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let mut made = Made::default();
    let done = match args.split_first() {
        Some((what, packages)) if what == "tidy" && !packages.is_empty() => packages.iter().try_for_each(|p| {
            let (before, after) = tidy(Path::new(p), &mut made).map_err(|e| format!("{p}: {e}"))?;
            println!("{p}: {}, now {}", size(before), size(after));
            Ok(())
        }),
        Some((what, [out, builds @ ..])) if what == "publish" && !builds.is_empty() => builds
            .iter()
            .map(|b| {
                let mut part = b.split('=').map(String::from);
                let (Some(name), Some(folder), Some(program)) = (part.next(), part.next(), part.next()) else {
                    return Err(format!("{b} is not NAME=FOLDER=PROGRAM"));
                };
                Ok(Build { name, folder: folder.into(), program, launcher: part.next().map(Into::into) })
            })
            .collect::<Result<Vec<_>, _>>()
            .and_then(|b| publish(&b, Path::new(out), LARGEST_PACK).map_err(|e| e.to_string())),
        _ => Err("tl-release tidy PACKAGE... or tl-release publish OUT NAME=FOLDER=PROGRAM[=LAUNCHER]...".into()),
    };
    if let Err(e) = done {
        eprintln!("{e}");
        return ExitCode::FAILURE;
    }
    ExitCode::SUCCESS
}
