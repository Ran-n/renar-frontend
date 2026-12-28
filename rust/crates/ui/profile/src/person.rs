/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:33.141781
+ Revised: 	2026/12/28 07:30:14.433130
*/

//! How a person is shown: the picture with its ring, the name in its colour, the badges, and the header over a picture
//! of their own.

use dioxus::prelude::*;
use renar_model_api::User;
use renar_model_theme::{Hex, Mode, readable_in_app};
use renar_ui_shared::{Icon, Picture, Symbol, Theme, use_words};

/// The crown of premium. The badges are fixed artwork, the same in every theme.
pub const PREMIUM: &str = include_str!("art/premium.svg");
const VERIFIED: &str = include_str!("art/verified.svg");
const TESTER: &str = include_str!("art/tester.svg");
/// The lightest a header's picture can be under its shade.
const SHADED: Hex = Hex([0x66; 3]);

/// What others see of a person.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Face {
    /// The username.
    pub name: String,
    /// The picture's path.
    pub avatar: Option<String>,
    /// The colour around the picture.
    pub ring: Option<String>,
    /// The colour of the name.
    pub colour: Option<String>,
    /// The path of the picture behind the header.
    pub background: Option<String>,
    /// `premium` or `verified`.
    pub badge: Option<String>,
    /// Writes reviews.
    pub is_reviewer: bool,
    /// Helped to test before the release.
    pub is_tester: bool,
}

impl From<&User> for Face {
    /// The server keeps answering the reader's own colours and background after premium ends; nobody else sees them.
    fn from(user: &User) -> Self {
        let own = |value: &Option<String>| value.clone().filter(|_| user.is_premium);
        Self {
            name: user.username.clone(),
            avatar: user.avatar.clone(),
            ring: own(&user.ring_color),
            colour: own(&user.name_color),
            background: own(&user.background).filter(|path| !path.is_empty()),
            badge: user.badge.clone(),
            is_reviewer: user.is_reviewer,
            is_tester: user.is_tester,
        }
    }
}

/// Whether `theme` is light or dark.
#[must_use]
pub fn mode_of(theme: &Theme) -> Mode {
    let light = match theme {
        Theme::BuiltIn(theme) => theme.light,
        Theme::Custom(theme) => return theme.mode,
    };
    if light { Mode::Light } else { Mode::Dark }
}

fn colour(text: Option<&String>) -> Option<Hex> {
    text.and_then(|text| text.parse().ok())
}

/// The class that draws a glow behind `colour` when it could vanish.
fn halo(colour: Option<Hex>) -> &'static str {
    match colour {
        Some(colour) if colour.needs_halo() => "profile-halo",
        _ => "",
    }
}

/// The picture, or the name's first letter, in a circle of `radius` pixels.
#[component]
pub fn Avatar(face: Face, radius: u32) -> Element {
    let ring = colour(face.ring.as_ref());
    let around = ring.map(|ring| {
        let (gap, width) = ((radius / 12).max(1), (radius / 10).max(2));
        format!(
            "padding: {gap}px; border-width: {width}px; border-style: solid; border-color: {ring};"
        )
    });
    let (side, letter) = (radius * 2, (radius * 3 / 4).max(12));
    let first = face.name.chars().next().unwrap_or('?').to_uppercase();
    rsx! {
        span { class: "profile-ring {halo(ring)}", style: around,
            span { class: "profile-avatar", style: "width: {side}px; height: {side}px; font-size: {letter}px;",
                if face.avatar.is_some() {
                    Picture { path: face.avatar.clone(), fallback: Symbol::Person }
                } else {
                    "{first}"
                }
            }
        }
    }
}

/// The name in its colour, `size` pixels tall, and the badges after it. `on_picture` is for one over a header's picture.
#[component]
pub fn Username(face: Face, size: u32, #[props(default)] on_picture: bool) -> Element {
    let theme = use_context::<Signal<Theme>>();
    let own = colour(face.colour.as_ref());
    let shown = own.map(|own| {
        let readable = if on_picture {
            own.readable_on(SHADED)
        } else {
            readable_in_app(own, mode_of(&theme.read()))
        };
        format!("color: {readable};")
    });
    let badge = (size * 9 / 11).max(14);
    rsx! {
        span { class: "profile-name", style: "font-size: {size}px;",
            b { class: halo(own), style: shown, dir: "auto", {face.name.clone()} }
            Badges { face, size: badge }
        }
    }
}

#[component]
fn Badges(face: Face, size: u32) -> Element {
    let words = use_words();
    rsx! {
        match face.badge.as_deref() {
            Some("verified") => rsx! { Verified { size } },
            Some("premium") => rsx! { Badge { art: PREMIUM, size, label: words.tr("Premium") } },
            _ => rsx! {},
        }
        if face.is_reviewer {
            span { class: "profile-badge profile-reviewer", role: "img", aria_label: words.tr("Reviewer"),
                Icon { symbol: Symbol::Star, size }
            }
        }
        if face.is_tester {
            Badge { art: TESTER, size, label: words.tr("First crew") }
        }
    }
}

/// A badge's artwork, `size` pixels square, named by `label` for a screen reader.
#[component]
pub fn Badge(art: &'static str, size: u32, label: String) -> Element {
    rsx! {
        span { class: "profile-badge", role: "img", aria_label: label, style: "width: {size}px; height: {size}px;",
            dangerous_inner_html: art,
        }
    }
}

/// The verified mark, `size` pixels square.
#[component]
pub fn Verified(size: u32) -> Element {
    let words = use_words();
    rsx! { Badge { art: VERIFIED, size, label: words.tr("Verified") } }
}

/// Under a tester's name: what the sailboat beside it is for.
#[component]
pub fn CrewLine(face: Face) -> Element {
    let words = use_words();
    rsx! {
        if face.is_tester {
            p { class: "dim", {words.tr("First crew: helped test Renar before its release")} }
        }
    }
}

/// The top of a profile, over the person's own background when they have one.
#[component]
pub fn Header(face: Face, children: Element) -> Element {
    rsx! {
        div { class: if face.background.is_some() { "profile-header profile-pictured" } else { "profile-header" },
            if face.background.is_some() {
                Picture { path: face.background.clone(), fallback: Symbol::Person }
                div { class: "profile-shade" }
            }
            div { class: "profile-front", {children} }
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;

    use super::Face;

    fn user() -> User {
        User {
            username: "reader".into(),
            is_premium: true,
            is_tester: true,
            ring_color: Some("#336699".into()),
            name_color: Some("#993366".into()),
            background: Some("/images/a".into()),
            ..User::default()
        }
    }

    #[test]
    fn the_colours_go_when_premium_ends_and_the_crew_s_badge_stays() {
        let with = Face::from(&user());
        assert_eq!(with.ring.as_deref(), Some("#336699"));
        assert_eq!(with.background.as_deref(), Some("/images/a"));
        let without = Face::from(&User {
            is_premium: false,
            ..user()
        });
        assert_eq!(
            (without.ring, without.colour, without.background),
            (None, None, None)
        );
        assert!(without.is_tester);
    }
}
