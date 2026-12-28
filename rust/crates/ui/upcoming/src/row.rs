/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.567843
+ Revised: 	2026/12/28 07:30:18.132619
*/

//! One release: the title, which episode or that it is a film, the day, and the countdown.

use dioxus::prelude::*;
use jiff::civil::Date;
use renar_model_api::{Kind, UpcomingItem};
use renar_model_i18n::Lang;
use renar_platform_api::{PictureSize, sized};
use renar_ui_home::episode_label::EpisodeStyle;
use renar_ui_home::wording::dates::day_text;
use renar_ui_shared::{Account, Nav, Opening, Picture, Screen, Symbol, use_words};

use crate::countdown::{Pill, Pills};

const SMALL: PictureSize = PictureSize("w92");

/// The row of `item`. The poster opens the title; the rest opens the episode, when it is one.
#[component]
pub fn Row(item: UpcomingItem, pills: ReadSignal<Pills>) -> Element {
    let nav = use_context::<Nav>();
    let account = use_context::<Account>();
    let words = use_words();
    let style = use_memo(move || {
        account
            .user()
            .as_ref()
            .map(EpisodeStyle::of)
            .unwrap_or_default()
    });
    let Some((what, day)) = facts(&item, style(), words.lang()) else {
        tracing::error!(entry = item.item_id, "a release has no day or no episode");
        return rsx! { p { class: "upcoming-wrong", {words.tr("This item couldn't be shown")} } };
    };
    let poster = item
        .poster_url
        .as_deref()
        .map(|path| sized(path, SMALL).into_owned());
    let title = opening(&item);
    let release = screen(&item);
    rsx! {
        div { class: "upcoming-row",
            button {
                class: "upcoming-poster", aria_label: item.title.clone(),
                onclick: move |_| nav.go(Screen::Title(Box::new(title.clone()))),
                Picture { path: poster, fallback: Symbol::Film }
            }
            button { class: "upcoming-what", onclick: move |_| nav.go(release.clone()),
                span { class: "upcoming-words",
                    b { dir: "auto", {item.title.clone()} }
                    small { {what} }
                    small { {day} }
                }
                Pill { days: item.days_until, pills }
            }
        }
    }
}

/// What comes out and its day, in words; nothing when the server's row lacks one of them.
fn facts(item: &UpcomingItem, style: EpisodeStyle, lang: Lang) -> Option<(String, String)> {
    let day: Date = item.date.parse().ok()?;
    let what = if is_series(item) {
        let label = style.write(item.season?, item.episode?, lang);
        let name = item.episode_name.as_deref().filter(|name| !name.is_empty());
        name.map_or_else(|| label.clone(), |name| format!("{label} \u{b7} {name}"))
    } else {
        lang.tr("Film release").to_owned()
    };
    Some((what, day_text(day, lang)))
}

fn is_series(item: &UpcomingItem) -> bool {
    item.media_type == Kind::TvShow.wire()
}

fn opening(item: &UpcomingItem) -> Opening {
    Opening {
        kind: if is_series(item) {
            Kind::TvShow
        } else {
            Kind::Film
        },
        title_id: Some(item.title_id),
        name: item.title.clone(),
        poster: item.poster_url.clone(),
        entry: None,
        isbn: None,
    }
}

/// The episode's own page, or the film's.
fn screen(item: &UpcomingItem) -> Screen {
    let title = Box::new(opening(item));
    match (item.season, item.episode) {
        (Some(season), Some(episode)) if is_series(item) => Screen::Episode {
            title,
            season,
            episode,
        },
        _ => Screen::Title(title),
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::UpcomingItem;
    use renar_model_i18n::Lang;
    use renar_ui_shared::Screen;

    use super::{EpisodeStyle, facts, screen};

    fn episode() -> UpcomingItem {
        UpcomingItem {
            media_type: "tv_show".into(),
            title: "Winter Meridian".into(),
            date: "2026-03-05".into(),
            season: Some(2),
            episode: Some(3),
            episode_name: Some("Thaw".into()),
            ..UpcomingItem::default()
        }
    }

    fn film() -> UpcomingItem {
        UpcomingItem {
            media_type: "film".into(),
            season: None,
            episode: None,
            ..episode()
        }
    }

    #[test]
    fn an_episode_says_its_number_and_its_name() {
        let words = |item: &UpcomingItem| {
            facts(item, EpisodeStyle::Cross, Lang::English).expect("a whole row")
        };
        let day = "05 Mar 2026".to_owned();
        assert_eq!(
            words(&episode()),
            ("2\u{d7}03 \u{b7} Thaw".into(), day.clone())
        );
        let nameless = UpcomingItem {
            episode_name: None,
            ..episode()
        };
        assert_eq!(words(&nameless), ("2\u{d7}03".into(), day.clone()));
        assert_eq!(words(&film()), ("Film release".into(), day));
    }

    #[test]
    fn a_damaged_row_is_told_apart() {
        let no_day = UpcomingItem {
            date: "soon".into(),
            ..episode()
        };
        let no_number = UpcomingItem {
            episode: None,
            ..episode()
        };
        for item in [no_day, no_number] {
            assert_eq!(facts(&item, EpisodeStyle::Cross, Lang::English), None);
        }
    }

    #[test]
    fn a_series_opens_its_episode_and_a_film_its_page() {
        assert!(matches!(
            screen(&episode()),
            Screen::Episode {
                season: 2,
                episode: 3,
                ..
            }
        ));
        assert!(matches!(screen(&film()), Screen::Title(_)));
    }
}
