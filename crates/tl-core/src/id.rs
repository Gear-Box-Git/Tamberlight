use serde::{Deserialize, Serialize};

macro_rules! id {
    ($(#[$doc:meta])* $name:ident, $inner:ty) => {
        $(#[$doc])*
        #[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
        pub struct $name(pub $inner);
    };
}

id!(/// Anything alive in the simulation. Not reused while a server runs, not saved.
    EntityId, u64);
id!(/// A persistent object: ship, crate, gun, part. Never reused.
    ItemId, u128);
id!(/// A player account or a computer-run owner such as a shop.
    AccountId, u128);
id!(/// Identifies one change of property. Applying the same id twice has no second effect.
    TxId, u128);
