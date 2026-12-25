/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:23.457446
+ Revised: 	2026/12/25 13:52:23.457446
*/

//! Numbers between the layout's kind (`f64`, as the sizes were worked out) and the kinds the drawing takes.

/// To the nearest whole pixel; a half goes to the even one, as the sizes were first worked out.
#[expect(
    clippy::cast_possible_truncation,
    reason = "a card is a few thousand pixels"
)]
pub fn px(value: f64) -> i32 {
    value.round_ties_even() as i32
}

/// A size in pixels; nothing below zero.
#[expect(
    clippy::cast_possible_truncation,
    clippy::cast_sign_loss,
    reason = "a card is a few thousand pixels, and the value is not negative"
)]
pub fn size(value: f64) -> u32 {
    value.round_ties_even().max(0.0) as u32
}

/// A colour's channel, 0 to 255.
#[expect(
    clippy::cast_possible_truncation,
    clippy::cast_sign_loss,
    reason = "kept between 0 and 255"
)]
pub fn byte(value: f64) -> u8 {
    value.round().clamp(0.0, 255.0) as u8
}

/// For the drawing, which works in single precision.
#[expect(clippy::cast_possible_truncation, reason = "a pixel needs no more")]
pub fn f(value: f64) -> f32 {
    value as f32
}

/// How many, as a number to work with.
pub fn count(many: usize) -> f64 {
    u32::try_from(many).map_or(f64::from(u32::MAX), f64::from)
}

#[cfg(test)]
mod tests {
    use super::{byte, px, size};

    #[test]
    fn a_half_goes_to_the_even_pixel() {
        assert_eq!((px(0.5), px(1.5), px(2.5), px(-0.5)), (0, 2, 2, 0));
    }

    #[test]
    fn sizes_and_channels_stay_in_range() {
        assert_eq!((size(-3.0), size(2.4)), (0, 2));
        assert_eq!((byte(-1.0), byte(300.0), byte(127.6)), (0, 255, 128));
    }
}
