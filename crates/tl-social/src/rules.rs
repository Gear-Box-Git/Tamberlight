use serde::Deserialize;
use std::path::Path;

/// Everything in `data/social/social.ron`.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rules {
    pub friend: FriendRules,
    pub party: PartyRules,
    pub company: CompanyRules,
    pub war: WarRules,
    pub mentor: MentorRules,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FriendRules {
    pub most: usize,
    /// Questions waiting for one person's answer.
    pub asking: usize,
    pub blocked: usize,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PartyRules {
    pub most: usize,
    /// People in all parties linked under one leader.
    pub crew: usize,
    pub invite_seconds: u64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CompanyRules {
    pub most: usize,
    pub ranks: usize,
    /// Goes into the new company's bank.
    pub founding_fee: i64,
    pub invite_days: u64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct WarRules {
    /// Between signing and the first shot that counts.
    pub notice_minutes: u64,
    pub shortest_hours: u64,
    pub longest_hours: u64,
    pub most_allies: usize,
    /// Someone who leaves stays a target this long.
    pub quitter_hours: u64,
    /// An unanswered offer lapses.
    pub offer_hours: u64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct MentorRules {
    pub lesson_minutes: u64,
    pub hands_off_days: u64,
    /// A student who is still playing after this many days, on enough different days, has stayed.
    pub stays_days: u64,
    pub stays_visits: u32,
    /// The average is shown after this many ratings, and changes only after as many new ones, so no
    /// student can be picked out.
    pub ratings_shown_from: u32,
    /// A student earns rewards for this many mentors, the first ones.
    pub mentors_counted: usize,
    pub lowest_average: f64,
    pub pause_days: u64,
    /// `(how many lessons, the look earned)`.
    pub lessons: Vec<(u32, String)>,
    /// `(how many students stayed, the look earned)`.
    pub stayed: Vec<(u32, String)>,
}

impl Rules {
    /// `data` is the repository's `data` folder.
    pub fn load(data: &Path) -> Result<Self, String> {
        let path = data.join("social/social.ron");
        let text = std::fs::read_to_string(&path).map_err(|e| format!("{}: {e}", path.display()))?;
        let rules: Self = ron::from_str(&text).map_err(|e| format!("{}: {e}", path.display()))?;
        rules.check()?;
        Ok(rules)
    }

    pub fn check(&self) -> Result<(), String> {
        let (p, c, w, m) = (&self.party, &self.company, &self.war, &self.mentor);
        if p.most < 2 || p.crew < p.most || c.most < 1 || c.ranks < 2 || c.founding_fee < 0 || c.invite_days < 1 {
            return Err("party or company limits make no sense".into());
        }
        if w.shortest_hours * 60 <= w.notice_minutes || w.longest_hours < w.shortest_hours {
            return Err("a war must outlast its notice".into());
        }
        for (_, look) in m.lessons.iter().chain(&m.stayed) {
            if !["paint_", "patch_", "jacket_"].iter().any(|k| look.starts_with(k)) {
                return Err(format!("{look}: mentors earn paint, patches and jackets, nothing else"));
            }
        }
        Ok(())
    }
}
