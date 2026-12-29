/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.603738
+ Revised: 	2026/12/29 16:29:19.921008
*/

//! The settings that are on or off: some the account's, one this device's.

use dioxus::prelude::*;
use renar_model_api::{ProfileUpdate, User};
use renar_platform_settings::Settings;
use renar_ui_auth::ended;
use renar_ui_shared::{Change, Changes, Symbol, Toasts, Words, use_words};

use crate::account::save;
use crate::tiles::SwitchRow;

/// Whether share cards carry the reader's own rating, by account.
const OWN_RATING: &str = "renar.share.own_rating";

/// A setting the account keeps.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Choice {
    /// The app opens on Home, not on the Library.
    OpenOnHome,
    /// Home starts with a large card.
    Hero,
    /// Titles go by their original name.
    OriginalTitles,
    /// Episodes that leaked count as out.
    Leaks,
}

impl Choice {
    const fn symbol(self) -> Symbol {
        match self {
            Self::OpenOnHome => Symbol::HomeOutline,
            Self::Hero => Symbol::PlayOutline,
            Self::OriginalTitles => Symbol::Subtitles,
            Self::Leaks => Symbol::Droplet,
        }
    }

    fn words(self, words: Words) -> (&'static str, &'static str) {
        match self {
            Self::OpenOnHome => (
                words.tr("Open on Home"),
                words.tr("Launch into Home instead of Library."),
            ),
            Self::Hero => (
                words.tr("Continue-watching hero"),
                words.tr(
                    "Show a large featured card for your most recent watch at the top of Home.",
                ),
            ),
            Self::OriginalTitles => (
                words.tr("Show original titles"),
                words.tr("Always show each title in its original language instead of yours."),
            ),
            Self::Leaks => (
                words.tr("Leaked episodes"),
                words.tr(
                    "Episodes that got out before their air date show on Home and can be marked.",
                ),
            ),
        }
    }

    const fn of(self, user: &User) -> bool {
        match self {
            Self::OpenOnHome => user.home_on_launch,
            Self::Hero => user.home_hero_enabled,
            Self::OriginalTitles => user.show_original_titles,
            Self::Leaks => matches!(user.shows_leaks, Some(true)),
        }
    }

    /// The save that sets it to `on`.
    fn change(self, on: Option<bool>) -> ProfileUpdate {
        let nothing = ProfileUpdate::default();
        match self {
            Self::OpenOnHome => ProfileUpdate {
                home_on_launch: on,
                ..nothing
            },
            Self::Hero => ProfileUpdate {
                home_hero_enabled: on,
                ..nothing
            },
            Self::OriginalTitles => ProfileUpdate {
                show_original_titles: on,
                ..nothing
            },
            Self::Leaks => ProfileUpdate {
                shows_leaks: on,
                ..nothing
            },
        }
    }
}

/// The switch of `choice`. It moves at once, and back when the server doesn't take it.
#[component]
pub fn AccountSwitch(choice: Choice, user: User) -> Element {
    let words = use_words();
    let mut saving = use_signal(|| None::<bool>);
    let (title, about) = choice.words(words);
    let flip = move |on: bool| {
        let toasts = consume_context::<Toasts>();
        if saving.peek().is_some() {
            return toasts.complain(words.tr("Still saving the last change."));
        }
        saving.set(Some(on));
        let sent = save(choice.change(Some(on)));
        spawn(async move {
            let answer = sent.await;
            saving.set(None);
            match answer {
                Ok(_) if choice == Choice::OpenOnHome => {}
                Ok(_) => consume_context::<Changes>().note(Change::Everything), // the titles, or Home, look different
                Err(error) if ended(&error) => {}
                Err(error) => toasts.complain(words.error(&error)),
            }
        });
    };
    rsx! {
        SwitchRow { lead: choice.symbol(), title, about, on: saving().unwrap_or_else(|| choice.of(&user)), onflip: flip }
    }
}

/// Whether account `user` puts its own rating on what it shares, instead of the average.
#[must_use]
pub fn own_rating(settings: &Settings, user: i64) -> bool {
    settings
        .get(&format!("{OWN_RATING}.{user}"))
        .unwrap_or_default()
}

/// The switch of the rating on share cards, which this device keeps for account `user`.
#[component]
pub fn OwnRatingSwitch(user: i64) -> Element {
    let words = use_words();
    let settings = use_context::<Settings>();
    let mut on = use_signal(|| own_rating(&settings, user));
    rsx! {
        SwitchRow {
            lead: Symbol::Grade, title: words.tr("My rating on share cards"),
            about: words.tr("Share images show your own rating instead of the community average."), on: on(),
            onflip: move |own: bool| {
                on.set(own);
                settings.set(&format!("{OWN_RATING}.{user}"), &own);
            },
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;

    use super::Choice;

    #[test]
    fn each_switch_reads_and_saves_its_own_setting_only() {
        let user = User {
            home_on_launch: true,
            ..User::default()
        };
        assert!(Choice::OpenOnHome.of(&user));
        assert!(!Choice::Leaks.of(&user), "off until it is turned on");
        assert!(!Choice::Hero.of(&user) && !Choice::OriginalTitles.of(&user));
        let change = Choice::Hero.change(Some(false));
        assert_eq!(change.home_hero_enabled, Some(false));
        assert_eq!(
            (change.home_on_launch, change.show_original_titles),
            (None, None)
        );
        let leaks = Choice::Leaks.change(Some(true));
        assert_eq!(
            (leaks.shows_leaks, leaks.home_hero_enabled),
            (Some(true), None)
        );
    }
}
