/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.378341
+ Revised: 	2026/12/29 16:29:19.418145
*/

//! One entry of Home's list: which card it gets, what it says and where it leads.

use dioxus::prelude::*;
use renar_model_api::{Entry, Kind, User};
use renar_model_i18n::Lang;
use renar_ui_shared::{Account, Nav, Opening, Screen, use_words};

use crate::book_card::BookCard;
use crate::episode_label::{EpisodeStyle, next_label};
use crate::hero::{Actions, Face, Hero, Place};
use crate::progress::{ProgressStyle, season_share, series_share};
use crate::row::Row;
use crate::store::Home;
use crate::wording::airing::leaked_text;
use crate::wording::dates::today;
use crate::wording::media::shown_title;

/// The card of `entry`.
#[component]
pub fn Item(
    entry: Entry,
    place: Place,
    /// Whether the line that names the rest of the list goes above it.
    starts_the_rest: bool,
) -> Element {
    let words = use_words();
    rsx! {
        if starts_the_rest {
            h2 { class: "home-rest", {words.tr("ALSO IN PROGRESS")} }
        }
        if entry.media_type == Kind::Book {
            BookCard { entry }
        } else {
            WatchCard { entry, place }
        }
    }
}

/// A film or a series.
#[component]
fn WatchCard(entry: Entry, place: Place) -> Element {
    let home = use_context::<Home>();
    let nav = use_context::<Nav>();
    let account = use_context::<Account>();
    let words = use_words();
    let id = entry.id;
    let busy = use_memo(move || home.is_busy(id));
    let user = account.user();
    let face = face_of(&entry, user.as_ref(), words.lang());
    let next = next_screen(&entry, user.as_ref());
    let title = title_screen(&entry, user.as_ref());
    let actions = Actions {
        onopen: use_callback(move |()| nav.go(next.clone())),
        onposter: use_callback(move |()| nav.go(title.clone())),
        onwatch: use_callback(move |()| home.mark(entry.clone())),
        is_busy: busy(),
    };
    let colours = home.colours.read().clone();
    match place {
        Place::Hero => rsx! { Hero { face, colours, actions } },
        Place::Row => rsx! { Row { face, colours, actions } },
    }
}

fn face_of(entry: &Entry, user: Option<&User>, lang: Lang) -> Face {
    let episode = next_label(entry, user.map(EpisodeStyle::of).unwrap_or_default(), lang);
    let name = entry
        .next_episode_name
        .clone()
        .filter(|name| !name.is_empty());
    let meta: Vec<_> = [episode, name].into_iter().flatten().collect();
    Face {
        kind: entry.media_type,
        title: shown_title(entry, user).to_owned(),
        meta: meta.join(" · "),
        leaked: entry
            .next_leaked
            .then(|| leaked_text(entry.next_air_date, today(), lang))
            .flatten(),
        poster: entry.poster_url.clone(),
        backdrop: entry.backdrop_url.clone(),
        is_favorite: entry.is_favorite,
        style: user.map(ProgressStyle::of).unwrap_or_default(),
        season: season_share(entry),
        series: series_share(entry),
    }
}

fn opening(entry: &Entry, user: Option<&User>) -> Opening {
    Opening {
        kind: entry.media_type,
        title_id: entry.title_id,
        name: shown_title(entry, user).to_owned(),
        poster: entry.poster_url.clone(),
        entry: Some(Box::new(entry.clone())),
        isbn: None,
    }
}

/// The page of `entry`'s title.
pub fn title_screen(entry: &Entry, user: Option<&User>) -> Screen {
    Screen::Title(Box::new(opening(entry, user)))
}

/// Where a card leads: a series' next episode when it is known, else the title.
fn next_screen(entry: &Entry, user: Option<&User>) -> Screen {
    let known = entry.media_type == Kind::TvShow && entry.title_id.is_some();
    match (entry.next_season, entry.next_episode) {
        (Some(season), Some(episode)) if known => Screen::Episode {
            title: Box::new(opening(entry, user)),
            season,
            episode,
        },
        _ => title_screen(entry, user),
    }
}

#[cfg(test)]
mod tests {
    use renar_model_i18n::Lang;
    use renar_ui_shared::Screen;
    use serde_json::json;

    use super::{face_of, next_screen};
    use crate::testing::entry;

    #[test]
    fn a_card_opens_the_next_episode_only_of_a_series_the_catalog_knows() {
        let is_episode = |fields| {
            let screen = next_screen(&entry(&fields), None);
            matches!(
                screen,
                Screen::Episode {
                    season: 2,
                    episode: 3,
                    ..
                }
            )
        };
        let next = json!({"next_season": 2, "next_episode": 3});
        assert!(is_episode(next.clone()));
        let mut by_hand = next.clone();
        by_hand["title_id"] = json!(null);
        assert!(!is_episode(by_hand));
        let mut film = next;
        film["media_type"] = json!("film");
        assert!(!is_episode(film));
        assert!(!is_episode(json!({"next_season": 2})));
    }

    #[test]
    fn a_card_names_the_next_episode_with_what_is_known() {
        let meta = |fields| face_of(&entry(&fields), None, Lang::English).meta;
        assert_eq!(meta(json!({})), "");
        let mut next = json!({"next_season": 2, "next_episode": 3});
        assert_eq!(meta(next.clone()), "2×03");
        next["next_episode_name"] = json!("First Snow");
        assert_eq!(meta(next), "2×03 · First Snow");
    }

    #[test]
    fn a_card_says_that_its_next_episode_leaked_only_when_the_server_does() {
        let leaked = |fields| face_of(&entry(&fields), None, Lang::English).leaked;
        let said = json!({"next_air_date": "9000-01-02", "next_leaked": true});
        assert_eq!(leaked(said).as_deref(), Some("Leaked · 02 Jan 9000"));
        assert_eq!(leaked(json!({"next_air_date": "9000-01-02"})), None);
        assert_eq!(leaked(json!({})), None, "an older server");
    }
}
