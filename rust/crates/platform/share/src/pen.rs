/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:31:06.139306
+ Revised: 	2026/12/28 09:31:06.139306
*/

//! From a letter's outline, in its font's units, to a path on the card.

use tiny_skia::PathBuilder;
use ttf_parser::OutlineBuilder;

/// Copies a letter's outline to where it is drawn; a font's own y grows upwards.
pub struct Pen<'a> {
    pub path: &'a mut PathBuilder,
    pub x: f32,
    pub y: f32,
    /// Pixels to a unit of the font.
    pub scale: f32,
}

impl Pen<'_> {
    fn place(&self, x: f32, y: f32) -> (f32, f32) {
        (self.x + x * self.scale, self.y - y * self.scale)
    }
}

impl OutlineBuilder for Pen<'_> {
    fn move_to(&mut self, x: f32, y: f32) {
        let (x, y) = self.place(x, y);
        self.path.move_to(x, y);
    }

    fn line_to(&mut self, x: f32, y: f32) {
        let (x, y) = self.place(x, y);
        self.path.line_to(x, y);
    }

    fn quad_to(&mut self, x1: f32, y1: f32, x: f32, y: f32) {
        let ((x1, y1), (x, y)) = (self.place(x1, y1), self.place(x, y));
        self.path.quad_to(x1, y1, x, y);
    }

    fn curve_to(&mut self, x1: f32, y1: f32, x2: f32, y2: f32, x: f32, y: f32) {
        let ((x1, y1), (x2, y2)) = (self.place(x1, y1), self.place(x2, y2));
        let (x, y) = self.place(x, y);
        self.path.cubic_to(x1, y1, x2, y2, x, y);
    }

    fn close(&mut self) {
        self.path.close();
    }
}
