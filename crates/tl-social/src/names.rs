//! Names that can be told apart, so that a friend can be found by theirs and nobody passes for another.

use crate::Social;
use std::collections::HashSet;
use tl_core::AccountId;

/// The longest name the network lets through, in bytes.
const LONGEST: usize = 32;

/// The same letters, whatever alphabet they are taken from, without spaces and marks.
fn looks(name: &str) -> String {
    let plain = |c: char| match c {
        'I' | '1' | '|' | 'І' | 'Ι' | 'ӏ' => 'l',
        '0' | 'О' | 'о' | 'Ο' | 'ο' => 'o',
        'А' | 'а' | 'Α' | 'α' => 'a',
        'В' | 'Β' => 'b',
        'С' | 'с' => 'c',
        'Е' | 'е' | 'Ε' => 'e',
        'Н' | 'Η' => 'h',
        'і' | 'ι' => 'i',
        'Ј' | 'ј' => 'j',
        'К' | 'к' | 'Κ' | 'κ' => 'k',
        'М' | 'Μ' => 'm',
        'Ν' => 'n',
        'Р' | 'р' | 'Ρ' | 'ρ' => 'p',
        'Ѕ' | 'ѕ' => 's',
        'Т' | 'Τ' => 't',
        'ν' => 'v',
        'Х' | 'х' | 'Χ' | 'χ' => 'x',
        'У' | 'у' | 'Υ' => 'y',
        'Ζ' => 'z',
        c => c,
    };
    name.chars().map(plain).filter(|c| c.is_alphanumeric()).flat_map(char::to_lowercase).collect()
}

/// Whether two names could be taken for each other.
pub fn alike(a: &str, b: &str) -> bool {
    a.to_lowercase() == b.to_lowercase() || (!looks(a).is_empty() && looks(a) == looks(b))
}

impl Social {
    /// What `who` is called if they ask for `name`: that, or with a number behind it if somebody else has
    /// it or one that looks like it. Whoever had it first keeps it, also while they are away.
    pub fn called(&self, who: AccountId, name: &str) -> String {
        let others = || self.people.iter().filter(|(a, _)| **a != who).map(|(_, p)| &p.name);
        let same: HashSet<String> = others().map(|n| n.to_lowercase()).collect();
        let like: HashSet<String> = others().map(|n| looks(n)).filter(|n| !n.is_empty()).collect();
        let free = |n: &String| !same.contains(&n.to_lowercase()) && !like.contains(&looks(n));
        let numbered = |n: usize| {
            let end = format!(" {n}");
            let mut base = name.to_string();
            while base.len() + end.len() > LONGEST && base.pop().is_some() {}
            base.trim_end().to_string() + &end
        };
        std::iter::once(name.to_string()).chain((2..).map(numbered)).find(free).expect("numbers do not run out")
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn names_that_look_the_same_are_alike() {
        for (a, b) in [("Ann", "ann"), ("Ann", "Аnn"), ("Ann", "A n-n"), ("Ann", "Ann\u{200d}"), ("Bill", "BiIl"), ("IAN", "ian"), ("Bob", "B0b")] {
            assert!(alike(a, b), "{a} and {b}");
        }
        for (a, b) in [("Ann", "Anne"), ("Al", "Ai"), ("!!", "??"), ("Ann", "Ann 2")] {
            assert!(!alike(a, b), "{a} and {b}");
        }
    }
}
