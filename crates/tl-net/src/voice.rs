//! Talking to people near you: from the microphone to packets, and from packets to sound.
//!
//! Everything is one channel at 48,000 samples a second, in Opus frames of 20 ms.

use opusic_c::{Application, Bitrate, Channels, Decoder, Encoder, SampleRate, Signal};
use std::collections::{BTreeMap, HashMap, VecDeque};
use tl_core::{msg::Channel, AccountId, EntityId};

pub const RATE: u32 = 48_000;
/// Samples in a frame.
pub const FRAME: usize = 960;
/// Nobody further than this is heard, metres.
pub const RANGE: f64 = 30.0;

/// How loud someone sounds from `metres` away: full within arm's reach, silent at [`RANGE`].
pub fn loudness(metres: f64) -> f32 {
    let near = 1.5;
    if metres >= RANGE {
        return 0.0;
    }
    let edge = ((RANGE - metres) / (RANGE * 0.3)).min(1.0);
    ((near / metres.max(near)).powf(0.7) * edge) as f32
}

/// Where somebody's words go: to people near them, out on a radio channel, or both.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct Over {
    pub near: bool,
    /// Never [`Channel::Nearby`].
    pub radio: Option<Channel>,
}

impl Default for Over {
    fn default() -> Self {
        Self::NEAR
    }
}

impl Over {
    pub const NEAR: Self = Self { near: true, radio: None };

    /// On this channel and nothing else.
    pub fn only(channel: Channel) -> Self {
        if channel == Channel::Nearby { Self::NEAR } else { Self { near: false, radio: Some(channel) } }
    }
}

/// Somebody who is speaking, and on what they say that they are.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Talking {
    pub who: AccountId,
    pub over: Over,
}

/// Who hears somebody, while they speak on exactly this.
#[derive(Clone, Debug, PartialEq)]
pub struct Hearing {
    /// What they are in the world.
    pub from: EntityId,
    pub over: Over,
    /// Each listener once, and how it reaches them: through the air, or by radio.
    pub to: Vec<(AccountId, Channel)>,
}

/// A frame of our own speech, for [`crate::Client::say_aloud`].
#[derive(Clone, Debug, PartialEq)]
pub struct Spoken {
    pub(crate) seq: u16,
    pub(crate) frame: Vec<u8>,
}

/// A frame of someone else's.
#[derive(Clone, Debug, PartialEq)]
pub struct Heard {
    /// The person speaking, as in snapshots.
    pub from: EntityId,
    /// How it reached us.
    pub on: Channel,
    pub(crate) seq: u16,
    pub(crate) frame: Vec<u8>,
}

impl Spoken {
    /// Bytes it takes in a packet.
    pub fn size(&self) -> usize {
        self.frame.len()
    }

    /// What it is to a listener, without a server between.
    pub fn heard_from(self, from: EntityId) -> Heard {
        Heard { from, on: Channel::Nearby, seq: self.seq, frame: self.frame }
    }
}

impl Heard {
    pub fn new(from: EntityId, seq: u16, frame: Vec<u8>) -> Self {
        Self { from, on: Channel::Nearby, seq, frame }
    }

    /// The same, as it comes over the radio.
    pub fn by(self, on: Channel) -> Self {
        Self { on, ..self }
    }
}

/// Frames still sent once it goes quiet, so that words do not lose their ends.
const TAIL: u32 = 15;

/// Turns sound from a microphone into frames, and leaves out silence.
pub struct Microphone {
    encoder: Encoder,
    /// Input samples per output sample.
    step: f64,
    /// Where the next output sample falls after `last`, in input samples.
    at: f64,
    last: f32,
    waiting: Vec<f32>,
    /// The quiet frame before speech, so that words do not lose their starts.
    before: Vec<f32>,
    tail: u32,
    seq: u16,
    /// Quieter than this counts as silence, from 0 to 1. 0 sends everything.
    pub threshold: f32,
}

