//! Turning what somebody says into words, on their own computer and without asking anyone else.
//!
//! The model is Moonshine Tiny (English), by Useful Sensors. It is run by `rten`, which is plain Rust, so
//! nothing has to be installed. `tools/build/speech_model.py` fetches it. This crate stands alone.

mod recogniser;
pub use recogniser::{Recogniser, FILES, LONGEST, RATE};

use std::{
    path::Path,
    sync::mpsc::{channel, sync_channel, Receiver, SyncSender},
};

/// What is listened to at a time, 20 ms.
const FRAME: usize = RATE as usize / 50;
/// Quieter than this is a pause, as for the microphone in `tl-net`.
const QUIET: f32 = 0.01;
/// Frames of pause that end a sentence, and those kept before one so that it does not lose its start.
const PAUSE: usize = 30;
const BEFORE: usize = 8;
/// Fewer frames of sound than this are a cough, a click or a key.
const LEAST: usize = 15;
/// Sentences that may wait. A computer that cannot keep up leaves some out.
const QUEUE: usize = 4;

/// Listens along while somebody speaks, and writes each sentence down on a thread of its own. `T` is
/// whatever has to be known later about where a sentence was said.
pub struct Scribe<T> {
    work: SyncSender<(T, Vec<f32>)>,
    done: Receiver<Result<(T, String), String>>,
    on: Option<T>,
    sentence: Vec<f32>,
    frame: Vec<f32>,
    /// Frames of pause at the end of the sentence, and of sound in all of it.
    quiet: usize,
    sound: usize,
    /// The mean of the samples that came since the last one that was kept, and how many they are.
    sum: f32,
    of: f64,
}

impl<T: Copy + PartialEq + Send + 'static> Scribe<T> {
    /// `folder` holds [`FILES`]. They are read on the other thread, and if that fails [`Scribe::poll`] says so.
    pub fn start(folder: &Path) -> Self {
        let (work, todo) = sync_channel::<(T, Vec<f32>)>(QUEUE);
        let (tell, done) = channel();
        let folder = folder.to_path_buf();
        std::thread::spawn(move || {
            // One of the computer's threads at most. Somebody is playing on the others.
            let model = match Recogniser::open(&folder, 1) {
                Ok(m) => m,
                Err(e) => return drop(tell.send(Err(e))),
            };
            for (on, sentence) in todo {
                let wrote = model.words(&sentence).map(|text| (on, text));
                if !matches!(&wrote, Ok((_, text)) if text.is_empty()) && tell.send(wrote).is_err() {
                    return;
                }
            }
        });
        Self { work, done, on: None, sentence: Vec::new(), frame: Vec::new(), quiet: 0, sound: 0, sum: 0.0, of: 0.0 }
    }

    /// Everything the microphone hears while its owner means to be heard, `rate` samples a second.
    pub fn push(&mut self, on: T, sound: &[f32], rate: f64) {
        if self.on != Some(on) {
            self.finish();
            self.on = Some(on);
        }
        let step = (rate / f64::from(RATE)).max(1.0);
        for s in sound {
            self.sum += if s.is_finite() { s.clamp(-1.0, 1.0) } else { 0.0 };
            self.of += 1.0;
            if self.of >= step {
                self.frame.push(self.sum / self.of.ceil() as f32);
                (self.sum, self.of) = (0.0, self.of - step);
                if self.frame.len() == FRAME {
                    self.take_frame();
                }
            }
        }
    }

    fn take_frame(&mut self) {
        let level = (self.frame.iter().map(|s| s * s).sum::<f32>() / FRAME as f32).sqrt();
        self.sentence.append(&mut self.frame);
        if level >= QUIET {
            (self.quiet, self.sound) = (0, self.sound + 1);
        } else {
            self.quiet += 1;
        }
        if self.sound == 0 {
            let most = BEFORE * FRAME;
            self.sentence.drain(..self.sentence.len().saturating_sub(most));
        } else if self.quiet >= PAUSE || self.sentence.len() as f32 >= LONGEST * RATE as f32 {
            self.finish();
        }
    }

    /// They let go of the key. What they said so far is a sentence.
    pub fn finish(&mut self) {
        let sentence = std::mem::take(&mut self.sentence);
        let enough = self.sound >= LEAST;
        (self.quiet, self.sound, self.sum, self.of) = (0, 0, 0.0, 0.0);
        self.frame.clear();
        if let (Some(on), true) = (self.on, enough) {
            let _ = self.work.try_send((on, sentence));
        }
    }

    /// The next sentence that has been written down, or why none ever will be.
    pub fn poll(&mut self) -> Option<Result<(T, String), String>> {
        self.done.try_recv().ok()
    }
}
