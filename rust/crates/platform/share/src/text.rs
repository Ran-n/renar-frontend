/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:27.555487
+ Revised: 	2026/12/28 12:03:41.259300
*/

//! Fitting text: breaking it into lines by the real width of its letters, cutting what doesn't fit, and the width of
//! a line whose letters are spaced out.

use crate::letters::may_break;
use crate::measure::Measure;
use crate::num::count;

/// How a text must fit: lines of at most `max_width` pixels, and at most `max_lines` of them.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct LineFit {
    pub max_width: f64,
    pub max_lines: usize,
}

impl LineFit {
    pub const fn new(max_width: f64, max_lines: usize) -> Self {
        Self {
            max_width,
            max_lines,
        }
    }
}

/// A stretch of a text that stays on one line, and whether a space parts it from the one before.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Piece<'a> {
    text: &'a str,
    is_spaced: bool,
}

/// The words of `text`; those of Chinese and Japanese, which are written without spaces, break between letters too.
fn pieces(text: &str) -> Vec<Piece<'_>> {
    let mut pieces = Vec::new();
    for word in text.split_whitespace() {
        let (mut start, mut before) = (0, None);
        let mut push = |start, end| {
            pieces.push(Piece {
                text: &word[start..end],
                is_spaced: start == 0,
            });
        };
        for (at, letter) in word.char_indices() {
            if before.is_some_and(|before| may_break(before, letter)) {
                push(start, at);
                start = at;
            }
            before = Some(letter);
        }
        push(start, word.len());
    }
    pieces
}