impl Microphone {
    /// `rate`: samples a second that will be given to [`Microphone::push`].
    pub fn new(rate: f64) -> Result<Self, String> {
        let bad = |e: opusic_c::ErrorCode| format!("voice encoder: {e:?}");
        if !(8_000.0..=384_000.0).contains(&rate) {
            return Err(format!("a microphone at {rate} samples a second"));
        }
        let mut encoder = Encoder::new(Channels::Mono, SampleRate::Hz48000, Application::Voip).map_err(bad)?;
        encoder.set_bitrate(Bitrate::Value(24_000)).map_err(bad)?;
        encoder.set_signal(Signal::Voice).map_err(bad)?;
        // Each packet can stand in for a lost one before it.
        encoder.set_inband_fec(opusic_c::InbandFec::Mode1).map_err(bad)?;
        encoder.set_packet_loss(10).map_err(bad)?;
        Ok(Self {
            encoder,
            step: rate / f64::from(RATE),
            at: 0.0,
            last: 0.0,
            waiting: Vec::new(),
            before: Vec::new(),
            tail: 0,
            seq: rand::random(),
            threshold: 0.01,
        })
    }

    /// Give it every sample as it comes, and send what it returns at once.
    pub fn push(&mut self, samples: &[f32]) -> Vec<Spoken> {
        for &s in samples {
            let s = if s.is_finite() { s.clamp(-1.0, 1.0) } else { 0.0 };
            while self.at < 1.0 {
                self.waiting.push(self.last + (s - self.last) * self.at as f32);
                self.at += self.step;
            }
            self.at -= 1.0;
            self.last = s;
        }
        let mut out = Vec::new();
        while self.waiting.len() >= FRAME {
            let rest = self.waiting.split_off(FRAME);
            let frame = std::mem::replace(&mut self.waiting, rest);
            let level = (frame.iter().map(|s| s * s).sum::<f32>() / FRAME as f32).sqrt();
            let was_quiet = self.tail == 0;
            if level >= self.threshold {
                self.tail = TAIL;
            } else if was_quiet {
                // Counted though not sent, so the listener knows how long the pause was.
                self.seq = self.seq.wrapping_add(1);
                self.before = frame;
                continue;
            } else {
                self.tail -= 1;
            }
            let before = std::mem::take(&mut self.before);
            if was_quiet && !before.is_empty() {
                self.seq = self.seq.wrapping_sub(1);
                out.extend(self.encode(&before));
            }
            out.extend(self.encode(&frame));
        }
        out
    }

    /// Call when the player lets go of the talk key or mutes. What was not sent yet is forgotten.
    pub fn stop(&mut self) {
        self.waiting.clear();
        self.before.clear();
        self.tail = 0;
    }

    fn encode(&mut self, frame: &[f32]) -> Option<Spoken> {
        let mut bytes = vec![0; crate::wire::MAX_VOICE];
        let seq = self.seq;
        self.seq = seq.wrapping_add(1);
        let len = self.encoder.encode_float_to_slice(frame, &mut bytes).ok()?;
        bytes.truncate(len);
        (len > 0).then_some(Spoken { seq, frame: bytes })
    }
}

/// Frames kept in hand before playing, to ride out uneven arrival.
const LEAD: usize = 3;
const MOST_LEAD: usize = 10;
/// Made-up frames in a row before taking it that they have stopped talking.
const PATIENCE: u32 = 4;

struct Speaker {
    decoder: Decoder,
    /// And what each came in on.
    frames: BTreeMap<u64, (Channel, Vec<u8>)>,
    /// What the frame that plays now came in on.
    on: Channel,
    /// Next to play.
    next: u64,
    playing: bool,
    /// Pulls since the first frame of this stretch came.
    waited: usize,
    missing: u32,
    /// Grows when frames come too late to be played, and shrinks slowly.
    lead: usize,
    on_time: u32,
    ready: VecDeque<f32>,
}

impl Speaker {
    fn new(first: u16, on: Channel) -> Result<Self, String> {
        let decoder = Decoder::new(Channels::Mono, SampleRate::Hz48000).map_err(|e| format!("voice decoder: {e:?}"))?;
        // Far enough from zero to count back from.
        let next = (1 << 32) + u64::from(first);
        Ok(Self { decoder, frames: BTreeMap::new(), on, next, playing: false, waited: 0, missing: 0, lead: LEAD, on_time: 0, ready: VecDeque::new() })
    }

    fn put(&mut self, seq: u16, on: Channel, frame: Vec<u8>) {
        let ahead = i64::from(seq.wrapping_sub(self.next as u16) as i16);
        let at = self.next.wrapping_add_signed(ahead);
        if ahead < 0 && (self.playing || self.frames.is_empty()) {
            // Late. A long way back is an old copy, or they have started again.
            if ahead > -50 {
                self.lead = (self.lead + 1).min(MOST_LEAD);
                self.on_time = 0;
                return;
            }
            self.playing = false;
            self.frames.clear();
        }
        if self.frames.len() < 100 {
            self.frames.insert(at, (on, frame));
        }
        self.on_time += 1;
        if self.on_time > 500 {
            (self.on_time, self.lead) = (0, self.lead.saturating_sub(1).max(LEAD));
        }
    }

