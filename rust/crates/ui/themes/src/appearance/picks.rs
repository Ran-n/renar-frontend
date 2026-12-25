/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.052039
+ Revised: 	2026/12/25 10:20:10.581322
*/

//! Picking a colour of the account: it shows at once, and goes back when the server refuses it.

use std::collections::BTreeMap;

use dioxus::prelude::*;
use renar_model_api::{PremiumStyle, User};
use renar_platform_api::Api;
use renar_ui_auth::{ended, remember_saved};
use renar_ui_shared::{Toasts, Words, use_words};

/// What a colour is for.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum For {
    /// A status, by the server's word for it.
    Status(&'static str),
    /// A countdown, by the server's word for how far it is.
    Countdown(&'static str),
}

impl For {
    /// The colour `user` has for it.
    pub fn of(self, user: &User) -> Option<String> {
        let (colours, name) = match self {
            Self::Status(name) => (&user.status_colors, name),
            Self::Countdown(name) => (&user.countdown_colors, name),
        };
        colours.as_ref()?.get(name).cloned()
    }

    fn change(self, colour: Option<String>) -> PremiumStyle {
        let (Self::Status(name) | Self::Countdown(name)) = self;
        let one = Some(Some(BTreeMap::from([(name.to_owned(), colour)])));
        match self {
            Self::Status(_) => PremiumStyle {
                status_colors: one,
                ..PremiumStyle::default()
            },
            Self::Countdown(_) => PremiumStyle {
                countdown_colors: one,
                ..PremiumStyle::default()
            },
        }
    }
}

/// The colour being saved, if any: one at a time, whichever it is for.
#[derive(Clone, Copy, PartialEq)]
pub struct Picks {
    saving: Signal<Option<(For, Option<String>)>>,
    words: Words,
}

pub fn use_picks() -> Picks {
    Picks {
        saving: use_signal(|| None),
        words: use_words(),
    }
}

impl Picks {
    /// The colour to show for `what`: the one being saved, or the one `user` has.
    pub fn colour(self, what: For, user: &User) -> Option<String> {
        match &*self.saving.read() {
            Some((saving, colour)) if *saving == what => colour.clone(),
            _ => what.of(user),
        }
    }

    /// Shows and saves `colour`; `None` returns to the theme's own.
    pub fn pick(mut self, what: For, colour: Option<String>) {
        if self.saving.peek().is_some() {
            let line = self.words.tr("Still saving the last change.");
            return consume_context::<Toasts>().complain(line);
        }
        let change = what.change(colour.clone());
        self.saving.set(Some((what, colour)));
        spawn(async move {
            let answer = consume_context::<Api>().update_premium_style(&change).await;
            match answer {
                Ok(user) => remember_saved(user),
                Err(error) if ended(&error) => return,
                Err(error) => consume_context::<Toasts>().complain(self.words.error(&error)),
            }
            self.saving.set(None);
        });
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;

    use super::For;

    #[test]
    fn only_the_colour_picked_is_sent_and_none_clears_it() {
        let json = |what: For, colour: Option<&str>| {
            let change = what.change(colour.map(str::to_owned));
            serde_json::to_string(&change).expect("plain data")
        };
        assert_eq!(
            json(For::Status("paused"), Some("#336699")),
            r##"{"status_colors":{"paused":"#336699"}}"##
        );
        assert_eq!(
            json(For::Countdown("soon"), None),
            r#"{"countdown_colors":{"soon":null}}"#
        );
    }

    #[test]
    fn a_colour_is_read_from_its_own_list() {
        let user = User {
            status_colors: Some([("paused".to_owned(), "#336699".to_owned())].into()),
            ..User::default()
        };
        assert_eq!(For::Status("paused").of(&user).as_deref(), Some("#336699"));
        assert_eq!(For::Status("watching").of(&user), None);
        assert_eq!(For::Countdown("paused").of(&user), None);
    }
}
