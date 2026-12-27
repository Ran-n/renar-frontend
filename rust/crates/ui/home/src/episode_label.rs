/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.262662
+ Revised: 	2026/12/27 05:31:35.730437
*/

//! How a season and an episode are written next to a title: the reader's choice, with premium.

use renar_model_api::{Entry, User};
use renar_model_i18n::{Lang, fill};

/// A way to write them.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum EpisodeStyle {
    /// `1×05`, the free one.
    #[default]
    Cross,
    /// `S01E05`, with the letters of the reader's language.
    Standard,
    /// `S01E05` in every language.
    Literal,
    /// `Season 1 · Episode 5`.
    Verbose,
}

impl EpisodeStyle {
    /// All of them, in the order the setting lists them.
    pub const ALL: [Self; 4] = [Self::Cross, Self::Standard, Self::Literal, Self::Verbose];

    /// The server's word for it.
    #[must_use]
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Cross => "cross",
            Self::Standard => "standard",
            Self::Literal => "literal",
            Self::Verbose => "verbose",
        }
    }

    /// Its name in English, a text to translate.
    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::Cross => "Compact",
            Self::Standard => "Abbreviated",
            Self::Literal => "Always S01E05",
            Self::Verbose => "Full text",
        }
    }

    /// Whether picking it needs premium.
    #[must_use]
    pub const fn needs_premium(self) -> bool {
        !matches!(self, Self::Cross)
    }

    /// The one `user` sees: their choice while they have premium.
    #[must_use]
    pub fn of(user: &User) -> Self {
        let chosen = Self::ALL
            .into_iter()
            .find(|style| style.wire() == user.episode_label_style);
        chosen.filter(|_| user.is_premium).unwrap_or_default()
    }

    /// `season` and `episode` written this way.
    #[must_use]
    pub fn write(self, season: i32, episode: i32, lang: Lang) -> String {
        match self {
            Self::Cross => format!("{season}×{episode:02}"),
            Self::Standard => {
                let letter = season_letter(lang);
                format!("{letter}{season:02}{EPISODE_LETTER}{episode:02}")
            }
            Self::Literal => format!("S{season:02}E{episode:02}"),
            Self::Verbose => {
                let season = fill(lang.tr("Season {n}"), &[("n", &season.to_string())]);
                let episode = fill(lang.tr("Episode {n}"), &[("n", &episode.to_string())]);
                format!("{season} · {episode}")
            }
        }
    }
}

/// The first letter of every language's word for an episode.
pub const EPISODE_LETTER: char = 'E';

/// The first letter of the language's word for a season.
#[must_use]
pub const fn season_letter(lang: Lang) -> char {
    match lang {
        Lang::English | Lang::Esperanto => 'S',
        Lang::Galician | Lang::Portuguese | Lang::Brazilian | Lang::Spanish => 'T',
    }
}

/// The label of the episode to watch next; `None` when none is known.
#[must_use]
pub fn next_label(entry: &Entry, style: EpisodeStyle, lang: Lang) -> Option<String> {
    Some(style.write(entry.next_season?, entry.next_episode?, lang))
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;
    use renar_model_i18n::Lang;
    use serde_json::json;

    use super::{EpisodeStyle, next_label};
    use crate::testing::entry;

    #[test]
    fn each_style_writes_the_same_episode_its_way() {
        let write = |style: EpisodeStyle, lang| style.write(1, 5, lang);
        assert_eq!(write(EpisodeStyle::Cross, Lang::Galician), "1×05");
        assert_eq!(write(EpisodeStyle::Standard, Lang::English), "S01E05");
        assert_eq!(write(EpisodeStyle::Standard, Lang::Galician), "T01E05");
        assert_eq!(write(EpisodeStyle::Standard, Lang::Brazilian), "T01E05");
        assert_eq!(write(EpisodeStyle::Literal, Lang::Galician), "S01E05");
        assert_eq!(
            write(EpisodeStyle::Verbose, Lang::English),
            "Season 1 · Episode 5"
        );
    }

    #[test]
    fn a_choice_counts_only_with_premium() {
        let user = |style: &str, is_premium| User {
            episode_label_style: style.into(),
            is_premium,
            ..User::default()
        };
        assert_eq!(
            EpisodeStyle::of(&user("verbose", true)),
            EpisodeStyle::Verbose
        );
        assert_eq!(
            EpisodeStyle::of(&user("verbose", false)),
            EpisodeStyle::Cross
        );
        assert_eq!(EpisodeStyle::of(&user("later", true)), EpisodeStyle::Cross);
    }

    #[test]
    fn a_show_without_a_known_next_episode_has_no_label() {
        let label = |fields| next_label(&entry(&fields), EpisodeStyle::Cross, Lang::English);
        assert_eq!(label(json!({})), None);
        assert_eq!(label(json!({"next_season": 2})), None);
        assert_eq!(
            label(json!({"next_season": 2, "next_episode": 3})).as_deref(),
            Some("2×03")
        );
    }
}