/// Puts as many pieces on each line as fit. Answers the lines and how many pieces went into them.
fn wrap_pieces(face: &impl Measure, pieces: &[Piece<'_>], fit: LineFit) -> (Vec<String>, usize) {
    let mut lines = Vec::new();
    let mut current = String::new();
    let mut used = 0;
    while used < pieces.len() && lines.len() < fit.max_lines {
        let Piece { text, is_spaced } = pieces[used];
        let space = if is_spaced { " " } else { "" };
        let candidate = format!("{current}{space}{text}");
        let candidate = candidate.trim();
        if current.is_empty() || face.width(candidate) <= fit.max_width {
            candidate.clone_into(&mut current);
            used += 1;
        } else {
            lines.push(std::mem::take(&mut current));
        }
    }
    if !current.is_empty() {
        lines.push(current);
    }
    (lines, used)
}

/// `text` without its last letters, until it is no wider than `max_width`. One letter always stays.
fn shorten(face: &impl Measure, mut text: String, max_width: f64) -> String {
    while face.width(&text) > max_width && text.chars().count() > 1 {
        text.pop();
    }
    text
}

/// `text` cut back until it fits with "…" after it.
fn shorten_with_ellipsis(face: &impl Measure, mut text: String, max_width: f64) -> String {
    while face.width(&format!("{text}…")) > max_width && text.chars().count() > 1 {
        text.pop();
    }
    text + "…"
}

/// `text` as it is when it fits, else cut with "…" after it: a name that lost its end without a sign would be another.
pub fn cut(face: &impl Measure, text: &str, max_width: f64) -> String {
    if face.width(text) <= max_width {
        text.to_owned()
    } else {
        shorten_with_ellipsis(face, text.to_owned(), max_width)
    }
}

/// `text` on at most `fit.max_lines` lines, none wider than `fit.max_width`. What is left over is cut, and the last
/// line then ends in "…". A text without a word comes back as it is.
pub fn wrap(face: &impl Measure, text: &str, fit: LineFit) -> Vec<String> {
    let pieces = pieces(text);
    if pieces.is_empty() {
        return vec![text.to_owned()];
    }
    let (lines, used) = wrap_pieces(face, &pieces, fit);
    let kept = lines.into_iter().take(fit.max_lines);
    let mut fitted: Vec<String> = kept
        .map(|line| shorten(face, line, fit.max_width))
        .collect();
    if used < pieces.len()
        && let Some(last) = fitted.pop()
    {
        fitted.push(shorten_with_ellipsis(face, last, fit.max_width));
    }
    fitted
}

/// The one line `text` is cut to.
pub fn one_line(face: &impl Measure, text: &str, max_width: f64) -> String {
    let mut lines = wrap(face, text, LineFit::new(max_width, 1));
    if lines.is_empty() {
        String::new()
    } else {
        lines.swap_remove(0)
    }
}

/// The width of `text` with `tracking` pixels between its letters.
pub fn tracked_width(face: &impl Measure, text: &str, tracking: f64) -> f64 {
    let letters = text.chars().count();
    if letters == 0 {
        return 0.0;
    }
    let mut letter = [0; 4];
    let widths = text
        .chars()
        .map(|each| face.width(each.encode_utf8(&mut letter)));
    widths.sum::<f64>() + tracking * (count(letters) - 1.0)
}

#[cfg(test)]
mod tests {
    use super::{LineFit, cut, one_line, tracked_width, wrap};
    use crate::measure::fake::Even;

    /// Every letter is 6 pixels wide.
    const FACE: Even = Even(10.0);

    #[test]
    fn a_text_without_a_word_comes_back_as_it_is() {
        assert_eq!(wrap(&FACE, "", LineFit::new(300.0, 3)), [""]);
        assert_eq!(wrap(&FACE, "   ", LineFit::new(300.0, 3)), ["   "]);
    }

    #[test]
    fn words_that_fit_share_a_line() {
        assert_eq!(wrap(&FACE, "Hello", LineFit::new(300.0, 3)), ["Hello"]);
        let fit = LineFit::new(66.0, 3);
        assert_eq!(wrap(&FACE, "Hello  World", fit), ["Hello World"]);
    }

    #[test]
    fn a_line_breaks_before_the_word_that_doesn_t_fit() {
        let lines = wrap(&FACE, "The quick brown fox jumps", LineFit::new(60.0, 3));
        assert_eq!(lines, ["The quick", "brown fox", "jumps"]);
    }

    #[test]
    fn what_is_left_over_ends_the_last_line_with_an_ellipsis() {
        let lines = wrap(&FACE, "The quick brown fox jumps", LineFit::new(60.0, 2));
        assert_eq!(lines, ["The quick", "brown fox…"]);
        let narrow = wrap(&FACE, "The quick brown fox jumps", LineFit::new(54.0, 2));
        assert_eq!(narrow, ["The quick", "brown fo…"]);
    }

    #[test]
    fn a_word_wider_than_the_line_is_cut_to_it() {
        let lines = wrap(&FACE, "Supercalifragilistic", LineFit::new(30.0, 1));
        assert_eq!(lines, ["Super"]);
        assert_eq!(one_line(&FACE, "Supercalifragilistic", 3.0), "S");
    }

    #[test]
    fn a_name_that_is_cut_says_so() {
        assert_eq!(cut(&FACE, "Supercali", 54.0), "Supercali");
        assert_eq!(cut(&FACE, "Supercali", 53.0), "Superca…");
    }

    #[test]
    fn a_cut_word_with_more_after_it_gets_the_ellipsis_inside_the_width() {
        assert_eq!(
            one_line(&FACE, "Supercalifragilistic expialidocious", 30.0),
            "Supe…"
        );
    }

    #[test]
    fn a_text_without_spaces_breaks_between_its_letters_and_ends_in_an_ellipsis() {
        let title = "千と千尋の神隠し"; // eight letters of 6 pixels
        assert_eq!(
            wrap(&FACE, title, LineFit::new(30.0, 2)),
            ["千と千尋の", "神隠し"]
        );
        assert_eq!(wrap(&FACE, title, LineFit::new(24.0, 1)), ["千と千…"]);
        assert_eq!(one_line(&FACE, "第2話 春", 300.0), "第2話 春");
    }

    #[test]
    fn a_line_never_starts_with_what_closes_the_one_before() {
        let fit = LineFit::new(24.0, 3);
        assert_eq!(wrap(&FACE, "君の名は。", fit), ["君の名", "は。"]);
        assert_eq!(wrap(&FACE, "あの「夏」へ", fit), ["あの", "「夏」へ"]);
        assert_eq!(wrap(&FACE, "Re:ゼロから", fit), ["Re:ゼ", "ロから"]);
    }

    #[test]
    fn spaced_letters_add_the_space_between_them_only() {
        assert!(tracked_width(&FACE, "", 3.0).abs() < 1e-9);
        assert!((tracked_width(&FACE, "A", 3.0) - 6.0).abs() < 1e-9);
        assert!((tracked_width(&FACE, "RENAR", 3.0) - 42.0).abs() < 1e-9);
    }
}
