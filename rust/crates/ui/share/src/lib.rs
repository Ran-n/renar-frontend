/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:29.370543
+ Revised: 	2026/12/27 06:01:47.583731
*/

//! Sharing a picture of what the reader is looking at: a title, an episode, a season, a series' grades, a comment or
//! a review. `renar-share` draws the cards; here their pictures are fetched, the reader's choice of grade is applied,
//! and the PNG goes to the system's share sheet.
//!
//! A title, an episode and a season go through a sheet ([`ShareSheet`]) that asks what to send; the rest is sent at
//! once. A share goes on when the reader leaves the screen it was asked from.

mod asked;
mod choices;
mod entry;
mod made;
mod said;
mod send;
mod sheet;
pub mod wording;

use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_platform_settings::Settings;
use renar_share::{Grade, RatingChoice, grid_card, pick_share_rating};
use renar_ui_profile::own_rating;
use renar_ui_shared::{Account, Words, outlive};
use renar_ui_talk::{ShareCard, Sharer};

pub use asked::About;
pub use entry::entry_card;
pub use renar_share::{
    EpisodeAir, GridCard, SeasonAir, SeasonCard, SeasonGrades, Source, TitleCard,
};
pub use send::Paths;
pub use sheet::ShareSheet;

use asked::{Asked, Card};
use send::{art, hand_over};
use sheet::Sharing;

/// The sheet's styles.
pub const STYLES: &str = include_str!("styles.css");

/// Whose grade this account shares: the setting "My rating on share cards", kept on the device.
fn choice() -> RatingChoice {
    let user = consume_context::<Account>().now();
    let settings = consume_context::<Settings>();
    if user.is_some_and(|user| own_rating(&settings, user.id)) {
        RatingChoice::Own
    } else {
        RatingChoice::App
    }
}

/// Opens the sheet on the card of a title or an episode. `card` carries the app's grade (see
/// [`wording::title_grade`]); `own` is the reader's for it, which takes its place when they chose that in their
/// profile.
pub fn share_title(mut card: TitleCard, about: About, own: Option<i32>) {
    let app = Grade {
        value: card.rating,
        source: card.rating_source,
    };
    // without a grade of the reader's own there is nothing to choose
    let choice = own.map_or(RatingChoice::App, |_| choice());
    let grade = pick_share_rating(own, app, choice);
    (card.rating, card.rating_source) = (grade.value, grade.source);
    let card = Card::Title(card);
    consume_context::<Sharing>().open(Asked { card, about });
}

/// Opens the sheet on the card of a season.
pub fn share_season(card: SeasonCard, about: About) {
    let card = Card::Season(card);
    consume_context::<Sharing>().open(Asked { card, about });
}

/// Shares the card of a series' grades; `seasons` come from [`wording::grades_grid`].
pub fn share_grid(card: GridCard, seasons: Vec<SeasonGrades>, paths: Paths) {
    drop(outlive(async move {
        let art = art(paths).await;
        hand_over("grid", move || grid_card(&card, &seasons, &art)).await;
    }));
}

/// Shares the card of a title of the library: what `LibraryScreen`'s `onshare` is given.
pub fn share_entry(entry: &Entry) {
    let user = consume_context::<Account>().now();
    let lang = consume_context::<Words>().lang();
    let (card, about) = entry_card(entry, user.as_ref(), lang);
    share_title(card, about, entry.rating);
}

/// Shares the card of a comment or a review.
pub fn share_said(card: ShareCard) {
    drop(outlive(said::share_said(card)));
}

/// Makes every "Share" work, for everything under the component that calls it, which draws [`ShareSheet`] too.
pub fn use_sharer() {
    use_context_provider(Sharing::new);
    let share = use_callback(share_said);
    use_context_provider(|| Sharer(share));
}
