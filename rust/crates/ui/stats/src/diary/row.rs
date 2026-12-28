/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.626831
+ Revised: 	2026/12/28 07:30:15.963513
*/

//! One watch in the diary.

use dioxus::prelude::*;
use renar_model_api::{DiaryEntry, DiaryKind};
use renar_ui_home::episode_label::EpisodeStyle;
use renar_ui_shared::{Account, Nav, Opening, Picture, Screen, Words, symbol_of, use_words};
use renar_ui_watch::{Place, PlaceMarks};

use crate::Chip;

/// What a press on `entry` opens: the episode, or the title.
fn target(entry: &DiaryEntry) -> Screen {
    let title = Box::new(Opening {
        kind: entry.media_type,
        title_id: Some(entry.title_id),
        name: entry.title.clone(),
        poster: entry.poster_url.clone(),
        entry: None,
        isbn: None,
    });
    match (entry.kind, entry.season, entry.episode) {
        (DiaryKind::Episode, Some(season), Some(episode)) => Screen::Episode {
            title,
            season,
            episode,
        },
        _ => Screen::Title(title),
    }
}

/// "Film", "Book", or which episode it was.
fn subtitle(entry: &DiaryEntry, style: EpisodeStyle, words: Words) -> String {
    let (season, episode) = match entry.kind {
        DiaryKind::Film => return words.tr("Film").to_owned(),
        DiaryKind::Book => return words.tr("Book").to_owned(),
        DiaryKind::Unknown => return words.tr("Other").to_owned(),
        DiaryKind::Episode => (entry.season, entry.episode),
    };
    let (season, episode) = (season.unwrap_or_default(), episode.unwrap_or_default());
    let label = style.write(season, episode, words.lang());
    let name = entry.episode_name.as_deref().unwrap_or_default();
    if name.is_empty() {
        label
    } else {
        format!("{label} · {name}")
    }
}

/// A watch: its poster, what it was, where it was seen and the reader's own rating.
#[component]
pub fn Row(entry: DiaryEntry) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let user = use_context::<Account>().user();
    let style = user.as_ref().map(EpisodeStyle::of).unwrap_or_default();
    let line = subtitle(&entry, style, words);
    let opens = target(&entry);
    let place = Place {
        screen: entry.screen,
        provider: entry.provider_id,
    };
    let fallback = symbol_of(entry.media_type);
    rsx! {
        button { class: "stats-watch", r#type: "button", onclick: move |_| nav.go(opens.clone()),
            span { class: "stats-poster", Picture { path: entry.poster_url, fallback } }
            span { class: "stats-grow",
                b { dir: "auto", {entry.title} }
                small { {line} }
            }
            PlaceMarks { place }
            if let Some(rating) = entry.rating {
                Chip { rating, name: words.tr("Your rating") }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::DiaryEntry;
    use renar_ui_shared::Screen;

    use super::target;

    fn entry(kind: &str, episode: Option<i32>) -> DiaryEntry {
        serde_json::from_value(serde_json::json!({
            "type": kind, "item_id": 1, "title_id": 2, "title": "Winter Meridian",
            "media_type": if kind == "episode" { "tv_show" } else { kind },
            "watched_at": "2026-01-05T22:40:00Z", "season": episode, "episode": episode
        }))
        .expect("a diary entry")
    }

    #[test]
    fn an_episode_opens_itself_and_the_rest_their_title() {
        let episode = target(&entry("episode", Some(3)));
        assert!(matches!(
            episode,
            Screen::Episode {
                season: 3,
                episode: 3,
                ..
            }
        ));
        for kind in ["film", "book"] {
            let Screen::Title(title) = target(&entry(kind, None)) else {
                panic!("a {kind} opens its title");
            };
            assert_eq!(title.title_id, Some(2));
        }
    }
}
