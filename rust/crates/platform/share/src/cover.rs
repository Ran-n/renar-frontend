/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:16.115924
+ Revised: 	2026/12/25 13:52:16.115924
*/

//! The art of a card: the backdrop that fills it, what stands in for one that is missing, the shade that lets text be
//! read over it, and the poster's tile.

use crate::Error;
use crate::canvas::{Canvas, Pen, picture, sweep};
use crate::kit::Kit;
use crate::num::{px, size};
use crate::palette::{ACCENT, BG, FG, PANEL, sheer};
use crate::pixels::{cover, decode};
use crate::shapes::{Area, oval, rounded};
use crate::soft::Plane;

/// The shade is clear through the top three tenths of the frame and nine tenths black at its foot, the same as over
/// the app's own hero card.
const SHADE_FROM: f64 = 0.3;
const SHADE_MOST: f64 = 229.0 / 255.0;

/// A canvas of the card's size filled by `photo`, or by the stand-in when there is none or it can't be read.
///
/// # Errors
/// [`Error::Size`] when the canvas has no room.
pub fn backdrop(photo: Option<&[u8]>, kit: &Kit, frame: (f64, f64)) -> Result<Canvas, Error> {
    let (wide, tall) = frame;
    let mut canvas = Canvas::new(wide, tall, BG)?;
    let whole = rounded(Area::new(0.0, 0.0, wide, tall), 0.0);
    let fitted = photo
        .and_then(decode)
        .and_then(|photo| cover(&photo, wide, tall));
    match fitted {
        Some(photo) => canvas.shade(whole.as_ref(), &picture(&photo, (0.0, 0.0))),
        None => empty_backdrop(&mut canvas, kit),
    }
    Ok(canvas)
}

/// What a title without a backdrop gets (one that isn't out yet has a poster and no more): a warm dark fall, a glow
/// off its middle for depth, and Renar's mark running off the top right corner, faint, as a texture.
fn empty_backdrop(canvas: &mut Canvas, kit: &Kit) {
    let (wide, tall) = (canvas.width(), canvas.height());
    let whole = rounded(Area::new(0.0, 0.0, wide, tall), 0.0);
    let fall = sweep(&[[46, 43, 40], [21, 19, 17]], (0.0, 0.0), (0.0, tall), 255);
    if let Some(fall) = fall {
        canvas.shade(whole.as_ref(), &fall);
    }
    let glow = oval(Area::new(
        wide * 0.35,
        -tall * 0.4,
        wide * 0.85,
        tall * 0.95,
    ));
    if let Some(mut glow) = Plane::of(glow.as_ref(), wide, tall) {
        glow.blur(110.0);
        if let Some(glow) = glow.tinted(sheer(ACCENT, 40)) {
            canvas.paste(&glow, (0, 0), 1.0);
        }
    }
    if let Some(mark) = kit.mark((wide * 0.62).round()) {
        let (mark_wide, mark_tall) = (f64::from(mark.width()), f64::from(mark.height()));
        let at = (px(wide) - px(mark_wide * 0.55), -px(mark_tall * 0.35));
        canvas.paste(&mark, at, 0.10);
    }
}

/// How dark the shade is at row `y` of a frame `tall` pixels high, 0 to 1.
pub fn shade_at(y: f64, tall: f64) -> f64 {
    let from = (tall * SHADE_FROM).round();
    let span = (tall - from).max(1.0);
    let alpha = (229.0 * ((y - from) / span).max(0.0).powf(1.4)).round();
    (alpha / 255.0).min(SHADE_MOST)
}

/// Shades the card towards its foot: the poster and the text stand on the picture itself, not on a sheet.
pub fn shade(canvas: &mut Canvas) {
    let tall = canvas.height();
    let from = size((tall * SHADE_FROM).round());
    canvas.darken_rows(from, |y| shade_at(f64::from(y), tall));
}

/// The poster in `tile`, with corners of `radius`; a dark sheet when there is none. A hairline edge keeps that sheet
/// from vanishing on a dark backdrop.
pub fn poster_tile(canvas: &mut Canvas, photo: Option<&[u8]>, tile: Area, radius: f64) {
    let shape = rounded(tile, radius);
    let fitted = photo
        .and_then(decode)
        .and_then(|photo| cover(&photo, tile.w, tile.h));
    match fitted {
        Some(photo) => canvas.shade(shape.as_ref(), &picture(&photo, (tile.x, tile.y))),
        None => canvas.fill(shape.as_ref(), PANEL),
    }
    let edge = rounded(tile.inset(0.5), radius - 0.5);
    let pen = Pen {
        width: 1.0,
        colour: sheer(FG, 40),
    };
    canvas.stroke(edge.as_ref(), pen);
}

#[cfg(test)]
mod tests {
    use super::shade_at;

    #[test]
    fn the_shade_is_clear_at_the_top_and_darkest_at_the_foot() {
        assert!(shade_at(0.0, 1200.0).abs() < 1e-9);
        assert!(shade_at(360.0, 1200.0).abs() < 1e-9);
        assert!((shade_at(1200.0, 1200.0) - 229.0 / 255.0).abs() < 1e-9);
        let (higher, lower) = (shade_at(600.0, 1200.0), shade_at(900.0, 1200.0));
        assert!(higher > 0.0 && lower > higher);
    }
}
