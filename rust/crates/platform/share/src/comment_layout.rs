/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:16.060799
+ Revised: 	2026/12/25 13:52:16.060799
*/

//! A comment's card, measured before anything is drawn: its fixed sizes, the fitted lines of its header and quote, and
//! where each block starts. The card is as tall as what it holds.

use renar_model_theme::Hex;

use crate::footer::branding_height;
use crate::marks::Badge;
use crate::measure::{Faces, Weight};
use crate::num::count;
use crate::text::{LineFit, one_line, wrap};

/// The card was designed 900 pixels wide and is drawn at this scale.
pub const SCALE: f64 = 1.6;

/// A size of the 900-wide design, in the card's pixels.
pub fn cs(design: f64) -> f64 {
    (design * SCALE).round_ties_even()
}

pub const EYEBROW_SIZE: f64 = 15.0;
pub const SUBTITLE_SIZE: f64 = 20.0;
pub const TITLE_SIZE: f64 = 30.0;
pub const META_SIZE: f64 = 18.0;
pub const AUTHOR_SIZE: f64 = 24.0;
pub const QUOTE_SIZE: f64 = 38.0;
/// The poster's tile, in the design's pixels.
pub const THUMB: (f64, f64) = (96.0, 144.0);
/// The most lines of a comment the card quotes.
const QUOTE_LINES: usize = 7;

/// What a comment's or a review's card shows: what it was written under, the words, who wrote them and how they were
/// taken.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct CommentCard {
    /// The title's name, or the episode's own under an episode.
    pub title: String,
    /// The words of the comment or the review, quoted on the card.
    pub comment_text: String,
    /// The author's name, written beside their picture.
    pub author_name: String,
    /// The colour the author chose for the ring around their picture; without one there is no ring.
    pub author_ring: Option<Hex>,
    /// The colour the author chose for their name; without one it is the card's own text colour.
    pub author_name_colour: Option<Hex>,
    /// The badge of the author's account, drawn after their name.
    pub author_badge: Option<Badge>,
    /// Whether the author has seen what they write about, and the grade they gave it. Never anybody else's.
    pub author_seen: bool,
    /// The grade the author gave it, drawn as the small pill on their row.
    pub author_rating: Option<i32>,
    /// The day it was written, in words.
    pub created_at: Option<String>,
    /// How many likes it has.
    pub likes: i32,
    /// How many dislikes it has.
    pub dislikes: i32,
    /// The eyebrow: "Film", "TV Show · Episode", "Film · Review".
    pub kind: Option<String>,
    /// Only under an episode: its series' name.
    pub show_title: Option<String>,
    /// Only under an episode: its number, "3×01", which leads the title.
    pub episode_label: Option<String>,
}

/// The card's fixed sizes, in its pixels.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Metrics {
    pub panel_w: f64,
    pub pad: f64,
    pub radius: f64,
    pub divider_gap: f64,
    pub avatar_r: f64,
    pub author_row_h: f64,
    pub quote_gap: f64,
    pub quote_mark_h: f64,
    pub quote_line_h: f64,
    pub date_gap: f64,
    pub date_line_h: f64,
    pub reactions_gap: f64,
    pub bottom_band_h: f64,
    pub brand_scale: f64,
}

impl Metrics {
    /// The sizes every comment's card has.
    pub fn fixed() -> Self {
        let brand_scale = 0.55 * SCALE;
        Self {
            panel_w: cs(900.0),
            pad: cs(48.0),
            radius: cs(32.0),
            divider_gap: cs(28.0),
            avatar_r: cs(32.0),
            author_row_h: 2.0 * cs(32.0),
            quote_gap: cs(36.0),
            quote_mark_h: cs(40.0),
            quote_line_h: cs(48.0),
            date_gap: cs(16.0),
            date_line_h: cs(30.0),
            reactions_gap: cs(32.0),
            bottom_band_h: cs(34.0).max(branding_height(brand_scale)),
            brand_scale,
        }
    }
}

/// The header: the poster's tile beside the eyebrow, the series and the title.
#[derive(Debug, Clone, PartialEq)]
pub struct Header {
    pub eyebrow: Option<String>,
    pub subtitle: Option<String>,
    pub title: Vec<String>,
    /// The header's height: the tile's, or the texts' when they are taller.
    pub h: f64,
    pub text_stack_h: f64,
    pub eyebrow_h: f64,
    pub eyebrow_gap: f64,
    pub subtitle_h: f64,
    pub subtitle_gap: f64,
    pub title_line_h: f64,
}

