/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 06:01:45.039079
+ Revised: 	2026/12/28 09:43:48.590436
*/

//! What is being shared: a title's, an episode's or a season's card, and the words and the address that go with it.

use renar_platform_links::address;
use renar_share::{
    Art, Error, GridCard, SeasonCard, SeasonGrades, TitleCard, grid_card, season_card, title_card,
};

use crate::grades::GradesOf;
use crate::send::Paths;

/// What the sheet has to know of a title beside its card.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct About {
    /// Where its pictures are.
    pub paths: Paths,
    /// The server's id of the title, or of the series of an episode or a season. One typed by hand has none, and then
    /// there is no link and no name in another language.
    pub title_id: Option<i64>,
    /// Its name in the app's language, also for a reader who sees the original ones.
    pub translated: String,
    /// Its name in its own language, when it is known.
    pub original: Option<String>,
}

/// The card of what is shared.
#[derive(Debug, Clone, PartialEq)]
pub enum Card {
    Title(TitleCard),
    Season(SeasonCard),
    Grades(GridCard, Vec<SeasonGrades>),
}

/// A card and what is known of its title.
#[derive(Debug, Clone, PartialEq)]
pub struct Asked {
    pub card: Card,
    pub about: About,
    /// A series' grades, for its grid.
    pub grades: Option<GradesOf>,
    pub first: First,
}

/// The picture the sheet opens with.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum First {
    /// The one sent last.
    Last,
    Grades,
}

impl Card {
    /// What the file is called after.
    pub const fn kind(&self) -> &'static str {
        match self {
            Self::Title(_) => "title",
            Self::Season(_) => "season",
            Self::Grades(..) => "grades",
        }
    }

    /// The card with the title, or the series of an episode or a season, called `name`, and with `address` under
    /// Renar's mark.
    pub fn ready(self, name: String, address: Option<String>) -> Self {
        let mut card = self.called(name);
        match &mut card {
            Self::Title(card) => card.address = address,
            Self::Season(card) => card.address = address,
            Self::Grades(card, _) => card.address = address,
        }
        card
    }

    fn called(mut self, name: String) -> Self {
        match &mut self {
            Self::Title(card) => *card.show_name.as_mut().unwrap_or(&mut card.title) = name,
            Self::Season(card) => card.show_title = name,
            Self::Grades(card, _) => card.show_title = name,
        }
        self
    }

    /// The card to draw: called `translated` when `writes` says that its name can't be written. The words sent beside the picture keep the name that was picked, which any app shows.
    pub fn written(self, translated: String, writes: impl Fn(&str) -> bool) -> Self {
        if translated.is_empty() || writes(self.name()) {
            return self;
        }
        tracing::info!(
            "a title's name can't be written on its card, which takes the translated one"
        );
        self.called(translated)
    }

    /// The name of the title, or of the series of an episode or a season.
    pub fn name(&self) -> &str {
        match self {
            Self::Title(card) => card.show_name.as_ref().unwrap_or(&card.title),
            Self::Season(card) => &card.show_title,
            Self::Grades(card, _) => &card.show_title,
        }
    }

    /// It in a line: "Winter Meridian (2021)", "Winter Meridian · 3×01 · The Long Night".
    pub fn line(&self) -> String {
        match self {
            Self::Title(card) => title_line(card),
            Self::Season(card) => format!("{} · {}", card.show_title, card.season_title),
            Self::Grades(card, _) => card.show_title.clone(),
        }
    }

    /// Draws it as a PNG.
    pub fn draw(&self, art: &Art) -> Result<Vec<u8>, Error> {
        match self {
            Self::Title(card) => title_card(card, art),
            Self::Season(card) => season_card(card, art),
            Self::Grades(card, seasons) => grid_card(card, seasons, art),
        }
    }
}

fn title_line(card: &TitleCard) -> String {
    let Some(show) = &card.show_name else {
        let year = card.year.as_ref();
        return year.map_or_else(
            || card.title.clone(),
            |year| format!("{} ({year})", card.title),
        );
    };
    let parts = [Some(show), card.episode_label.as_ref(), Some(&card.title)];
    let parts: Vec<&str> = parts
        .into_iter()
        .flatten()
        .map(String::as_str)
        .filter(|part| !part.is_empty())
        .collect();
    parts.join(" · ")
}

/// The words sent beside the picture: what it is, and its whole address on a line of its own.
pub fn words_of(card: &Card, id: i64) -> String {
    format!("{}\nhttps://{}", card.line(), address(id))
}

#[cfg(test)]
mod tests {
    use renar_share::{SeasonCard, TitleCard};

    use super::{Card, words_of};

    fn film() -> TitleCard {
        TitleCard {
            title: "Winter Meridian".to_owned(),
            year: Some("2021".to_owned()),
            ..TitleCard::default()
        }
    }

    #[test]
    fn a_title_goes_with_its_year_and_its_whole_address() {
        let words = words_of(&Card::Title(film()), 12);
        assert_eq!(words, "Winter Meridian (2021)\nhttps://renar.app/t/12");
        let undated = TitleCard {
            year: None,
            ..film()
        };
        assert_eq!(Card::Title(undated).line(), "Winter Meridian");
    }

    #[test]
    fn an_episode_and_a_season_change_the_name_of_their_series() {
        let episode = Card::Title(TitleCard {
            title: "The Long Night".to_owned(),
            show_name: Some("Winter Meridian".to_owned()),
            episode_label: Some("3×01".to_owned()),
            ..TitleCard::default()
        });
        assert_eq!(episode.name(), "Winter Meridian");
        let episode = episode.ready("Meridiano".to_owned(), None);
        assert_eq!(episode.line(), "Meridiano · 3×01 · The Long Night");
        let season = Card::Season(SeasonCard {
            show_title: "Winter Meridian".to_owned(),
            season_title: "Season 2".to_owned(),
            ..SeasonCard::default()
        });
        let season = season.ready("Meridiano".to_owned(), Some("renar.app/t/1".to_owned()));
        assert_eq!(season.line(), "Meridiano · Season 2");
    }

    #[test]
    fn a_name_that_can_t_be_written_gives_way_to_the_app_s_on_the_picture_only() {
        let card = Card::Title(film()).ready("جدایی".to_owned(), None);
        let ours = || "Winter Meridian".to_owned();
        assert_eq!(card.clone().written(ours(), |_| true).name(), "جدایی");
        assert_eq!(card.clone().written(ours(), |_| false).name(), ours());
        assert!(words_of(&card, 12).starts_with("جدایی (2021)"));
    }

    #[test]
    fn a_title_changes_its_own_name() {
        let card = Card::Title(film()).ready("Meridiano".to_owned(), None);
        assert_eq!(
            (card.name(), card.line().as_str()),
            ("Meridiano", "Meridiano (2021)")
        );
    }
}
