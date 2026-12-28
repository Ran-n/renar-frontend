/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:29.644161
+ Revised: 	2026/12/28 12:54:25.947360
*/

//! The card of a comment or a review. The discussion knows only which title or episode it is under, so the poster and
//! the names the card needs are asked for when it is shared.

use dioxus::prelude::*;
use futures_util::future::join3;
use jiff::Timestamp;
use renar_model_api::{Comment, Details, Entry, Episode, Review, User};
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError, Thread};
use renar_share::{Badge, CommentArt, CommentCard, comment_card};
use renar_ui_home::episode_label::EpisodeStyle;
use renar_ui_home::wording::dates::moment_day;
use renar_ui_home::wording::media::{kind_label, shown_title};
use renar_ui_shared::{Account, Words};
use renar_ui_talk::{Said, ShareCard};

use crate::send::{hand_over, not_made, picture};

/// What the server knows of the title a discussion is under. Each part may be missing: a title typed by hand has no
/// place in the catalog.
#[derive(Default)]
struct Under {
    details: Option<Details>,
    entry: Option<Entry>,
    episode: Option<Episode>,
}

impl Under {
    /// The name the title goes by for `user`; the discussion knows only the one it was made with.
    fn shown_name(&self, user: Option<&User>) -> Option<String> {
        let own = self.entry.as_ref().map(|entry| shown_title(entry, user));
        let name = own.or_else(|| self.details.as_ref().map(|details| details.title.as_str()));
        name.filter(|name| !name.is_empty()).map(str::to_owned)
    }
}

/// What the server answered, or nothing with a warning: the card is then drawn from what is known.
fn heard<T>(answer: Result<T, ApiError>) -> Option<T> {
    answer
        .inspect_err(|error| {
            if !renar_ui_auth::ended(error) {
                tracing::warn!(%error, "something for a comment's share card couldn't be loaded");
            }
        })
        .ok()
}

async fn look_up(thread: &Thread, lang: Lang) -> Under {
    let api = consume_context::<Api>();
    let Some(title) = thread.title.id else {
        return Under::default();
    };
    let episodes = async {
        let (season, number) = thread.episode?;
        let episodes = heard(api.season(title, season, lang).await)?;
        episodes
            .into_iter()
            .find(|episode| episode.episode == number)
    };
    let asked = join3(api.details(title, lang), api.entry_of(title), episodes);
    let (details, entry, episode) = asked.await;
    Under {
        details: heard(details),
        entry: heard(entry).flatten(),
        episode,
    }
}

/// The day a moment was, on this device's clock.
fn day_of(moment: Timestamp, lang: Lang) -> String {
    moment_day(moment, None, lang)
}

fn badge_of(badge: Option<&str>) -> Option<Badge> {
    match badge? {
        "premium" => Some(Badge::Premium),
        "verified" => Some(Badge::Verified),
        _ => None,
    }
}

/// The author's part of the card and the words, of a comment.
fn of_comment(comment: &Comment, lang: Lang) -> CommentCard {
    CommentCard {
        comment_text: comment.text.clone(),
        author_name: comment.username.clone().unwrap_or_else(|| "?".to_owned()),
        author_ring: comment
            .ring_color
            .as_deref()
            .and_then(|colour| colour.parse().ok()),
        author_name_colour: comment
            .name_color
            .as_deref()
            .and_then(|colour| colour.parse().ok()),
        author_badge: badge_of(comment.badge.as_deref()),
        author_seen: comment.seen_by_author,
        author_rating: comment.author_rating,
        created_at: Some(day_of(comment.created_at, lang)),
        likes: comment.likes,
        dislikes: comment.dislikes,
        ..CommentCard::default()
    }
}

/// The same of a review: the review is the quote, and its own grade is the author's.
fn of_review(review: &Review, lang: Lang) -> CommentCard {
    CommentCard {
        comment_text: review.text.clone(),
        author_name: review.username.clone(),
        author_ring: review
            .ring_color
            .as_deref()
            .and_then(|colour| colour.parse().ok()),
        author_name_colour: review
            .name_color
            .as_deref()
            .and_then(|colour| colour.parse().ok()),
        author_badge: badge_of(review.badge.as_deref()),
        author_rating: Some(review.rating),
        created_at: Some(day_of(review.created_at, lang)),
        likes: review.likes,
        dislikes: review.dislikes,
        ..CommentCard::default()
    }
}

/// The eyebrow: the kind of title, "TV Show · Episode" under an episode, and "· Review" after it for a review.
fn kind_text(under: &Thread, said: &Said, lang: Lang) -> String {
    let kind = if under.episode.is_some() {
        format!("{} · {}", lang.tr("TV Show"), lang.tr("Episode"))
    } else {
        lang.tr(kind_label(under.title.kind)).to_owned()
    };
    match said {
        Said::Comment(_) => kind,
        Said::Review(_) => format!("{kind} · {}", lang.tr("Review")),
    }
}

