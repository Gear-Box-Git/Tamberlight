//! Stones and boulders on open ground look like broken rock, and are as big as the rest of the game thinks.

use glam::Vec3;
use tl_world::{boulder, terrain};

/// Faces of a boulder: which way each looks and how large it is, largest first.
fn faces(shape: u8) -> Vec<(Vec3, f32)> {
    let (points, _) = boulder::mesh(shape, 20);
    let mut out: Vec<(Vec3, f32)> = Vec::new();
    for t in points.chunks(3) {
        let across = (t[1] - t[0]).cross(t[2] - t[0]);
        let Some(n) = across.try_normalize() else { continue };
        match out.iter_mut().find(|(m, _)| m.dot(n) > 0.9999) {
            Some(f) => f.1 += across.length() * 0.5,
            None => out.push((n, across.length() * 0.5)),
        }
    }
    out.sort_by(|a, b| b.1.total_cmp(&a.1));
    out
}

/// A boulder with many faces of about one size is a ball, and a ball in the sand looks like a mistake.
#[test]
fn a_few_broad_faces_make_up_most_of_a_boulder() {
    for shape in 0..boulder::SHAPES as u8 {
        let all = faces(shape);
        let (sum, most): (f32, f32) = (all.iter().map(|f| f.1).sum(), all.iter().take(6).map(|f| f.1).sum());
        println!("shape {shape}: {} faces, six are {:.2}", all.len(), most / sum);
        assert!(most > 0.55 * sum, "shape {shape}: six faces are {:.2} of it", most / sum);
    }
}

#[test]
fn no_part_of_a_boulder_is_further_off_than_it_says() {
    for shape in 0..boulder::SHAPES as u8 {
        let b = boulder::Boulder { at: glam::DVec3::ZERO, rot: glam::DQuat::IDENTITY, size: 1.0, shape };
        let (points, _) = boulder::mesh(shape, 20);
        let (far, top) = points.iter().fold((0.0f32, 0.0f32), |(f, t), p| (f.max(p.length()), t.max(p.y)));
        println!("shape {shape}: {far:.2} across, {top:.2} high");
        assert!(f64::from(far) < b.reach(), "shape {shape}: {far}");
        assert!((0.5..1.4).contains(&top), "shape {shape} stands {top} high");
    }
}

/// The shader presses wide stones flat so that they stand no higher than a knee. It has to know how high that is.
#[test]
fn the_look_of_stones_agrees_with_where_they_are_put() {
    let shader = include_str!("../../../client/world/stone.gdshader");
    for line in [format!("const float TOP = {};", terrain::STONE_TOP), format!("const float KNEE = {};", terrain::BOULDER_TOP)] {
        assert!(shader.contains(&line), "stone.gdshader lacks `{line}`");
    }
}
