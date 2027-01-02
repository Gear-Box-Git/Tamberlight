//! Bytes on the wire. Anything a player can send is decoded here and must never panic.

use crate::voice::{Heard, Over};
use glam::{DQuat, DVec3};
use std::f32::consts::TAU;
use serde::{de::DeserializeOwned, Deserialize, Serialize};
use tl_core::{
    clothes::ClothesAction,
    fight::{BuildFrom, FightAction, Held},
    deal::DealAsk,
    make::MakeAsk,
    msg::{Action, Channel, EntityState, InputFrame, Request, Snapshot, ToClient, OPEN_CHANNELS, PROTOCOL},
    person::{PersonOwn, PersonVisible, Stance, ToolHead},
    ship::{FlightMode, ShipOwn, ShipVisible},
    test::TestAsk,
    social::{Right, SocialAsk, Whom},
    war::{WarAsk, WarGoal, WarTerms},
    story::StoryAsk,
    EntityId, FrameId, Pose, Tick, Velocity,
};

/// Bump when this crate's own format changes. `tl_core::msg::PROTOCOL` covers the messages.
const FORMAT: u32 = 6;

/// What both ends must agree on.
pub const fn version() -> u32 {
    PROTOCOL << 12 | FORMAT
}

/// First thing on the stream, before anything that could change between versions.
pub(crate) fn greeting() -> [u8; 8] {
    let mut g = *b"TLGT\0\0\0\0";
    g[4..].copy_from_slice(&version().to_le_bytes());
    g
}

pub(crate) fn greeting_version(g: &[u8; 8]) -> Option<u32> {
    (&g[..4] == b"TLGT").then(|| u32::from_le_bytes(g[4..].try_into().unwrap()))
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub(crate) struct Hello {
    pub name: String,
    /// Made up by the client each time it starts. Request numbers count within it.
    pub session: u128,
    /// Oldest request without a reply; the client is about to send it (again).
    pub first_seq: u32,
}

/// The server's half of the ordered stream.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub(crate) enum FromServer {
    /// `resumed`: the same session came back, so nothing was missed or repeated.
    Accepted { tick: Tick, resumed: bool },
    Msg(ToClient),
    /// Exact state too large for a datagram.
    Own { tick: Tick, acked_input: Tick, state: Vec<u8> },
}

/// Largest message a client may send, and largest it will accept.
pub(crate) const MAX_FROM_CLIENT: usize = 8 * 1024;
pub(crate) const MAX_FROM_SERVER: usize = 1024 * 1024;

pub(crate) fn encode<T: Serialize>(value: &T) -> Vec<u8> {
    postcard::to_stdvec(value).expect("plain data always encodes")
}

/// Refuses leftovers, so every message has one valid form.
pub(crate) fn decode<T: DeserializeOwned>(bytes: &[u8]) -> Option<T> {
    postcard::take_from_bytes(bytes).ok().filter(|(_, rest)| rest.is_empty()).map(|(v, _)| v)
}

pub(crate) fn framed<T: Serialize>(value: &T) -> Vec<u8> {
    let body = encode(value);
    let mut out = (body.len() as u32).to_le_bytes().to_vec();
    out.extend(body);
    out
}

pub(crate) async fn read_framed<T: DeserializeOwned>(from: &mut quinn::RecvStream, most: usize) -> Option<T> {
    let mut len = [0; 4];
    from.read_exact(&mut len).await.ok()?;
    let len = u32::from_le_bytes(len) as usize;
    if len > most {
        return None;
    }
    let mut body = vec![0; len];
    from.read_exact(&mut body).await.ok()?;
    decode(&body)
}

/// Newest last. Several ticks are repeated in each datagram to cover loss.
pub(crate) type Inputs = Vec<InputFrame>;
pub(crate) const INPUTS_PER_PACKET: usize = 8;

/// Starts every voice datagram, in both directions. Inputs and snapshots start with a number, and
/// numbers are never written this way.
const VOICE: [u8; 2] = [0x80, 0];
pub(crate) const MAX_VOICE: usize = 400;

/// Speech from a player: what it goes out on, a frame number and the frame.
pub(crate) fn voice_up(over: Over, seq: u16, frame: &[u8]) -> Vec<u8> {
    let [kind, number @ ..] = pack_channel(over.radio.unwrap_or(Channel::Nearby));
    [&VOICE[..], &[kind << 1 | u8::from(over.near)], &number, &seq.to_le_bytes(), frame].concat()
}

/// `None` if it is not voice at all, `Some(None)` if it is bad.
pub(crate) fn read_voice_up(bytes: &[u8]) -> Option<Option<(Over, u16, &[u8])>> {
    let rest = bytes.strip_prefix(&VOICE)?;
    let read = || {
        let ([how, low, high], rest) = rest.split_first_chunk()?;
        let (seq, frame) = rest.split_first_chunk()?;
        let radio = Some(read_channel([how >> 1, *low, *high])?).filter(|c| *c != Channel::Nearby);
        let over = Over { near: how & 1 != 0, radio };
        ((over.near || over.radio.is_some()) && (1..=MAX_VOICE).contains(&frame.len())).then(|| (over, u16::from_le_bytes(*seq), frame))
    };
    Some(read())
}

