/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:30.641263
+ Revised: 	2026/12/25 13:52:30.641263
*/

//! What a card says of a series, a season or an episode, in the reader's language, and which grade it carries. The same
//! words as the title's page, so a card never says something else than the screen it was shared from.

use std::collections::BTreeMap;

use jiff::civil::Date;
use renar_model_i18n::{Lang, fill};
use renar_share::{EpisodeAir, Grade, SeasonAir, SeasonGrades, Source};

/// The catalog's words for a series that will have no new episodes.
const ENDED: [&str; 2] = ["Ended", "Canceled"];
/// Each is a text to translate.
const MONTHS: [&str; 12] = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

/// "05 Jan 2010" for the catalog's "2010-01-05"; a day that can't be read stays as it is.
#[must_use]
pub fn day_text(day: &str, lang: Lang) -> String {
    let Ok(date) = day.parse::<Date>() else {
        return day.to_owned();
    };
    let month = usize::try_from(date.month() - 1).unwrap_or_default();
    let (number, year) = (format!("{:02}", date.day()), date.year().to_string());
    let values = [
        ("day", number.as_str()),
        ("month", lang.tr(MONTHS[month])),
        ("year", year.as_str()),
    ];
    fill(lang.tr("{day} {month} {year}"), &values)
}

/// Whether a series goes on, in words ("Airing", "Ended (2019)"), and whether it has ended. `None` for a film and
/// for a series the catalog says nothing of. A word of the catalog's that isn't known is shown as it is.
#[must_use]
pub fn show_status(
    state: Option<&str>,
    last_year: Option<i32>,
    lang: Lang,
) -> Option<(String, bool)> {
    let state = state.filter(|state| !state.is_empty())?;
    let ended = ENDED.contains(&state);
    let text = match state {
        "Returning Series" => lang.tr("Airing"),
        "Ended" => lang.tr("Ended"),
        "Canceled" => lang.tr("Canceled"),
        "In Production" | "Planned" | "Pilot" => lang.tr("In production"),
        other => lang.tr(other),
    };
    let year = last_year.filter(|&year| ended && year != 0);
    let text = year.map_or_else(|| text.to_owned(), |year| format!("{text} ({year})"));
    Some((text, ended))
}

/// "8 episodes".
#[must_use]
pub fn episodes_text(count: i32, lang: Lang) -> String {
    if count == 1 {
        lang.tr("1 episode").to_owned()
    } else {
        fill(lang.tr("{n} episodes"), &[("n", &count.to_string())])
    }
}

fn seasons_text(count: i32, lang: Lang) -> String {
    if count == 1 {
        lang.tr("1 season").to_owned()
    } else {
        fill(
            lang.tr("{seasons} seasons"),
            &[("seasons", &count.to_string())],
        )
    }
}

/// The facts under a title's name: "3 seasons · 24 episodes", then its status. The second answer is whether the series
/// has ended, and `None` when no status was added: the card colours its last fact only then.
#[must_use]
pub fn show_facts(
    counts: (Option<i32>, Option<i32>),
    status: Option<(String, bool)>,
    lang: Lang,
) -> (Vec<String>, Option<bool>) {
    let mut facts = Vec::new();
    if let Some(seasons) = counts.0.filter(|&seasons| seasons != 0) {
        let mut parts = vec![seasons_text(seasons, lang)];
        // the catalog now and then knows the seasons before the episodes
        if let Some(episodes) = counts.1.filter(|&episodes| episodes != 0) {
            parts.push(episodes_text(episodes, lang));
        }
        facts.push(parts.join(" · "));
    }
    let ended = status.as_ref().map(|(_, ended)| *ended);
    facts.extend(status.map(|(text, _)| text));
    (facts, ended)
}

/// A season's own run, by its episodes' days: "05 Jan 2010 – 19 Mar 2010" (one day when only one is known), where it
/// stands in words, and which of the three it is. Not the series' status: every episode of a season can be out while
/// the series goes on. `None` when no episode has a day yet.
#[must_use]
pub fn season_run<'a>(
    days: impl IntoIterator<Item = Option<&'a str>>,
    today: Date,
    lang: Lang,
) -> Option<(String, String, SeasonAir)> {
    let known = days.into_iter().flatten().filter(|day| !day.is_empty());
    let mut days: Vec<&str> = known.collect();
    days.sort_unstable();
    let (first, last) = (*days.first()?, *days.last()?);
    let range = if first == last {
        day_text(first, lang)
    } else {
        format!("{} – {}", day_text(first, lang), day_text(last, lang))
    };
    let today = today.to_string();
    let (text, air) = if first > today.as_str() {
        (lang.tr("Unaired"), SeasonAir::Unaired)
    } else if last <= today.as_str() {
        (lang.tr("Aired"), SeasonAir::Aired)
    } else {
        (lang.tr("Airing"), SeasonAir::Airing)
    };
    Some((range, text.to_owned(), air))
}

