/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:29.644161
+ Revised: 	2026/12/28 09:43:48.850171
*/

//! The card of a comment or a review. The discussion knows only which title or episode it is under, so the poster and
//! the names the card needs are asked for when it is shared.

use dioxus::prelude::*;
use futures_util::future::join3;
use jiff::Timestamp;
use renar_model_api::{Comment, Details, Entry, Episode, Review};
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
    let Some((season, number)) = shared.under.episode else {
        card.title.clone_from(&shared.under.title.name);
        return Some(card);
    };
    // without the episode's name there is nothing true to put on the card
    card.title.clone_from(&under.episode.as_ref()?.name);
    let series = under
        .entry
        .as_ref()
        .map(|entry| shown_title(entry, user.as_ref()).to_owned());
    let series = series.or_else(|| under.details.as_ref().map(|details| details.title.clone()));
    card.show_title = Some(series.unwrap_or_else(|| shared.under.title.name.clone()));
    let style = user.as_ref().map(EpisodeStyle::of).unwrap_or_default();
    card.episode_label = Some(style.write(season, number, lang));
    Some(card)
}

/// The card with the `translated` name of an episode's series when `writes` says that the one it has can't be written.
fn written(
    mut card: CommentCard,
    translated: Option<String>,
    writes: impl Fn(&str) -> bool,
) -> CommentCard {
    if card.show_title.as_deref().is_some_and(|name| !writes(name)) && translated.is_some() {
        card.show_title = translated;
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
    use renar_share::CommentCard;

    use super::written;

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