/// The same on its way to a listener, with who is speaking and how it reaches this listener.
pub(crate) fn voice_down(from: EntityId, on: Channel, seq: u16, frame: &[u8]) -> Vec<u8> {
    [&VOICE[..], &from.0.to_le_bytes(), &pack_channel(on), &seq.to_le_bytes(), frame].concat()
}

pub(crate) fn read_voice_down(bytes: &[u8]) -> Option<Heard> {
    let (from, rest) = bytes.strip_prefix(&VOICE)?.split_first_chunk()?;
    let (on, rest) = rest.split_first_chunk()?;
    let (seq, frame) = rest.split_first_chunk()?;
    Some(Heard { from: EntityId(u64::from_le_bytes(*from)), on: read_channel(*on)?, seq: u16::from_le_bytes(*seq), frame: frame.to_vec() })
}

fn pack_channel(c: Channel) -> [u8; 3] {
    let (kind, number) = match c {
        Channel::Nearby => (0, 0),
        Channel::Party => (1, 0),
        Channel::Company => (2, 0),
        Channel::Radio(n) => (3, n),
    };
    let [low, high] = number.to_le_bytes();
    [kind, low, high]
}

/// Every channel has one valid form. Whether somebody may use it is for the game to say.
fn read_channel([kind, low, high]: [u8; 3]) -> Option<Channel> {
    match (kind, u16::from_le_bytes([low, high])) {
        (0, 0) => Some(Channel::Nearby),
        (1, 0) => Some(Channel::Party),
        (2, 0) => Some(Channel::Company),
        (3, n) if OPEN_CHANNELS.contains(&n) => Some(Channel::Radio(n)),
        _ => None,
    }
}

/// Keeps the compiler honest about what a request is made of.
pub(crate) type ClientFrame = Request;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub(crate) struct SnapPacket {
    pub tick: Tick,
    pub acked_input: Tick,
    /// Newest input received minus the server's tick: how early inputs are arriving.
    pub margin: i32,
    pub own_ship: Option<ShipOwn>,
    pub own_person: Option<PersonOwn>,
    pub own: Option<Vec<u8>>,
    pub entities: Vec<Packed>,
}

impl SnapPacket {
    pub fn unpack(self) -> (Snapshot, Option<Vec<u8>>, i32) {
        let entities = self.entities.iter().map(Packed::unpack).collect();
        let snap = Snapshot { tick: self.tick, acked_input: self.acked_input, entities, own_ship: self.own_ship, own_person: self.own_person };
        (snap, self.own, self.margin)
    }
}

/// One thing's state as it goes on the wire. The same bytes do for everyone who sees it, so a
/// server makes it once.
#[derive(Clone, Debug, PartialEq)]
pub struct PackedEntity(Vec<u8>);

impl PackedEntity {
    pub fn new(e: &EntityState) -> Self {
        Self(encode(&Packed::new(e)))
    }
}

/// Datagrams and bytes a snapshot takes on the wire, for measuring.
pub fn packed_size(head: &Snapshot, entities: &[&PackedEntity], own: Option<&[u8]>, room: usize) -> (usize, usize) {
    let packets = pack(head, entities, own, 0, room).0;
    (packets.len(), packets.iter().map(Vec::len).sum())
}

/// Splits a snapshot into datagrams of at most `room` bytes. Each stands alone, so losing one
/// loses only the things in it. Returns the exact state too if it needs the stream instead.
/// `head.entities` is not looked at.
pub(crate) fn pack(head: &Snapshot, entities: &[&PackedEntity], own: Option<&[u8]>, margin: i32, room: usize) -> (Vec<Vec<u8>>, bool) {
    // Tick, acked and margin as the longest varints, option tags, ShipOwn, PersonOwn and the list length.
    const HEAD: usize = 10 + 10 + 5 + 3 + 20 + 34 + 3;
    let own_fits = own.is_none_or(|o| HEAD + 3 + o.len() <= room);
    let own = own.filter(|_| own_fits);
    // An empty list is a single zero at the end, so a full one can be put in its place.
    let start = |own_ship, own_person, own| {
        let mut bytes = encode(&SnapPacket { tick: head.tick, acked_input: head.acked_input, margin, own_ship, own_person, own, entities: vec![] });
        bytes.pop();
        bytes
    };
    let mut out = vec![];
    let mut rest = entities;
    loop {
        let first = out.is_empty();
        let mut bytes = if first { start(head.own_ship, head.own_person, own.map(<[u8]>::to_vec)) } else { start(None, None, None) };
        let mut size = HEAD + own.filter(|_| first).map_or(0, |o| o.len() + 3);
        let fits = rest.iter().take_while(|e| {
            size += e.0.len();
            size <= room
        });
        // Something too big for any packet still goes, alone.
        let least = usize::from(!(first && own.is_some()));
        let (now, later) = rest.split_at(fits.count().max(least).min(rest.len()));
        bytes.extend(encode(&now.len()));
        now.iter().for_each(|e| bytes.extend(&e.0));
        out.push(bytes);
        rest = later;
        if rest.is_empty() {
            return (out, !own_fits);
        }
    }
}

