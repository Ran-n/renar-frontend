/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:13.635966
+ Revised: 	2026/12/29 21:51:38.488400
*/

//! What every screen shares: the look, the icons, pictures, and where the reader is.

mod account;
mod band;
mod card;
mod changes;
mod confirming;
mod dialog;
mod entries;
mod flags;
mod form;
mod half_done;
mod home_button;
mod icon;
mod languages;
mod lasting;
mod nav;
mod page;
mod picture;
mod progress;
mod refill;
mod removing;
mod sight;
mod spoken;
mod tabs;
#[cfg(any(test, feature = "testing"))]
pub mod testing;
mod theme;
mod toast;
mod unsent;
mod words;

pub use account::Account;
pub use band::grade_band;
pub use card::{Card, Tone};
pub use changes::{Change, Changes, use_changes};
pub use confirming::{Confirming, Password, Why};
pub use dialog::{Dialog, Dialogs, use_dialog_focus};
pub use entries::{newest, write_entry, written};
pub use form::{Field, Holds, Loading, Problem, Submit};
pub use half_done::{HalfDone, forget_half_done, half_done, use_half_done};
pub use home_button::HomeButton;
pub use icon::{Icon, IconButton, IdleIcon, Symbol};
pub use languages::{Flag, PickLanguage};
pub use lasting::{Turns, outlive, outlive_or, spawn_in, use_is_open, use_return};
pub use nav::{Layer, Nav, Opening, Screen, Trail, Within};
pub use page::{copy, system_is_light};
pub use picture::{PICTURES, Picture, picture_src, symbol_of};
pub use progress::{PageProgress, PosterProgress, percent, use_status_colours};
pub use refill::refill;
pub use removing::{AskToRemove, remove_from_library};
pub use sight::{rows_seen, rows_wanted};
pub use spoken::{
    device_languages, pick_language, saved_language, speak_like_the_account, use_marked_page,
    use_the_region_s_portuguese,
};
pub use tabs::{TABS, TabBar};
pub use theme::{Theme, colour_name, painted, painted_as_the_system};
pub use toast::{ToastLayer, Toasts};
pub use unsent::{Held, Unsent, unsent, use_at_the_end, use_unsent};
pub use words::{Words, said_of, use_words};

/// The one stylesheet, put into the page before its first frame.
pub const STYLES: &str = include_str!("styles.css");
/// Renar's mark.
pub const MARK: &str = include_str!("mark.svg");
