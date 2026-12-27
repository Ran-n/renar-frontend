/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:16.600100
+ Revised: 	2026/12/27 05:49:30.356828
*/

//! The grid of a series' grades: a column a season, a cell an episode. Here it is sized to its room; `grid_card`
//! draws it.

use crate::num::px;

/// A short series doesn't blow its few cells up to a poster's size.
pub const CELL_MAX: i32 = 96;
/// Under this a two-digit grade can't be read, so the colours carry the card alone.
pub const NUMBER_MIN_CELL: i32 = 30;
/// The smallest a cell gets before the card grows instead: its grade is still easy to read.
const CELL_LEAST: i32 = 40;
/// The widest and the tallest the grid makes a card, which bounds the memory it takes. Past it (more than 84 seasons,
/// or a season of more than 164 episodes) the cells shrink.
const GROWN_MOST: (i32, i32) = (3800, 7400);

/// A rectangle on the card, in whole pixels.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Room {
    pub x: i32,
    pub y: i32,
    pub w: i32,
    pub h: i32,
}

/// Where the cells go: the left edge of the first column, the top row, a cell's width and height and the gap between
/// cells, and every which column and row has its number beside it.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Grid {
    pub x0: i32,
    pub top: i32,
    pub wide: i32,
    pub tall: i32,
    pub gap: i32,
    pub label_every: i32,
}

fn gap_for(cell: i32) -> i32 {
    let eighth = (f64::from(cell) / 8.0).round_ties_even();
    px(eighth).max(2)
}

/// The side and the gap for `columns` by `rows` square cells in `room` (width, height): as big as fits, never over
/// [`CELL_MAX`], the gap about an eighth of a cell and at least two pixels.
pub fn grid_cell_size(columns: i32, rows: i32, room: (i32, i32)) -> (i32, i32) {
    if columns <= 0 || rows <= 0 {
        return (0, 0);
    }
    let pitch = |room: i32, cells: i32| {
        let (room, cells) = (f64::from(room), f64::from(cells));
        (room + room / (9.0 * cells)) / cells
    };
    // a cell and its gap; the gap is a ninth of them, which keeps it an eighth of the cell
    let pitch = pitch(room.0, columns).min(pitch(room.1, rows));
    let mut cell = px((pitch * 8.0 / 9.0).floor()).min(CELL_MAX);
    let overflows = |cell: i32| {
        let gap = gap_for(cell);
        length(columns, cell, gap) > room.0 || length(rows, cell, gap) > room.1
    };
    // the estimate can be a pixel or two off on a tight grid, either way
    while cell > 1 && overflows(cell) {
        cell -= 1;
    }
    while cell < CELL_MAX && !overflows(cell + 1) {
        cell += 1;
    }
    (cell, gap_for(cell))
}

/// How long `cells` cells of `cell` pixels are with their gaps.
const fn length(cells: i32, cell: i32, gap: i32) -> i32 {
    cells * cell + (cells - 1) * gap
}

/// `room` with as much more width and height as `columns` by `rows` cells need to stay readable.
pub fn grown(room: Room, columns: i32, rows: i32) -> Room {
    let needs = |cells: i32| length(cells.clamp(1, 1000), CELL_LEAST, gap_for(CELL_LEAST));
    Room {
        w: room.w.max(needs(columns).min(GROWN_MOST.0)),
        h: room.h.max(needs(rows).min(GROWN_MOST.1)),
        ..room
    }
}

/// The grid sized to `room` and centred across it. A long season makes the cells low; they are then up to twice as wide,
/// as far as the room goes. `None` when there is nothing to draw.
pub fn grid_layout(room: Room, columns: i32, rows: i32) -> Option<Grid> {
    let (cell, gap) = grid_cell_size(columns, rows, (room.w, room.h));
    if cell <= 0 {
        return None;
    }
    let widest = (room.w + gap) / columns - gap;
    let wide = widest.min(cell * 2).min(CELL_MAX).max(cell);
    // the numbers thin out when the cells are too small for them
    let label_every = if cell >= NUMBER_MIN_CELL {
        1
    } else {
        let apart = f64::from(NUMBER_MIN_CELL) * 1.6 / f64::from(cell + gap);
        px(apart).max(1)
    };
    Some(Grid {
        x0: room.x + (room.w - length(columns, wide, gap)).div_euclid(2),
        top: room.y,
        wide,
        tall: cell,
        gap,
        label_every,
    })
}

