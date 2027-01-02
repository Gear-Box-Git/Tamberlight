//! Bodies: six parts that can each be hurt in three steps, bleeding, going down, being helped, and
//! the beds that mend people and bring them back after death.
//!
//! Pure rules with no clock, network or global state. Armour is worked out before this, by `tl-gear`:
//! what arrives here is what reached the person.
//!
//! Not used by the shipped game yet: this is step 4 work behind the server's `--fighting` switch.

mod body;
mod needs;
mod spec;

pub use body::{Body, Cause, Hurt, Life, Step, Symptoms};
pub use needs::{Needs, NeedsSpec, Surroundings};
pub use spec::{BedSpec, BodySpec, Grade};

pub const LIMBS: [tl_core::person::Limb; 6] = {
    use tl_core::person::Limb::*;
    [Head, Chest, LeftArm, RightArm, LeftLeg, RightLeg]
};
