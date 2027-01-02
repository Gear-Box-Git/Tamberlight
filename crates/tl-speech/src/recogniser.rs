//! The model itself: sound in, words out.

use rten::{Model, NodeId, RunOptions, ThreadPool, Value, ValueOrView};
use rten_tensor::{prelude::*, Tensor};
use std::{fmt::Display, path::Path, sync::Arc};

/// Samples a second it wants.
pub const RATE: u32 = 16_000;
/// Files that have to be in its folder.
pub const FILES: [&str; 3] = ["encoder_model.onnx", "decoder_model_merged.onnx", "tokenizer.bin"];
/// Longer than this at once is cut, seconds. It was taught with nothing longer.
pub const LONGEST: f32 = 20.0;
/// Shorter than this is a cough or a click.
const SHORTEST: f32 = 0.4;

const BEGIN: i32 = 1;
const END: i32 = 2;
const LAYERS: usize = 6;
const HEADS: usize = 8;
const WIDTH: usize = 36;
/// Words come no faster than this. Without a limit it can repeat itself for ever over noise.
const TOKENS_PER_SECOND: f32 = 6.5;

pub struct Recogniser {
    encoder: Model,
    decoder: Model,
    /// Inputs of the decoder: words so far, what was heard, whether this is not the first, and its memory.
    ins: [NodeId; 3],
    memory: Vec<NodeId>,
    /// Scores of each word, then the new memory in the same order.
    outs: Vec<NodeId>,
    words: Vec<Vec<u8>>,
    pool: Arc<ThreadPool>,
}

fn say(e: impl Display) -> String {
    format!("speech as text: {e}")
}

impl Recogniser {
    /// `folder` holds [`FILES`]. `threads` is how many of the computer's it may keep busy.
    pub fn open(folder: &Path, threads: usize) -> Result<Self, String> {
        let [encoder, decoder, words] = FILES.map(|f| folder.join(f));
        let encoder = Model::load_file(encoder).map_err(say)?;
        let decoder = Model::load_file(decoder).map_err(say)?;
        let words = vocabulary(&std::fs::read(words).map_err(say)?).ok_or_else(|| say("the list of words is damaged"))?;
        let node = |n: &str| decoder.node_id(n).map_err(say);
        let ins = [node("input_ids")?, node("encoder_hidden_states")?, node("use_cache_branch")?];
        let parts = || (0..LAYERS).flat_map(|i| ["decoder.key", "decoder.value", "encoder.key", "encoder.value"].map(|p| format!("{i}.{p}")));
        let memory = parts().map(|p| node(&format!("past_key_values.{p}"))).collect::<Result<_, _>>()?;
        let outs = std::iter::once("logits".to_string()).chain(parts().map(|p| format!("present.{p}"))).map(|n| node(&n)).collect::<Result<_, _>>()?;
        Ok(Self { encoder, decoder, ins, memory, outs, words, pool: Arc::new(ThreadPool::with_num_threads(threads.max(1))) })
    }

    /// What was said, or nothing when it was too short or no words. `sound` is at [`RATE`].
    pub fn words(&self, sound: &[f32]) -> Result<String, String> {
        let seconds = sound.len() as f32 / RATE as f32;
        if seconds < SHORTEST {
            return Ok(String::new());
        }
        let sound = &sound[..sound.len().min((LONGEST * RATE as f32) as usize)];
        let seconds = seconds.min(LONGEST);
        let options = || Some(RunOptions::default().with_thread_pool(Some(self.pool.clone())));
        let heard = self.encoder.run_one(Tensor::from_data(&[1, sound.len()], sound.to_vec()).into(), options()).map_err(say)?;
        let mut memory: Vec<Value> = self.memory.iter().map(|_| Tensor::<f32>::zeros(&[0, HEADS, 1, WIDTH]).into()).collect();
        let (mut last, mut said) = (BEGIN, Vec::new());
        for n in 0..(seconds * TOKENS_PER_SECOND).ceil() as usize {
            let mut ins: Vec<(NodeId, ValueOrView)> = vec![
                (self.ins[0], Tensor::from_data(&[1, 1], vec![last]).into()),
                (self.ins[1], heard.as_view().into()),
                (self.ins[2], Tensor::from_data(&[1], vec![i32::from(n > 0)]).into()),
            ];
            ins.extend(self.memory.iter().zip(&memory).map(|(id, m)| (*id, m.as_view().into())));
            let mut outs = self.decoder.run(ins, &self.outs, options()).map_err(say)?.into_iter();
            let scores: Tensor<f32> = outs.next().ok_or_else(|| say("no answer"))?.try_into().map_err(say)?;
            last = scores.iter().enumerate().max_by(|a, b| a.1.total_cmp(b.1)).map_or(END, |(i, _)| i as i32);
            if last == END {
                break;
            }
            said.push(last);
            for (i, new) in outs.enumerate() {
                // What it remembers of the sound comes only once, with the first word.
                if n == 0 || i % 4 < 2 {
                    memory[i] = new;
                }
            }
        }
        Ok(self.spell(&said))
    }

    fn spell(&self, said: &[i32]) -> String {
        let bytes: Vec<u8> = said.iter().filter_map(|t| self.words.get(*t as usize)).flatten().copied().collect();
        String::from_utf8_lossy(&bytes).replace('\u{2581}', " ").trim().to_string()
    }
}

/// Each word's length, in one byte or two, and then the word.
fn vocabulary(mut file: &[u8]) -> Option<Vec<Vec<u8>>> {
    let mut out = Vec::new();
    while let Some((first, rest)) = file.split_first() {
        let (len, rest) = match *first {
            n @ 0..=127 => (usize::from(n), rest),
            n => rest.split_first().map(|(m, rest)| (usize::from(n - 128) + usize::from(*m) * 128, rest))?,
        };
        let (word, rest) = rest.split_at_checked(len)?;
        out.push(word.to_vec());
        file = rest;
    }
    (out.len() > 1000).then_some(out)
}