/// Whether an episode is out, in words and as the card colours it. `None` without a day to judge by.
#[must_use]
pub fn episode_air(day: Option<&str>, today: Date, lang: Lang) -> Option<(String, EpisodeAir)> {
    let day = day.filter(|day| !day.is_empty())?;
    Some(if day <= today.to_string().as_str() {
        (lang.tr("Aired").to_owned(), EpisodeAir::Aired)
    } else {
        (lang.tr("Unaired").to_owned(), EpisodeAir::Unaired)
    })
}

/// The grade of a title's card: the average of Renar's readers, or else the catalog's. A zero is no grade.
#[must_use]
pub fn title_grade(average: Option<i32>, catalog: Option<i32>) -> Grade {
    let given = |grade: Option<i32>| grade.filter(|&grade| grade != 0);
    let (value, source) = match (given(average), given(catalog)) {
        (Some(average), _) => (Some(average), Some(Source::Renar)),
        (None, Some(catalog)) => (Some(catalog), Some(Source::Tmdb)),
        (None, None) => (None, None),
    };
    Grade { value, source }
}

/// The grade of an episode's card. With both Renar's average and the catalog's it is the two blended by how many
/// gave each (evenly when nobody is counted); else the one there is. Each is `(grade, how many gave it)`.
#[must_use]
pub fn episode_grade(renar: (Option<i32>, i32), catalog: (Option<i32>, i32)) -> Grade {
    let given = |grade: Option<i32>| grade.filter(|&grade| grade != 0);
    let (Some(average), Some(vote)) = (given(renar.0), given(catalog.0)) else {
        return title_grade(renar.0, catalog.0);
    };
    let (average, vote) = (f64::from(average), f64::from(vote));
    let (ours, theirs) = (f64::from(renar.1), f64::from(catalog.1));
    let blend = if ours + theirs > 0.0 {
        (average * ours + vote * theirs) / (ours + theirs)
    } else {
        f64::midpoint(average, vote)
    };
    #[expect(
        clippy::cast_possible_truncation,
        reason = "between two grades, 0 to 100"
    )]
    let value = blend.round_ties_even() as i32;
    Grade {
        value: Some(value),
        source: Some(Source::Overall),
    }
}