/// Where each block starts, top to bottom. A comment without a day has no `date_y`.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Flow {
    pub rule_y: f64,
    pub author_top: f64,
    pub quote_top: f64,
    pub date_y: Option<f64>,
    pub bottom_y: f64,
}

/// Every measure of a comment's card.
#[derive(Debug, Clone, PartialEq)]
pub struct Layout {
    pub panel_h: f64,
    pub metrics: Metrics,
    pub quote_lines: Vec<String>,
    pub header: Header,
    pub flow: Flow,
}

fn filled(text: Option<&String>) -> Option<&String> {
    text.filter(|text| !text.is_empty())
}

/// The title on at most two lines of `text_w`; under an episode its number leads it.
fn title_lines(faces: &impl Faces, card: &CommentCard, text_w: f64) -> Vec<String> {
    let shown = filled(card.episode_label.as_ref()).map_or_else(
        || card.title.clone(),
        |label| format!("{label} · {}", card.title),
    );
    let face = faces.face(Weight::ExtraBold, cs(TITLE_SIZE));
    wrap(&face, &shown, LineFit::new(text_w, 2))
}

fn header(faces: &impl Faces, card: &CommentCard, text_w: f64) -> Header {
    let face = |weight, size: f64| faces.face(weight, cs(size));
    let eyebrow = filled(card.kind.as_ref()).map(|kind| {
        one_line(
            &face(Weight::ExtraBold, EYEBROW_SIZE),
            &kind.to_uppercase(),
            text_w,
        )
    });
    let label = filled(card.episode_label.as_ref());
    let series = label.and(filled(card.show_title.as_ref()));
    let subtitle =
        series.map(|series| one_line(&face(Weight::SemiBold, SUBTITLE_SIZE), series, text_w));
    let title = title_lines(faces, card, text_w);
    let room = |shown: bool, tall: f64| if shown { cs(tall) } else { 0.0 };
    let (eyebrow_h, eyebrow_gap) = (room(eyebrow.is_some(), 22.0), room(eyebrow.is_some(), 10.0));
    let (subtitle_h, subtitle_gap) = (
        room(subtitle.is_some(), 28.0),
        room(subtitle.is_some(), 6.0),
    );
    let title_line_h = cs(38.0);
    let text_stack_h =
        eyebrow_h + eyebrow_gap + subtitle_h + subtitle_gap + count(title.len()) * title_line_h;
    Header {
        h: cs(THUMB.1).max(text_stack_h),
        eyebrow,
        subtitle,
        title,
        text_stack_h,
        eyebrow_h,
        eyebrow_gap,
        subtitle_h,
        subtitle_gap,
        title_line_h,
    }
}

/// Whether a comment says the day it was written, which gets a line of its own under the quote.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Day {
    /// It has a day to print.
    Stated,
    /// It has none, and the line is left out.
    Missing,
}

/// The blocks in the order they are drawn: the rule under the header, the author's row, the quote, the day, and the
/// band of reactions. Answers the flow and the card's height.
fn flow(header: &Header, quote_lines: usize, day: Day, m: &Metrics) -> (Flow, f64) {
    let dated = day == Day::Stated;
    let rule_y = m.pad + header.h + m.divider_gap;
    let author_top = rule_y + (m.divider_gap * 0.6).round_ties_even();
    let quote_top = author_top + m.author_row_h + m.quote_gap;
    let quote_block = m.quote_mark_h + count(quote_lines) * m.quote_line_h;
    let quote_end = quote_top + quote_block;
    let date_y = dated.then_some(quote_end + m.date_gap);
    let bottom_y = date_y.map_or(quote_end, |date_y| date_y + m.date_line_h) + m.reactions_gap;
    let date_block = if dated {
        m.date_gap + m.date_line_h
    } else {
        0.0
    };
    let blocks = header.h + m.divider_gap + m.author_row_h + m.quote_gap + quote_block + date_block;
    let panel_h = (m.pad + blocks + m.reactions_gap + m.bottom_band_h + m.pad).round_ties_even();
    let flow = Flow {
        rule_y,
        author_top,
        quote_top,
        date_y,
        bottom_y,
    };
    (flow, panel_h)
}

