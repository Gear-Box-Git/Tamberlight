//! One tick, exactly as the server runs it and as the client predicts it.
//!
//! `tl-flight` knows how a ship moves and `tl-world` knows what is around it. This joins them:
//! the air, the ground underneath, and moving between frames. Nothing here knows about players
//! or the network.

pub mod air;
mod alongside;
mod avoid;
mod burn;
pub mod base;
pub mod cabin;
mod docks;
mod frames;
pub mod ride;
mod hull;
pub mod lamps;
mod meet;
mod near;
mod outposts;
mod own;
mod pads;
mod person;
pub mod place;
pub mod route;
mod rough;
pub mod rover;
mod scene;
mod ship;
mod shot;
mod spacewalk;
pub mod spots;
mod suit;
pub mod taxi;
pub mod tram;
pub mod wick;

pub use alongside::{alongside, Alongside};
pub use avoid::round_about;
pub use burn::{bend_past, clear_burn, is_round, join_burn, part_burns, place_beside, plot_burn, plot_burn_in, plot_burn_over, plot_course, shell_room, wait_beside, Beside, Course};
pub use docks::{dock_target, mated, ports, ship_docks, Mated, Port, ShipDock};
pub use frames::{change_ship_frame, frame_for, give_pad, pad_frame};
pub use hull::{balls, caught_in, room_round, ship_in_way, AllDoors, Standing};
pub use meet::{keep_apart, stop_at_ships, Other, Whereabouts};
pub use own::Own;
pub use person::{bring_in, first_hit, leave_seat, room_to_stand, make_room, people_agree, seat_pose, step_in, step_person, Aboard, Around};
pub use pads::{berths, fits, pad_fits, pad_list, pad_target, pads, towers, Pad, Size};
pub use scene::{scene, Built};
pub use suit::{in_storm, pressure_at, Suit};
pub use spacewalk::Way;
pub use ship::{coasting, ground_under, no_room_to_turn, ships_agree, step_ship};
pub use shot::{through, Struck};
