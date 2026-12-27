/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:18.408124
+ Revised: 	2026/12/27 06:01:47.201634
*/

//! The layout the title, episode and season cards share, the same as the hero card of the app's own Home: the
//! backdrop all over under a shade, the poster top left, the grade top right, and the eyebrow, subtitle, title and
//! facts bottom left. Here its texts are fitted and its sizes worked out; `hero_paint` draws it.

use crate::badges::Grade;
use crate::measure::{Faces, Weight};
use crate::num::count;
use crate::palette::{
    CARD_H, CARD_W, MARGIN, POSTER_GAP, POSTER_H_MAX, POSTER_H_MIN, POSTER_W_MAX, Rgb,
};
use crate::text::{LineFit, one_line, wrap};

pub const EYEBROW_SIZE: f64 = 34.0;
pub const SUBTITLE_SIZE: f64 = 46.0;
pub const TITLE_SIZE: f64 = 76.0;
pub const META_SIZE: f64 = 38.0;
pub const TITLE_LINE: f64 = 92.0;
pub const META_LINE: f64 = 48.0;
/// The room the eyebrow, the subtitle and the facts have; the footer keeps the rest.
const CONTENT_W: f64 = CARD_W - 2.0 * MARGIN - 260.0;
const TITLE_W: f64 = CARD_W - 2.0 * MARGIN - 150.0;

/// Everything a hero card says.
#[derive(Debug, Clone, PartialEq)]
pub struct HeroCard {
    /// The short word for what it is ("TV SHOW", "EPISODE"), drawn in capitals.
    pub eyebrow: Option<String>,
    /// A proper name over the title: the series of an episode or a season.
    pub subtitle: Option<String>,
    /// What follows the subtitle, and whether it means "ended" (red) or not (green).
    pub subtitle_status: Option<(String, bool)>,
    pub title: String,
    /// One fact a line, each with its colour.
    pub meta_lines: Vec<(String, Rgb)>,
    /// The grade in the corner; `None` leaves the corner empty.
    pub badge: Option<Grade>,
    pub title_max_lines: usize,
    /// The address under Renar's mark, in its name's place.
    pub address: Option<String>,
}

/// The subtitle as it fits: its name, and its status when the cut left it whole.
#[derive(Debug, Clone, PartialEq)]
pub struct Subtitle {
    pub name: String,
    pub status: Option<(String, bool)>,
}

/// The fitted texts of a hero card and where they start.
#[derive(Debug, Clone, PartialEq)]
pub struct HeroText {
    pub eyebrow: Option<String>,
    pub eyebrow_h: f64,
    pub subtitle: Option<Subtitle>,
    pub subtitle_h: f64,
    pub lines: Vec<String>,
    pub facts: Vec<(String, Rgb)>,
    /// The top of the whole stack, which ends a margin over the card's foot.
    pub text_top: f64,
}

fn filled(text: Option<&String>) -> Option<&String> {
    text.filter(|text| !text.is_empty())
}

fn fit_subtitle(faces: &impl Faces, card: &HeroCard) -> Option<Subtitle> {
    let name = filled(card.subtitle.as_ref())?;
    let face = faces.face(Weight::SemiBold, SUBTITLE_SIZE);
    let status = card.subtitle_status.as_ref();
    let suffix = status.map(|(text, _)| format!(" · {text}"));
    let whole = format!("{name}{}", suffix.as_deref().unwrap_or_default());
    let line = one_line(&face, &whole, CONTENT_W);
    let kept = suffix.and_then(|suffix| line.strip_suffix(&suffix).map(str::to_owned));
    Some(match kept {
        Some(name) => Subtitle {
            name,
            status: status.cloned(),
        },
        None => Subtitle {
            name: line,
            status: None,
        },
    })
}

/// Fits every row of `card` to its width and works out where the stack starts.
pub fn measure_hero(faces: &impl Faces, card: &HeroCard) -> HeroText {
    let eyebrow_face = faces.face(Weight::ExtraBold, EYEBROW_SIZE);
    let eyebrow = filled(card.eyebrow.as_ref())
        .map(|eyebrow| one_line(&eyebrow_face, &eyebrow.to_uppercase(), CONTENT_W));
    let eyebrow_h = eyebrow
        .as_ref()
        .map_or(0.0, |_| (EYEBROW_SIZE * 1.53).round());
    let subtitle = fit_subtitle(faces, card);
    let subtitle_h = subtitle
        .as_ref()
        .map_or(0.0, |_| (SUBTITLE_SIZE * 1.45).round());
    let title_face = faces.face(Weight::ExtraBold, TITLE_SIZE);
    let lines = wrap(
        &title_face,
        &card.title,
        LineFit::new(TITLE_W, card.title_max_lines),
    );
    let meta_face = faces.face(Weight::Regular, META_SIZE);
    let stated = card.meta_lines.iter().filter(|(text, _)| !text.is_empty());
    let fitted: Vec<_> = stated
        .map(|(text, colour)| (one_line(&meta_face, text, CONTENT_W), *colour))
        .collect();
    let stack = count(fitted.len()) * META_LINE + count(lines.len()) * TITLE_LINE;
    HeroText {
        text_top: CARD_H - MARGIN - stack - subtitle_h - eyebrow_h,
        eyebrow,
        eyebrow_h,
        subtitle,
        subtitle_h,
        lines,
        facts: fitted,
    }
}