/// Every place and size of `card`, before it is drawn.
pub fn measure_comment(faces: &impl Faces, card: &CommentCard) -> Layout {
    let metrics = Metrics::fixed();
    let quote_face = faces.face(Weight::SemiBold, cs(QUOTE_SIZE));
    let quote_w = metrics.panel_w - 2.0 * metrics.pad;
    let quote_lines = wrap(
        &quote_face,
        &card.comment_text,
        LineFit::new(quote_w, QUOTE_LINES),
    );
    // the poster's tile, with 24 of air before the text
    let header = header(faces, card, quote_w - cs(THUMB.0) - cs(24.0));
    let day = filled(card.created_at.as_ref()).map_or(Day::Missing, |_| Day::Stated);
    let (flow, panel_h) = flow(&header, quote_lines.len(), day, &metrics);
    Layout {
        panel_h,
        metrics,
        quote_lines,
        header,
        flow,
    }
}

#[cfg(test)]
mod tests {
    use super::{CommentCard, Metrics, cs, measure_comment};
    use crate::measure::fake::EvenFaces;

    fn card() -> CommentCard {
        CommentCard {
            title: "Winter Meridian".to_owned(),
            comment_text: "Slow, cold and worth it.".to_owned(),
            author_name: "reader".to_owned(),
            kind: Some("Film".to_owned()),
            ..CommentCard::default()
        }
    }

    #[test]
    fn the_design_s_sizes_are_scaled_to_whole_pixels() {
        assert_eq!(
            (cs(900.0), cs(48.0), cs(18.0), cs(38.0), cs(82.0)),
            (1440.0, 77.0, 29.0, 61.0, 131.0)
        );
        let metrics = Metrics::fixed();
        assert_eq!(
            (metrics.author_row_h, metrics.bottom_band_h),
            (102.0, 114.0)
        );
    }

    #[test]
    fn a_short_comment_without_a_day_makes_the_shortest_card() {
        let layout = measure_comment(&EvenFaces, &card());
        assert_eq!(layout.header.eyebrow.as_deref(), Some("FILM"));
        assert_eq!(
            (layout.header.text_stack_h, layout.header.h),
            (112.0, 230.0)
        );
        let flow = layout.flow;
        assert_eq!(
            (flow.rule_y, flow.author_top, flow.quote_top),
            (352.0, 379.0, 539.0)
        );
        assert_eq!(
            (flow.date_y, flow.bottom_y, layout.panel_h),
            (None, 731.0, 895.0)
        );
    }

    #[test]
    fn the_day_gets_a_line_of_its_own_under_the_quote() {
        let dated = CommentCard {
            comment_text: "word ".repeat(10),
            created_at: Some("05 Jan 2010".to_owned()),
            ..card()
        };
        let layout = measure_comment(&EvenFaces, &dated);
        assert_eq!(layout.quote_lines.len(), 2);
        assert_eq!(
            (layout.flow.date_y, layout.flow.bottom_y),
            (Some(783.0), 882.0)
        );
        assert!((layout.panel_h - 1046.0).abs() < 1e-9);
    }

    #[test]
    fn a_long_comment_is_quoted_for_seven_lines_and_an_episode_names_its_series() {
        let episode = CommentCard {
            title: "word ".repeat(30),
            comment_text: "word ".repeat(400),
            created_at: Some("05 Jan 2010".to_owned()),
            show_title: Some("Harbour Lights".to_owned()),
            episode_label: Some("3×01".to_owned()),
            ..card()
        };
        let layout = measure_comment(&EvenFaces, &episode);
        assert_eq!(layout.quote_lines.len(), 7);
        assert!(layout.quote_lines[6].ends_with('…'));
        assert_eq!(layout.header.subtitle.as_deref(), Some("Harbour Lights"));
        assert!(layout.header.title[0].starts_with("3×01 · word"));
        assert_eq!(
            (layout.header.title.len(), layout.header.text_stack_h),
            (2, 228.0)
        );
        assert_eq!((layout.flow.date_y, layout.panel_h), (Some(1168.0), 1431.0));
    }

    #[test]
    fn a_series_is_named_only_under_an_episode() {
        let film = CommentCard {
            show_title: Some("Harbour Lights".to_owned()),
            ..card()
        };
        assert_eq!(measure_comment(&EvenFaces, &film).header.subtitle, None);
    }
}
