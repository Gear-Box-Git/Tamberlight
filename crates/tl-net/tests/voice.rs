//! Speech from one end to the other, with loss and uneven arrival.

use std::f32::consts::TAU;
use tl_core::{msg::Channel, EntityId};
use tl_net::voice::*;

const WHO: EntityId = EntityId(7);

/// Something like a held vowel.
fn hum(rate: f64, seconds: f64) -> Vec<f32> {
    (0..(rate * seconds) as usize)
        .map(|i| {
            let t = (i as f64 / rate) as f32;
            (1..6).map(|h| (TAU * 140.0 * h as f32 * t).sin() * 0.25 / h as f32).sum()
        })
        .collect()
}

fn level(s: &[f32]) -> f32 {
    (s.iter().map(|v| v * v).sum::<f32>() / s.len().max(1) as f32).sqrt()
}

/// How strongly the hum's note sounds in it, against all the rest.
fn note(s: &[f32]) -> f32 {
    let (mut a, mut b) = (0.0, 0.0);
    for (i, v) in s.iter().enumerate() {
        let w = TAU * 140.0 * i as f32 / RATE as f32;
        a += v * w.sin();
        b += v * w.cos();
    }
    (a * a + b * b).sqrt() / s.len() as f32 * 2.0
}

/// Plays `spoken` in real time. `path` says how many frames late each one comes, `None` if never.
fn listen(spoken: &[Vec<Spoken>], mut path: impl FnMut(usize) -> Option<usize>) -> Vec<f32> {
    let mut voices = Voices::default();
    let mut arriving: Vec<Vec<Heard>> = vec![Vec::new(); spoken.len() + 60];
    let mut n = 0;
    for (at, frames) in spoken.iter().enumerate() {
        for f in frames {
            if let Some(late) = path(n) {
                arriving[at + late].push(f.clone().heard_from(WHO));
            }
            n += 1;
        }
    }
    let mut sound = Vec::new();
    for now in arriving {
        now.into_iter().for_each(|h| voices.hear(h));
        let mut out = [0.0; FRAME];
        voices.play(WHO, &mut out);
        sound.extend(out);
    }
    assert_eq!(voices.talking().count(), 0, "still talking a second after the end");
    sound
}

/// 20 ms at a time, as a sound card gives it.
fn speak(mic: &mut Microphone, rate: f64, sound: &[f32]) -> Vec<Vec<Spoken>> {
    sound.chunks((rate / 50.0) as usize).map(|c| mic.push(c)).collect()
}

#[test]
fn speech_arrives_whole_and_silence_is_not_sent() {
    for rate in [16_000.0, 44_100.0, 48_000.0, 96_000.0] {
        let mut mic = Microphone::new(rate).unwrap();
        let mut sound = vec![0.0; rate as usize];
        sound.extend(hum(rate, 1.0));
        sound.extend(vec![0.0; rate as usize]);
        let spoken = speak(&mut mic, rate, &sound);
        let sent: usize = spoken.iter().map(Vec::len).sum();
        assert!((51..=70).contains(&sent), "{sent} frames sent for one second of speech at {rate}");
        let bytes: usize = spoken.iter().flatten().map(Spoken::size).sum();
        assert!(bytes < 5_000, "{bytes} bytes for a second");
        let heard = listen(&spoken, |_| Some(0));
        let loud = heard.chunks(FRAME).filter(|f| level(f) > 0.05).count();
        assert!((48..=54).contains(&loud), "{loud} loud frames of 50 at {rate}");
        let from = heard.chunks(FRAME).position(|f| level(f) > 0.05).unwrap();
        assert!((50..=56).contains(&from), "began after {from} frames instead of 50 at {rate}");
        let middle = &heard[(from + 10) * FRAME..(from + 40) * FRAME];
        assert!(note(middle) > 0.18, "the note is {:.2} of 0.25 at {rate}", note(middle));
    }
}

#[test]
fn loss_and_uneven_arrival_leave_no_holes() {
    let rate = 48_000.0;
    let spoken = speak(&mut Microphone::new(rate).unwrap(), rate, &hum(rate, 6.0));
    let mut seed = 12345u32;
    let mut roll = move || {
        seed = seed.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        (seed >> 16) as usize % 100
    };
    let heard = listen(&spoken, |_| (roll() >= 5).then(|| 4 + roll() % 3));
    let from = heard.chunks(FRAME).position(|f| level(f) > 0.05).unwrap();
    // The first second is for learning how uneven the line is.
    let quiet = heard.chunks(FRAME).skip(from + 50).take(230).filter(|f| level(f) < 0.05).count();
    assert!(quiet <= 6, "{quiet} silent frames of 230");
}

#[test]
fn someone_who_starts_again_is_heard_again() {
    let rate = 48_000.0;
    let (one, two) = (hum(rate, 0.5), vec![0.0; 48_000]);
    let mut spoken = speak(&mut Microphone::new(rate).unwrap(), rate, &[&one[..], &two].concat());
    // A new microphone counts from somewhere else.
    spoken.extend(speak(&mut Microphone::new(rate).unwrap(), rate, &one));
    let heard = listen(&spoken, |_| Some(0));
    let loud = |s: &[f32]| s.chunks(FRAME).filter(|f| level(f) > 0.05).count();
    assert!(loud(&heard[..60 * FRAME]) >= 23 && loud(&heard[60 * FRAME..]) >= 23);
}

#[test]
fn one_voice_that_comes_by_two_ways_is_played_once() {
    let rate = 48_000.0;
    let spoken = speak(&mut Microphone::new(rate).unwrap(), rate, &hum(rate, 1.0));
    let mut voices = Voices::default();
    let (mut sound, mut on) = (Vec::new(), Vec::new());
    for (n, frames) in spoken.iter().enumerate() {
        for f in frames {
            let air = f.clone().heard_from(WHO);
            if n < 25 {
                voices.hear(air.clone());
            }
            voices.hear(air.by(Channel::Radio(4)));
        }
        let mut out = [0.0; FRAME];
        voices.play(WHO, &mut out);
        sound.extend(out);
        on.push(voices.on(WHO));
    }
    assert_eq!(voices.talking().count(), 1);
    let middle = &sound[10 * FRAME..40 * FRAME];
    assert!((0.18..0.3).contains(&note(middle)), "{}", note(middle));
    assert_eq!(on.last(), Some(&Some(Channel::Radio(4))));
}

#[test]
fn rubbish_never_panics() {
    let mut voices = Voices::default();
    let mut out = [0.0; 777];
    for i in 0..5_000u32 {
        let bytes: Vec<u8> = (0..rand::random::<u8>()).map(|_| rand::random()).collect();
        voices.hear(Heard::new(EntityId(u64::from(i % 40)), rand::random(), bytes));
        voices.play(EntityId(u64::from(i % 40)), &mut out);
        assert!(out.iter().all(|s| s.is_finite()));
    }
    assert!(voices.talking().count() <= 24);
    let mut mic = Microphone::new(44_100.0).unwrap();
    mic.push(&[f32::NAN, f32::INFINITY, -9.0e9]);
    assert!(Microphone::new(0.0).is_err() && Microphone::new(f64::NAN).is_err());
}

#[test]
fn voices_fade_with_distance() {
    assert_eq!(loudness(0.0), 1.0);
    assert_eq!(loudness(RANGE), 0.0);
    let steps: Vec<_> = (0..=30).map(|m| loudness(f64::from(m))).collect();
    assert!(steps.windows(2).all(|w| w[1] <= w[0]), "{steps:?}");
}
