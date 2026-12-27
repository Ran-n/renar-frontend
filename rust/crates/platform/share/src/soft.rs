/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:27.323216
+ Revised: 	2026/12/27 19:46:51.934194
*/

//! Soft marks: the shadow under a poster or a sheet, and the glow of a card without a backdrop. A shape's cover is
//! blurred as a plane of its own, then given its colour.

use tiny_skia::{FillRule, IntSize, Mask, Path, Pixmap, Transform};

use crate::num::{byte, px, size};
use crate::palette::{Colour, sheer};
use crate::shapes::{Area, rounded};

/// A soft shadow: how far it spreads, and how dark it is at its darkest.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Shadow {
    pub blur: f64,
    pub alpha: u8,
}

impl Shadow {
    pub const DEFAULT: Self = Self {
        blur: 28.0,
        alpha: 130,
    };
}

/// How much of each pixel a shape covers, 0 to 255, row after row.
pub struct Plane {
    data: Vec<u8>,
    wide: usize,
    tall: usize,
}

impl Plane {
    /// The cover of `path` on `wide` by `tall` pixels.
    pub fn of(path: Option<&Path>, wide: f64, tall: f64) -> Option<Self> {
        let mut mask = Mask::new(size(wide), size(tall))?;
        if let Some(path) = path {
            mask.fill_path(path, FillRule::Winding, true, Transform::identity());
        }
        Some(Self {
            data: mask.data().to_vec(),
            wide: usize::try_from(mask.width()).ok()?,
            tall: usize::try_from(mask.height()).ok()?,
        })
    }

    /// Blurs it, as a bell of `sigma` pixels would: three passes of an even window come close, at a fraction of
    /// the work.
    pub fn blur(&mut self, sigma: f64) {
        let window = (4.0 * sigma * sigma + 1.0).sqrt();
        let reach = usize::try_from(size((window - 1.0) / 2.0))
            .unwrap_or(1)
            .clamp(1, 2_000);
        let mut kept = Vec::new();
        for _ in 0..3 {
            for row in self.data.chunks_exact_mut(self.wide) {
                smear(row, &mut kept, reach);
            }
            self.smear_columns(&mut kept, reach);
        }
    }

    /// As [`smear`] down every column, all of them at once: a column of its own at a time would jump through the
    /// whole plane for each value.
    fn smear_columns(&mut self, kept: &mut Vec<u8>, reach: usize) {
        kept.clear();
        kept.extend_from_slice(&self.data);
        let (wide, Some(last)) = (self.wide, self.tall.checked_sub(1)) else {
            return;
        };
        let row = |place: usize| &kept[place.min(last) * wide..][..wide];
        let mean = Mean::of(reach);
        let mut sums: Vec<u32> = row(0)
            .iter()
            .map(|first| u32::from(*first) * mean.reach)
            .collect();
        for place in 0..=reach {
            for (sum, value) in sums.iter_mut().zip(row(place)) {
                *sum += u32::from(*value);
            }
        }
        for (at, line) in self.data.chunks_exact_mut(wide).enumerate() {
            let (comes, goes) = (row(at + reach + 1), row(at.saturating_sub(reach)));
            let sides = comes.iter().zip(goes);
            for ((value, sum), (comes, goes)) in line.iter_mut().zip(&mut sums).zip(sides) {
                *value = mean.of_sum(*sum);
                *sum = *sum + u32::from(*comes) - u32::from(*goes);
            }
        }
    }

    /// The plane in `colour`, as solid at its most as the colour is.
    pub fn tinted(&self, colour: Colour) -> Option<Pixmap> {
        let most = f64::from(colour.alpha) / 255.0;
        let inks: Vec<[u8; 4]> = (0..=u8::MAX)
            .map(|cover| {
                let alpha = f64::from(cover) * most;
                let channel = |value: u8| byte(f64::from(value) * alpha / 255.0);
                let [r, g, b] = colour.rgb.map(channel);
                [r, g, b, byte(alpha)]
            })
            .collect();
        let mut pixels = Vec::with_capacity(self.data.len() * 4);
        for &cover in &self.data {
            pixels.extend_from_slice(&inks[usize::from(cover)]);
        }
        let wide = u32::try_from(self.wide).ok()?;
        let tall = u32::try_from(self.tall).ok()?;
        Pixmap::from_vec(pixels, IntSize::from_wh(wide, tall)?)
    }
}

/// The rounded mean of a window that goes up to `reach` to each side.
struct Mean {
    reach: u32,
    window: u32,
    /// 2^32 parts of one part of the window: multiplying by it gives what dividing by the window would, for the sum of
    /// any window of less than 4,096 values.
    part: u64,
}

