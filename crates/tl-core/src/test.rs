//! What someone in a test world may ask for. Every other server refuses all of it.

use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum TestAsk {
    /// To a place in `tl_sim::spots`, by its id: on foot, or at the controls of your ship.
    Go { to: String, ship: bool },
    /// Your ship becomes this model, a key into `data/ships`, and you sit at its controls.
    Ship { model: String },
    /// Hull, faults and fuel as new. You are healed, let out of prison and forgiven too.
    Mend,
    /// Puts your ship back on its legs, a little above where it lies.
    Upright,
    /// Carries these guns, by their names in `data/gear/guns.ron`, with rounds for them, a suit of medium
    /// plates, things to throw and dressings. What was carried goes to the locker. Everyone whom the
    /// computer plays on foot starts afresh.
    Arm { guns: Vec<String> },
    /// Locks you up in the Hale mine for a quarter of an hour, at this mark of the building or, for an
    /// unknown one, in your cell.
    Jail { at: String },
    /// Puts you in the middle of something that the law does.
    Law(LawScene),
    /// New credits.
    Money { amount: i64 },
    /// New crates, strapped down in your ship's hold.
    Crates { good: String, count: u8 },
    /// Destroys every crate in your ship's hold. Another model can only be had with an empty one.
    EmptyHold,
    /// Starts a story over at one of its chapters, or at its beginning for an empty one, and stands you there.
    Story { story: String, chapter: String },
    /// Moves time on until it is this time of day where you are. Everyone is connected again.
    Hour(Hour),
    /// Takes this job, a key into `data/jobs/work`, whether or not it is on offer. Jobs you lead already
    /// are given up first.
    Job { key: String },
    /// Counts the step in hand of your job as done. Leaving or landing puts you there in your ship.
    /// Loading and handing over cannot be skipped.
    Skip,
    /// Your first day over again: you stand in the arrivals hall and choose a job. Your ship becomes the
    /// one that comes with it, so its hold must be empty.
    Begin,
    /// While on, ships take no damage and burn no fuel.
    Safe { on: bool },
    /// Begins an event of this kind, by its name in `data/events/events.ron`, at the port where you are, or
    /// at Vantry. What causes it is made to be so, as far as the shop goes. Asked for again while it is on,
    /// it has half a minute left.
    Event { kind: String },
    /// Raiders come to damp your Wick the next time you warm it. Or, with `runaway`, a beaten raider is put
    /// ahead of you, about to light hers.
    Interdict { runaway: bool },
    /// A scar on your face, as a bad head wound leaves.
    Scar,
    /// Something goes wrong with your ship, to fly her with.
    Trouble(Trouble),
    /// A rover of this model, a key into `data/vehicles`, right in front of you on foot. `load` puts
    /// a crate of this good on its bed.
    Rover { model: String, load: Option<String> },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Trouble {
    /// The main tank is empty, so every engine is out. The emergency tank is as it was.
    NoFuel,
    /// The right flap sticks a little way up.
    JammedFlap,
    /// Half of the heat tiles are gone.
    LostTiles,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum LawScene {
    /// The nearest guard stops you over a banned crate.
    Stopped,
    /// You have killed a stranger here, and whoever is sent for is nearly there.
    Wanted,
    /// You are a marshal captain on shift, and someone has just been killed a street away.
    Marshal,
    /// This place goes into Lockdown.
    Lockdown,
    /// A Crackdown here, and a checkpoint for the ship you fly.
    Checkpoint,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Hour {
    Morning,
    Noon,
    Evening,
    Night,
}
