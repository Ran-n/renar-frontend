/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:16.346288
+ Revised: 	2026/12/27 06:01:47.139371
*/

//! Renar's mark with its name under it, bottom right on every card. No plate behind it: a soft shadow under the mark
//! and a dark halo under the name keep them readable.

use crate::canvas::Canvas;
use crate::draw_text::{Look, write_tracked};
use crate::kit::Kit;
use crate::measure::{Anchor, Weight};
use crate::num::px;
use crate::palette::FG_DIM;
use crate::soft::{Shadow, drop_shadow};
use crate::text::tracked_width;

const NAME: &str = "RENAR";
const TRACKING: f64 = 3.0;

/// The height of the mark and its name at `scale`: what it is drawn with, and what the layouts keep free for it.
pub fn branding_height(scale: f64) -> f64 {
    (88.0 * scale).round_ties_even()
        + (12.0 * scale).round_ties_even()
        + (30.0 * scale).round_ties_even()
}

/// Where the footer goes: its left and top, its width, and the mark's side.
struct Footer {
    x: f64,
    y: f64,
    wide: f64,
    mark: f64,
    scale: f64,
}

/// Draws the mark and its name with their right edge at `corner.0` and their foot at `corner.1`.
pub fn branding_mark(canvas: &mut Canvas, kit: &Kit, corner: (f64, f64), scale: f64) {
    signature(canvas, kit, corner, (NAME, TRACKING, scale));
}

/// Draws the mark over `address`, a short one like "renar.app/t/12", which takes the name's place because it holds it.
/// The right edge and the foot are at `corner`.
pub fn addressed_mark(canvas: &mut Canvas, kit: &Kit, corner: (f64, f64), address: &str) {
    signature(canvas, kit, corner, (address, 0.0, 1.0));
}

/// The mark over `words`, spaced by `tracking`.
fn signature(
    canvas: &mut Canvas,
    kit: &Kit,
    corner: (f64, f64),
    (words, tracking, scale): (&str, f64, f64),
) {
    let mark = (88.0 * scale).round_ties_even();
    let font = kit.font(
        Weight::ExtraBold,
        (24.0 * scale).round_ties_even().max(12.0),
    );
    let name_wide = tracked_width(&font, words, tracking);
    let wide = mark.max(name_wide).round_ties_even();
    let footer = Footer {
        x: (corner.0 - wide).round_ties_even(),
        y: (corner.1 - branding_height(scale)).round_ties_even(),
        wide,
        mark,
        scale,
    };
    paste_mark(canvas, kit, &footer);
    let (gap, name_tall) = (
        (12.0 * scale).round_ties_even(),
        (30.0 * scale).round_ties_even(),
    );
    let at = (
        footer.x + footer.wide / 2.0 - name_wide / 2.0,
        footer.y + footer.mark + gap + name_tall / 2.0,
    );
    let look = Look::new(font, FG_DIM, Anchor::LEFT_MIDDLE).dark_halo(2.0, 170);
    write_tracked(canvas, at, words, (&look, tracking));
}

/// The mark in the middle of the footer, over its shadow; left out when it couldn't be read.
fn paste_mark(canvas: &mut Canvas, kit: &Kit, footer: &Footer) {
    let Some(mark) = kit.mark(footer.mark) else {
        return;
    };
    let (wide, tall) = (f64::from(mark.width()), f64::from(mark.height()));
    let left = px(footer.x) + px((footer.wide - wide) / 2.0);
    let top = px(footer.y);
    let shadow = Shadow {
        blur: (14.0 * footer.scale).round_ties_even(),
        alpha: 130,
    };
    if let Some((shadow, pad)) = drop_shadow(wide, tall, (wide / 2.0).floor(), shadow) {
        let lower = px(6.0 * footer.scale);
        canvas.paste(&shadow, (left - pad, top - pad + lower), 1.0);
    }
    canvas.paste(&mark, (left, top), 1.0);
}

#[cfg(test)]
mod tests {
    use super::branding_height;

    #[test]
    fn the_footer_s_height_is_the_mark_the_gap_and_the_name() {
        assert!((branding_height(1.0) - 130.0).abs() < 1e-9);
        // the comment card's: 77 + 11 + 26
        assert!((branding_height(0.55 * 1.6) - 114.0).abs() < 1e-9);
    }
}
