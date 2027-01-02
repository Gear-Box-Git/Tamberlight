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
    "first_landing", "the_patience",
    "wreck_marigold", "wreck_second_helping", "wreck_quick_word", "wreck_low_tide", "wreck_warm_welcome", "wreck_pennyweight",
    "wreck_glass_slipper", "wreck_long_haul", "wreck_even_money", "wreck_borrowed_sugar", "wreck_last_orders", "wreck_half_measure",
    "wreck_second_honeymoon", "wreck_tin_soldier", "wreck_tin_drum", "wreck_too_soon", "wreck_plain_sailing", "wreck_small_change", "wreck_heavy_heart", "wreck_fair_shares",
    "sill_camp",
];