/// The poster's width and height, two to three, from where the text starts: a card with little text gets a bigger
/// one, within bounds.
pub fn poster_size(text_top: f64) -> (f64, f64) {
    let room = text_top - MARGIN - POSTER_GAP;
    let tall = room.clamp(POSTER_H_MIN, POSTER_H_MAX);
    let wide = (tall * 2.0 / 3.0).round_ties_even().min(POSTER_W_MAX);
    (wide, (wide * 3.0 / 2.0).round_ties_even())
}

#[cfg(test)]
mod tests {
    use super::{HeroCard, measure_hero, poster_size};
    use crate::measure::fake::EvenFaces;
    use crate::palette::FG_DIM;

    fn card() -> HeroCard {
        HeroCard {
            eyebrow: Some("Film".to_owned()),
            subtitle: None,
            subtitle_status: None,
            title: "Winter Meridian".to_owned(),
            meta_lines: vec![("2021".to_owned(), FG_DIM)],
            badge: None,
            title_max_lines: 2,
            address: None,
        }
    }

    #[test]
    fn the_stack_ends_a_margin_over_the_foot_and_starts_by_what_it_holds() {
        let text = measure_hero(&EvenFaces, &card());
        assert_eq!(text.eyebrow.as_deref(), Some("FILM"));
        assert_eq!((text.eyebrow_h, text.subtitle_h), (52.0, 0.0));
        assert_eq!(text.lines, ["Winter Meridian"]);
        assert!((text.text_top - (1200.0 - 80.0 - 48.0 - 92.0 - 52.0)).abs() < 1e-9);
    }

    #[test]
    fn a_long_title_takes_two_lines_and_ends_in_an_ellipsis() {
        let long = HeroCard {
            title: "word ".repeat(80),
            ..card()
        };
        let text = measure_hero(&EvenFaces, &long);
        assert_eq!(text.lines.len(), 2);
        assert!(text.lines[1].ends_with('…'));
        assert!((text.text_top - (1200.0 - 80.0 - 48.0 - 184.0 - 52.0)).abs() < 1e-9);
    }

    #[test]
    fn the_status_follows_the_series_name_while_both_fit() {
        let episode = HeroCard {
            subtitle: Some("Harbour Lights".to_owned()),
            subtitle_status: Some(("Ended (2019)".to_owned(), true)),
            ..card()
        };
        let text = measure_hero(&EvenFaces, &episode);
        let subtitle = text.subtitle.expect("a subtitle");
        assert_eq!(subtitle.name, "Harbour Lights");
        assert_eq!(subtitle.status, Some(("Ended (2019)".to_owned(), true)));
        assert!((text.subtitle_h - 67.0).abs() < 1e-9);
    }

    #[test]
    fn a_name_too_long_for_its_status_is_cut_and_loses_it() {
        let episode = HeroCard {
            subtitle: Some("Harbour ".repeat(20)),
            subtitle_status: Some(("Airing".to_owned(), false)),
            ..card()
        };
        let subtitle = measure_hero(&EvenFaces, &episode)
            .subtitle
            .expect("a subtitle");
        assert!(subtitle.name.ends_with('…'));
        assert_eq!(subtitle.status, None);
    }

    #[test]
    fn empty_rows_take_no_room() {
        let bare = HeroCard {
            eyebrow: Some(String::new()),
            meta_lines: vec![(String::new(), FG_DIM)],
            ..card()
        };
        let text = measure_hero(&EvenFaces, &bare);
        assert_eq!((text.eyebrow, text.facts.len()), (None, 0));
        assert!((text.text_top - (1200.0 - 80.0 - 92.0)).abs() < 1e-9);
    }

    #[test]
    fn the_poster_grows_with_the_room_over_the_text_within_bounds() {
        assert_eq!(poster_size(928.0), (547.0, 820.0));
        assert_eq!(poster_size(673.0), (379.0, 568.0));
        assert_eq!(poster_size(300.0), (333.0, 500.0));
    }
}
