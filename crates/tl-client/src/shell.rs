//! Who burns beside this ship, as the interface shows it. The server decides: `crates/tl-server/src/shell.rs`.

use crate::view::View;
use serde_json::{json, Value};
use tl_core::{msg::GameEvent, shell::{Mate, ShellNews}};

#[derive(Default)]
pub struct Shell {
    with: Vec<Mate>,
    leads: bool,
    offers: Vec<Mate>,
}

impl Shell {
    pub fn hear(&mut self, e: &GameEvent) {
        if let GameEvent::Shell(ShellNews::Now { with, leads, offers }) = e {
            *self = Self { with: with.clone(), leads: *leads, offers: offers.clone() };
        }
    }

    /// `with` has the names of those who share the burn, and `offers` the ships this one could go along with.
    pub fn show(&self, view: &View) -> Value {
        let with: Vec<&str> = self.with.iter().map(|m| m.name.as_str()).collect();
        let offer = |m: &Mate| json!({ "ship": m.ship.0, "name": m.name, "to": m.to.and_then(|b| view.name(b)).unwrap_or_default() });
        json!({ "with": with, "leads": self.leads, "offers": self.offers.iter().map(offer).collect::<Vec<_>>() })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tl_core::EntityId;

    #[test]
    fn the_latest_news_is_what_shows() {
        let (mut s, view) = (Shell::default(), View::default());
        let ann = Mate { ship: EntityId(7), name: "Ann".into(), to: Some(tl_world::body::SILL) };
        s.hear(&GameEvent::Shell(ShellNews::Now { with: vec![], leads: false, offers: vec![ann.clone()] }));
        assert_eq!(s.show(&view), json!({ "with": [], "leads": false, "offers": [{ "ship": 7, "name": "Ann", "to": "Sill" }] }));
        s.hear(&GameEvent::Shell(ShellNews::Now { with: vec![ann], leads: false, offers: vec![] }));
        assert_eq!(s.show(&view), json!({ "with": ["Ann"], "leads": false, "offers": [] }));
    }
}
