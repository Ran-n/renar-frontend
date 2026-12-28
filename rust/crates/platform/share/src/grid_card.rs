/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:17.849849
+ Revised: 	2026/12/28 09:31:12.454690
*/

//! The card of a whole series' grades: its name, whose grades they are and its poster down the left, and the grid over
//! the rest. The backdrop is under an even veil, not the hero's shade: the grid covers the whole frame, and every part
//! of it needs the same contrast.

use crate::canvas::{Canvas, sweep};
use crate::cover::{backdrop, poster_tile};
use crate::draw_text::{Look, write, write_tracked};
use crate::footer::{addressed_mark, branding_mark};
use crate::grid::{Grid, NUMBER_MIN_CELL, Room, cell_grade, grid_layout, grown};
use crate::kit::Kit;
use crate::measure::{Anchor, Weight};
use crate::num::px;
use crate::palette::{
    ACCENT, CARD_H, CARD_W, FG, FG_DIM, MARGIN, RAINBOW, Rgb, clearest_on, score_colour, sheer,
    solid,
};
use crate::shapes::{Area, rounded};
use crate::soft::{Shadow, drop_shadow};
use crate::text::{LineFit, wrap};
use crate::{Art, Error};

/// The poster and the names.
const SIDE_W: f64 = 520.0;
/// The seasons' numbers over the columns.
const HEADER_H: i32 = 54;
/// The episodes' numbers beside the rows.
const ROWS_W: i32 = 72;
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
    /// Whose grades the cells are: "My grades", "Renar average", "Metagrades".
    pub source_label: Option<String>,
    /// What a season's and an episode's number follow, as in S1 and E5.
    pub letters: (char, char),
    /// The short address of the series' page, in place of Renar's name under the mark.
    pub address: Option<String>,
}

/// A season's number and its episodes' grades in order; `None` for an episode without one.
pub type SeasonGrades = (i32, Vec<Option<i32>>);

