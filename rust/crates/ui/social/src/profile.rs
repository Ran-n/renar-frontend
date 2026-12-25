/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.525037
+ Revised: 	2026/12/25 10:20:10.143697
*/

//! Another reader's profile: who they are, their badges and what they saved.

use dioxus::prelude::*;
use renar_model_api::PublicUser;
use renar_model_i18n::fill;
use renar_platform_api::Post;
use renar_ui_profile::{Avatar, CrewLine, Header, Username};
use renar_ui_shared::{Change, Changes, Icon, IconButton, Loading, Nav, Screen, Symbol, use_words};
use renar_ui_stats::{BadgeShelf, Failure, Page, Scroll, use_fresh, watch_time};
use renar_ui_talk::{BlockDialog, ReportDialog, Reported};
use renar_ui_watch::use_here;

use crate::face::face_of;
use crate::follow::{FollowButton, Follows};
use crate::library::Library;
use crate::person::Person;
use crate::wording::profile_counts;

/// What the reader is asked on top of the profile.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Asking {
    Nothing,
    /// The menu, which reports or goes on to blocking.
    Menu,
    Block,
}

/// The profile of the person called `username`.
#[component]
pub fn UserScreen(username: String) -> Element {
    let _here = use_here();
    let words = use_words();
    let person = use_hook(|| Person::new(username.clone()));
    let mut asking = use_signal(|| Asking::Nothing);
    use_fresh(Screen::User(username), move || person.load());
    let user = person.user.read().clone();
    let other = user.filter(|user| !user.is_me && !person.is_suspended());
    let menu = other.is_some().then(|| {
        rsx! {
            IconButton { symbol: Symbol::More, label: "More options", onclick: move |_| asking.set(Asking::Menu) }
        }
    });
    rsx! {
        Page { title: words.tr("Profile"), actions: menu,
            Body { person }
            if let Some(user) = other {
                Question { person, user, asking }
            }
        }
    }
}

#[component]
fn Body(person: Person) -> Element {
    let words = use_words();
    let user = person.user.read().clone();
    let problem = person.problem.read().clone();
    if person.is_suspended() {
        return rsx! {
            main { class: "message",
                Icon { symbol: Symbol::Blocked, size: 48 }
                p { role: "status", class: "social-suspended", {words.tr("This account is suspended")} }
            }
        };
    }
    match (user, problem) {
        (Some(user), _) => rsx! {
            Scroll { list: person.library,
                About { person, user: user.clone() }
                BadgeShelf { user: user.id }
                Library { list: person.library }
            }
        },
        (None, Some(error)) => rsx! {
            main { class: "page stats-page",
                Failure { text: words.error(&error), onretry: move |()| person.load() }
            }
        },
        (None, None) => rsx! { Loading {} },
    }
}

/// The top of the profile.
#[component]
fn About(person: Person, user: PublicUser) -> Element {
    let words = use_words();
    let lang = words.lang();
    let face = face_of(&user);
    let on_picture = face.background.is_some();
    let time = watch_time(user.total_watch_minutes, lang);
    let mut known = person.user;
    let ondone = move |follows: Follows| {
        if let Some(user) = known.write().as_mut() {
            user.is_following = follows.into();
        }
        person.load();
    };
    rsx! {
        Header { face: face.clone(),
            Avatar { face: face.clone(), radius: 40 }
            Username { face: face.clone(), size: 24, on_picture }
            CrewLine { face }
            p { class: "dim", {profile_counts(&user, lang)} }
            p { class: "dim", {fill(words.tr("{time} watched"), &[("time", &time)])} }
            if !user.is_me {
                div { class: "social-follow",
                    FollowButton { user, ondone, ongone: move |()| person.suspend() }
                }
            }
        }
    }
}

/// The menu, or the question that follows it.
#[component]
fn Question(person: Person, user: PublicUser, asking: Signal<Asking>) -> Element {
    let nav = use_context::<Nav>();
    let changes = use_context::<Changes>();
    let (mut known, mut asking) = (person.user, asking);
    let onclose = move |()| asking.set(Asking::Nothing);
    match asking() {
        Asking::Nothing => rsx! {},
        Asking::Menu => rsx! {
            ReportDialog {
                post: Post::Profile(user.id), reported: user.reported_by_me, onclose,
                onreported: move |reported: Reported| {
                    if let Some(user) = known.write().as_mut() {
                        user.reported_by_me = reported.into();
                    }
                },
                onblock: move |()| asking.set(Asking::Block),
            }
        },
        Asking::Block => rsx! {
            BlockDialog {
                user: user.id, username: user.username, onclose,
                // nobody sees the profile of someone they blocked, nor what they wrote
                onblocked: move |()| {
                    nav.back();
                    changes.note(Change::Everything);
                },
            }
        },
    }
}
