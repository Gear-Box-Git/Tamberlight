//! Writes the table that the base and workbench screens read. Run it after changing data/bases or data/craft.
fn main() -> std::io::Result<()> {
    let path = concat!(env!("CARGO_MANIFEST_DIR"), "/../../client/assets/bases/catalogue.json");
    std::fs::write(path, tl_bases::view::standard())
}
