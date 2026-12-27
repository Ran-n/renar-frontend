/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 05:31:36.205578
+ Revised: 	2026/12/27 05:31:36.205578
*/

//! The band of a grade, which gives it its colour wherever it is a coloured number. `renar-share` has the same bands for
//! the pictures it draws, with the colours themselves.

/// The name of `grade`'s band: two steps for the bad half, one for each ten above it, and 99 and 100 apart. The
/// stylesheets turn it into a colour; `grade-<band>` in the shared one is the solid fill with a text that reads on it.
#[must_use]
pub const fn grade_band(grade: i32) -> &'static str {
    match grade {
        ..=24 => "garnet",
        25..=49 => "red",
        50..=59 => "orange",
        60..=69 => "yellow",
        70..=79 => "green",
        80..=89 => "blue",
        90..=98 => "purple",
        99 => "tyrian",
        _ => "rainbow",
    }
}

#[cfg(test)]
mod tests {
    use super::grade_band;

    #[test]
    fn each_band_ends_where_the_next_begins() {
        let ends = [24, 25, 49, 50, 59, 60, 69, 70, 79, 80, 89, 90, 98, 99, 100].map(grade_band);
        let colours = [
            "garnet", "red", "red", "orange", "orange", "yellow", "yellow", "green", "green",
            "blue", "blue", "purple", "purple", "tyrian", "rainbow",
        ];
        assert_eq!(ends, colours);
    }
}
