/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:15.716935
+ Revised: 	2026/12/25 13:52:15.716935
*/

//! A commenter's picture: their photo cut to a disc, or the first letter of their name on an orange one, with the ring
//! they chose around it.

use renar_model_theme::Hex;

use crate::canvas::{Canvas, Pen, picture};
use crate::draw_text::{Look, write};
use crate::kit::Kit;
use crate::marks::Circle;
use crate::measure::{Anchor, Weight};
use crate::palette::{ACCENT, BG, FG, solid};
use crate::pixels::{cover, decode};
use crate::shapes::circle;

/// Whose picture it is.
pub struct Avatar<'a> {
    /// Their photo's file, when they have one.
    pub photo: Option<&'a [u8]>,
    pub name: &'a str,
    /// The ring's colour, when they chose one.
    pub ring: Option<Hex>,
}

/// The letter that stands in for a photo.
pub fn initial(name: &str) -> String {
    let first = name.chars().next().unwrap_or('?');
    first.to_uppercase().collect()
}

/// Draws the avatar to fill the disc `spot`. A photo that can't be read gives way to the letter.
pub fn draw_avatar(canvas: &mut Canvas, kit: &Kit, avatar: &Avatar<'_>, spot: Circle) {
    let side = 2.0 * spot.r;
    let (left, top) = (
        (spot.cx - spot.r).round_ties_even(),
        (spot.cy - spot.r).round_ties_even(),
    );
    let (cx, cy) = (left + spot.r, top + spot.r);
    let disc = circle(cx, cy, spot.r);
    let photo = avatar.photo.and_then(decode);
    if let Some(photo) = photo.and_then(|photo| cover(&photo, side, side)) {
        canvas.shade(disc.as_ref(), &picture(&photo, (left, top)));
    } else {
        canvas.fill(disc.as_ref(), solid(ACCENT));
        let font = kit.font(Weight::ExtraBold, (side * 0.45).round_ties_even());
        write(
            canvas,
            (cx, cy),
            &initial(avatar.name),
            &Look::new(font, BG, Anchor::MIDDLE),
        );
    }
    if let Some(ring) = avatar.ring {
        draw_ring(canvas, ring, Circle { cx, cy, r: spot.r });
    }
}

/// The ring, three pixels wide, a pixel in from the edge; under it a cream hairline when its colour could vanish into
/// the dark card.
fn draw_ring(canvas: &mut Canvas, ring: Hex, spot: Circle) {
    if ring.needs_halo() {
        let edge = Pen {
            width: 1.0,
            colour: solid(FG),
        };
        canvas.stroke(circle(spot.cx, spot.cy, spot.r - 0.5).as_ref(), edge);
    }
    let pen = Pen {
        width: 3.0,
        colour: solid(ring.0),
    };
    canvas.stroke(circle(spot.cx, spot.cy, spot.r - 2.5).as_ref(), pen);
}

#[cfg(test)]
mod tests {
    use super::initial;

    #[test]
    fn a_name_gives_its_first_letter_in_capitals_and_no_name_a_question_mark() {
        assert_eq!(initial("reader"), "R");
        assert_eq!(initial("ánxel"), "Á");
        assert_eq!(initial(""), "?");
    }
}
