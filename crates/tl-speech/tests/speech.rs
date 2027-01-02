//! Needs the model: `python3 tools/build/speech_model.py`. Without it there is nothing to test, except in CI,
//! where `rust_tests.py` has fetched it.

use std::{path::PathBuf, time::{Duration, Instant}};
use tl_speech::{Recogniser, Scribe, RATE};

fn model() -> Option<PathBuf> {
    let folder = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../build/speech");
    let there = tl_speech::FILES.iter().all(|f| folder.join(f).exists());
    assert!(there || std::env::var_os("GITHUB_ACTIONS").is_none(), "no model in {folder:?}");
    if !there {
        println!("left out: no model in {folder:?}");
    }
    there.then_some(folder)
}

/// Rosa, in our own recording: "Plot Vantry and line up with the marker."
fn line() -> Vec<f32> {
    include_bytes!("line.pcm").chunks_exact(2).map(|b| f32::from(i16::from_le_bytes([b[0], b[1]])) / 32768.0).collect()
}

/// As another sound card gives it: each sample several times.
fn at_48k(sound: &[f32]) -> Vec<f32> {
    sound.iter().flat_map(|s| [*s; 3]).collect()
}

fn wait<T: Copy + PartialEq + Send + 'static>(s: &mut Scribe<T>) -> Option<Result<(T, String), String>> {
    let start = Instant::now();
    while start.elapsed() < Duration::from_secs(60) {
        if let Some(said) = s.poll() {
            return Some(said);
        }
        std::thread::sleep(Duration::from_millis(5));
    }
    None
}

#[test]
fn a_spoken_line_is_written_down() {
    let Some(folder) = model() else { return };
    let model = Recogniser::open(&folder, 2).unwrap();
    let text = model.words(&line()).unwrap();
    println!("{text}");
    assert!(text.contains("line up with the marker"), "{text}");
    assert_eq!(model.words(&line()[..1000]).unwrap(), "", "too short to be a word");
    // Noise may be taken for a word or two, but it has an end.
    let noise: Vec<f32> = (0..RATE * 3).map(|i| ((i * 7919 % 1009) as f32 / 1009.0 - 0.5) * 0.2).collect();
    assert!(model.words(&noise).unwrap().len() < 200);
}

#[test]
fn a_scribe_writes_each_sentence_with_where_it_was_said() {
    let Some(folder) = model() else { return };
    let mut s = Scribe::start(&folder);
    let pause = vec![0.0; 48_000];
    for (on, sound) in [(1, &pause), (1, &at_48k(&line())), (1, &pause), (2, &at_48k(&line()))] {
        sound.chunks(960).for_each(|c| s.push(on, c, 48_000.0));
    }
    s.finish(); // the key is let go before any pause
    for on in [1, 2] {
        let (at, text) = wait(&mut s).expect("a sentence").unwrap();
        assert!(at == on && text.contains("line up with the marker"), "{at} {text}");
    }
    // A click is not a sentence, and neither is silence.
    s.push(1, &[0.5; 2000], 48_000.0);
    s.push(1, &pause, 48_000.0);
    s.finish();
    std::thread::sleep(Duration::from_millis(300));
    assert_eq!(s.poll(), None);
}

#[test]
fn without_its_files_it_says_so_and_harms_nothing() {
    let mut s = Scribe::start(&std::env::temp_dir().join("tl-speech-nothing-here"));
    assert!(wait(&mut s).expect("an answer").is_err());
    at_48k(&line()).chunks(960).for_each(|c| s.push((), c, 48_000.0));
    s.finish();
    s.push((), &[f32::NAN; 5000], 8_000.0);
}
