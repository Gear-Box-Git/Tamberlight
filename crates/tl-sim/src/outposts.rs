//! The files of the outposts in `data/world/sites.ron`, built into the program.

macro_rules! files {
    ($($name:literal),* $(,)?) => {
        &[$(($name, include_str!(concat!("../../../client/assets/places/", $name, ".ron")))),*]
    };
}

/// Name and text, in the order of the sites, so that neighbours come together.
pub(crate) const FILES: &[(&str, &str)] = files![
    "ostrell_canyon_fort", "ostrell_high_watch", "ostrell_dust_clinic", "ostrell_ice_shelter",
    "ostrell_cold_battery", "ostrell_motor_pool", "reefwright_spire", "reefwright_terraces",
    "reefwright_fan", "reefwright_limpet", "reefwright_cowrie", "reefwright_urchin", "reefwright_husk",
    "harrow_pithead", "harrow_depot", "harrow_breakers", "harrow_relay_nineteen", "harrow_garage",
    "harrow_storm_shelter", "harrow_ice_rig", "lantern_quiet_lawn", "lantern_long_acre",
    "lantern_sunken_acre", "lantern_seed_vault", "lantern_warm_pools", "stack_halfway", "stack_pound",
    "stack_pithead", "stack_breakers", "stack_clinic", "stack_greens", "stack_needle", "burrow_cellars",
    "burrow_through", "burrow_ledges", "picked_clean", "slow_puncture", "second_crop", "keel_up",
    "windfall", "tall_story", "harrow_refinery", "ostrell_bastion", "ostrell_picket", "lantern_drum_two",
    "lantern_high_table", "lantern_lost_drum", "reefwright_shell", "stackhouse", "odd_lot", "false_bottom",
    "burrow", "burrow_prospect", "burrow_listener", "burrow_old_four", "burrow_hollow",
    "first_landing", "the_patience", "sill_camp", "corrin_yards",
];