/// The grade a cell shows: whole, and kept between 0 and 100.
pub fn cell_grade(grade: Option<i32>) -> Option<i32> {
    grade.map(|grade| grade.clamp(0, 100))
}

#[cfg(test)]
mod tests {
    use super::{CELL_LEAST, CELL_MAX, Grid, Room, grid_cell_size, grid_layout, grown};

    const ROOM: Room = Room {
        x: 720,
        y: 134,
        w: 1360,
        h: 836,
    };

    #[test]
    fn a_small_series_is_capped() {
        assert_eq!(grid_cell_size(3, 4, (1400, 800)), (CELL_MAX, 12));
    }

    #[test]
    fn a_tall_series_is_limited_by_its_rows() {
        assert_eq!(grid_cell_size(3, 8, (1400, 800)), (90, 11));
        assert_eq!(grid_cell_size(8, 24, (1400, 800)), (29, 4));
        assert_eq!(grid_cell_size(40, 60, (1400, 800)), (11, 2));
    }

    #[test]
    fn nothing_to_draw_has_no_size() {
        assert_eq!(grid_cell_size(0, 0, (1400, 800)), (0, 0));
        assert_eq!(grid_layout(ROOM, 0, 5), None);
    }

    #[test]
    fn whatever_its_shape_the_grid_stays_inside_its_room() {
        for columns in 1..=60 {
            for rows in 1..=60 {
                let grid = grid_layout(ROOM, columns, rows).expect("a grid");
                let what = format!("{columns}x{rows}: {grid:?}");
                assert!((1..=CELL_MAX).contains(&grid.tall), "{what}");
                assert!((grid.tall..=CELL_MAX).contains(&grid.wide), "{what}");
                let across = columns * grid.wide + (columns - 1) * grid.gap;
                assert!(across <= ROOM.w && grid.x0 >= ROOM.x, "{what}");
                assert!(rows * grid.tall + (rows - 1) * grid.gap <= ROOM.h, "{what}");
            }
        }
    }

    #[test]
    fn the_grid_is_centred_and_small_cells_have_fewer_numbers() {
        let layout = |columns, rows| {
            let grid = grid_layout(ROOM, columns, rows).expect("a grid");
            let Grid {
                x0,
                top,
                wide,
                tall,
                gap,
                label_every,
            } = grid;
            assert_eq!(top, ROOM.y);
            (x0, wide, tall, gap, label_every)
        };
        assert_eq!(layout(3, 4), (1244, 96, 96, 12, 1));
        assert_eq!(layout(8, 24), (1138, 62, 31, 4, 1));
        assert_eq!(layout(60, 10), (741, 20, 20, 2, 2));
        assert_eq!(layout(40, 60), (921, 22, 11, 2, 4));
    }

    #[test]
    fn a_long_series_gets_more_room_and_keeps_its_cells_readable() {
        assert_eq!(grown(ROOM, 5, 13), ROOM);
        for (columns, rows) in [(1, 100), (30, 100), (30, 1), (60, 24)] {
            let room = grown(ROOM, columns, rows);
            assert_eq!((room.x, room.y), (ROOM.x, ROOM.y));
            let grid = grid_layout(room, columns, rows).expect("a grid");
            assert!(grid.tall >= CELL_LEAST, "{columns}x{rows}: {grid:?}");
        }
        let endless = grown(ROOM, 5000, 5000);
        assert_eq!((endless.w, endless.h), (3800, 7400));
    }
}
