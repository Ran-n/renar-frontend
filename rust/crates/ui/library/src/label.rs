/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.730995
+ Revised: 	2026/12/28 06:59:47.133603
*/

//! What a title on the shelf says about itself: where the reader is in it, and its status.

use renar_model_api::{Entry, Kind};
use renar_model_i18n::Lang;
use renar_ui_home::episode_label::EpisodeStyle;
use renar_ui_home::wording::books::short_page_line;

/// The small line over a title's name: the episode or the page the reader is at, else the status.
pub fn place(entry: &Entry, style: EpisodeStyle, lang: Lang) -> String {
    let place = match entry.media_type {
        Kind::Film | Kind::Unknown => None,
        Kind::TvShow => entry
            .current_season
            .zip(entry.current_episode)
            .map(|(season, episode)| style.write(season, episode, lang)),
        Kind::Book => short_page_line(entry, lang),
    };
    place.unwrap_or_else(|| lang.tr(entry.status.label_of(entry.media_type)).to_owned())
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
        let written = |style| place(&show, style, Lang::English);
        assert_eq!(written(EpisodeStyle::Cross), "1\u{d7}09");
        assert_eq!(written(EpisodeStyle::Literal), "S01E09");
        assert_eq!(said(&entry(1)), "In progress");
    }

    #[test]
    fn a_book_says_its_page_and_speaks_of_reading() {
        assert_eq!(said(&book(50, Some(500))), "p. 50/500");
        assert_eq!(said(&book(50, None)), "Page 50");
        assert_eq!(said(&book(0, Some(500))), "Reading");
    }
}
