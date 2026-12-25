/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.532085
+ Revised: 	2026/12/25 02:50:30.532085
*/

//! A show's facts in a line: how many seasons and episodes, whether it goes on, and the years it ran.

use renar_model_api::{Details, Entry};
use renar_model_i18n::{Lang, fill};

use super::media::{has_ended, show_status_label};

/// What is known of a show; what isn't is `None`.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct ShowFacts<'a> {
    /// The year it began.
    pub year: Option<i32>,
    /// How many seasons it has.
    pub seasons: Option<i32>,
    /// How many episodes in all.
    pub episodes: Option<i32>,
    /// The catalog's production status.
    pub status: Option<&'a str>,
    /// The year of its last episode so far.
    pub last_year: Option<i32>,
}

impl<'a> From<&'a Details> for ShowFacts<'a> {
    fn from(details: &'a Details) -> Self {
        Self {
            year: details.year,
            seasons: details.total_seasons,
            episodes: details.total_episodes,
            status: details.show_status.as_deref(),
            last_year: details.last_air_year,
        }
    }
}

impl<'a> From<&'a Entry> for ShowFacts<'a> {
    fn from(entry: &'a Entry) -> Self {
        Self {
            year: entry.year,
            seasons: entry.total_seasons,
            episodes: entry.total_episodes,
            status: entry.show_status.as_deref(),
            last_year: None,
        }
    }
}

/// Whether a show goes on, in words.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StatusFact {
    /// `Airing`, `Ended (2019)`…
    pub text: String,
    /// Whether it is over.
    pub ended: bool,
}

fn known(count: Option<i32>) -> Option<i32> {
    count.filter(|&count| count > 0)
}

impl ShowFacts<'_> {
    /// Whether it goes on; `None` when the catalog doesn't say.
    #[must_use]
    pub fn status_fact(self, lang: Lang) -> Option<StatusFact> {
        let status = self.status.filter(|status| !status.is_empty())?;
        let (text, ended) = (lang.tr(show_status_label(status)), has_ended(status));
        let last = known(self.last_year).filter(|_| ended);
        let text = last.map_or_else(|| text.to_owned(), |year| format!("{text} ({year})"));
        Some(StatusFact { text, ended })
    }

    /// `3 seasons · 24 episodes`.
    #[must_use]
    pub fn counts(self, lang: Lang) -> Option<String> {
        let seasons = seasons_text(known(self.seasons)?, lang);
        // the catalog can know the seasons before the episodes
        Some(match known(self.episodes) {
            Some(count) => format!("{seasons} · {}", episodes_text(count, lang)),
            None => seasons,
        })
    }

    /// The years it ran: `2013–2019`, `2013–present`, or the first alone.
    #[must_use]
    pub fn years(self, lang: Lang) -> Option<String> {
        let start = known(self.year)?;
        let Some(status) = self.status.filter(|status| !status.is_empty()) else {
            return Some(start.to_string());
        };
        if !has_ended(status) {
            let text = lang.tr("{start}–present");
            return Some(fill(text, &[("start", &start.to_string())]));
        }
        let end = known(self.last_year).filter(|&end| end != start);
        Some(end.map_or_else(|| start.to_string(), |end| format!("{start}–{end}")))
    }
}

/// `1 season`, `3 seasons`.
#[must_use]
pub fn seasons_text(count: i32, lang: Lang) -> String {
    if count == 1 {
        return lang.tr("1 season").to_owned();
    }
    fill(
        lang.tr("{seasons} seasons"),
        &[("seasons", &count.to_string())],
    )
}

/// `1 episode`, `24 episodes`.
#[must_use]
pub fn episodes_text(count: i32, lang: Lang) -> String {
    if count == 1 {
        return lang.tr("1 episode").to_owned();
    }
    fill(lang.tr("{n} episodes"), &[("n", &count.to_string())])
}

/// A season in a list to pick from: its name and how many episodes it has.
#[must_use]
pub fn season_option(name: &str, count: i32, lang: Lang) -> String {
    let text = if count == 1 {
        lang.tr("{name} · {n} ep")
    } else {
        lang.tr("{name} · {n} eps")
    };
    fill(text, &[("name", name), ("n", &count.to_string())])
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;

    use super::{ShowFacts, season_option};

    const EN: Lang = Lang::English;
    const SHOW: ShowFacts = ShowFacts {
        year: Some(2013),
        seasons: Some(3),
        episodes: Some(1),
        status: Some("Ended"),
        last_year: Some(2019),
    };

    #[test]
    fn an_ended_show_says_when() {
        let fact = SHOW.status_fact(EN).expect("a fact");
        assert_eq!((fact.text.as_str(), fact.ended), ("Ended (2019)", true));
        assert_eq!(SHOW.years(EN).as_deref(), Some("2013–2019"));
        assert_eq!(SHOW.counts(EN).as_deref(), Some("3 seasons · 1 episode"));
    }

    #[test]
    fn one_that_goes_on_has_no_end() {
        let show = ShowFacts {
            status: Some("Returning Series"),
            episodes: None,
            seasons: Some(1),
            ..SHOW
        };
        let fact = show.status_fact(EN).expect("a fact");
        assert_eq!((fact.text.as_str(), fact.ended), ("Airing", false));
        assert_eq!(show.years(EN).as_deref(), Some("2013–present"));
        assert_eq!(show.counts(EN).as_deref(), Some("1 season"));
    }

    #[test]
    fn what_isnt_known_is_left_out() {
        let nothing = ShowFacts::default();
        assert_eq!(nothing.status_fact(EN), None);
        assert_eq!((nothing.counts(EN), nothing.years(EN)), (None, None));
        let one_year = ShowFacts {
            last_year: Some(2013),
            ..SHOW
        };
        assert_eq!(one_year.years(EN).as_deref(), Some("2013"));
    }

    #[test]
    fn a_season_to_pick_counts_its_episodes() {
        assert_eq!(season_option("Season 1", 1, EN), "Season 1 · 1 ep");
        assert_eq!(season_option("Season 1", 8, EN), "Season 1 · 8 eps");
    }
}
