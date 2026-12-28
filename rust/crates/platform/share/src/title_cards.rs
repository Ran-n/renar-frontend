/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:28.424649
+ Revised: 	2026/12/28 09:31:13.848085
*/

//! The title, episode and season cards: what each says and how its facts are coloured. `hero` lays them out.

use crate::badges::Grade;
use crate::hero::HeroCard;
use crate::hero_paint::hero_card;
use crate::icons::Source;
use crate::kit::Kit;
use crate::palette::{AQUA, BLUE, FG_DIM, GREEN, RED, Rgb};
use crate::{Art, Error};

/// Whether an episode is out.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum EpisodeAir {
    /// It is out: its status is drawn green.
    Aired,
    /// It is still to come: its status is drawn blue.
    Unaired,
}

/// Where a season stands by its own episodes' days: not begun, some out, or all out.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SeasonAir {
    /// None of its episodes is out: its status is drawn blue.
    Unaired,
    /// Some of its episodes are out: its status is drawn green.
    Airing,
    /// All of its episodes are out: its status is drawn aqua.
    Aired,
}

/// What a title's or an episode's card shows.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct TitleCard {
    /// The title's name, or the episode's own on an episode's card.
    pub title: String,
    /// The year; an episode's `air_date` comes before it.
    pub year: Option<String>,
    /// The day an episode airs, in words; it takes the year's place on the first line of facts.
    pub air_date: Option<String>,
    /// The grade in the corner and whose it is; without one the pill shows "—".
    pub rating: Option<i32>,
    /// Whose grade `rating` is, which picks the mark under the pill.
    pub rating_source: Option<Source>,
    /// The eyebrow: "Film", "TV Show · Episode".
    pub kind: Option<String>,
    /// An episode's series, and that series' status with whether it has ended.
    pub show_name: Option<String>,
    /// The status of an episode's series in words, and whether it means "ended" (red) or not (green).
    pub show_status: Option<(String, bool)>,
    /// "3×01", which leads an episode's name on its line.
    pub episode_label: Option<String>,
    /// Facts already put into words, one a line. The last is the status that the two fields below colour.
    pub extra_meta: Vec<String>,
    /// A series: green while it goes on, red once ended.
    pub show_ended: Option<bool>,
    /// An episode: green once out, blue while it is still to come.
    pub episode_status: Option<EpisodeAir>,
    /// The title's short address, drawn under Renar's mark.
    pub address: Option<String>,
}

/// What a season's card shows.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct SeasonCard {
    /// The eyebrow, "TV Show · Season".
    pub season_label: String,
    /// The series' name, written over the season's.
    pub show_title: String,
    /// The series' status in words, and whether it means "ended" (red) or not (green).
    pub show_status: Option<(String, bool)>,
    /// The season's name, the card's big line.
    pub season_title: String,
    /// How many episodes it has, in words.
    pub meta: Option<String>,
    /// Its days and its status, the status last.
    pub extra_meta: Vec<String>,
    /// Where the season stands, which colours the last line of `extra_meta`.
    pub season_status: Option<SeasonAir>,
    /// The reader's own grade for the season, the only one a season has; without one there is no pill.
    pub rating: Option<i32>,
    /// The series' short address, drawn under Renar's mark.
    pub address: Option<String>,
}

/// One dim line for each of `lead`, then one for each of `extra`: dim too, but for the last when `status` gives its
/// colour. The status is always the last fact, so both cards agree on "a fact a line, the status last".
pub fn status_coloured_meta(
    lead: &[&str],
    extra: &[String],
    status: Option<Rgb>,
) -> Vec<(String, Rgb)> {
    let stated = lead.iter().filter(|line| !line.is_empty());
    let mut lines: Vec<_> = stated.map(|line| ((*line).to_owned(), FG_DIM)).collect();
    let facts: Vec<_> = extra.iter().filter(|fact| !fact.is_empty()).collect();
    let last = facts.len().saturating_sub(1);
    for (place, fact) in facts.into_iter().enumerate() {
        let colour = status.filter(|_| place == last).unwrap_or(FG_DIM);
        lines.push((fact.clone(), colour));
    }
    lines
}

impl TitleCard {
    fn status_colour(&self) -> Option<Rgb> {
        let of_show = self.show_ended.map(|ended| if ended { RED } else { GREEN });
        let of_episode = self.episode_status.map(|status| match status {
            EpisodeAir::Aired => GREEN,
            EpisodeAir::Unaired => BLUE,
        });
        of_show.or(of_episode)
    }

    /// The card as the hero layout takes it.
    pub(crate) fn hero(&self) -> HeroCard {
        let day = self.air_date.as_deref().filter(|day| !day.is_empty());
        let lead = day.or(self.year.as_deref()).unwrap_or_default();
        let label = self
            .episode_label
            .as_deref()
            .filter(|label| !label.is_empty());
        let title = label.map_or_else(
            || self.title.clone(),
            |label| format!("{label} · {}", self.title),
        );
        HeroCard {
            eyebrow: self.kind.clone(),
            subtitle: self.show_name.clone(),
            subtitle_status: self.show_status.clone(),
            title,
            meta_lines: status_coloured_meta(&[lead], &self.extra_meta, self.status_colour()),
            badge: Some(Grade {
                value: self.rating,
                source: self.rating_source,
            }),
            title_max_lines: 2,
            address: self.address.clone(),
        }
    }
}

