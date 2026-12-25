/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:08.707365
+ Revised: 	2026/12/25 02:17:08.707365
*/

//! A QR code as one shape to draw.

use std::fmt::Write;

use qrcodegen::{QrCode, QrCodeEcc};

/// The empty squares around the code, which scanners need to find it.
const EDGE: i32 = 2;

/// A QR code's dark squares.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Qr {
    /// Squares on each side, the edge included.
    pub side: i32,
    /// The outline of the dark ones, as an SVG path.
    pub path: String,
}

impl Qr {
    /// The code of `text`, or `None` when it is too long for one.
    pub fn of(text: &str) -> Option<Self> {
        let code = QrCode::encode_text(text, QrCodeEcc::Medium).ok()?;
        let mut path = String::new();
        for y in 0..code.size() {
            row(&code, y, &mut path);
        }
        Some(Self {
            side: code.size() + 2 * EDGE,
            path,
        })
    }
}

/// Adds the row `y` to `path`, neighbours as one bar: separate squares would show hairlines between them.
fn row(code: &QrCode, y: i32, path: &mut String) {
    let mut x = 0;
    while x < code.size() {
        let end = (x..code.size())
            .find(|x| !code.get_module(*x, y))
            .unwrap_or(code.size());
        if end > x {
            let (left, top, length) = (x + EDGE, y + EDGE, end - x);
            write!(path, "M{left} {top}h{length}v1h-{length}z").expect("a string takes any text");
        }
        x = end + 1;
    }
}

#[cfg(test)]
mod tests {
    use super::Qr;

    #[test]
    fn a_code_starts_with_its_corner_mark_inside_the_edge() {
        let qr = Qr::of("otpauth://totp/Renar:reader?secret=ABCD").expect("a short text");
        assert!(qr.path.starts_with("M2 2h7v1h-7z"), "{}", qr.path);
        // 17 squares and four for each version, plus the edge
        assert_eq!((qr.side - 4 - 17) % 4, 0);
    }

    #[test]
    fn a_text_too_long_for_a_code_has_none() {
        assert_eq!(Qr::of(&"x".repeat(5000)), None);
    }
}
