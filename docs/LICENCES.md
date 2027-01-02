# Outside code, art, audio and fonts

| Item | Source | Licence | Used in |
|---|---|---|---|
| Barlow Bold, Barlow SemiBold, Barlow Condensed SemiBold (lettering painted on ships) | https://github.com/google/fonts/tree/main/ofl/barlow | SIL Open Font License 1.1, copy in `art/ships/fonts/OFL.txt` | `art/ships` |
| Godot 4.8 | godotengine.org | MIT | Client engine |
| GearyForge logo | Given by the project's owner for this game; redrawn in `art/logo/gearyforge.svg` | The owner's own | Start-up picture, `client/boot/splash.png` |
| Rust crates | crates.io, listed in `Cargo.lock` | Each crate's own; to be checked automatically before the first release | Client and server |
| Opus voice codec (libopus 1.6), built from source by the crate `opusic-sys` | opus-codec.org, crates.io | BSD 3-Clause; its notice must ship with the game | Client and server |
| Moonshine Tiny (English), the model that writes down what players say, by Useful Sensors (now Moonshine AI) | Model: `@moonshine-ai/moonshine-js` 0.1.29 (npmjs.com), word list: `moonshine-voice` 0.1.6 (pypi.org); `tools/build/speech_model.py` | MIT; its text ships beside it as `speech/LICENCE.txt`. Only the English model is MIT: those for other languages are not, and are not used | The folder `speech` beside the game, 28 MB |
| Barlow Condensed SemiBold | github.com/google/fonts, ofl/barlowcondensed | SIL OFL 1.1 (copy in `art/places/fonts`) | Raised lettering in places |
| Vollkorn SC Bold | github.com/google/fonts, ofl/vollkornsc | SIL OFL 1.1 (copy in `art/places/fonts`) | Vantry shop signs |
| Barlow and Barlow Condensed, used for raised lettering on models | Google Fonts, github.com/google/fonts, `ofl/barlow` and `ofl/barlowcondensed` | SIL Open Font License 1.1, copy in `art/gear/fonts/OFL.txt` | `art/gear` |
| Barlow and Barlow Condensed (Regular, Medium, SemiBold) | github.com/google/fonts, by The Barlow Project Authors | SIL Open Font Licence 1.1, text in `client/assets/fonts/OFL-Barlow.txt` | All interface text |
| Tower and guide voices, and the blurred crowd in place sounds | Made with Kokoro-82M (huggingface.co/hexgrad/Kokoro-82M) through kokoro-onnx (github.com/thewh1teagle/kokoro-onnx). The model is not shipped | Apache 2.0 (model), MIT (kokoro-onnx) | `client/assets/audio/voice`, `art/audio/source/crowd.ogg`, three beds in `client/assets/audio/bed` |
| Vollkorn SC Bold (Calloway & Finch and Kettle & Pike lettering) | github.com/google/fonts, ofl/vollkornsc | SIL OFL 1.1 (copy in `art/ships/fonts/OFL-VollkornSC.txt`) | `art/ships` |
| Character bodies, skins, eyes, brows, lashes and hair (MakeHuman, by Data Collection AB, Joel Palmius and Jonas Hauquier; bun hairstyle by RehmanPolanski) | MPFB2 data in `anny` 0.6.2 (pypi.org) and `ara3d-data` 1.4.0 (npmjs.com); `art/character/fetch_sources.sh` | CC0 1.0 | `client/assets/character`. No motion capture is used |
| Barlow, Barlow Condensed, Vollkorn, Courier Prime, Kalam, Patrick Hand, Caveat and Stardos Stencil (type and handwriting on printed paper) | github.com/google/fonts, `ofl/` | SIL Open Font License 1.1, copies in `art/print/fonts/OFL-*.txt` | `art/print`, and the plates on units in `art/units`. All words and drawings on the sheets are our own |
| Character bodies, skins, eye shapes and brow shapes (MakeHuman, by Data Collection AB, Joel Palmius and Jonas Hauquier). Hair, lashes and iris pictures are our own, made by `art/character` | MPFB2 data in `anny` 0.6.2 (pypi.org) and `ara3d-data` 1.4.0 (npmjs.com); `art/character/fetch_sources.sh` | CC0 1.0 | `client/assets/character`. No motion capture is used |
| Shots of real guns (The Free Firearm Sound Library, by Ben Jaszczak, Brian Nelson, Kevin Heras and Matthew Nanney) | opengameart.org/content/the-free-firearm-sound-library | CC0 1.0 | `art/audio/source/guns`, `client/assets/audio/gun` |
| Magazines, bolts, pumps, levers and shells being worked, by a dozen recordists | freesound.org, each named in `art/audio/source/guns/README.md` | CC0 1.0 | `art/audio/source/guns`, `client/assets/audio/gun` |
