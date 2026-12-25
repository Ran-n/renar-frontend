/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:21.993496
+ Revised: 	2026/12/25 13:52:21.993496
*/

//! The drawn badges: premium's crown, the verified seal, and the tick of somebody who has seen what they comment on.
//! The crown and the seal are traced from the app's own artwork, 24 units across.

use crate::canvas::{Canvas, Pen};
use crate::palette::{GREEN, PREMIUM, VERIFIED, solid};
use crate::shapes::{Area, circle, line, polygon, rounded};

/// A disc: its middle and its radius.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Circle {
    pub cx: f64,
    pub cy: f64,
    pub r: f64,
}

/// The badge an account carries beside its name.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Badge {
    /// A premium account: drawn as the crown.
    Premium,
    /// A verified account: drawn as the seal with a tick.
    Verified,
}

const STUDS: [((f64, f64), f64); 3] = [((2.7, 6.0), 1.7), ((12.0, 3.2), 1.9), ((21.3, 6.0), 1.7)];
const CROWN: [(f64, f64); 7] = [
    (2.7, 8.1),
    (7.7, 11.5),
    (12.0, 5.6),
    (16.3, 11.5),
    (21.3, 8.1),
    (19.8, 16.3),
    (4.2, 16.3),
];
const BASE: (f64, f64, f64, f64) = (4.2, 17.5, 19.8, 20.2);
const GEM: [(f64, f64); 4] = [(12.0, 9.4), (14.1, 12.0), (12.0, 14.6), (9.9, 12.0)];
const GEM_COLOUR: [u8; 3] = [255, 246, 220];
const CROWN_MIDDLE: (f64, f64) = (12.0, 10.75);
const SEAL: [(f64, f64); 20] = [
    (23.0, 12.0),
    (20.56, 9.21),
    (20.90, 5.52),
    (17.29, 4.70),
    (15.40, 1.50),
    (12.0, 2.96),
    (8.6, 1.5),
    (6.71, 4.69),
    (3.10, 5.50),
    (3.44, 9.20),
    (1.0, 12.0),
    (3.44, 14.79),
    (3.10, 18.49),
    (6.71, 19.31),
    (8.60, 22.51),
    (12.00, 21.04),
    (15.40, 22.50),
    (17.29, 19.31),
    (20.90, 18.49),
    (20.56, 14.80),
];
const CHECK: [(f64, f64); 3] = [(6.29, 12.91), (10.09, 16.72), (17.42, 9.37)];
const SEAL_MIDDLE: (f64, f64) = (12.0, 12.0);
/// How many units the artwork of either badge spans.
const SPAN: f64 = 22.0;
const WHITE: [u8; 3] = [255, 255, 255];

/// Where a point of the artwork lands: the artwork's `middle` goes to the spot's, at `scale` pixels a unit.
fn placed(points: &[(f64, f64)], middle: (f64, f64), spot: Circle, scale: f64) -> Vec<(f64, f64)> {
    let place = |&(x, y): &(f64, f64)| {
        (
            spot.cx + (x - middle.0) * scale,
            spot.cy + (y - middle.1) * scale,
        )
    };
    points.iter().map(place).collect()
}

fn crown(canvas: &mut Canvas, spot: Circle, scale: f64) {
    let gold = solid(PREMIUM);
    for (middle, radius) in STUDS {
        let at = placed(&[middle], CROWN_MIDDLE, spot, scale)[0];
        canvas.fill(circle(at.0, at.1, radius * scale).as_ref(), gold);
    }
    canvas.fill(
        polygon(&placed(&CROWN, CROWN_MIDDLE, spot, scale)).as_ref(),
        gold,
    );
    let ends = placed(
        &[(BASE.0, BASE.1), (BASE.2, BASE.3)],
        CROWN_MIDDLE,
        spot,
        scale,
    );
    let bar = Area::new(
        ends[0].0,
        ends[0].1,
        ends[1].0 - ends[0].0,
        ends[1].1 - ends[0].1,
    );
    canvas.fill(rounded(bar, (bar.h / 2.0).max(0.25)).as_ref(), gold);
    let gem = polygon(&placed(&GEM, CROWN_MIDDLE, spot, scale));
    canvas.fill(gem.as_ref(), solid(GEM_COLOUR));
}

/// The white tick with round ends, `width` pixels thick.
fn tick(canvas: &mut Canvas, spot: Circle, scale: f64, width: f64) {
    let check = line(&placed(&CHECK, SEAL_MIDDLE, spot, scale));
    let pen = Pen {
        width,
        colour: solid(WHITE),
    };
    canvas.stroke(check.as_ref(), pen);
}

/// Draws an account's badge to fill the disc `spot`.
pub fn badge_mark(canvas: &mut Canvas, spot: Circle, badge: Badge) {
    let scale = 2.0 * spot.r / SPAN;
    match badge {
        Badge::Premium => crown(canvas, spot, scale),
        Badge::Verified => {
            let seal = polygon(&placed(&SEAL, SEAL_MIDDLE, spot, scale));
            canvas.fill(seal.as_ref(), solid(VERIFIED));
            tick(canvas, spot, scale, (spot.r * 0.26).max(0.5));
        }
    }
}

/// Draws "the commenter has seen this": a plain green disc with a tick. Not the scalloped seal, which would read as
/// the comment being verified.
pub fn seen_mark(canvas: &mut Canvas, spot: Circle) {
    canvas.fill(circle(spot.cx, spot.cy, spot.r).as_ref(), solid(GREEN));
    tick(canvas, spot, spot.r / 11.0, (spot.r * 0.3).max(0.5));
}

#[cfg(test)]
mod tests {
    use super::{CROWN_MIDDLE, Circle, SEAL, SEAL_MIDDLE, placed};

    #[test]
    fn the_artwork_s_middle_lands_on_the_spot_s() {
        let spot = Circle {
            cx: 100.0,
            cy: 50.0,
            r: 11.0,
        };
        assert_eq!(
            placed(&[CROWN_MIDDLE], CROWN_MIDDLE, spot, 1.0),
            [(100.0, 50.0)]
        );
        let seal = placed(&SEAL, SEAL_MIDDLE, spot, 1.0);
        assert!(
            seal.iter()
                .all(|&(x, y)| (x - 100.0).abs() <= 11.0 && (y - 50.0).abs() <= 11.0)
        );
    }
}
