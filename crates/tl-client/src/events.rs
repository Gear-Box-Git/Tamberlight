//! Events that everyone has a part in, for the News page of the wrist device and the subtitles.

use serde_json::{json, Value};
use tl_core::event::{Counts, EventCard, EventNews};

#[derive(Default)]
pub struct Events {
    /// The server has sent a list, even an empty one.
    open: bool,
    cards: Vec<EventCard>,
    /// Server time when they came, seconds.
    at: f64,
}

impl Events {
    /// What scripts hear of it. The list is in `shown` instead.
    pub fn hear(&mut self, news: EventNews, now: f64) -> Option<Value> {
        match news {
            EventNews::All { events } => {
                let on = |c: &EventCard| c.ended.is_none();
                let new: Vec<_> = events.iter().filter(|c| on(c) && !self.cards.iter().any(|o| on(o) && o.title == c.title)).map(|c| c.title.clone()).collect();
                (self.open, self.cards, self.at) = (true, events, now);
                (!new.is_empty()).then(|| json!({ "type": "EventsBegun", "titles": new }))
            }
            EventNews::Says { who, text } => Some(json!({ "type": "Speech", "who": who, "text": text, "line": "" })),
            EventNews::Counted { title, counts, done, goal } => Some(json!({ "type": "Counted", "title": title, "so_far": so_far(counts, done, goal) })),
        }
    }

    /// `until` is when it ends, or ended, in server time, and null if only people can end it.
    pub fn shown(&self) -> Value {
        let card = |c: &EventCard| json!({
            "kind": c.kind,
            "place": c.place,
            "title": c.title,
            "about": c.about,
            "helps": c.helps,
            "so_far": so_far(c.counts, c.done, c.goal),
            "share": f64::from(c.done) / f64::from(c.goal.max(1)),
            "until": (c.ended.is_some() || c.seconds != u32::MAX).then(|| self.at + f64::from(c.seconds) * if c.ended.is_some() { -1.0 } else { 1.0 }),
            "over": c.ended.is_some(),
            "well": c.ended == Some(true),
        });
        json!({ "open": self.open, "events": self.cards.iter().map(card).collect::<Vec<_>>() })
    }
}

/// `2.5 of 15 tonnes`.
fn so_far(counts: Counts, done: u32, goal: u32) -> String {
    let (per, what) = match counts {
        Counts::Kilograms => (1000.0, "tonnes"),
        Counts::Raiders => (1.0, "raiders"),
    };
    let n = |n: u32| (f64::from(n) / per * 10.0).floor() / 10.0;
    format!("{} of {} {what}", n(done), n(goal))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_list_says_how_far_it_is_and_when_it_ends() {
        let mut e = Events::default();
        let card = |done, ended| EventCard { kind: "relief".into(), place: "Vantry".into(), title: "Food for Vantry".into(), about: "".into(), helps: "".into(), counts: Counts::Kilograms, done, goal: 15_000, seconds: 60, ended };
        let all = || EventNews::All { events: vec![card(2_590, None), card(15_000, Some(true))] };
        assert_eq!(e.hear(all(), 90.0), Some(json!({ "type": "EventsBegun", "titles": ["Food for Vantry"] })));
        assert_eq!(e.hear(all(), 100.0), None, "known already");
        let v = e.shown()["events"].take();
        assert_eq!((&v[0]["so_far"], &v[0]["until"], &v[0]["over"]), (&json!("2.5 of 15 tonnes"), &json!(160.0), &json!(false)));
        assert_eq!((&v[1]["until"], &v[1]["well"]), (&json!(40.0), &json!(true)));
        e.hear(EventNews::All { events: vec![EventCard { seconds: u32::MAX, ..card(0, None) }] }, 100.0);
        assert!(e.shown()["events"][0]["until"].is_null(), "until somebody ends it");
        let says = e.hear(EventNews::Says { who: "Vantry port".into(), text: "Hello.".into() }, 0.0).unwrap();
        assert_eq!((&says["type"], &says["who"]), (&json!("Speech"), &json!("Vantry port")));
    }
}
