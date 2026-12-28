/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/26 18:59:30.256336
+ Revised: 	2026/12/28 20:29:59.123138
*/

//! The bar that says how far the reader is in a title, and the colour of each status. The colour alone never says it: a
//! screen reader hears where they are.

use std::collections::BTreeMap;

use dioxus::prelude::*;
use renar_model_api::{Kind, Progress, Standing, Status, User};
use renar_model_i18n::Lang;
use renar_model_theme::{Hex, Look};

use crate::{Account, Theme, use_words};

/// The colour of a status's bar.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
struct Paint {
    /// Over a picture, as it was chosen.
    over_picture: Hex,
    /// On the page: moved in lightness when it wouldn't show.
    on_page: Hex,
}

/// The colour of each status: the reader's own with premium, else the theme's.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct StatusColours(BTreeMap<Status, Paint>);

const fn accent(status: Status) -> &'static str {
    match status {
        Status::WantToWatch => "accent_blue",
        Status::Watching => "accent_yellow",
        Status::Paused | Status::Unknown => "accent_gray",
        Status::Completed => "accent_green",
        Status::Dropped => "accent_red",
    }
}

impl StatusColours {
    fn new(user: Option<&User>, look: &Look) -> Self {
        let premium = user.filter(|user| user.is_premium);
        let own = premium.and_then(|user| user.status_colors.as_ref());
        let trough = look.get("surface_container_highest");
        let every = Status::ALL.into_iter().chain([Status::Unknown]);
        let paints = every.map(|status| {
            let own: Option<Hex> = own
                .and_then(|colours| colours.get(status.wire()))
                .and_then(|colour| colour.parse().ok());
            let colour = own.unwrap_or_else(|| look.get(accent(status)));
            let paint = Paint {
                over_picture: colour,
                on_page: colour.readable_on(trough),
            };
            (status, paint)
        });
        Self(paints.collect())
    }

    fn of(&self, standing: Standing) -> Paint {
        self.0[&standing.painted_as()]
    }
}

/// Gives every screen the reader's [`StatusColours`], worked out again only when the account or the theme changes.
pub fn use_status_colours() {
    let account = use_context::<Account>();
    let theme = use_context::<Signal<Theme>>();
    let colours =
        use_memo(move || StatusColours::new(account.user().as_ref(), &theme.read().look()));
    use_context_provider(|| colours);
}

fn hundredths(share: f64) -> f64 {
    let most = if share < 1.0 { 99.0 } else { 100.0 };
    (share * 100.0).round_ties_even().min(most)
}

/// `share`, 0 to 1, as a whole percentage: 100 only for all of it.
#[must_use]
pub fn percent(share: f64) -> String {
    format!("{:.0}%", hundredths(share))
}

/// Where the reader is, in words: "Up to date", "Finished", or the percentage.
fn in_words(progress: Progress, kind: Kind, lang: Lang) -> String {
    match progress.standing {
        Standing::UpToDate => lang.tr("Up to date").to_owned(),
        Standing::At(Status::Completed) => lang.tr(Status::Completed.label_of(kind)).to_owned(),
        Standing::At(_) => percent(progress.share),
    }
}

#[component]
fn Bar(class: &'static str, progress: Progress, kind: Kind, colour: String) -> Element {
    let words = use_words();
    let (width, now) = (progress.share * 100.0, hundredths(progress.share));
    rsx! {
        div {
            class, role: "progressbar", aria_label: words.tr("Progress"), aria_valuemin: "0", aria_valuemax: "100",
            aria_valuenow: "{now:.0}", aria_valuetext: in_words(progress, kind, words.lang()),
            i { width: "{width}%", background_color: colour }
        }
    }
}

/// The bar at the foot of a poster, whose box holds it.
#[component]
pub fn PosterProgress(progress: Progress, kind: Kind) -> Element {
    let colours = use_context::<Memo<StatusColours>>();
    let colour = colours.read().of(progress.standing).over_picture;
    let class = if colour.needs_halo() {
        "track faint"
    } else {
        "track"
    };
    rsx! {
        Bar { class, progress, kind, colour: colour.to_string() }
    }
}

/// The bar on a title's own page.
#[component]
pub fn PageProgress(progress: Progress, kind: Kind) -> Element {
    let colours = use_context::<Memo<StatusColours>>();
    let colour = colours.read().of(progress.standing).on_page;
    rsx! {
        Bar { class: "line", progress, kind, colour: colour.to_string() }
    }
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use renar_model_api::{Kind, Progress, Standing, Status, User};
    use renar_model_i18n::Lang;
    use renar_model_theme::{BUILT_IN, BuiltIn, Hex, Look};

    use super::{StatusColours, in_words, percent};

    /// A reader who chose their own colours without being premium.
    fn user() -> User {
        User {
            status_colors: Some(BTreeMap::from([
                ("watching".into(), "#123456".into()),
                ("completed".into(), "#ff00ff".into()),
                ("paused".into(), "not a colour".into()),
            ])),
            ..User::default()
        }
    }

    fn premium() -> User {
        User {
            is_premium: true,
            ..user()
        }
    }

    fn colours(user: &User) -> StatusColours {
        StatusColours::new(Some(user), &Look::from(BuiltIn::default_one()))
    }

    #[test]
    fn a_reader_s_own_colours_count_only_while_premium_lasts() {
        let (free, premium) = (colours(&user()), colours(&premium()));
        let watching = Standing::At(Status::Watching);
        let own = Hex([0x12, 0x34, 0x56]);
        assert_eq!(premium.of(watching).over_picture, own);
        assert_ne!(free.of(watching).over_picture, own);
        let paused = Standing::At(Status::Paused);
        assert_eq!(premium.of(paused), free.of(paused), "a damaged one");
    }

    #[test]
    fn up_to_date_has_the_finished_colour_the_reader_s_own_too() {
        for colours in [colours(&user()), colours(&premium())] {
            let done = colours.of(Standing::UpToDate);
            assert_eq!(done, colours.of(Standing::At(Status::Completed)));
            assert_ne!(done, colours.of(Standing::At(Status::Watching)));
        }
        let own = colours(&premium()).of(Standing::UpToDate).over_picture;
        assert_eq!(own, Hex([0xff, 0, 0xff]));
    }

    #[test]
    fn every_bar_shows_on_the_page_in_every_theme() {
        for theme in BUILT_IN {
            let look = Look::from(theme);
            let colours = StatusColours::new(Some(&premium()), &look);
            let trough = look.get("surface_container_highest");
            for status in Status::ALL.into_iter().chain([Status::Unknown]) {
                let bar = colours.of(Standing::At(status)).on_page;
                assert!(bar.contrast(trough) >= 4.5, "{} {status:?}", theme.name);
            }
        }
    }

    #[test]
    fn a_bar_says_what_its_colour_means() {
        let said =
            |share, standing, kind| in_words(Progress { share, standing }, kind, Lang::English);
        assert_eq!(said(1.0, Standing::UpToDate, Kind::TvShow), "Up to date");
        let done = Standing::At(Status::Completed);
        assert_eq!(said(1.0, done, Kind::Film), "Finished");
        assert_eq!(said(1.0, done, Kind::Book), "Read");
        let going = Standing::At(Status::Watching);
        assert_eq!(said(0.75, going, Kind::TvShow), "75%");
    }

    #[test]
    fn a_percentage_is_whole_and_100_only_for_all_of_it() {
        assert_eq!(percent(0.324), "32%");
        assert_eq!(percent(1.0), "100%");
        assert_eq!(percent(0.0), "0%");
        assert_eq!(percent(299.0 / 300.0), "99%", "one is left");
    }
}