/// Fills in what the card says of the title: under an episode its own name, its series and its number; else the
/// title's name.
fn name(
    mut card: CommentCard,
    shared: &ShareCard,
    under: &Under,
    lang: Lang,
) -> Option<CommentCard> {
    let user = consume_context::<Account>().now();
    card.kind = Some(kind_text(&shared.under, &shared.said, lang));
    let title = under
        .shown_name(user.as_ref())
        .unwrap_or_else(|| shared.under.title.name.clone());
    let Some((season, number)) = shared.under.episode else {
        card.title = title;
        return Some(card);
    };
    // without the episode's name there is nothing true to put on the card
    card.title.clone_from(&under.episode.as_ref()?.name);
    card.show_title = Some(title);
    let style = user.as_ref().map(EpisodeStyle::of).unwrap_or_default();
    card.episode_label = Some(style.write(season, number, lang));
    Some(card)
}

/// The card with the `translated` name of the title, or of an episode's series, when `writes` says that the one it has
/// can't be written.
fn written(
    mut card: CommentCard,
    translated: Option<String>,
    writes: impl Fn(&str) -> bool,
) -> CommentCard {
    let name = card.show_title.as_mut().unwrap_or(&mut card.title);
    if let Some(translated) = translated.filter(|_| !writes(name)) {
        *name = translated;
    }
    card
}

/// Makes the picture of what somebody wrote and opens the share sheet on it.
pub(crate) async fn share_said(shared: ShareCard) {
    let lang = consume_context::<Words>().lang();
    let under = look_up(&shared.under, lang).await;
    let (card, avatar) = match &shared.said {
        Said::Comment(comment) => (of_comment(comment, lang), comment.avatar.clone()),
        Said::Review(review) => (of_review(review, lang), review.avatar.clone()),
    };
    let Some(card) = name(card, &shared, &under, lang) else {
        return not_made();
    };
    // the title's poster, never an episode's still: a wide picture forced into the upright tile reads soft
    let own = under
        .entry
        .as_ref()
        .and_then(|entry| entry.poster_url.clone());
    let poster = own.or_else(|| {
        under
            .details
            .as_ref()
            .and_then(|details| details.poster_url.clone())
    });
    let translated = under
        .entry
        .as_ref()
        .map(|entry| shown_title(entry, None).to_owned());
    let (poster, avatar) = futures_util::future::join(picture(poster), picture(avatar)).await;
    let art = CommentArt { poster, avatar };
    hand_over("comment", move || {
        comment_card(&written(card, translated, renar_share::writes), &art)
    })
    .await;
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::{Kind, User};
    use renar_model_i18n::Lang;
    use renar_platform_api::{Thread, TitleRef};
    use renar_share::CommentCard;
    use renar_ui_shared::Account;
    use renar_ui_shared::testing::use_app;
    use renar_ui_talk::{Said, ShareCard};
    use serde_json::json;

    use super::{Under, name, written};

    /// What the card of a comment on a film calls it, for `reader`.
    fn called(under: &Under, reader: &User) -> String {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        let shared = ShareCard {
            under: Thread {
                title: TitleRef {
                    kind: Kind::Film,
                    id: Some(2),
                    name: "Winter Meridian".into(),
                },
                episode: None,
            },
            said: Said::Comment(Box::default()),
        };
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            consume_context::<Account>().set(Some(reader.clone()));
            let card = name(CommentCard::default(), &shared, under, Lang::Galician);
            card.expect("a card").title
        })
    }

    /// The picture had the English name on a page that said it in Galician.
    #[test]
    fn a_film_goes_by_the_name_the_reader_sees() {
        let details = json!({"id": 2, "type": "film", "title": "Meridiano de inverno"});
        let entry = json!({
            "id": 1, "media_type": "film", "title_id": 2, "title": "Winter Meridian",
            "display_title": "Meridiano de inverno", "original_title": "Midvinter", "status": "completed",
            "episodes_watched": 0, "is_favorite": false,
            "created_at": "2026-12-24T20:00:00Z", "updated_at": "2026-12-24T20:00:00Z"
        });
        let own = Under {
            entry: Some(serde_json::from_value(entry).expect("an entry")),
            ..Under::default()
        };
        let known = Under {
            details: Some(serde_json::from_value(details).expect("details")),
            ..Under::default()
        };
        let reader = User::default();
        let of_originals = User {
            show_original_titles: true,
            ..User::default()
        };
        assert_eq!(called(&known, &reader), "Meridiano de inverno");
        assert_eq!(called(&own, &reader), "Meridiano de inverno");
        assert_eq!(called(&own, &of_originals), "Midvinter");
        assert_eq!(called(&Under::default(), &reader), "Winter Meridian");
    }

    #[test]
    fn a_film_whose_name_can_t_be_written_goes_by_the_translated_one() {
        let card = CommentCard {
            title: "جدایی".to_owned(),
            ..CommentCard::default()
        };
        let card = written(card, Some("A Separation".to_owned()), |_| false);
        assert_eq!(
            (card.title.as_str(), card.show_title),
            ("A Separation", None)
        );
    }

    #[test]
    fn a_series_whose_name_can_t_be_written_goes_by_the_translated_one() {
        let card = CommentCard {
            show_title: Some("جدایی".to_owned()),
            ..CommentCard::default()
        };
        let named = |translated: Option<&str>, writes: bool| {
            let card = written(card.clone(), translated.map(str::to_owned), |_| writes);
            card.show_title.expect("a name")
        };
        assert_eq!(named(Some("A Separation"), false), "A Separation");
        assert_eq!(named(Some("A Separation"), true), "جدایی");
        assert_eq!(named(None, false), "جدایی");
    }
}
