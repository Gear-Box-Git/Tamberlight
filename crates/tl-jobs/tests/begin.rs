//! Any first job opens the work that waits for the first delivery.

mod common;
use common::*;

#[test]
fn any_first_job_opens_the_rest_of_the_board() {
    let all = content();
    let waits: Vec<_> = all.jobs.iter().filter(|(_, d)| d.trial && d.after.as_deref() == Some("first_delivery")).map(|(k, _)| k.clone()).collect();
    assert!(waits.len() > 5);
    for s in &all.starts {
        let (_disk, mut j) = fresh();
        j.offer_all(false);
        j.offer_trials(true);
        j.offer_fights(true);
        j.newcomer(ANN).unwrap();
        assert!(j.offers(ANN).is_empty());
        j.begin(ctx("begin"), ANN, &s.key).unwrap();
        let open = |j: &tl_jobs::Jobs<_>| j.offers(ANN).into_iter().map(|o| o.def).collect::<Vec<_>>();
        assert!(!waits.iter().any(|w| open(&j).contains(w)), "{}", s.key);
        let before = j.ledger().credits(ANN);
        play(&mut j, ANN, &s.job).unwrap();
        assert!(j.ledger().credits(ANN) >= before + j.content().jobs[&s.job].pay, "{}", s.key);
        let now = open(&j);
        assert!(!all.starts.iter().any(|o| now.contains(&o.job)), "{}: {now:?}", s.key);
        for w in waits.iter().filter(|w| all.jobs[*w].trust == 0) {
            assert!(now.contains(w), "{}: {w} stays shut", s.key);
        }
    }
}