    /// The next 20 ms, or `None` in a pause.
    fn frame(&mut self) -> Option<[f32; FRAME]> {
        if !self.playing {
            let first = *self.frames.keys().next()?;
            self.waited += 1;
            if self.frames.len() < self.lead && self.waited < self.lead {
                return None;
            }
            (self.playing, self.waited, self.missing, self.next) = (true, 0, 0, first);
        }
        // Behind by more than uneven arrival explains, since the clocks at both ends differ a little.
        if self.frames.len() > self.lead + 5 {
            if let Some((at, _)) = self.frames.pop_first() {
                self.next = at + 1;
            }
        }
        let mut out = [0.0; FRAME];
        let done = if let Some((on, bytes)) = self.frames.remove(&self.next) {
            (self.missing, self.on) = (0, on);
            self.decoder.decode_float_to_slice(&bytes, &mut out, false)
        } else if let Some((_, after)) = self.frames.get(&(self.next + 1)) {
            self.decoder.decode_float_to_slice(after, &mut out, true)
        } else if self.missing >= PATIENCE {
            self.playing = false;
            return None;
        } else {
            self.missing += 1;
            self.decoder.decode_float_to_slice(&[], &mut out, false)
        };
        self.next += 1;
        if done.is_err() {
            out = [0.0; FRAME];
        }
        Some(out)
    }
}

/// Everyone who can be heard. Play each with a sound of their own, placed at their head.
#[derive(Default)]
pub struct Voices {
    speakers: HashMap<EntityId, Speaker>,
    muted: std::collections::HashSet<EntityId>,
}

/// More people than this talking at once is a noise, and each costs time.
const MOST: usize = 24;

impl Voices {
    pub fn hear(&mut self, heard: Heard) {
        if self.muted.contains(&heard.from) {
            return;
        }
        if !self.speakers.contains_key(&heard.from) {
            if self.speakers.len() >= MOST {
                let Some(idle) = self.speakers.iter().find(|(_, s)| !s.playing && s.frames.is_empty()).map(|(id, _)| *id) else { return };
                self.speakers.remove(&idle);
            }
            let Ok(new) = Speaker::new(heard.seq, heard.on) else { return };
            self.speakers.insert(heard.from, new);
        }
        if let Some(s) = self.speakers.get_mut(&heard.from) {
            s.put(heard.seq, heard.on, heard.frame);
        }
    }

    /// Everyone who is talking or about to.
    pub fn talking(&self) -> impl Iterator<Item = EntityId> + '_ {
        self.speakers.iter().filter(|(_, s)| s.playing || !s.frames.is_empty() || !s.ready.is_empty()).map(|(id, _)| *id)
    }

    /// What this person is heard on now.
    pub fn on(&self, who: EntityId) -> Option<Channel> {
        self.speakers.get(&who).map(|s| s.on)
    }

    /// Fills `out` with what this person says next. Ask for as much as the sound card has played,
    /// for everyone in [`Voices::talking`]. Pauses are filled with silence.
    pub fn play(&mut self, who: EntityId, out: &mut [f32]) {
        out.fill(0.0);
        let Some(s) = self.speakers.get_mut(&who) else { return };
        while s.ready.len() < out.len() {
            match s.frame() {
                Some(f) => s.ready.extend(f),
                // A pause takes as long as anything else.
                None if s.frames.is_empty() => break,
                None => s.ready.extend([0.0; FRAME]),
            }
        }
        let have = s.ready.len().min(out.len());
        for (o, r) in out.iter_mut().zip(s.ready.drain(..have)) {
            *o = r;
        }
    }

    pub fn mute(&mut self, who: EntityId, muted: bool) {
        if muted {
            self.muted.insert(who);
            self.speakers.remove(&who);
        } else {
            self.muted.remove(&who);
        }
    }

    /// They are out of sight, or the connection is new and ids mean other people.
    pub fn forget(&mut self, who: EntityId) {
        self.speakers.remove(&who);
    }

    pub fn clear(&mut self) {
        *self = Self::default();
    }
}
