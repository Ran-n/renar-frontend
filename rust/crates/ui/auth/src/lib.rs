/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:21:53.979056
+ Revised: 	2026/12/29 09:25:36.631436
*/

//! Signing up, signing in and what comes with it: confirming the address, the authenticator, and the welcome tour.

mod account;
mod authenticator;
mod confirm;
mod consent;
mod draft;
mod frame;
mod fresh;
mod human;
mod kept;
mod qr;
mod recovery;
mod reminder;
mod saved;
mod set_up;
mod sign_in;
mod sign_up;
mod typed;
mod username;
mod welcome;

pub use account::{
    Asked, amend, ended, first_screen, go_in, language_change, leave, refresh, remember, sign_out,
};
pub use authenticator::AuthenticatorScreen;
pub use confirm::{ConfirmEmailScreen, wants_code};
pub use frame::SERVER;
pub use fresh::{Fresh, fresh};
pub use kept::{load as kept_account, opening_screen};
pub use recovery::RecoveryCodes;
pub use reminder::{ConfirmReminder, confirming};
pub use saved::{code_sent, in_turn, remember_saved, save, type_again};
pub use set_up::SetUp;
pub use sign_in::SignInScreen;
pub use sign_up::SignUpScreen;
pub use welcome::{WelcomeScreen, landing};

/// These screens' own rules, on top of the shared ones.
pub const STYLES: &str = include_str!("styles.css");
