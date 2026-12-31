use serde::{de::Error, Deserialize, Deserializer, Serialize, Serializer};

macro_rules! id {
    ($(#[$doc:meta])* $name:ident, $inner:ty) => {
        $(#[$doc])*
        #[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
        pub struct $name(pub $inner);
    };
}

/// As [`id!`], but 128 bits do not fit in a JSON number everywhere (Godot reads them as floats), so
/// readable formats get decimal text. Binary formats get the plain number.
macro_rules! long_id {
    ($(#[$doc:meta])* $name:ident) => {
        $(#[$doc])*
        #[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
        pub struct $name(pub u128);

        impl Serialize for $name {
            fn serialize<S: Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
                if s.is_human_readable() { s.collect_str(&self.0) } else { s.serialize_u128(self.0) }
            }
        }
        impl<'de> Deserialize<'de> for $name {
            fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
                if d.is_human_readable() {
                    String::deserialize(d)?.parse().map($name).map_err(D::Error::custom)
                } else {
                    u128::deserialize(d).map($name)
                }
            }
        }
    };
}

id!(/// Anything alive in the simulation. Not reused while a server runs, not saved.
    EntityId, u64);
long_id!(/// A persistent object: ship, crate, gun, part. Never reused.
    ItemId);
long_id!(/// A player account or a computer-run owner such as a shop.
    AccountId);
long_id!(/// Identifies one change of property. Applying the same id twice has no second effect.
    TxId);

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeMap;

    const BIG: u128 = u128::MAX - 1;

    #[test]
    fn long_ids_are_text_in_readable_formats() {
        let text = format!("\"{BIG}\"");
        assert_eq!(serde_json::to_string(&ItemId(BIG)).unwrap(), text);
        assert_eq!(serde_json::from_str::<ItemId>(&text).unwrap(), ItemId(BIG));
        assert_eq!(serde_json::from_str::<AccountId>(&text).unwrap(), AccountId(BIG));
        assert_eq!(serde_json::from_str::<TxId>(&text).unwrap(), TxId(BIG));
        for bad in ["\"\"", "\"-1\"", "\"x\"", "7"] {
            assert!(serde_json::from_str::<ItemId>(bad).is_err(), "{bad}");
        }
        let map = BTreeMap::from([(ItemId(BIG), 1)]);
        let json = serde_json::to_string(&map).unwrap();
        assert_eq!(serde_json::from_str::<BTreeMap<ItemId, i32>>(&json).unwrap(), map);
    }

    #[test]
    fn long_ids_are_plain_numbers_in_binary_formats() {
        let bytes = postcard::to_allocvec(&(ItemId(BIG), AccountId(3), TxId(4))).unwrap();
        assert_eq!(bytes, postcard::to_allocvec(&(BIG, 3u128, 4u128)).unwrap());
        assert_eq!(postcard::from_bytes::<(ItemId, AccountId, TxId)>(&bytes).unwrap(), (ItemId(BIG), AccountId(3), TxId(4)));
    }
}
