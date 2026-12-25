/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:27.555487
+ Revised: 	2026/12/25 13:52:27.555487
*/

//! Fitting text: breaking it into lines by the real width of its letters, cutting what doesn't fit, and the width of
//! a line whose letters are spaced out.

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

/// Puts as many words on each line as fit. Answers the lines and how many words went into them.
fn wrap_words(face: &impl Measure, words: &[&str], fit: LineFit) -> (Vec<String>, usize) {
    let mut lines = Vec::new();
    let mut current = String::new();
    let mut used = 0;
    while used < words.len() && lines.len() < fit.max_lines {
        let candidate = format!("{current} {}", words[used]);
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

/// `text` on at most `fit.max_lines` lines, none wider than `fit.max_width`. What is left over is cut, and the last
/// line then ends in "…". A text without a word comes back as it is.
pub fn wrap(face: &impl Measure, text: &str, fit: LineFit) -> Vec<String> {
    let words: Vec<&str> = text.split_whitespace().collect();
    if words.is_empty() {
        return vec![text.to_owned()];
    }
    let (lines, used) = wrap_words(face, &words, fit);
    let kept = lines.into_iter().take(fit.max_lines);
    let mut fitted: Vec<String> = kept
        .map(|line| shorten(face, line, fit.max_width))
        .collect();
    if used < words.len()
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
    use super::{LineFit, one_line, tracked_width, wrap};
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
    fn a_cut_word_with_more_after_it_gets_the_ellipsis_inside_the_width() {
        assert_eq!(
            one_line(&FACE, "Supercalifragilistic expialidocious", 30.0),
            "Supe…"
        );
    }

    #[test]
    fn spaced_letters_add_the_space_between_them_only() {
        assert!(tracked_width(&FACE, "", 3.0).abs() < 1e-9);
        assert!((tracked_width(&FACE, "A", 3.0) - 6.0).abs() < 1e-9);
        assert!((tracked_width(&FACE, "RENAR", 3.0) - 42.0).abs() < 1e-9);
    }
}