impl SeasonCard {
    /// The card as the hero layout takes it. Its series' status and its own are coloured apart, so a season that is
    /// all out isn't taken for one with more to come.
    pub(crate) fn hero(&self) -> HeroCard {
        let status = self.season_status.map(|status| match status {
            SeasonAir::Unaired => BLUE,
            SeasonAir::Airing => GREEN,
            SeasonAir::Aired => AQUA,
        });
        let lead = self.meta.as_deref().unwrap_or_default();
        HeroCard {
            eyebrow: Some(self.season_label.clone()),
            subtitle: Some(self.show_title.clone()),
            subtitle_status: self.show_status.clone(),
            title: self.season_title.clone(),
            meta_lines: status_coloured_meta(&[lead], &self.extra_meta, status),
            badge: self.rating.map(|rating| Grade {
                value: Some(rating),
                source: None,
            }),
            title_max_lines: 2,
            address: self.address.clone(),
        }
    }
}

/// The card of a title or an episode, as a PNG. `art` holds its backdrop (an episode's still) and its poster.
///
/// # Errors
/// [`Error`] when the picture can't be made.
pub fn title_card(card: &TitleCard, art: &Art) -> Result<Vec<u8>, Error> {
    title_card_with(&Kit::load()?, card.clone(), art)
}

/// The same, written with the fonts of `kit`.
pub(crate) fn title_card_with(kit: &Kit, mut card: TitleCard, art: &Art) -> Result<Vec<u8>, Error> {
    let mut nobody = String::new();
    let show = card.show_name.as_mut().unwrap_or(&mut nobody);
    kit.fonts.settle([&mut card.title, show]);
    hero_card(kit, &card.hero(), art)
}

/// The card of a season, as a PNG. `art` holds the series' backdrop, and the season's poster or else the series'.
///
/// # Errors
/// [`Error`] when the picture can't be made.
pub fn season_card(card: &SeasonCard, art: &Art) -> Result<Vec<u8>, Error> {
    let (kit, mut card) = (Kit::load()?, card.clone());
    kit.fonts
        .settle([&mut card.show_title, &mut card.season_title]);
    hero_card(&kit, &card.hero(), art)
}

#[cfg(test)]
mod tests {
    use super::{EpisodeAir, SeasonAir, SeasonCard, TitleCard, status_coloured_meta};
    use crate::palette::{AQUA, BLUE, FG_DIM, GREEN, RED};

    fn facts(texts: &[&str]) -> Vec<String> {
        texts.iter().map(|&text| text.to_owned()).collect()
    }

    #[test]
    fn nothing_in_gives_no_lines_and_empty_ones_are_skipped() {
        assert!(status_coloured_meta(&[], &[], None).is_empty());
        let lines = status_coloured_meta(&["", "2021"], &[], None);
        assert_eq!(lines, [("2021".to_owned(), FG_DIM)]);
    }

    #[test]
    fn only_the_last_fact_takes_the_status_colour() {
        let lines =
            status_coloured_meta(&["2013"], &facts(&["5 seasons", "Ended (2019)"]), Some(RED));
        let colours: Vec<_> = lines.iter().map(|(_, colour)| *colour).collect();
        assert_eq!(colours, [FG_DIM, FG_DIM, RED]);
        let plain = status_coloured_meta(&[], &facts(&["148 min"]), None);
        assert_eq!(plain, [("148 min".to_owned(), FG_DIM)]);
    }

    #[test]
    fn a_series_is_green_while_it_goes_on_and_red_once_ended() {
        let mut card = TitleCard {
            extra_meta: facts(&["Airing"]),
            show_ended: Some(false),
            ..TitleCard::default()
        };
        assert_eq!(card.hero().meta_lines[0].1, GREEN);
        card.show_ended = Some(true);
        assert_eq!(card.hero().meta_lines[0].1, RED);
    }

    #[test]
    fn an_episode_leads_with_its_label_and_is_blue_until_it_airs() {
        let card = TitleCard {
            title: "The Long Night".to_owned(),
            episode_label: Some("3×01".to_owned()),
            air_date: Some("05 Jan 2010".to_owned()),
            year: Some("2009".to_owned()),
            extra_meta: facts(&["Unaired"]),
            episode_status: Some(EpisodeAir::Unaired),
            ..TitleCard::default()
        };
        let hero = card.hero();
        assert_eq!(hero.title, "3×01 · The Long Night");
        let expected = [
            ("05 Jan 2010".to_owned(), FG_DIM),
            ("Unaired".to_owned(), BLUE),
        ];
        assert_eq!(hero.meta_lines, expected);
        let aired = TitleCard {
            episode_status: Some(EpisodeAir::Aired),
            ..card
        };
        assert_eq!(aired.hero().meta_lines[1].1, GREEN);
    }

    #[test]
    fn a_title_always_has_a_pill_and_a_season_only_once_graded() {
        assert!(TitleCard::default().hero().badge.is_some());
        assert!(SeasonCard::default().hero().badge.is_none());
        let graded = SeasonCard {
            rating: Some(90),
            ..SeasonCard::default()
        };
        let badge = graded.hero().badge.expect("a pill");
        assert_eq!((badge.value, badge.source), (Some(90), None));
    }

    #[test]
    fn a_season_s_three_states_have_three_colours() {
        let colour = |status| {
            let card = SeasonCard {
                extra_meta: facts(&["05 Jan 2010", "status"]),
                season_status: status,
                ..SeasonCard::default()
            };
            card.hero().meta_lines[1].1
        };
        assert_eq!(colour(Some(SeasonAir::Unaired)), BLUE);
        assert_eq!(colour(Some(SeasonAir::Airing)), GREEN);
        assert_eq!(colour(Some(SeasonAir::Aired)), AQUA);
        assert_eq!(colour(None), FG_DIM);
    }
}