/// The room the grid has on a card of the usual size: right of the side column and the episodes' numbers, under the
/// seasons', over the footer.
pub fn grid_room() -> Room {
    let x = px(MARGIN + SIDE_W + 40.0) + ROWS_W;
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

/// One cell, filling the area `cell`: the colour of its grade's band (a rainbow for a 100, grey without a
/// grade), with the grade on it when the cell is big enough to read.
fn draw_cell(canvas: &mut Canvas, kit: &Kit, cell: Area, grade: Option<i32>) {
    let shape = rounded(cell, cell.h * 0.2);
    let ground = if grade == Some(100) {
        if let Some(colours) = sweep(&RAINBOW, (cell.x, cell.y), (cell.x + cell.w, cell.y), 255) {
            canvas.shade(shape.as_ref(), &colours);
        }
        RAINBOW_GROUND
    } else {
        let colour = grade.map_or(EMPTY, score_colour);
        canvas.fill(shape.as_ref(), solid(colour));
        colour
    };
    let Some(grade) = grade.filter(|_| cell.h >= f64::from(NUMBER_MIN_CELL)) else {
        return;
    };
    let fraction = if grade == 100 { 0.36 } else { 0.44 };
    let size = (cell.h * fraction).round_ties_even().max(12.0);
    let font = kit.font(Weight::ExtraBold, size);
    let look = Look::new(font, clearest_on(ground), Anchor::MIDDLE);
    let middle = (cell.x + cell.w / 2.0, cell.y + cell.h / 2.0);
    write(canvas, middle, &grade.to_string(), &look);
}

/// A season's number over its column, or an episode's beside its row, with its anchor at `at`.
fn number(
    canvas: &mut Canvas,
    kit: &Kit,
    grid: Grid,
    (text, at, anchor): (&str, (f64, f64), Anchor),
) {
    let size = (f64::from(grid.tall) * 0.5)
        .round_ties_even()
        .clamp(14.0, 26.0);
    let font = kit.font(Weight::SemiBold, size);
    let look = Look::new(font, FG_DIM, anchor).dark_halo(2.0, 130);
    write(canvas, at, text, &look);
}

/// The numbers around the grid: every season's over its column and every episode's place beside its row.
fn numbers(
    canvas: &mut Canvas,
    kit: &Kit,
    grid: Grid,
    around: (&[SeasonGrades], i32, (char, char)),
) {
    let (seasons, rows, (season, episode)) = around;
    let every = |at: &i32| at % grid.label_every == 0;
    for ((name, _), column) in seasons.iter().zip(0..).filter(|(_, at)| every(at)) {
        let x = grid.x0 + column * (grid.wide + grid.gap);
        let at = (
            f64::from(x) + f64::from(grid.wide) / 2.0,
            f64::from(grid.top) - 14.0,
        );
        let text = format!("{season}{name}");
        number(canvas, kit, grid, (&text, at, Anchor::MIDDLE_BOTTOM));
    }
    for row in (0..rows).filter(every) {
        let y = grid.top + row * (grid.tall + grid.gap);
        let at = (
            f64::from(grid.x0 - ROWS_W / 2 - 4),
            f64::from(y) + f64::from(grid.tall) / 2.0,
        );
        let text = format!("{episode}{}", row + 1);
        number(canvas, kit, grid, (&text, at, Anchor::MIDDLE));
    }
}

/// How many columns and rows `seasons` take.
fn shape(seasons: &[SeasonGrades]) -> (i32, i32) {
    let longest = seasons.iter().map(|(_, grades)| grades.len()).max();
    let whole = |count: usize| i32::try_from(count).unwrap_or(i32::MAX);
    (whole(seasons.len()), whole(longest.unwrap_or(0)))
}

fn draw_grid(canvas: &mut Canvas, kit: &Kit, seasons: &[SeasonGrades], grid: Grid) {
    for ((_, grades), column) in seasons.iter().zip(0..) {
        let x = grid.x0 + column * (grid.wide + grid.gap);
        for (grade, row) in grades.iter().zip(0..) {
            let y = grid.top + row * (grid.tall + grid.gap);
            let place = [x, y, grid.wide, grid.tall].map(f64::from);
            let cell = Area::new(place[0], place[1], place[2], place[3]);
            draw_cell(canvas, kit, cell, cell_grade(*grade));
        }
    }
}

/// The card of a whole series' grades, as a PNG: a column a season, a cell an episode going down it, with the numbers
/// of both. A series with too many of either for the usual size gets a larger card, so that its grades stay readable.
///
/// # Errors
/// [`Error`] when the picture can't be made.
pub fn grid_card(card: &GridCard, seasons: &[SeasonGrades], art: &Art) -> Result<Vec<u8>, Error> {
    let (kit, mut card) = (Kit::load()?, card.clone());
    kit.fonts.settle([&mut card.show_title]);
    let (columns, rows) = shape(seasons);
    let usual = grid_room();
    let room = grown(usual, columns, rows);
    let wide = CARD_W + f64::from(room.w - usual.w);
    let tall = CARD_H + f64::from(room.h - usual.h);
    let mut canvas = backdrop(art.backdrop.as_deref(), &kit, (wide, tall))?;
    let whole = rounded(Area::new(0.0, 0.0, wide, tall), 0.0);
    canvas.fill(whole.as_ref(), sheer([20, 20, 20], 205));
    let text_end = side_column(&mut canvas, &kit, &card);
    paste_poster(&mut canvas, art.poster.as_deref(), text_end);
    if let Some(grid) = grid_layout(room, columns, rows) {
        numbers(&mut canvas, &kit, grid, (seasons, rows, card.letters));
        draw_grid(&mut canvas, &kit, seasons, grid);
    }
    let corner = (wide - MARGIN, tall - MARGIN);
    match &card.address {
        Some(address) => addressed_mark(&mut canvas, &kit, corner, address),
        None => branding_mark(&mut canvas, &kit, corner, 1.0),
    }
    canvas.png()
}

#[cfg(test)]
mod tests {
    use super::{grid_room, poster_height};
    use crate::grid::Room;

    #[test]
    fn the_grid_has_the_room_right_of_the_names_and_over_the_footer() {
        let room = Room {
            x: 712,
            y: 134,
            w: 1368,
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
