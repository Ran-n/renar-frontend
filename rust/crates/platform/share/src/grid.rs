/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:16.600100
+ Revised: 	2026/12/25 13:52:16.600100
*/

//! The grid of a series' grades: a column a season, a cell an episode. Here it is sized to its room; `grid_card`
//! draws it.

use crate::num::px;

/// A short series doesn't blow its few cells up to a poster's size.
pub const CELL_MAX: i32 = 96;
/// Under this a two-digit grade can't be read, so the colours carry the card alone.
pub const NUMBER_MIN_CELL: i32 = 30;

/// A rectangle on the card, in whole pixels.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Room {
    pub x: i32,
    pub y: i32,
    pub w: i32,
    pub h: i32,
}

/// Where the cells go: the left edge of the first column, the top row, the cell's side and the gap between cells, and
/// every which column has its season's number over it.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Grid {
    pub x0: i32,
    pub top: i32,
    pub cell: i32,
    pub gap: i32,
    pub label_every: i32,
}

fn gap_for(cell: i32) -> i32 {
    let eighth = (f64::from(cell) / 8.0).round_ties_even();
    px(eighth).max(2)
}

/// The cell's side and the gap for `columns` by `rows` square cells in `room` (width, height): as big as fits, never
/// over [`CELL_MAX`], the gap about an eighth of a cell and at least two pixels.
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
        let needs = |cells: i32| cells * cell + (cells - 1) * gap;
        needs(columns) > room.0 || needs(rows) > room.1
    };
    // the rounding can overshoot by a pixel or two on a tight grid
    while cell > 1 && overflows(cell) {
        cell -= 1;
    }
    (cell, gap_for(cell))
}

/// The grid sized to `room` and centred across it. `None` when there is nothing to draw.
pub fn grid_layout(room: Room, columns: i32, rows: i32) -> Option<Grid> {
    let (cell, gap) = grid_cell_size(columns, rows, (room.w, room.h));
    if cell <= 0 {
        return None;
    }
    let wide = columns * cell + (columns - 1) * gap;
    // the seasons' numbers thin out when the columns are too narrow for them
    let label_every = if cell >= NUMBER_MIN_CELL {
        1
    } else {
        let apart = f64::from(NUMBER_MIN_CELL) * 1.6 / f64::from(cell + gap);
        px(apart).max(1)
    };
    Some(Grid {
        x0: room.x + (room.w - wide).div_euclid(2),
        top: room.y,
        cell,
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
    use super::{CELL_MAX, Grid, Room, grid_cell_size, grid_layout};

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
        let room = Room {
            x: 720,
            y: 134,
            w: 1360,
            h: 836,
        };
        assert_eq!(grid_layout(room, 0, 5), None);
    }

    #[test]
    fn whatever_its_shape_the_grid_stays_inside_its_room() {
        for columns in 1..=60 {
            for rows in 1..=60 {
                let (cell, gap) = grid_cell_size(columns, rows, (1400, 800));
                assert!((1..=CELL_MAX).contains(&cell), "{columns}x{rows}");
                assert!(
                    columns * cell + (columns - 1) * gap <= 1400,
                    "{columns}x{rows}"
                );
                assert!(rows * cell + (rows - 1) * gap <= 800, "{columns}x{rows}");
            }
        }
    }

    #[test]
    fn the_grid_is_centred_and_narrow_columns_number_fewer_seasons() {
        let room = Room {
            x: 720,
            y: 134,
            w: 1360,
            h: 836,
        };
        let layout = |columns, rows| {
            let Grid {
                x0,
                top,
                cell,
                gap,
                label_every,
            } = grid_layout(room, columns, rows).expect("a grid");
            (x0, top, cell, gap, label_every)
        };
        assert_eq!(layout(3, 4), (1244, 134, 96, 12, 1));
        assert_eq!(layout(8, 24), (1262, 134, 31, 4, 1));
        assert_eq!(layout(60, 10), (741, 134, 20, 2, 2));
        assert_eq!(layout(40, 60), (1141, 134, 11, 2, 4));
    }
}
