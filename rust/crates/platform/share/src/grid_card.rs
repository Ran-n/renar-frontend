/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:17.849849
+ Revised: 	2026/12/25 13:52:17.849849
*/

//! The card of a whole series' grades: its name, whose grades they are and its poster down the left, and the grid over
//! the rest. The backdrop is under an even veil, not the hero's shade: the grid covers the whole frame, and every part
//! of it needs the same contrast.

use crate::canvas::{Canvas, sweep};
use crate::cover::{backdrop, poster_tile};
use crate::draw_text::{Look, write, write_tracked};
use crate::footer::branding_mark;
use crate::grid::{Grid, NUMBER_MIN_CELL, Room, cell_grade, grid_layout};
use crate::kit::Kit;
use crate::measure::{Anchor, Weight};
use crate::num::px;
use crate::palette::{
    ACCENT, CARD_H, CARD_W, FG, FG_DIM, MARGIN, RAINBOW, Rgb, score_colour, sheer, solid, text_on,
};
use crate::shapes::{Area, rounded};
use crate::soft::{Shadow, drop_shadow};
use crate::text::{LineFit, wrap};
use crate::{Art, Error};

/// The poster and the names.
const SIDE_W: f64 = 520.0;
/// The seasons' numbers over the columns.
const HEADER_H: i32 = 54;
/// An episode without a grade: a cell like the others, only colourless. Never left out, so the grid keeps its shape
/// and a gap reads as "no grade", not "no episode".
const EMPTY: Rgb = [88, 82, 76];
/// The light middle of the rainbow: dark digits read on all of it.
const RAINBOW_GROUND: Rgb = [255, 235, 59];

/// What the card says. The grades themselves go to [`grid_card`].
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct GridCard {
    /// The series' name, the big text of the side column.
    pub show_title: String,
    /// The eyebrow, "TV Show · Episode grades".
    pub kind: Option<String>,
    /// Whose grades the cells are: "My grades", "Renar average", "TMDB average".
    pub source_label: Option<String>,
}

/// A season's number and its episodes' grades in order; `None` for an episode without one.
pub type SeasonGrades = (i32, Vec<Option<i32>>);

/// The room the grid has: right of the side column, under the seasons' numbers, over the footer.
pub fn grid_room() -> Room {
    let x = px(MARGIN + SIDE_W + 60.0);
    let y = px(MARGIN) + HEADER_H;
    Room {
        x,
        y,
        w: px(CARD_W - MARGIN) - x,
        h: px(CARD_H - MARGIN) - 150 - y,
    }
}

/// How tall the poster is under a side column that ends at `text_end`; `None` when less than 240 pixels are left.
pub fn poster_height(text_end: f64) -> Option<f64> {
    let tall = (CARD_H - MARGIN - (text_end + 40.0)).min(600.0);
    (tall >= 240.0).then_some(tall)
}

/// The eyebrow, the series' name and whose grades they are, down the left. Answers where the last line ends.
fn side_column(canvas: &mut Canvas, kit: &Kit, card: &GridCard) -> f64 {
    let mut y = MARGIN;
    if let Some(kind) = card.kind.as_ref().filter(|kind| !kind.is_empty()) {
        let font = kit.font(Weight::ExtraBold, 34.0);
        let lines = wrap(&font, &kind.to_uppercase(), LineFit::new(SIDE_W, 2));
        let look = Look::new(font, ACCENT, Anchor::LEFT_MIDDLE).dark_halo(2.0, 170);
        for line in lines {
            write_tracked(canvas, (MARGIN, y + 26.0), &line, (&look, 3.0));
            y += 52.0;
        }
        y += 14.0; // clear of the name's tall letters
    }
    let font = kit.font(Weight::ExtraBold, 64.0);
    let lines = wrap(&font, &card.show_title, LineFit::new(SIDE_W, 3));
    let look = Look::new(font, FG, Anchor::LEFT_TOP).dark_halo(3.0, 150);
    for line in lines {
        write(canvas, (MARGIN, y), &line, &look);
        y += 78.0;
    }
    if let Some(source) = card.source_label.as_ref().filter(|label| !label.is_empty()) {
        let font = kit.font(Weight::Regular, 38.0);
        let lines = wrap(&font, source, LineFit::new(SIDE_W, 2));
        let look = Look::new(font, FG_DIM, Anchor::LEFT_TOP).dark_halo(2.0, 130);
        for line in lines {
            write(canvas, (MARGIN, y + 8.0), &line, &look);
            y += 50.0;
        }
    }
    y
}

/// The poster bottom left, under the side column, when there is room for one.
fn paste_poster(canvas: &mut Canvas, poster: Option<&[u8]>, text_end: f64) {
    let Some(tall) = poster_height(text_end) else {
        return;
    };
    let wide = (tall * 2.0 / 3.0).round_ties_even();
    let top = CARD_H - MARGIN - tall;
    if let Some((shadow, pad)) = drop_shadow(wide, tall, 28.0, Shadow::DEFAULT) {
        canvas.paste(&shadow, (px(MARGIN) - pad, px(top) - pad + 10), 1.0);
    }
    poster_tile(canvas, poster, Area::new(MARGIN, top, wide, tall), 28.0);
}

