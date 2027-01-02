//! The vault of False Bottom, the smugglers' den in the Grindstone. Three keys hang about the station, one for
//! each colour. Put all three in the lock and it turns for a while, which everybody in the station hears. Then
//! the vault stands open for a moment, and somebody has to be there. Each key pays one crate to whoever put it in,
//! to be carried out to the only place a ship can land. No law and no tax reaches it, and a key that somebody
//! loses with their life hangs on its hook again for the next.
//!
//! The server keeps who has which key. Keys are never saved: after a restart they hang on their hooks again.
//! When the vault is filled again is saved with the first crate, all at once, so it can never pay twice.

use super::*;
use tl_core::story::{LocalNews, Said};

pub(super) const KIND_VAULT: &str = "vault";
pub const PLACE: &str = "false_bottom";
const LOCK: &str = "term_vault";
/// The colour, a mark for those who see colours otherwise, where it hangs and how people there call that.
/// The client offers the same: `VAULT` in client/boot/hands.gd.
const KEYS: [(&str, &str, &str, &str); 3] = [
    ("red", "one notch", "term_watch", "in the watch room behind the sliding shelf"),
    ("blue", "two notches", "term_bar", "behind the bar"),
    ("yellow", "three notches", "term_stall_1", "at the stall by the stairs"),
];
/// A key goes back to its hook if it is not used for so long.
const KEPT: u64 = 300 * SECOND;
/// How long the lock turns, and how long the vault then stands open.
const TURNS: u64 = 90 * SECOND;
const OPEN: u64 = 60 * SECOND;
/// Seconds until somebody has filled it again.
const FILLED: u64 = 3 * 3600;
const GOOD: &str = "lampglass";
/// Where they stand, from the lock and in the station's axes, in the room in front of it.
const OUT: DVec3 = DVec3::new(-1.6, 0.0, 0.8);

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Key {
    Hangs,
    With(AccountId, Tick),
    InLock(AccountId, Tick),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Stage {
    Shut,
    Turning(Tick),
    Open(Tick),
}

pub(super) struct Vault {
    built: usize,
    keys: [Key; 3],
    stage: Stage,
    /// Unix seconds. Before this there is nothing in it.
    full_at: u64,
}

/// Nobody collects tax at the station, also where the law is not switched on.
pub(super) fn is_lawless(at: &Pose) -> bool {
    scene().iter().any(|b| b.name == PLACE && b.pose.frame == at.frame)
}

impl Vault {
    /// `None` where the station does not exist.
    pub(super) fn open<S: Storage>(jobs: &mut Jobs<S>) -> Result<Option<Self>, String> {
        let Some(built) = scene().iter().position(|b| b.name == PLACE) else { return Ok(None) };
        let saved = jobs.ledger_mut().records(KIND_VAULT).map_err(|e| e.to_string())?;
        let full_at = saved.iter().find(|(k, _)| k == PLACE).map(|(_, v)| serde_json::from_slice(v)).transpose().map_err(|e| format!("saved vault: {e}"))?;
        Ok(Some(Self { built, keys: [Key::Hangs; 3], stage: Stage::Shut, full_at: full_at.unwrap_or(0) }))
    }

    pub(super) fn has(&self, built: Option<usize>, point: &str) -> bool {
        built == Some(self.built) && (point == LOCK || KEYS.iter().any(|k| k.2 == point))
    }

    fn shut(&mut self) {
        (self.keys, self.stage) = ([Key::Hangs; 3], Stage::Shut);
    }

    /// What is still missing from the lock, and where to look for it.
    fn missing(&self) -> String {
        let want = KEYS.iter().zip(&self.keys).filter(|(_, k)| !matches!(k, Key::InLock(..)));
        let want: Vec<_> = want.map(|(k, at)| if *at == Key::Hangs { format!("the {} one hangs {}", k.0, k.3) } else { format!("somebody has the {} one", k.0) }).collect();
        want.join(", ")
    }
}

impl<S: Storage> Game<S> {
    /// Everyone in the station or on its landing deck.
    fn at_vault(&self) -> Vec<AccountId> {
        let Some(built) = self.vault.as_ref().map(|v| &scene()[v.built]) else { return Vec::new() };
        let near = |p: &Person| p.gone.is_none() && self.inside(built, &p.pose()).is_some_and(|at| at.length() < 130.0);
        self.people.iter().filter(|(_, p)| near(p)).map(|(who, _)| *who).collect()
    }

    fn vault_says(&mut self, to: &[AccountId], text: &str) {
        for who in to {
            let line = Said { id: "vault".into(), who: "resident".into(), text: text.into() };
            self.send(*who, ToClient::Event(GameEvent::Local(LocalNews::Says { name: "False Bottom".into(), line })));
        }
    }

    pub(super) fn use_vault(&mut self, who: AccountId, point: &str) -> Result<(), Refusal> {
        let v = self.vault.as_ref().ok_or(Refusal::Invalid)?;
        let built = &scene()[v.built];
        let p = built.place.point(point).ok_or(Refusal::Invalid)?;
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        let here = self.inside(built, &me.pose()).ok_or(Refusal::TooFar)?;
        if here.distance(p.at) > p.radius + SLACK {
            return Err(Refusal::TooFar);
        }
        let (tick, now) = (self.tick, self.now);
        let v = self.vault.as_mut().expect("seen above");
        if let Some(i) = KEYS.iter().position(|k| k.2 == point) {
            let (colour, mark, ..) = KEYS[i];
            let text = match v.keys[i] {
                Key::Hangs => {
                    v.keys[i] = Key::With(who, tick);
                    format!("You take the {colour} key, the one with {mark}. The vault is on the lower deck. Keep the key too long and somebody will want it back.")
                }
                Key::With(a, _) if a == who => format!("You have the {colour} key already."),
                _ => format!("The hook for the {colour} key is empty."),
            };
            self.vault_says(&[who], &text);
            return Ok(());
        }
        match v.stage {
            Stage::Open(_) => return self.empty_vault(built.out(p.at + OUT, DQuat::IDENTITY)),
            Stage::Turning(at) => {
                let text = format!("The lock is turning. {} seconds.", at.0.saturating_sub(tick.0).div_ceil(SECOND));
                self.vault_says(&[who], &text);
                return Ok(());
            }
            Stage::Shut if v.full_at > now => {
                let text = format!("The vault is empty. They fill it again in about {} minutes.", (v.full_at - now).div_ceil(60));
                self.vault_says(&[who], &text);
                return Ok(());
            }
            Stage::Shut => {}
        }
        for k in &mut v.keys {
            if matches!(k, Key::With(a, _) if *a == who) {
                *k = Key::InLock(who, tick);
            }
        }
        if v.keys.iter().all(|k| matches!(k, Key::InLock(..))) {
            v.stage = Stage::Turning(Tick(tick.0 + TURNS));
            let all = self.at_vault();
            self.vault_says(&all, &format!("All three keys are in the vault. It opens in {} seconds.", TURNS / SECOND));
        } else {
            let text = format!("The lock takes three keys: {}.", v.missing());
            self.vault_says(&[who], &text);
        }
        Ok(())
    }

    /// The crates come out, one for each key.
    fn empty_vault(&mut self, near: Pose) -> Result<(), Refusal> {
        let full_at = self.now + FILLED;
        let owners = self.vault.as_ref().expect("asked about it").keys;
        for (n, key) in owners.into_iter().enumerate() {
            let Key::InLock(owner, _) = key else { continue };
            let mut ctx = Ctx::new(TxId(rand::random()), self.now);
            if n == 0 {
                ctx.records.push(RecordChange::put(KIND_VAULT, PLACE, serde_json::to_vec(&full_at).expect("a number")));
            }
            let around = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, specs: &self.specs, doors: &self.doors, rovers: self.rovers.as_ref() };
            match self.work.dug(&mut self.jobs, &around, ctx, owner, GOOD, near) {
                Ok(()) => {}
                // Nothing was saved, so it stays open and they can ask again.
                Err(e) if n == 0 => return Err(refusal("the vault", e)),
                Err(e) => log("the vault", e),
            }
            // So that the next one sees that this floor is taken.
            self.pass_on_notices();
        }
        let v = self.vault.as_mut().expect("asked about it");
        v.full_at = full_at;
        v.shut();
        let all = self.at_vault();
        self.vault_says(&all, "The crates are out, one for each key. The only way off this station is the landing deck.");
        Ok(())
    }

    /// Every tick: keys go back, the lock turns, the vault shuts.
    pub(super) fn step_vault(&mut self) {
        let Some(v) = &self.vault else { return };
        if v.stage == Stage::Shut && v.keys == [Key::Hangs; 3] {
            return;
        }
        let (tick, here) = (self.tick, self.at_vault());
        let up = |who: &AccountId| here.contains(who) && self.fight.as_ref().is_none_or(|f| f.may_act(*who, tick));
        let keys = v.keys.map(|k| match k {
            Key::With(who, at) if !up(&who) || tick.0 > at.0 + KEPT => Key::Hangs,
            Key::InLock(_, at) if v.stage == Stage::Shut && tick.0 > at.0 + KEPT => Key::Hangs,
            k => k,
        });
        let v = self.vault.as_mut().expect("seen above");
        v.keys = keys;
        let text = match v.stage {
            Stage::Turning(at) if tick >= at => {
                v.stage = Stage::Open(Tick(tick.0 + OPEN));
                "The vault is open."
            }
            Stage::Turning(at) if at.0 - tick.0 == 30 * SECOND => "The vault opens in 30 seconds.",
            Stage::Open(until) if tick >= until => {
                v.shut();
                "The vault has shut again. The keys are back on their hooks."
            }
            _ => return,
        };
        self.vault_says(&here, text);
    }
}
