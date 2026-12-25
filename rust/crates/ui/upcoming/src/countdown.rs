/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.160768
+ Revised: 	2026/12/25 02:50:47.160768
*/

//! How long until something comes out, or since it did: the words, and the colour that says how near it is.

use std::collections::BTreeMap;
use std::fmt::Write;

use dioxus::prelude::*;
use renar_model_i18n::{Lang, fill};
use renar_model_theme::{Hex, Look, Mode, readable_in_app};
use renar_ui_shared::{Account, Theme, use_words};

/// How near a day is.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Near {
    /// Today or tomorrow.
    Urgent,
    /// This week.
    Soon,
    /// Weeks or months away.
    Later,
    /// Out already.
    Past,
}

impl Near {
    const ALL: [Self; 4] = [Self::Urgent, Self::Soon, Self::Later, Self::Past];

    const fn of(days: i32) -> Self {
        match days {
            0 | 1 => Self::Urgent,
            2..=6 => Self::Soon,
            7.. => Self::Later,
            _ => Self::Past,
        }
    }

    /// The account's name for it, and its class on the page.
    const fn wire(self) -> &'static str {
        match self {
            Self::Urgent => "urgent",
            Self::Soon => "soon",
            Self::Later => "later",
            Self::Past => "past",
        }
    }
}

/// `days` in `size`s, a half going to the even number as the server's own counts do.
const fn in_units(days: i32, size: i32) -> i32 {
    let (whole, rest) = (days / size, days % size);
    if rest * 2 > size || (rest * 2 == size && whole % 2 == 1) {
        whole + 1
    } else {
        whole
    }
}

/// The words for `days` from today; below zero they are past.
fn wording(days: i32, lang: Lang) -> String {
    let counted = |text: &str, count: i32| fill(text, &[("n", &count.to_string())]);
    let either = |count: i32, one: &'static str, many: &'static str| {
        let text = if count > 1 { many } else { one };
        counted(lang.tr(text), count)
    };
    match days {
        0 => lang.tr("TODAY").to_owned(),
        1 => lang.tr("1 DAY").to_owned(),
        2..=6 => counted(lang.tr("{n} DAYS"), days),
        7..=29 => either(in_units(days, 7), "{n} WK", "{n} WKS"),
        30.. => either(in_units(days, 30), "{n} MO", "{n} MOS"),
        -1 => lang.tr("1 DAY AGO").to_owned(),
        -6..=-2 => counted(lang.tr("{n} DAYS AGO"), -days),
        -29..=-7 => either(in_units(-days, 7), "{n} WK AGO", "{n} WKS AGO"),
        -364..=-30 => either(in_units(-days, 30), "{n} MO AGO", "{n} MOS AGO"),
        _ => either(
            in_units(days.saturating_neg(), 365),
            "{n} YR AGO",
            "{n} YRS AGO",
        ),
    }
}

/// The colours the reader chose for the countdown, ready to paint. Empty ones are the theme's.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Pills([String; 4]);

impl Pills {
    /// Those in `colours` (`urgent`, `soon`, `later`, `past`, each a hex colour) on the surfaces of `look`.
    #[must_use]
    pub fn new(colours: &BTreeMap<String, String>, look: &Look) -> Self {
        Self(Near::ALL.map(|near| {
            let own = colours
                .get(near.wire())
                .and_then(|colour| colour.parse().ok());
            own.map(|colour| painted(colour, look)).unwrap_or_default()
        }))
    }

    fn style(&self, near: Near) -> &str {
        let [urgent, soon, later, past] = &self.0;
        match near {
            Near::Urgent => urgent,
            Near::Soon => soon,
            Near::Later => later,
            Near::Past => past,
        }
    }
}

