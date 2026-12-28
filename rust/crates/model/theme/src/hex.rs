/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:19:06.446922
+ Revised: 	2026/12/28 07:30:12.569396
*/

//! Colours as `#rrggbb`, and the contrast rules (WCAG) that keep text readable on them.

use std::fmt;
use std::str::FromStr;

/// The contrast every text must have.
const READABLE: f64 = 4.5;
/// The luminance where black and white text read equally well.
const EVEN: f64 = 0.179;
const STEPS: u32 = 255;

/// A colour.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Hex(pub [u8; 3]);

/// The text isn't a `#rgb` or `#rrggbb` colour.
#[derive(Debug, Clone, PartialEq, Eq, thiserror::Error)]
#[error("not a hex colour: {0}")]
pub struct NotHex(String);

impl FromStr for Hex {
    type Err = NotHex;

    fn from_str(text: &str) -> Result<Self, NotHex> {
        let wrong = || NotHex(text.to_owned());
        let digits = text.strip_prefix('#').unwrap_or(text);
        let digits: Vec<u8> = digits
            .chars()
            .map(|digit| {
                digit
                    .to_digit(16)
                    .and_then(|value| u8::try_from(value).ok())
            })
            .collect::<Option<_>>()
            .ok_or_else(wrong)?;
        match digits[..] {
            [r, g, b] => Ok(Self([r * 17, g * 17, b * 17])),
            [r, r2, g, g2, b, b2] => Ok(Self([r * 16 + r2, g * 16 + g2, b * 16 + b2])),
            _ => Err(wrong()),
        }
    }
}

impl fmt::Display for Hex {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let [r, g, b] = self.0;
        write!(f, "#{r:02x}{g:02x}{b:02x}")
    }
}

impl Hex {
    const BLACK: Self = Self([0; 3]);
    const WHITE: Self = Self([255; 3]);

    /// The colour of `text` only when it is exactly `#rrggbb`, the one form a theme is saved and shared with.
    #[must_use]
    pub fn whole(text: &str) -> Option<Self> {
        let is_whole = text.len() == 7 && text.starts_with('#');
        is_whole.then(|| text.parse().ok()).flatten()
    }

    /// The colour of `hue`, in degrees, as the theme builder offers it.
    #[must_use]
    pub fn of_hue(hue: f64) -> Self {
        Self::from_hls(hue.rem_euclid(360.0) / 360.0, 0.55, 0.6)
    }

    /// The English name of the colour it is closest to, a text to translate.
    #[must_use]
    pub fn name(self) -> &'static str {
        let (hue, lightness, saturation) = self.to_hls();
        if lightness < 0.1 {
            return "Black";
        }
        if lightness > 0.95 {
            return "White";
        }
        if saturation < 0.1 {
            return "Gray";
        }
        match hue * 360.0 {
            ..14.0 => "Red",
            ..40.0 if lightness < 0.4 => "Brown",
            ..40.0 => "Orange",
            ..68.0 => "Yellow",
            ..165.0 => "Green",
            ..195.0 => "Turquoise",
            ..255.0 => "Blue",
            ..292.0 => "Purple",
            ..345.0 => "Pink",
            _ => "Red",
        }
    }

    /// Whether it can vanish into a surface (a grey, or nearly black or white), so it is drawn with a glow behind it.
    #[must_use]
    pub fn needs_halo(self) -> bool {
        let (_, lightness, saturation) = self.to_hls();
        saturation < 0.15 || !(0.15..=0.9).contains(&lightness)
    }

    /// 0 (black) to 1 (white).
    fn luminance(self) -> f64 {
        let [r, g, b] = self.0.map(|channel| {
            let c = f64::from(channel) / 255.0;
            if c <= 0.03928 {
                c / 12.92
            } else {
                ((c + 0.055) / 1.055).powf(2.4)
            }
        });
        0.2126 * r + 0.7152 * g + 0.0722 * b
    }

    /// The contrast between two colours, 1 to 21.
    #[must_use]
    pub fn contrast(self, other: Self) -> f64 {
        let (a, b) = (self.luminance(), other.luminance());
        (a.max(b) + 0.05) / (a.min(b) + 0.05)
    }

    /// Black or white, whichever reads better on this colour: never below 4.5 to 1.
    #[must_use]
    pub fn text_on(self) -> Self {
        if self.contrast(Self::BLACK) > self.contrast(Self::WHITE) {
            Self::BLACK
        } else {
            Self::WHITE
        }
    }

    /// This colour moved towards black or white by `amount`, 0 to 1.
    pub(crate) fn towards(self, pole: Pole, amount: f64) -> Self {
        let end = match pole {
            Pole::Black => Self::BLACK,
            Pole::White => Self::WHITE,
        };
        self.mixed_with(end, amount)
    }

    /// This colour under a layer of `other` that is as opaque as `share`, 0 to 1.
    #[must_use]
    pub fn mixed_with(self, other: Self, share: f64) -> Self {
        let [from, to] = [self, other].map(|colour| colour.0.map(f64::from));
        Self([0, 1, 2].map(|at| byte(from[at] + (to[at] - from[at]) * share)))
    }

    /// This colour as text on `background`: its lightness moved, its hue kept, until it reads; unchanged if it does.
    #[must_use]
    pub fn readable_on(self, background: Self) -> Self {
        if self.contrast(background) >= READABLE {
            return self;
        }
        let (hue, lightness, saturation) = self.to_hls();
        let target = if background.luminance() < EVEN {
            1.0
        } else {
            0.0
        };
        (1..=STEPS)
            .map(|step| {
                let moved = lightness + (target - lightness) * f64::from(step) / f64::from(STEPS);
                Self::from_hls(hue, moved, saturation)
            })
            .find(|candidate| candidate.contrast(background) >= READABLE)
            .unwrap_or_else(|| Self::from_hls(hue, target, saturation))
    }

    fn to_hls(self) -> (f64, f64, f64) {
        let [r, g, b] = self.0.map(|channel| f64::from(channel) / 255.0);
        let (max, min) = (r.max(g).max(b), r.min(g).min(b));
        let (sum, range) = (max + min, max - min);
        let lightness = sum / 2.0;
        if range == 0.0 {
            return (0.0, lightness, 0.0);
        }
        let saturation = range
            / if lightness <= 0.5 {
                sum
            } else {
                2.0 - max - min
            };
        let [red, green, blue] = [r, g, b].map(|channel| (max - channel) / range);
        let sixths = if r >= max {
            blue - green
        } else if g >= max {
            2.0 + red - blue
        } else {
            4.0 + green - red
        };
        ((sixths / 6.0).rem_euclid(1.0), lightness, saturation)
    }

    fn from_hls(hue: f64, lightness: f64, saturation: f64) -> Self {
        let high = if lightness <= 0.5 {
            lightness * (1.0 + saturation)
        } else {
            lightness + saturation - lightness * saturation
        };
        let low = 2.0 * lightness - high;
        let channel = |hue: f64| {
            let hue = hue.rem_euclid(1.0);
            let value = if hue < 1.0 / 6.0 {
                low + (high - low) * hue * 6.0
            } else if hue < 0.5 {
                high
            } else if hue < 2.0 / 3.0 {
                low + (high - low) * (2.0 / 3.0 - hue) * 6.0
            } else {
                low
            };
            byte(value * 255.0)
        };
        Self([
            channel(hue + 1.0 / 3.0),
            channel(hue),
            channel(hue - 1.0 / 3.0),
        ])
    }
}