/// The grid's columns: for each season its episodes' grades in the episodes' order, `None` where `grades` has
/// nothing. A season without episodes is left out: there is nothing to draw.
#[must_use]
pub fn grades_grid(
    seasons: &[(i32, Vec<i32>)],
    grades: &BTreeMap<(i32, i32), i32>,
) -> Vec<SeasonGrades> {
    let filled = seasons.iter().filter(|(_, episodes)| !episodes.is_empty());
    let column = |(season, episodes): &(i32, Vec<i32>)| {
        let mut episodes = episodes.clone();
        episodes.sort_unstable();
        let grade = |episode: &i32| grades.get(&(*season, *episode)).copied();
        (*season, episodes.iter().map(grade).collect())
    };
    filled.map(column).collect()
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use jiff::civil::date;
    use renar_model_i18n::Lang;
    use renar_share::{EpisodeAir, Grade, SeasonAir, Source};

    use super::{
        day_text, episode_air, episode_grade, grades_grid, season_run, show_facts, show_status,
        title_grade,
    };

    const EN: Lang = Lang::English;

    #[test]
    fn a_series_status_says_the_year_it_ended() {
        let ended = show_status(Some("Ended"), Some(2019), EN);
        assert_eq!(ended, Some(("Ended (2019)".to_owned(), true)));
        let airing = show_status(Some("Returning Series"), Some(2024), EN);
        assert_eq!(airing, Some(("Airing".to_owned(), false)));
        assert_eq!(
            show_status(Some("Pilot"), None, EN),
            Some(("In production".to_owned(), false))
        );
        assert_eq!(
            show_status(Some("Rumored"), None, EN),
            Some(("Rumored".to_owned(), false))
        );
        assert_eq!(show_status(None, Some(2019), EN), None);
        assert_eq!(show_status(Some(""), None, EN), None);
    }

    #[test]
    fn the_facts_are_the_counts_then_the_status() {
        let status = Some(("Ended (2019)".to_owned(), true));
        let (facts, ended) = show_facts((Some(3), Some(24)), status, EN);
        assert_eq!(facts, ["3 seasons · 24 episodes", "Ended (2019)"]);
        assert_eq!(ended, Some(true));
        let (facts, ended) = show_facts((Some(1), None), None, EN);
        assert_eq!((facts, ended), (vec!["1 season".to_owned()], None));
        let (film, ended) = show_facts((None, Some(4)), None, EN);
        assert!(film.is_empty() && ended.is_none());
    }

    #[test]
    fn a_season_runs_from_its_first_day_to_its_last() {
        let days = [
            Some("2010-03-19"),
            Some("2010-01-05"),
            None,
            Some("2010-02-12"),
        ];
        let (range, status, air) = season_run(days, date(2011, 1, 1), EN).expect("a run");
        assert_eq!(range, "05 Jan 2010 – 19 Mar 2010");
        assert_eq!((status.as_str(), air), ("Aired", SeasonAir::Aired));
        let one = season_run([Some("2010-01-05")], date(2010, 1, 5), EN).expect("a run");
        assert_eq!((one.0.as_str(), one.2), ("05 Jan 2010", SeasonAir::Aired));
        assert_eq!(season_run([None, Some("")], date(2010, 1, 5), EN), None);
    }

    #[test]
    fn a_season_is_unaired_then_airing_then_aired() {
        let days = [Some("2010-01-05"), Some("2010-03-19")];
        let on = |today| season_run(days, today, EN).expect("a run").2;
        assert_eq!(on(date(2010, 1, 4)), SeasonAir::Unaired);
        assert_eq!(on(date(2010, 1, 5)), SeasonAir::Airing);
        assert_eq!(on(date(2010, 3, 18)), SeasonAir::Airing);
        assert_eq!(on(date(2010, 3, 19)), SeasonAir::Aired);
    }

    #[test]
    fn an_episode_is_out_from_its_own_day() {
        let today = date(2010, 1, 5);
        let aired = Some(("Aired".to_owned(), EpisodeAir::Aired));
        assert_eq!(episode_air(Some("2010-01-05"), today, EN), aired);
        let unaired = Some(("Unaired".to_owned(), EpisodeAir::Unaired));
        assert_eq!(episode_air(Some("2010-01-06"), today, EN), unaired);
        assert_eq!(episode_air(None, today, EN), None);
    }

    #[test]
    fn a_day_that_can_t_be_read_stays_as_it_is() {
        assert_eq!(day_text("2010-01-05", EN), "05 Jan 2010");
        assert_eq!(day_text("soon", EN), "soon");
    }

    #[test]
    fn a_title_takes_renar_s_average_before_the_catalog_s() {
        let grade = |value, source| Grade { value, source };
        assert_eq!(
            title_grade(Some(80), Some(70)),
            grade(Some(80), Some(Source::Renar))
        );
        assert_eq!(
            title_grade(Some(0), Some(70)),
            grade(Some(70), Some(Source::Tmdb))
        );
        assert_eq!(title_grade(None, Some(0)), grade(None, None));
    }

    #[test]
    fn an_episode_blends_both_grades_by_how_many_gave_each() {
        let blend = |value| Grade {
            value: Some(value),
            source: Some(Source::Overall),
        };
        assert_eq!(episode_grade((Some(90), 1), (Some(70), 3)), blend(75));
        assert_eq!(episode_grade((Some(90), 0), (Some(70), 0)), blend(80));
        assert_eq!(
            episode_grade((Some(90), 4), (None, 0)).source,
            Some(Source::Renar)
        );
        assert_eq!(
            episode_grade((None, 0), (Some(70), 9)).source,
            Some(Source::Tmdb)
        );
        assert_eq!(episode_grade((None, 0), (Some(0), 0)).value, None);
    }

    #[test]
    fn the_grid_follows_the_episodes_order_and_leaves_empty_seasons_out() {
        let grades = BTreeMap::from([((1, 2), 70)]);
        let seasons = [(1, vec![2, 1]), (2, vec![]), (3, vec![1])];
        let grid = grades_grid(&seasons, &grades);
        assert_eq!(grid, [(1, vec![None, Some(70)]), (3, vec![None])]);
    }
}
