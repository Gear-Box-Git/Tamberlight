//! How a ship is painted, as scripts get it: the scheme with its colours in numbers beside their keys.

use crate::wire;
use serde_json::{json, Value};
use std::sync::LazyLock;
use tl_core::paint::Scheme;
use tl_market::paints::{How, Paints};

static PAINTS: LazyLock<Paints> = LazyLock::new(Paints::standard);

/// Scripts can send the same dictionary back: the server reads only what belongs to a scheme.
pub fn told(s: &Scheme) -> Value {
    let mut out = wire::to_script(s);
    out["rgb"] = json!(PAINTS.rgb(s));
    out
}

/// Every colour there is, in the order of the shelf, and how somebody comes by those not in `open`.
pub fn colours(open: &[String]) -> Value {
    let row = |c: &tl_market::paints::Colour| {
        let how = match &c.how {
            How::Given => String::new(),
            How::Jobs(n) => format!("Yours after {n} jobs."),
            How::Look(_) => "Comes with paint earned by teaching others to fly.".into(),
        };
        json!({ "key": c.key, "name": c.name, "rgb": c.rgb, "open": open.contains(&c.key), "how": how })
    };
    PAINTS.colours.iter().map(row).collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    use tl_core::{deal::DealAsk, msg::Action, ItemId};

    #[test]
    fn a_scheme_is_told_in_numbers_and_can_be_sent_back() {
        let s = Scheme { colours: ["ochre".into(), String::new(), "gone_from_the_shelf".into()], wear: 30, number: Some(7) };
        let told = told(&s);
        assert_eq!(told["rgb"], json!([[192, 138, 42], null, null]));
        let ask = json!({ "type": "Deal", "value": { "type": "PaintShip", "ship": "12", "paint": told, "at_most": 600 } });
        assert_eq!(wire::from_script::<Action>(ask).unwrap(), Action::Deal(DealAsk::PaintShip { ship: ItemId(12), paint: s, at_most: 600 }));
        let shelf = colours(&["sand".into()]);
        assert_eq!((&shelf[1]["open"], &shelf[2]["open"]), (&json!(true), &json!(false)));
    }
}