/// An end of the lightness scale.
#[derive(Clone, Copy)]
pub(crate) enum Pole {
    Black,
    White,
}

/// `value` as a channel, a half going to the even number as in Python.
#[expect(
    clippy::cast_possible_truncation,
    clippy::cast_sign_loss,
    reason = "clamped to a byte first"
)]
fn byte(value: f64) -> u8 {
    value.round_ties_even().clamp(0.0, 255.0) as u8
}

#[cfg(test)]
mod tests {
    use super::Hex;

    #[test]
    fn a_colour_is_read_long_or_short_and_nothing_else_is() {
        assert_eq!("#fff".parse(), Ok(Hex([255; 3])));
        assert_eq!("0a141E".parse(), Ok(Hex([10, 20, 30])));
        for wrong in ["", "#ffff", "#ffeeddcc", "red", "#ggg", "#é"] {
            assert!(wrong.parse::<Hex>().is_err(), "{wrong}");
        }
    }

    #[test]
    fn only_the_long_form_is_whole() {
        assert_eq!(Hex::whole("#0a141E"), Some(Hex([10, 20, 30])));
        for wrong in [
            "#fff",
            "0a141e",
            "#0a141eff",
            "red",
            "",
            "#0a14g1",
            "#é1234",
        ] {
            assert_eq!(Hex::whole(wrong), None, "{wrong}");
        }
    }

    #[test]
    fn greys_and_the_ends_of_every_hue_need_a_halo() {
        for colour in ["#ffffff", "#000000", "#808080", "#1a0000"] {
            assert!(
                colour.parse::<Hex>().expect("a colour").needs_halo(),
                "{colour}"
            );
        }
        assert!(!Hex([250, 80, 70]).needs_halo());
    }

    #[test]
    fn a_colour_is_called_what_a_person_would() {
        let called = [
            ("#f44336", "Red"),
            ("#ff9800", "Orange"),
            ("#795548", "Brown"),
            ("#fbc02d", "Yellow"),
            ("#4caf50", "Green"),
            ("#00bcd4", "Turquoise"),
            ("#2196f3", "Blue"),
            ("#673ab7", "Purple"),
            ("#e91e63", "Pink"),
            ("#808080", "Gray"),
            ("#000000", "Black"),
            ("#ffffff", "White"),
        ];
        for (colour, name) in called {
            assert_eq!(colour.parse::<Hex>().expect("a colour").name(), name);
        }
    }

    #[test]
    fn a_hue_becomes_the_colour_the_builder_offers() {
        assert_eq!(Hex::of_hue(0.0).to_string(), "#d14747");
        assert_eq!(Hex::of_hue(360.0), Hex::of_hue(0.0));
    }

    #[test]
    fn every_grey_becomes_readable_on_black_and_on_white() {
        for grey in 0..=255 {
            for background in [Hex::BLACK, Hex::WHITE] {
                let text = Hex([grey; 3]).readable_on(background);
                assert!(text.contrast(background) >= 4.5, "{grey} on {background}");
            }
        }
    }
}