/// An entity in about 50 bytes instead of 170, or 32 for a person. Positions to the millimetre anywhere in the
/// system, directions to a few millionths of a radian.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub(crate) struct Packed {
    id: EntityId,
    frame: FrameId,
    pos: [i64; 3],
    rot: [u8; 6],
    /// Centimetres a second, and ten-thousandths of a radian a second. Small numbers take few bytes.
    linear: [i64; 3],
    angular: Option<[i32; 3]>,
    what: What,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
enum What {
    Held,
    Person(PackedPerson),
    Ship(PackedShip),
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct PackedPerson {
    stance: Stance,
    /// Yaw and pitch, each as a share of a whole turn.
    look: [[u8; 2]; 2],
    /// 1 for a helmet, 2 for holding on, 4 for a tool that is working.
    does: u8,
    /// Most hands are empty.
    hands: Option<(Option<EntityId>, Option<ToolHead>)>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct PackedShip {
    mode: FlightMode,
    throttle: u8,
    lift: u8,
    gear: u8,
    panels: u8,
    flaps: [i16; 2],
    skin_temp: u16,
    dimmed: u8,
}

const SPEED: f64 = 100.0;
const SPIN: f64 = 10_000.0;

fn pack_turn(v: f32) -> [u8; 2] {
    (((v / TAU).rem_euclid(1.0) * 65_536.0).round() as u32 as u16).to_le_bytes()
}

fn unpack_turn(v: [u8; 2]) -> f32 {
    f32::from(i16::from_le_bytes(v)) / 65_536.0 * TAU
}

fn unit(v: f32) -> u8 {
    (v.clamp(0.0, 1.0) * 255.0).round() as u8
}

impl Packed {
    pub fn new(e: &EntityState) -> Self {
        let angular = e.vel.angular.to_array().map(|v| (v * SPIN).round() as i32);
        Self {
            id: e.id,
            frame: e.pose.frame,
            pos: e.pose.pos.to_array().map(|v| (v * 1000.0).round() as i64),
            rot: pack_rot(e.pose.rot),
            linear: e.vel.linear.to_array().map(|v| (v * SPEED).round() as i64),
            angular: (angular != [0; 3]).then_some(angular),
            what: match (&e.person, &e.ship) {
                (Some(p), _) => What::Person(PackedPerson {
                    stance: p.stance,
                    look: [p.look_yaw, p.look_pitch].map(pack_turn),
                    does: u8::from(p.helmet_on) | u8::from(p.holding) << 1 | u8::from(p.tool_on) << 2 | u8::from(p.reading) << 3,
                    hands: (p.carrying.is_some() || p.tool.is_some()).then_some((p.carrying, p.tool)),
                }),
                (None, Some(s)) => What::Ship(PackedShip {
                    mode: s.mode,
                    throttle: unit(s.throttle),
                    lift: unit(s.lift),
                    gear: unit(s.gear),
                    panels: unit(s.panels),
                    flaps: s.flaps.map(|f| (f * 10_000.0).round() as i16),
                    skin_temp: s.skin_temp.round() as u16,
                    dimmed: unit(s.dimmed),
                }),
                _ => What::Held,
            },
        }
    }

    pub fn unpack(&self) -> EntityState {
        EntityState {
            id: self.id,
            pose: Pose {
                frame: self.frame,
                pos: DVec3::from_array(self.pos.map(|v| v as f64 / 1000.0)),
                rot: unpack_rot(self.rot),
            },
            vel: Velocity {
                linear: DVec3::from_array(self.linear.map(|v| v as f64 / SPEED)),
                angular: self.angular.map_or(DVec3::ZERO, |a| DVec3::from_array(a.map(|v| f64::from(v) / SPIN))),
            },
            ship: if let What::Ship(s) = &self.what { Some(ShipVisible {
                mode: s.mode,
                throttle: s.throttle as f32 / 255.0,
                lift: s.lift as f32 / 255.0,
                gear: s.gear as f32 / 255.0,
                panels: s.panels as f32 / 255.0,
                flaps: s.flaps.map(|f| f as f32 / 10_000.0),
                skin_temp: s.skin_temp as f32,
                dimmed: s.dimmed as f32 / 255.0,
            }) } else { None },
            person: if let What::Person(p) = &self.what {
                let [look_yaw, look_pitch] = p.look.map(unpack_turn);
                let (carrying, tool) = p.hands.unwrap_or_default();
                let does = |bit| p.does & bit != 0;
                Some(PersonVisible { stance: p.stance, look_yaw, look_pitch, helmet_on: does(1), holding: does(2), carrying, tool, tool_on: does(4), reading: does(8) })
            } else {
                None
            },
        }
    }
}

/// Drops the largest of the four parts, which the other three imply: 2 bits say which, then
/// 15 bits each: within a millimetre at the end of a 30 m wing.
fn pack_rot(q: DQuat) -> [u8; 6] {
    let q = if q.is_finite() && q.length_squared() > 1e-12 { q.normalize() } else { DQuat::IDENTITY };
    let parts = q.to_array();
    let big = (0..4).max_by(|a, b| parts[*a].abs().total_cmp(&parts[*b].abs())).unwrap();
    let sign = parts[big].signum();
    let mut out = big as u64;
    for (_, v) in parts.iter().enumerate().filter(|(i, _)| *i != big) {
        let scaled = (v * sign * std::f64::consts::SQRT_2 + 1.0) * 0.5 * ROT_MAX;
        out = out << 15 | scaled.round().clamp(0.0, ROT_MAX) as u64;
    }
    std::array::from_fn(|i| (out >> (8 * i)) as u8)
}

const ROT_MAX: f64 = ((1u64 << 15) - 1) as f64;

fn unpack_rot(bytes: [u8; 6]) -> DQuat {
    let bits = bytes.iter().rev().fold(0, |all, b| all << 8 | u64::from(*b));
    let big = (bits >> 45 & 3) as usize;
    let mut parts = [0.0; 4];
    let mut sum = 0.0;
    for (n, i) in (0..4).filter(|i| *i != big).enumerate() {
        let raw = (bits >> (30 - 15 * n) & 0x7FFF) as f64;
        parts[i] = (raw / ROT_MAX * 2.0 - 1.0) / std::f64::consts::SQRT_2;
        sum += parts[i] * parts[i];
    }
    parts[big] = (1.0 - sum).max(0.0).sqrt();
    DQuat::from_array(parts).normalize()
}

/// Name and text limits, in bytes.
pub(crate) const MAX_NAME: usize = 32;
pub(crate) const MAX_POINT: usize = 64;
/// More than any gun has places for.
const MAX_PARTS: usize = 16;
pub(crate) const MAX_SAY: usize = 400;
/// Most of one thing bought at once.
pub(crate) const MAX_COUNT: u32 = 1000;
pub(crate) const MAX_COMBAT: usize = 128;
/// Crates or people in one request.
pub(crate) const MAX_ITEMS: usize = 64;
/// Short words people make up, in bytes.
pub(crate) const MAX_LABEL: usize = 128;

/// Trims a player's name to something safe to print, or refuses it.
pub(crate) fn clean_name(name: &str) -> Option<String> {
    // Nothing that turns the text round or cannot be seen either.
    let hidden = |c: &char| matches!(c, '\u{200b}' | '\u{200e}' | '\u{200f}' | '\u{202a}'..='\u{202e}' | '\u{2060}'..='\u{2069}' | '\u{feff}');
    let name: String = name.chars().filter(|c| !c.is_control() && !hidden(c)).collect();
    let name = name.trim();
    (!name.is_empty() && name.len() <= MAX_NAME).then(|| name.to_string())
}

pub(crate) fn sizes_ok(action: &Action) -> bool {
    match action {
        Action::Interact { point, .. } => point.len() <= MAX_POINT,
        Action::Say { text, .. } | Action::Spoke { text, .. } => !text.trim().is_empty() && text.len() <= MAX_SAY,
        Action::Fight(f) => fight_sizes_ok(f),
        Action::Combat(bytes) => bytes.len() <= MAX_COMBAT,
        Action::Deal(ask) => deal_ok(ask),
        Action::Test(TestAsk::Go { to: key, .. } | TestAsk::Ship { model: key } | TestAsk::Crates { good: key, .. } | TestAsk::Job { key } | TestAsk::Event { kind: key }) => key.len() <= MAX_POINT,
        Action::Test(TestAsk::Arm { guns }) => guns.len() <= 3 && guns.iter().all(|g| g.len() <= MAX_POINT),
        Action::Test(TestAsk::Story { story, chapter }) => story.len() <= MAX_LABEL && chapter.len() <= MAX_LABEL,
        Action::Social(ask) => social_ok(ask),
        Action::Story(StoryAsk::Talk { who: key } | StoryAsk::Choose { option: key } | StoryAsk::Follow { story: key }) => key.len() <= MAX_LABEL,
        Action::Story(StoryAsk::Look) => true,
        Action::Begin { start } => start.len() <= MAX_POINT,
        Action::Make(ask) => make_ok(ask),
        Action::Clothes(ask) => clothes_ok(ask),
        _ => true,
    }
}

/// As for deals. Headings are the only numbers here that might not be numbers.
fn make_ok(ask: &MakeAsk) -> bool {
    let key = |s: &str| s.len() <= MAX_POINT;
    match ask {
        MakeAsk::Bring { items } => items.len() <= MAX_ITEMS,
        MakeAsk::Pack { crate_of: k, .. } | MakeAsk::Make { design: k } | MakeAsk::Refine { process: k, .. } | MakeAsk::BuyPlan { design: k } | MakeAsk::Place { module: k, .. } => key(k),
        MakeAsk::Survey { heading, .. } => heading.is_finite(),
        MakeAsk::Claim { name, heading, .. } => name.len() <= MAX_POINT && heading.is_finite(),
        MakeAsk::Rename { name } => name.len() <= MAX_POINT,
        _ => true,
    }
}

/// There is at most one thing of each kind, so only the names can be long.
fn clothes_ok(ask: &ClothesAction) -> bool {
    let key = |s: &str| s.len() <= MAX_POINT;
    match ask {
        ClothesAction::Browse { point, .. } => key(point),
        ClothesAction::Buy { point, id, .. } => key(point) && key(id),
        ClothesAction::Wear { outfit } => outfit.worn.values().all(|w| key(&w.id)),
    }
}

fn fight_sizes_ok(f: &FightAction) -> bool {
    use FightAction as F;
    match f {
        F::Rest { point, .. } | F::Browse { point, .. } | F::Labour { point, .. } => point.len() <= MAX_POINT,
        F::Buy { point, id, count, .. } => point.len() <= MAX_POINT && id.len() <= MAX_POINT && (1..=MAX_COUNT).contains(count),
        F::Throw { kind, dir } => kind.len() <= MAX_POINT && dir.is_finite() && (0.5..2.0).contains(&dir.length()),
        F::FitPart { part, .. } | F::RemovePart { part, .. } => part.len() <= MAX_POINT,
        F::Build { point, from, parts, .. } => {
            let gun = !matches!(from, BuildFrom::New(id) if id.len() > MAX_POINT);
            gun && point.len() <= MAX_POINT && parts.len() <= MAX_PARTS && parts.iter().all(|p| p.len() <= MAX_POINT)
        }
        F::TakeOff { slot } => slot.len() <= MAX_POINT,
        F::Move { what, count, .. } => {
            (1..=MAX_COUNT).contains(count)
                && match what {
                    Held::Gun { id: key, .. } | Held::Piece { slot: key } | Held::Fitted { part: key, .. } | Held::Gear { id: key, .. } | Held::Loose { ammo: key, .. } | Held::Thrown { id: key } => key.len() <= MAX_POINT,
                    _ => true,
                }
        }
        _ => true,
    }
}

/// The rules refuse prices that make no sense; this only keeps what is stored and searched small.
fn deal_ok(ask: &DealAsk) -> bool {
    let key = |s: &str| s.len() <= MAX_POINT;
    match ask {
        DealAsk::Buy { good, .. } | DealAsk::Order { good, .. } => key(good),
        DealAsk::Sell { items, .. } | DealAsk::Shift { items, .. } | DealAsk::Offer { items, .. } => items.len() <= MAX_ITEMS,
        DealAsk::Melt { method, items } => key(method) && items.len() <= MAX_ITEMS,
        DealAsk::Post(f) => key(&f.kind) && key(&f.from) && key(&f.to) && f.about.len() <= MAX_SAY && f.crates.len() <= MAX_ITEMS,
        _ => true,
    }
}

/// The rules check what names and numbers mean; this only keeps what is stored and searched small.
fn social_ok(ask: &SocialAsk) -> bool {
    let whom = |w: &Whom| !matches!(w, Whom::Named(n) if n.len() > MAX_NAME);
    match ask {
        SocialAsk::Befriend(w) | SocialAsk::Block { who: w, .. } | SocialAsk::Invite(w) | SocialAsk::Link(w) | SocialAsk::Recruit(w) => whom(w),
        SocialAsk::Split(parts) => parts.len() <= MAX_ITEMS,
        SocialAsk::Mark(Some(m)) => m.label.len() <= MAX_LABEL && m.at.pos.is_finite() && m.at.rot.is_finite(),
        SocialAsk::Found { name, tag } => name.len() <= MAX_LABEL && tag.len() <= MAX_LABEL,
        SocialAsk::SetPaint(Some(key)) => key.len() <= MAX_LABEL,
        SocialAsk::WearLook { look, .. } => look.len() <= MAX_LABEL,
        SocialAsk::EditRank { to, .. } => to.name.len() <= MAX_LABEL && to.may.len() <= Right::ALL.len(),
        SocialAsk::War(ask) => war_ok(ask),
        _ => true,
    }
}

fn war_ok(ask: &WarAsk) -> bool {
    let terms = |t: &WarTerms| {
        let site = match &t.goal {
            WarGoal::HoldPlace { site } | WarGoal::TakeStation { site, .. } => site.len(),
            WarGoal::SinkCargo => 0,
        };
        site <= MAX_POINT && t.yours.ships.len() + t.theirs.ships.len() <= MAX_ITEMS
    };
    match ask {
        WarAsk::List { find } => find.len() <= MAX_LABEL,
        WarAsk::Offer { terms: t, .. } | WarAsk::Change { terms: t, .. } | WarAsk::Sign { terms: t, .. } => terms(t),
        WarAsk::AskAlly { whom: Whom::Named(n), .. } => n.len() <= MAX_NAME,
        _ => true,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn nothing_hides_in_a_name() {
        assert_eq!(clean_name(" \u{202e}A\u{200b}nn\n").as_deref(), Some("Ann"));
        assert_eq!(clean_name("\u{200b}"), None);
    }

    #[test]
    fn names_of_clothes_are_kept_short() {
        use tl_core::clothes::{Kind, Outfit, Worn};
        for (n, fits) in [(MAX_POINT, true), (MAX_POINT + 1, false)] {
            let long = "x".repeat(n);
            let worn = [(Kind::Shirt, Worn { id: long.clone(), colour: 255 })].into();
            for ask in [
                ClothesAction::Browse { target: EntityId(1), point: long.clone() },
                ClothesAction::Buy { target: EntityId(1), point: "term_outfitter".into(), id: long.clone() },
                ClothesAction::Wear { outfit: Outfit { on: true, worn } },
            ] {
                assert_eq!(sizes_ok(&Action::Clothes(ask.clone())), fits, "{ask:?}");
            }
        }
    }

    #[test]
    fn oversized_fight_requests_are_refused() {
        let throw = |dir| Action::Fight(FightAction::Throw { kind: "ostrell_frag".into(), dir });
        assert!(sizes_ok(&throw(DVec3::NEG_Z)));
        assert!(!sizes_ok(&throw(DVec3::NAN)) && !sizes_ok(&throw(DVec3::X * 1.0e9)));
        let buy = |count| Action::Fight(FightAction::Buy { target: EntityId(1), point: "term_guns".into(), id: "ostrell_p9".into(), count });
        assert!(sizes_ok(&buy(30)) && !sizes_ok(&buy(0)) && !sizes_ok(&buy(u32::MAX)));
        let long = "x".repeat(MAX_POINT + 1);
        assert!(!sizes_ok(&Action::Fight(FightAction::FitPart { gun: 0, part: long.clone() })));
        let build = |id: &str, part: &str, n| {
            let from = BuildFrom::New(id.into());
            Action::Fight(FightAction::Build { target: EntityId(1), point: "term_guns".into(), from, parts: vec![part.into(); n], at_most: 0 })
        };
        assert!(sizes_ok(&build("ostrell_p9", "sight_ring", 9)));
        assert!(!sizes_ok(&build(&long, "sight_ring", 1)) && !sizes_ok(&build("ostrell_p9", &long, 1)) && !sizes_ok(&build("ostrell_p9", "sight_ring", 1000)));
    }

    use tl_core::ItemId;
    use rand::{Rng, SeedableRng};

    fn entity(i: u64) -> EntityState {
        EntityState {
            id: EntityId(i),
            pose: Pose {
                frame: FrameId::System,
                pos: DVec3::new(1.0e11 + i as f64 * 0.1234, -3.0e10, 12.3456),
                rot: DQuat::from_euler(glam::EulerRot::XYZ, i as f64, 0.3, -1.0),
            },
            vel: Velocity { linear: DVec3::new(12_000.0, -3.0, 0.5), angular: DVec3::new(0.1, 0.0, 0.0) },
            ship: Some(ShipVisible { throttle: 0.5, gear: 1.0, flaps: [-0.4, 0.4], skin_temp: 1400.0, ..Default::default() }),
            person: None,
        }
    }

    #[test]
    fn oversized_social_asks_are_refused() {
        use tl_core::social::{Marked, RankCard, Who};
        let long = |n: usize| "x".repeat(n);
        let at = |x: f64| Pose { frame: FrameId::System, pos: DVec3::splat(x), rot: DQuat::IDENTITY };
        let both = |fits: SocialAsk, not: SocialAsk| {
            assert!(sizes_ok(&Action::Social(fits.clone())), "{fits:?}");
            assert!(!sizes_ok(&Action::Social(not.clone())), "{not:?}");
        };
        let by_name = |n: usize| Whom::Named(long(n));
        both(SocialAsk::Befriend(by_name(MAX_NAME)), SocialAsk::Befriend(by_name(MAX_NAME + 1)));
        both(SocialAsk::Recruit(by_name(MAX_NAME)), SocialAsk::Recruit(by_name(MAX_NAME + 1)));
        both(SocialAsk::Block { who: by_name(1), yes: true }, SocialAsk::Block { who: by_name(MAX_NAME + 1), yes: true });
        both(SocialAsk::Split(vec![(Who(1), 1); MAX_ITEMS]), SocialAsk::Split(vec![(Who(1), 1); MAX_ITEMS + 1]));
        let mark = |n: usize, x: f64| SocialAsk::Mark(Some(Marked { at: at(x), label: long(n) }));
        both(mark(MAX_LABEL, 1.0), mark(MAX_LABEL + 1, 1.0));
        both(mark(0, 1.0), mark(0, f64::NAN));
        both(SocialAsk::Found { name: long(3), tag: long(3) }, SocialAsk::Found { name: long(3), tag: long(MAX_LABEL + 1) });
        let war = |n: usize, ships: usize| {
            use tl_core::war::WarStake;
            let stake = |n| WarStake { credits: 1, ships: vec![tl_core::ItemId(1); n] };
            SocialAsk::War(WarAsk::Offer { against: 1, terms: WarTerms { goal: WarGoal::HoldPlace { site: long(n) }, hours: 1, allies: 1, yours: stake(ships), theirs: stake(0) } })
        };
        both(war(MAX_POINT, MAX_ITEMS), war(MAX_POINT + 1, 0));
        both(war(1, 0), war(1, MAX_ITEMS + 1));
        both(SocialAsk::War(WarAsk::List { find: long(MAX_LABEL) }), SocialAsk::War(WarAsk::List { find: long(MAX_LABEL + 1) }));
        both(SocialAsk::War(WarAsk::AskAlly { war: 1, whom: by_name(MAX_NAME) }), SocialAsk::War(WarAsk::AskAlly { war: 1, whom: by_name(MAX_NAME + 1) }));
        both(SocialAsk::WearLook { look: long(MAX_LABEL), on: true }, SocialAsk::WearLook { look: long(MAX_LABEL + 1), on: true });
        both(SocialAsk::SetPaint(Some(long(MAX_LABEL))), SocialAsk::SetPaint(Some(long(MAX_LABEL + 1))));
        let rank = |n: usize, rights: usize| SocialAsk::EditRank { rank: None, to: RankCard { name: long(n), may: vec![Right::Use; rights], daily: 0 } };
        both(rank(3, Right::ALL.len()), rank(3, Right::ALL.len() + 1));
        both(rank(3, 0), rank(MAX_LABEL + 1, 0));
    }

    #[test]
    fn oversized_deals_are_refused() {
        let sell = |n: u128| Action::Deal(DealAsk::Sell { items: (0..n).map(ItemId).collect(), at_least: 0 });
        assert!(sizes_ok(&sell(64)));
        assert!(!sizes_ok(&sell(65)));
        let buy = |n: usize| Action::Deal(DealAsk::Buy { good: "x".repeat(n), crates: 1, at_most: 1, aboard: false });
        assert!(sizes_ok(&buy(64)));
        assert!(!sizes_ok(&buy(65)));
        let melt = |name: usize, n: u128| Action::Deal(DealAsk::Melt { method: "x".repeat(name), items: (0..n).map(ItemId).collect() });
        assert!(sizes_ok(&melt(64, 64)));
        assert!(!sizes_ok(&melt(65, 1)) && !sizes_ok(&melt(1, 65)));
    }

    #[test]
    fn oversized_or_senseless_building_is_refused() {
        let claim = |n: usize, heading: f32| Action::Make(MakeAsk::Claim { name: "x".repeat(n), heading, company: false });
        assert!(sizes_ok(&claim(20, 90.0)));
        assert!(!sizes_ok(&claim(65, 90.0)));
        assert!(!sizes_ok(&claim(20, f32::NAN)));
        assert!(!sizes_ok(&Action::Make(MakeAsk::Bring { items: (0..65).map(ItemId).collect() })));
    }

    #[test]
    fn packing_keeps_millimetres_and_small_angles() {
        let mut rng = rand::rngs::StdRng::seed_from_u64(1);
        for i in 0..2000 {
            let mut e = entity(i);
            e.pose.rot = DQuat::from_array(std::array::from_fn(|_| rng.random_range(-1.0..1.0f64))).normalize();
            let back = Packed::new(&e).unpack();
            assert!((back.pose.pos - e.pose.pos).abs().max_element() < 0.0006);
            assert!(back.pose.rot.angle_between(e.pose.rot).min(back.pose.rot.angle_between(-e.pose.rot)) < 1.5e-4);
            assert!((back.vel.linear - e.vel.linear).abs().max_element() < 0.0051);
            assert!((back.vel.angular - e.vel.angular).abs().max_element() < 0.0001);
        }
        assert!(encode(&Packed::new(&entity(300))).len() < 65);
    }

    #[test]
    fn a_person_is_small_and_comes_back_the_same() {
        let mut e = entity(300);
        (e.ship, e.vel) = (None, Velocity { linear: DVec3::new(1.5, -0.2, 2.0), angular: DVec3::ZERO });
        e.pose = Pose { frame: FrameId::Body(7), pos: DVec3::new(-250.0, 3.0, 60.0), ..e.pose };
        for (yaw, pitch, on) in [(-2.0, 1.5, true), (0.0, 0.0, false), (3.1, -1.5, true)] {
            let hands = on.then_some((Some(EntityId(77)), Some(ToolHead::Cutter)));
            let (carrying, tool) = hands.unwrap_or_default();
            let was = PersonVisible { stance: Stance::Crouch, look_yaw: yaw, look_pitch: pitch, helmet_on: on, holding: !on, carrying, tool, tool_on: on, reading: !on };
            e.person = Some(was);
            let is = Packed::new(&e).unpack().person.unwrap();
            assert!((is.look_yaw - yaw).abs() < 1e-4 && (is.look_pitch - pitch).abs() < 1e-4);
            assert_eq!(PersonVisible { look_yaw: yaw, look_pitch: pitch, ..is }, was);
            let size = PackedEntity::new(&e).0.len();
            assert!(size <= if on { 36 } else { 32 }, "{size}");
        }
    }

    #[test]
    fn every_packet_fits_and_nothing_is_missed() {
        let snap = Snapshot { tick: Tick(u64::MAX), acked_input: Tick(u64::MAX), own_ship: Some(ShipOwn::default()), own_person: None, entities: (0..100).map(entity).collect() };
        let packed: Vec<_> = snap.entities.iter().map(PackedEntity::new).collect();
        let refs: Vec<_> = packed.iter().collect();
        for own in [0usize, 300, 1000, 5000] {
            let state = vec![7u8; own];
            let (packets, by_stream) = pack(&snap, &refs, Some(&state), i32::MIN, 1150);
            assert_eq!(by_stream, own == 5000);
            let mut ids = vec![];
            for (n, p) in packets.iter().enumerate() {
                assert!(p.len() <= 1150, "{}", p.len());
                let (s, o, _) = decode::<SnapPacket>(p).unwrap().unpack();
                assert_eq!(o.is_some(), n == 0 && !by_stream);
                assert_eq!(s.own_ship.is_some(), n == 0);
                ids.extend(s.entities.iter().map(|e| e.id.0));
            }
            assert_eq!(ids, (0..100).collect::<Vec<_>>());
        }
    }

    #[test]
    fn speech_says_what_it_goes_out_on_in_one_way_only() {
        for radio in [None, Some(Channel::Party), Some(Channel::Company), Some(Channel::Radio(1)), Some(Channel::Radio(999))] {
            for near in [true, false] {
                let over = Over { near, radio };
                let sent = voice_up(over, 7, b"abc");
                let good = near || radio.is_some();
                assert_eq!(read_voice_up(&sent), Some(good.then_some((over, 7, &b"abc"[..]))), "{over:?}");
            }
            let on = radio.unwrap_or(Channel::Nearby);
            let heard = read_voice_down(&voice_down(EntityId(5), on, 7, b"abc")).unwrap();
            assert_eq!((heard.from, heard.on, heard.seq, &heard.frame[..]), (EntityId(5), on, 7, &b"abc"[..]));
        }
        // Made-up kinds, numbers that no set has, and a number where none belongs.
        for bad in [[3u8 << 1, 0, 0], [3 << 1, 0xE8, 3], [3 << 1, 255, 255], [4 << 1, 0, 0], [255, 0, 0], [1 << 1, 1, 0], [1, 9, 0]] {
            assert_eq!(read_voice_up(&[&VOICE[..], &bad, &[0, 0, 1]].concat()), Some(None), "{bad:?}");
        }
        assert_eq!(read_voice_up(&voice_up(Over::NEAR, 1, &[])), Some(None));
        assert_eq!(read_voice_up(&voice_up(Over::NEAR, 1, &[0; MAX_VOICE + 1])), Some(None));
    }

    #[test]
    fn rubbish_never_panics() {
        let mut rng = rand::rngs::StdRng::seed_from_u64(2);
        let good = encode(&vec![InputFrame { tick: Tick(5), control: tl_core::msg::Control::Foot(Default::default()) }]);
        for _ in 0..50_000 {
            let mut bytes = if rng.random() { good.clone() } else { vec![0; rng.random_range(0..200)] };
            for _ in 0..rng.random_range(1..8) {
                if !bytes.is_empty() {
                    let at = rng.random_range(0..bytes.len());
                    bytes[at] = rng.random();
                }
            }
            let _ = decode::<Inputs>(&bytes);
            let voice = [&VOICE[..], &bytes].concat();
            let _ = (read_voice_up(&voice), read_voice_down(&voice));
            let _ = decode::<Hello>(&bytes);
            let _ = decode::<ClientFrame>(&bytes);
            if let Some(p) = decode::<SnapPacket>(&bytes) {
                p.unpack();
            }
        }
    }
}