impl Mean {
    fn of(reach: usize) -> Self {
        let reach = u32::try_from(reach).unwrap_or(u32::MAX).min(2_000);
        let window = 2 * reach + 1;
        Self {
            reach,
            window,
            part: (1_u64 << 32).div_ceil(u64::from(window)),
        }
    }

    fn of_sum(&self, sum: u32) -> u8 {
        let mean = (u64::from(sum + self.window / 2) * self.part) >> 32;
        u8::try_from(mean).unwrap_or(u8::MAX)
    }
}

/// Replaces each value of `line` by the mean of those up to `reach` away. Past an end that end's own value goes on,
/// so a glow cut by the card's edge stays as bright there.
fn smear(line: &mut [u8], kept: &mut Vec<u8>, reach: usize) {
    kept.clear();
    kept.extend_from_slice(line);
    let Some(last) = kept.len().checked_sub(1) else {
        return;
    };
    let at_place = |place: usize| u32::from(kept[place.min(last)]);
    let mean = Mean::of(reach);
    let mut sum = at_place(0) * mean.reach + (0..=reach).map(at_place).sum::<u32>();
    for (at, value) in line.iter_mut().enumerate() {
        *value = mean.of_sum(sum);
        sum += at_place(at + reach + 1);
        sum -= at_place(at.saturating_sub(reach));
    }
}

/// The shadow of a `wide` by `tall` shape with corners of `radius`, and the room left around the shape for the blur
/// not to be cut. It goes under the shape, that room up and to the left of it, and a little lower.
pub fn drop_shadow(wide: f64, tall: f64, radius: f64, shadow: Shadow) -> Option<(Pixmap, i32)> {
    let pad = shadow.blur * 2.0;
    let shape = rounded(Area::new(pad, pad, wide, tall), radius);
    let mut plane = Plane::of(shape.as_ref(), wide + 2.0 * pad, tall + 2.0 * pad)?;
    plane.blur(shadow.blur);
    Some((plane.tinted(sheer([0, 0, 0], shadow.alpha))?, px(pad)))
}

#[cfg(test)]
mod tests {
    use super::{Mean, Plane, Shadow, drop_shadow, smear};

    #[test]
    fn a_mean_is_what_dividing_gives() {
        for reach in [1, 2, 37, 109, 2_000] {
            let window = u32::try_from(2 * reach + 1).expect("few");
            let mean = Mean::of(reach);
            for sum in (0..=255 * window).step_by(7) {
                let divided = (sum + window / 2) / window;
                assert_eq!(u32::from(mean.of_sum(sum)), divided, "{sum} of {window}");
            }
        }
    }

    #[test]
    fn columns_are_smeared_as_rows_are() {
        let data = vec![9, 0, 200, 7, 90, 3, 255, 1, 40, 60];
        let mut plane = Plane {
            data: data.clone(),
            wide: 2,
            tall: 5,
        };
        plane.smear_columns(&mut Vec::new(), 2);
        for x in 0..2 {
            let column = |of: &[u8]| -> Vec<u8> { of.iter().skip(x).step_by(2).copied().collect() };
            let mut line = column(&data);
            smear(&mut line, &mut Vec::new(), 2);
            assert_eq!(column(&plane.data), line);
        }
    }

    #[test]
    fn a_smear_spreads_a_value_evenly_and_keeps_its_sum() {
        let mut line = [0, 0, 0, 90, 0, 0, 0];
        smear(&mut line, &mut Vec::new(), 1);
        assert_eq!(line, [0, 0, 30, 30, 30, 0, 0]);
    }

    #[test]
    fn a_smear_at_the_end_goes_on_with_the_end_s_value() {
        let mut line = [90, 0, 0];
        smear(&mut line, &mut Vec::new(), 1);
        assert_eq!(line, [60, 30, 0]);
        let mut even = [90, 90, 90];
        smear(&mut even, &mut Vec::new(), 5);
        assert_eq!(even, [90, 90, 90]);
    }

    #[test]
    fn a_shadow_leaves_room_for_its_blur_on_every_side() {
        let (shadow, pad) = drop_shadow(100.0, 50.0, 10.0, Shadow::DEFAULT).expect("a shadow");
        assert_eq!(pad, 56);
        assert_eq!((shadow.width(), shadow.height()), (212, 162));
        let middle = shadow.pixel(106, 81).expect("its middle");
        let corner = shadow.pixel(0, 0).expect("its corner");
        assert!(middle.alpha() > 60 && corner.alpha() < 4);
    }
}
