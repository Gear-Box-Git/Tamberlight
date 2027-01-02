//! What differs between Windows and Linux: folders, shortcuts, and the list of installed programs.

pub use own::*;

#[cfg(windows)]
mod own {
    use std::{
        os::windows::ffi::OsStrExt,
        path::{Path, PathBuf},
    };
    use windows::{
        core::{w, Interface, Result, HSTRING, PCWSTR},
        Win32::{
            System::{
                Com::{CoCreateInstance, CoInitializeEx, CoTaskMemFree, IPersistFile, CLSCTX_INPROC_SERVER, COINIT_APARTMENTTHREADED},
                Console::{AttachConsole, ATTACH_PARENT_PROCESS},
                Registry::{RegDeleteTreeW, RegSetKeyValueW, HKEY_CURRENT_USER, REG_DWORD, REG_SZ},
            },
            UI::Shell::{
                FOLDERID_Desktop, FOLDERID_LocalAppData, FOLDERID_Programs, FileOpenDialog, IFileOpenDialog, IShellLinkW, SHGetKnownFolderPath, ShellLink,
                FOS_FORCEFILESYSTEM, FOS_PICKFOLDERS, KF_FLAG_DEFAULT, SIGDN_FILESYSPATH,
            },
        },
    };

    pub const CAN_CHOOSE: bool = true;
    const LISTED: PCWSTR = w!(r"Software\Microsoft\Windows\CurrentVersion\Uninstall\Tamberlight");

    /// Lets what we print show in the terminal that started us, if one did.
    pub fn use_terminal() {
        // SAFETY: takes no memory of ours.
        let _ = unsafe { AttachConsole(ATTACH_PARENT_PROCESS) };
    }

    /// A plain message, for when our own window does not open.
    pub fn tell(text: &str) {
        use windows::Win32::UI::WindowsAndMessaging::{MessageBoxW, MB_ICONWARNING};
        // SAFETY: the text outlives the call.
        unsafe { MessageBoxW(None, &HSTRING::from(text), w!("Tamberlight"), MB_ICONWARNING) };
    }

    /// Opens a text file in whatever the player reads those with.
    pub fn show(file: &Path) {
        let _ = std::process::Command::new("explorer").arg(file).spawn();
    }

    pub fn has_screen() -> bool {
        true
    }

    fn known(folder: &windows::core::GUID) -> Result<PathBuf> {
        // SAFETY: Windows gives us a text that ends with 0, and wants it back.
        unsafe {
            let text = SHGetKnownFolderPath(folder, KF_FLAG_DEFAULT, None)?;
            let path = text.to_string().map(PathBuf::from);
            CoTaskMemFree(Some(text.0.cast()));
            Ok(path?)
        }
    }

    /// Needs no administrator.
    pub fn usual_folder() -> PathBuf {
        known(&FOLDERID_LocalAppData).unwrap_or_else(|_| PathBuf::from(".")).join(r"Programs\Tamberlight")
    }

    pub fn choose_folder() -> Option<PathBuf> {
        // SAFETY: plain use of a dialog of Windows, on the window's own thread, which has set up COM.
        unsafe {
            let ask: IFileOpenDialog = CoCreateInstance(&FileOpenDialog, None, CLSCTX_INPROC_SERVER).ok()?;
            ask.SetOptions(FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM).ok()?;
            ask.SetTitle(w!("Where should Tamberlight go?")).ok()?;
            ask.Show(None).ok()?;
            let text = ask.GetResult().ok()?.GetDisplayName(SIGDN_FILESYSPATH).ok()?;
            let path = text.to_string().ok().map(PathBuf::from);
            CoTaskMemFree(Some(text.0.cast()));
            path
        }
    }

    fn shortcuts() -> Vec<PathBuf> {
        [&FOLDERID_Programs, &FOLDERID_Desktop].into_iter().filter_map(|f| Some(known(f).ok()?.join("Tamberlight.lnk"))).collect()
    }

    /// Start menu, desktop, and the list of installed programs, for this user only.
    pub fn settle(launcher: &Path, root: &Path, bytes: u64) -> std::result::Result<(), String> {
        let all = || -> Result<()> {
            let first = !listed();
            for at in shortcuts() {
                // A player who deleted one does not want it back.
                if first || at.exists() {
                    shortcut(&at, launcher, root)?;
                }
            }
            let path = launcher.display();
            set(w!("DisplayName"), "Tamberlight")?;
            set(w!("Publisher"), "Tamberlight")?;
            set(w!("DisplayIcon"), &path.to_string())?;
            set(w!("InstallLocation"), &root.display().to_string())?;
            set(w!("UninstallString"), &format!("\"{path}\" --uninstall"))?;
            set_number(w!("EstimatedSize"), u32::try_from(bytes / 1024).unwrap_or(u32::MAX))?;
            set_number(w!("NoModify"), 1)?;
            set_number(w!("NoRepair"), 1)
        };
        all().map_err(|e| e.to_string())
    }

    fn listed() -> bool {
        use windows::Win32::System::Registry::{RegCloseKey, RegOpenKeyExW, HKEY, KEY_READ};
        let mut key = HKEY::default();
        // SAFETY: opens and closes a key that is ours.
        unsafe {
            let found = RegOpenKeyExW(HKEY_CURRENT_USER, LISTED, None, KEY_READ, &mut key).is_ok();
            if found {
                let _ = RegCloseKey(key);
            }
            found
        }
    }

