//! Gives the Windows program its icon and its name, which Windows shows when it asks whether to run it.

fn main() {
    println!("cargo::rerun-if-changed=icon.ico");
    if std::env::var("CARGO_CFG_WINDOWS").is_ok() {
        winresource::WindowsResource::new()
            .set_icon("icon.ico")
            .set("ProductName", "Tamberlight")
            .set("FileDescription", "Tamberlight")
            .set("OriginalFilename", "Tamberlight-Setup.exe")
            .set("LegalCopyright", "")
            .compile()
            .expect("the icon and name of the program");
    }
}
