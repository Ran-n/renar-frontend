/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.730995
+ Revised: 	2026/12/28 05:36:14.790943
*/

//! What a title on the shelf says about itself: where the reader is in it, and its status.

use renar_model_api::{Entry, Kind};
use renar_model_i18n::{Lang, fill};

/// How a season and an episode are written together.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum EpisodeStyle {
    /// `1×09`.
    #[default]
    Cross,
    /// `S01E09` in every language.
    Literal,
    /// `S01E09` with the language's own letters.
    Standard,
    /// `Season 1 · Episode 9`.
    Verbose,
}

impl EpisodeStyle {
    /// The style the server calls `name`; the usual one for a name this version doesn't know.
    pub fn named(name: &str) -> Self {
        match name {
            "literal" => Self::Literal,
            "standard" => Self::Standard,
            "verbose" => Self::Verbose,
            _ => Self::Cross,
        }
    }

    fn write(self, season: i32, episode: i32, lang: Lang) -> String {
        match self {
            Self::Cross => format!("{season}\u{d7}{episode:02}"),
            Self::Literal => format!("S{season:02}E{episode:02}"),
            Self::Standard => {
                let letter = match lang {
                    Lang::English | Lang::Esperanto => 'S',
                    Lang::Galician | Lang::Portuguese | Lang::Brazilian | Lang::Spanish => 'T',
                };
                format!("{letter}{season:02}E{episode:02}")
            }
            Self::Verbose => {
                let numbered = |text, n: i32| fill(lang.tr(text), &[("n", &n.to_string())]);
                let (season, episode) = (
                    numbered("Season {n}", season),
                    numbered("Episode {n}", episode),
                );
                format!("{season} \u{b7} {episode}")
            }
        }
    }
}

/// The small line over a title's name: the episode or the page the reader is at, else the status.
pub fn place(entry: &Entry, style: EpisodeStyle, lang: Lang) -> String {
    let place = match entry.media_type {
        Kind::Film | Kind::Unknown => None,
        Kind::TvShow => entry
            .current_season
            .zip(entry.current_episode)
            .map(|(season, episode)| style.write(season, episode, lang)),
        Kind::Book => page(entry, lang),
    };
    place.unwrap_or_else(|| lang.tr(entry.status.label_of(entry.media_type)).to_owned())
}

fn page(entry: &Entry, lang: Lang) -> Option<String> {
    let read = Some(entry.pages_read).filter(|read| *read != 0)?;
    let read = read.to_string();
    Some(match pages(entry) {
        Some(total) => fill(
            lang.tr("p. {n}/{total}"),
            &[("n", &read), ("total", &total.to_string())],
        ),
        None => fill(lang.tr("Page {n}"), &[("n", &read)]),
    })
}

fn pages(entry: &Entry) -> Option<i32> {
    entry.pages_total.filter(|total| *total > 0)
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Entry, Kind};
    use renar_model_i18n::Lang;

    use super::{EpisodeStyle, place};
    use crate::rows::samples::entry;

    fn book(pages_read: i32, pages_total: Option<i32>) -> Entry {
        Entry {
            media_type: Kind::Book,
            pages_read,
            pages_total,
            ..entry(1)
        }
    }

    fn said(entry: &Entry) -> String {
        place(entry, EpisodeStyle::Cross, Lang::English)
    }

    #[test]
    fn a_series_says_its_episode_in_the_reader_s_style() {
        let show = Entry {
            current_season: Some(1),
            current_episode: Some(9),
            ..entry(1)
        };
        let written = |name, lang| place(&show, EpisodeStyle::named(name), lang);
        assert_eq!(written("cross", Lang::English), "1\u{d7}09");
        assert_eq!(written("literal", Lang::Galician), "S01E09");
        assert_eq!(written("standard", Lang::Galician), "T01E09");
        assert_eq!(written("standard", Lang::Esperanto), "S01E09");
        assert_eq!(
            written("verbose", Lang::English),
            "Season 1 \u{b7} Episode 9"
        );
        assert_eq!(written("new", Lang::English), "1\u{d7}09");
        assert_eq!(said(&entry(1)), "In progress");
    }

    #[test]
    fn a_book_says_its_page_and_speaks_of_reading() {
        assert_eq!(said(&book(50, Some(500))), "p. 50/500");
        assert_eq!(said(&book(50, None)), "Page 50");
        assert_eq!(said(&book(0, Some(500))), "Reading");
    }
}