    fn shortcut(at: &Path, to: &Path, folder: &Path) -> Result<()> {
        // SAFETY: the texts outlive the calls, and every caller is on a thread of ours.
        unsafe {
            let _ = CoInitializeEx(None, COINIT_APARTMENTTHREADED);
            let link: IShellLinkW = CoCreateInstance(&ShellLink, None, CLSCTX_INPROC_SERVER)?;
            link.SetPath(&HSTRING::from(to))?;
            link.SetWorkingDirectory(&HSTRING::from(folder))?;
            link.SetDescription(w!("Play Tamberlight"))?;
            link.cast::<IPersistFile>()?.Save(&HSTRING::from(at), true)
        }
    }

    fn set(name: PCWSTR, text: &str) -> Result<()> {
        let wide: Vec<u16> = std::ffi::OsStr::new(text).encode_wide().chain([0]).collect();
        // SAFETY: the size is that of the text, with its 0.
        unsafe { RegSetKeyValueW(HKEY_CURRENT_USER, LISTED, name, REG_SZ.0, Some(wide.as_ptr().cast()), wide.len() as u32 * 2).ok() }
    }

    fn set_number(name: PCWSTR, n: u32) -> Result<()> {
        // SAFETY: four bytes, as it says.
        unsafe { RegSetKeyValueW(HKEY_CURRENT_USER, LISTED, name, REG_DWORD.0, Some((&raw const n).cast()), 4).ok() }
    }

    /// The program that does this cannot delete itself, so it moves to the folder that Windows clears.
    pub fn unsettle(root: &Path, launcher: &str, listed: bool) {
        if listed {
            for at in shortcuts() {
                let _ = std::fs::remove_file(at);
            }
            // SAFETY: a key of ours.
            let _ = unsafe { RegDeleteTreeW(HKEY_CURRENT_USER, LISTED) };
        }
        let own = root.join(format!("{launcher}.exe"));
        if std::fs::remove_file(&own).is_err() {
            let _ = std::fs::rename(&own, std::env::temp_dir().join(format!("{launcher}-{}.exe", std::process::id())));
        }
        let _ = std::fs::remove_file(root.join("lock"));
        let _ = std::fs::remove_dir(root);
    }
}

#[cfg(not(windows))]
mod own {
    use crate::draw::icon;
    use std::{
        env, fs, io,
        path::{Path, PathBuf},
    };

    /// Use --folder instead.
    pub const CAN_CHOOSE: bool = false;

    pub fn use_terminal() {}

    pub fn tell(_: &str) {}

    pub fn show(file: &Path) {
        let _ = std::process::Command::new("xdg-open").arg(file).spawn();
    }

    pub fn has_screen() -> bool {
        ["WAYLAND_DISPLAY", "DISPLAY"].iter().any(|v| env::var_os(v).is_some_and(|v| !v.is_empty()))
    }

    fn data() -> PathBuf {
        let set = env::var_os("XDG_DATA_HOME").map(PathBuf::from).filter(|p| p.is_absolute());
        set.unwrap_or_else(|| PathBuf::from(env::var_os("HOME").unwrap_or_default()).join(".local/share"))
    }

    pub fn usual_folder() -> PathBuf {
        data().join("Tamberlight")
    }

    pub fn choose_folder() -> Option<PathBuf> {
        None
    }

    fn entry() -> PathBuf {
        data().join("applications/tamberlight.desktop")
    }

    /// The list of programs that every desktop shows.
    pub fn settle(launcher: &Path, root: &Path, _: u64) -> Result<(), String> {
        let (picture, solid) = icon(256);
        let (image, entry) = (root.join("icon.png"), entry());
        let all = || -> io::Result<()> {
            fs::write(&image, picture.png(|i| solid[i]))?;
            fs::create_dir_all(entry.parent().unwrap_or(Path::new("/")))?;
            fs::write(&entry, desktop(launcher, &image))
        };
        all().map_err(|e| e.to_string())
    }

    fn desktop(launcher: &Path, image: &Path) -> String {
        // Inside quotes these need a backslash, which itself needs one in such a file. % starts a code.
        let quoted: String = launcher.display().to_string().chars().fold(String::new(), |mut s, c| {
            match c {
                '"' | '`' | '$' => s.extend(["\\\\", &c.to_string()]),
                '\\' => s.push_str(r"\\\\"),
                '%' => s.push_str("%%"),
                _ => s.push(c),
            }
            s
        });
        format!(
            "[Desktop Entry]\nType=Application\nName=Tamberlight\nComment=Live, work and fight in one star system\n\
             Exec=\"{quoted}\"\nIcon={}\nTerminal=false\nCategories=Game;Simulation;\nActions=remove;\n\n\
             [Desktop Action remove]\nName=Remove Tamberlight\nExec=\"{quoted}\" --uninstall\n",
            image.display()
        )
    }

    pub fn unsettle(root: &Path, launcher: &str, listed: bool) {
        if listed {
            let _ = fs::remove_file(entry());
        }
        for f in [launcher, "icon.png", "lock"] {
            let _ = fs::remove_file(root.join(f));
        }
        let _ = fs::remove_dir(root);
    }

    #[cfg(test)]
    mod tests {
        #[test]
        fn odd_folders_are_quoted() {
            let text = super::desktop("/a b/50% $x/go".as_ref(), "/i.png".as_ref());
            assert!(text.contains("Exec=\"/a b/50%% \\\\$x/go\"\n"), "{text}");
        }
    }
}
