/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:27.078243
+ Revised: 	2026/12/25 13:52:27.078243
*/

//! The outlines the cards are made of.

use tiny_skia::{Path, PathBuilder, Rect};

use crate::num::f;

/// A rectangle on a card, in pixels.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Area {
    pub x: f64,
    pub y: f64,
    pub w: f64,
    pub h: f64,
}

impl Area {
    pub const fn new(x: f64, y: f64, w: f64, h: f64) -> Self {
        Self { x, y, w, h }
    }

    /// This area with `by` pixels taken off every side.
    pub fn inset(self, by: f64) -> Self {
        Self::new(
            self.x + by,
            self.y + by,
            self.w - 2.0 * by,
            self.h - 2.0 * by,
        )
    }
}

/// How far a corner's curve is pulled towards the corner, for a quarter of a circle.
const TOWARDS_CORNER: f32 = 0.447_715_25;

/// `area` with corners of `radius`; a radius over half a side makes a capsule. `None` for an area without a size.
pub fn rounded(area: Area, radius: f64) -> Option<Path> {
    let (left, top, wide, tall) = (f(area.x), f(area.y), f(area.w), f(area.h));
    let radius = f(radius).min(wide / 2.0).min(tall / 2.0);
    if radius <= 0.0 {
        return Some(PathBuilder::from_rect(Rect::from_xywh(
            left, top, wide, tall,
        )?));
    }
    let pull = radius * TOWARDS_CORNER;
    let (right, bottom) = (left + wide, top + tall);
    let mut path = PathBuilder::new();
    path.move_to(left + radius, top);
    path.line_to(right - radius, top);
    path.cubic_to(right - pull, top, right, top + pull, right, top + radius);
    path.line_to(right, bottom - radius);
    path.cubic_to(
        right,
        bottom - pull,
        right - pull,
        bottom,
        right - radius,
        bottom,
    );
    path.line_to(left + radius, bottom);
    path.cubic_to(
        left + pull,
        bottom,
        left,
        bottom - pull,
        left,
        bottom - radius,
    );
    path.line_to(left, top + radius);
    path.cubic_to(left, top + pull, left + pull, top, left + radius, top);
    path.close();
    path.finish()
}

/// A circle.
pub fn circle(cx: f64, cy: f64, radius: f64) -> Option<Path> {
    PathBuilder::from_circle(f(cx), f(cy), f(radius))
}

/// The oval that fills `area`.
pub fn oval(area: Area) -> Option<Path> {
    let rect = Rect::from_xywh(f(area.x), f(area.y), f(area.w), f(area.h))?;
    PathBuilder::from_oval(rect)
}

/// Whether an outline's last point is joined back to its first.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Ends {
    /// Left apart: a line.
    Open,
    /// Joined: a shape.
    Closed,
}

/// Straight lines through `points`, in order; [`Ends::Closed`] joins the last to the first.
fn through(points: &[(f64, f64)], ends: Ends) -> Option<Path> {
    let (&(x, y), rest) = points.split_first()?;
    let mut path = PathBuilder::new();
    path.move_to(f(x), f(y));
    for &(x, y) in rest {
        path.line_to(f(x), f(y));
    }
    if ends == Ends::Closed {
        path.close();
    }
    path.finish()
}

/// The shape with its corners at `points`.
pub fn polygon(points: &[(f64, f64)]) -> Option<Path> {
    through(points, Ends::Closed)
}

/// The line through `points`.
pub fn line(points: &[(f64, f64)]) -> Option<Path> {
    through(points, Ends::Open)
}