/// One cell: the colour of its grade's band (a rainbow for a 100, grey without a grade), with the grade on it when
/// the cell is big enough to read.
fn draw_cell(canvas: &mut Canvas, kit: &Kit, place: (i32, i32, i32), grade: Option<i32>) {
    let (x, y, side) = (f64::from(place.0), f64::from(place.1), f64::from(place.2));
    let shape = rounded(Area::new(x, y, side, side), side * 0.2);
    let ground = if grade == Some(100) {
        if let Some(colours) = sweep(&RAINBOW, (x, y), (x + side, y), 255) {
            canvas.shade(shape.as_ref(), &colours);
        }
        RAINBOW_GROUND
    } else {
        let colour = grade.map_or(EMPTY, score_colour);
        canvas.fill(shape.as_ref(), solid(colour));
        colour
    };
    let Some(grade) = grade.filter(|_| place.2 >= NUMBER_MIN_CELL) else {
        return;
    };
    let fraction = if grade == 100 { 0.36 } else { 0.44 };
    let font = kit.font(
        Weight::ExtraBold,
        (side * fraction).round_ties_even().max(12.0),
    );
    let look = Look::new(font, text_on(ground), Anchor::MIDDLE);
    write(
        canvas,
        (x + side / 2.0, y + side / 2.0),
        &grade.to_string(),
        &look,
    );
}

/// A season's number over its column.
fn season_label(canvas: &mut Canvas, kit: &Kit, grid: Grid, column: (i32, i32)) {
    let (x, number) = column;
    let size = (f64::from(grid.cell) * 0.5)
        .round_ties_even()
        .clamp(14.0, 34.0);
    let font = kit.font(Weight::SemiBold, size);
    let look = Look::new(font, FG_DIM, Anchor::MIDDLE_BOTTOM).dark_halo(2.0, 130);
    let at = (
        f64::from(x) + f64::from(grid.cell) / 2.0,
        f64::from(grid.top) - 14.0,
    );
    write(canvas, at, &number.to_string(), &look);
}

fn draw_grid(canvas: &mut Canvas, kit: &Kit, seasons: &[SeasonGrades], room: Room) {
    let columns = i32::try_from(seasons.len()).unwrap_or(i32::MAX);
    let longest = seasons.iter().map(|(_, grades)| grades.len()).max();
    let rows = i32::try_from(longest.unwrap_or(0)).unwrap_or(i32::MAX);
    let Some(grid) = grid_layout(room, columns, rows) else {
        return;
    };
    let pitch = grid.cell + grid.gap;
    for ((number, grades), column) in seasons.iter().zip(0..) {
        let x = grid.x0 + column * pitch;
        if column % grid.label_every == 0 {
            season_label(canvas, kit, grid, (x, *number));
        }
        for (grade, row) in grades.iter().zip(0..) {
            let place = (x, grid.top + row * pitch, grid.cell);
            draw_cell(canvas, kit, place, cell_grade(*grade));
        }
    }
}

/// The card of a whole series' grades, as a PNG: a column a season, a cell an episode going down it. On a very long
/// series the cells get small, and under [`NUMBER_MIN_CELL`] pixels their colours carry the card alone.
///
/// # Errors
/// [`Error`] when the picture can't be made.
pub fn grid_card(card: &GridCard, seasons: &[SeasonGrades], art: &Art) -> Result<Vec<u8>, Error> {
    let kit = Kit::load()?;
    let mut canvas = backdrop(art.backdrop.as_deref(), &kit, (CARD_W, CARD_H))?;
    let whole = rounded(Area::new(0.0, 0.0, CARD_W, CARD_H), 0.0);
    canvas.fill(whole.as_ref(), sheer([20, 20, 20], 205));
    let text_end = side_column(&mut canvas, &kit, card);
    paste_poster(&mut canvas, art.poster.as_deref(), text_end);
    draw_grid(&mut canvas, &kit, seasons, grid_room());
    branding_mark(&mut canvas, &kit, (CARD_W - MARGIN, CARD_H - MARGIN), 1.0);
    canvas.png()
}

#[cfg(test)]
mod tests {
    use super::{grid_room, poster_height};
    use crate::grid::Room;

    #[test]
    fn the_grid_has_the_room_right_of_the_names_and_over_the_footer() {
        let room = Room {
            x: 660,
            y: 134,
            w: 1420,
            h: 836,
        };
        assert_eq!(grid_room(), room);
    }

    #[test]
    fn the_poster_takes_what_the_names_leave_or_stays_out() {
        assert_eq!(poster_height(300.0), Some(600.0));
        assert_eq!(poster_height(700.0), Some(380.0));
        assert_eq!(poster_height(850.0), None);
    }
}