/// The colour itself behind, and a shade of it that reads in front.
fn painted(colour: Hex, look: &Look) -> String {
    let mode = if look.light { Mode::Light } else { Mode::Dark };
    let shade = readable_in_app(colour, mode);
    let mut style = format!("--tint: {colour}; color: {shade};");
    if shade.needs_halo() {
        let glow = look.get("on_surface");
        write!(
            style,
            " text-shadow: -1px -1px 3px {glow}80, 1px -1px 3px {glow}80, -1px 1px 3px {glow}80, 1px 1px 3px {glow}80;"
        )
        .expect("a string takes any text");
    }
    style
}

/// The signed-in reader's own countdown colours, which only premium has.
#[must_use]
pub fn use_pills() -> Memo<Pills> {
    let account = use_context::<Account>();
    let theme = use_context::<Signal<Theme>>();
    use_memo(move || {
        let user = account.user().filter(|user| user.is_premium);
        let colours = user.and_then(|user| user.countdown_colors);
        colours.map_or_else(Pills::default, |colours| {
            Pills::new(&colours, &theme.read().look())
        })
    })
}

/// The countdown to something `days` away.
#[component]
pub fn Pill(days: i32, pills: ReadSignal<Pills>) -> Element {
    let words = use_words();
    let near = Near::of(days);
    let style = pills.read().style(near).to_owned();
    rsx! {
        span { class: "upcoming-pill {near.wire()}", style, {wording(days, words.lang())} }
    }
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use renar_model_i18n::Lang;
    use renar_model_theme::{BuiltIn, Look};

    use super::{Near, Pills, wording};

    fn words<const N: usize>(days: [i32; N]) -> [String; N] {
        days.map(|days| wording(days, Lang::English))
    }

    #[test]
    fn what_is_to_come_is_counted_in_days_weeks_and_months() {
        assert_eq!(words([0, 1, 2, 6]), ["TODAY", "1 DAY", "2 DAYS", "6 DAYS"]);
        assert_eq!(words([7, 10, 11, 29]), ["1 WK", "1 WK", "2 WKS", "4 WKS"]);
        assert_eq!(
            words([30, 44, 46, 400]),
            ["1 MO", "1 MO", "2 MOS", "13 MOS"]
        );
    }

    #[test]
    fn what_is_out_is_counted_up_to_years() {
        assert_eq!(
            words([-1, -6, -7, -29]),
            ["1 DAY AGO", "6 DAYS AGO", "1 WK AGO", "4 WKS AGO"]
        );
        assert_eq!(words([-30, -364]), ["1 MO AGO", "12 MOS AGO"]);
        assert_eq!(words([-365, -900]), ["1 YR AGO", "2 YRS AGO"]);
    }

    #[test]
    fn half_a_month_goes_to_the_even_number() {
        assert_eq!(
            words([45, 75, 105, 135]),
            ["2 MOS", "2 MOS", "4 MOS", "4 MOS"]
        );
    }

    #[test]
    fn the_nearer_the_day_the_stronger_the_colour() {
        let near = [0, 1, 2, 6, 7, 300, -1].map(Near::of);
        let expected = [
            Near::Urgent,
            Near::Urgent,
            Near::Soon,
            Near::Soon,
            Near::Later,
            Near::Later,
            Near::Past,
        ];
        assert_eq!(near, expected);
    }

    #[test]
    fn a_colour_of_the_reader_s_is_painted_and_anything_else_is_the_theme_s() {
        let look = Look::from(BuiltIn::default_one());
        let own = [
            ("urgent", "#ff0000"),
            ("soon", "red; }"),
            ("later", "#ffffff"),
        ];
        let own: BTreeMap<_, _> = own
            .map(|(near, colour)| (near.to_owned(), colour.to_owned()))
            .into();
        let pills = Pills::new(&own, &look);
        assert!(
            pills
                .style(Near::Urgent)
                .starts_with("--tint: #ff0000; color: #")
        );
        assert!(!pills.style(Near::Urgent).contains("shadow"));
        assert_eq!(pills.style(Near::Soon), "");
        assert!(
            pills.style(Near::Later).contains("text-shadow"),
            "white could vanish"
        );
        assert_eq!(pills.style(Near::Past), "");
    }
}
