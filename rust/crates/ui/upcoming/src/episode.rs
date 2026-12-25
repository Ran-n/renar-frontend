/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.261273
+ Revised: 	2026/12/26 00:30:49.883317
*/

//! How an episode is numbered, in the way the reader chose.

use renar_model_api::User;
use renar_model_i18n::{Lang, fill};

/// A way to number an episode.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Style {
    /// `1×05`, the only one without premium.
    #[default]
    Cross,
    /// `S01E05`, with the letters of the language.
    Standard,
    /// `S01E05` in every language.
    Literal,
    /// `Season 1 · Episode 5`.
    Verbose,
}

impl Style {
    /// The one `user` sees.
    #[must_use]
    pub fn of(user: &User) -> Self {
        match user.episode_label_style.as_str() {
            _ if !user.is_premium => Self::Cross,
            "standard" => Self::Standard,
            "literal" => Self::Literal,
            "verbose" => Self::Verbose,
            _ => Self::Cross,
        }
    }
}

/// Episode `episode` of season `season`.
#[must_use]
pub fn episode_label(style: Style, (season, episode): (i32, i32), lang: Lang) -> String {
    let numbered = |text: &str, number: i32| fill(text, &[("n", &number.to_string())]);
    match style {
        Style::Cross => format!("{season}\u{d7}{episode:02}"),
        Style::Literal => format!("S{season:02}E{episode:02}"),
        Style::Standard => {
            let letter = match lang {
                Lang::English | Lang::Esperanto => 'S',
                Lang::Galician | Lang::Portuguese | Lang::Brazilian | Lang::Spanish => 'T',
            };
            format!("{letter}{season:02}E{episode:02}")
        }
        Style::Verbose => {
            let season = numbered(lang.tr("Season {n}"), season);
            let episode = numbered(lang.tr("Episode {n}"), episode);
            format!("{season} \u{b7} {episode}")
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;
    use renar_model_i18n::Lang;

    use super::{Style, episode_label};

    #[test]
    fn each_style_numbers_an_episode_its_way() {
        let label = |style, lang| episode_label(style, (1, 5), lang);
        assert_eq!(label(Style::Cross, Lang::Galician), "1\u{d7}05");
        assert_eq!(label(Style::Literal, Lang::Galician), "S01E05");
        assert_eq!(label(Style::Standard, Lang::Galician), "T01E05");
        assert_eq!(label(Style::Standard, Lang::English), "S01E05");
        assert_eq!(
            label(Style::Verbose, Lang::English),
            "Season 1 \u{b7} Episode 5"
        );
    }

    #[test]
    fn a_style_lasts_as_long_as_premium() {
        let user = |is_premium| User {
            is_premium,
            episode_label_style: "verbose".into(),
            ..User::default()
        };
        assert_eq!(Style::of(&user(true)), Style::Verbose);
        assert_eq!(Style::of(&user(false)), Style::Cross);
    }
}
