/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.342578
+ Revised: 	2026/12/28 07:30:13.520576
*/

//! How far the season and the whole series are, in the style the reader picked.

use std::f64::consts::TAU;

use dioxus::prelude::*;
use renar_ui_shared::{Words, use_words};

use crate::colours::{ProgressColours, Tint};
use crate::hero::Place;
use crate::progress::{ProgressStyle, percent};

/// Both figures in one shape; one that isn't known is left out.
#[component]
pub fn Indicator(
    style: ProgressStyle,
    season: Option<f64>,
    series: Option<f64>,
    colours: ProgressColours,
    place: Place,
) -> Element {
    let ProgressColours {
        season: season_tint,
        series: series_tint,
        ..
    } = colours;
    let said = in_words([season, series], use_words());
    let season = season.map(|share| (share, season_tint));
    let series = series.map(|share| (share, series_tint));
    match style {
        ProgressStyle::Rings => rsx! { Rings { season, series, place, said } },
        ProgressStyle::Capsule => rsx! { Capsule { season, series, place, said } },
        ProgressStyle::Chips => rsx! { Chips { season, series, place, said } },
    }
}

/// Both figures for a screen reader, which can't tell one shape or colour from the other.
fn in_words(figures: [Option<f64>; 2], words: Words) -> String {
    let names = [words.tr("Season progress"), words.tr("Series progress")];
    let known = names.into_iter().zip(figures);
    let said = known.filter_map(|(name, share)| Some(format!("{name}: {}", percent(share?))));
    said.collect::<Vec<_>>().join(", ")
}

type Figure = Option<(f64, Tint)>;

/// The edge of a shape, when one of its colours needs it.
fn edge(figures: [&Figure; 2]) -> String {
    let mut rims = figures.into_iter().flatten();
    let rim = rims.find_map(|(_, tint)| tint.rim.as_deref());
    rim.map_or_else(String::new, |rim| format!("box-shadow: 0 0 0 1px {rim}"))
}

/// A ring's line, in pixels.
#[derive(Debug, Clone, Copy, PartialEq)]
struct Ring {
    radius: f64,
    width: f64,
}

impl Ring {
    /// The dashes that draw `share` of it.
    fn dashes(self, share: f64) -> String {
        let around = TAU * self.radius;
        format!("{:.2} {around:.2}", around * share)
    }
}

/// The size of the badge, and its outer and inner ring.
const fn rings(place: Place) -> (u32, Ring, Ring) {
    match place {
        Place::Hero => (
            64,
            Ring {
                radius: 30.0,
                width: 4.0,
            },
            Ring {
                radius: 20.0,
                width: 8.0,
            },
        ),
        Place::Row => (
            34,
            Ring {
                radius: 15.75,
                width: 2.5,
            },
            Ring {
                radius: 10.5,
                width: 4.0,
            },
        ),
    }
}

/// The series around, the season inside.
#[component]
fn Rings(season: Figure, series: Figure, place: Place, said: String) -> Element {
    let (size, outer, inner) = rings(place);
    let edge = match place {
        Place::Hero => String::new(),
        Place::Row => edge([&season, &series]),
    };
    let middle = f64::from(size) / 2.0;
    let drawn = [(outer, series), (inner, season)];
    let drawn = drawn
        .into_iter()
        .filter_map(|(ring, figure)| Some((ring, figure?)));
    rsx! {
        div { class: if place == Place::Hero { "home-rings over" } else { "home-rings" }, style: "{edge}", role: "img", aria_label: said,
            svg { width: size, height: size, view_box: "0 0 {size} {size}", "aria-hidden": "true",
                for (ring , (share , tint)) in drawn {
                    circle { class: "home-trough", cx: middle, cy: middle, r: ring.radius, stroke_width: ring.width }
                    circle {
                        cx: middle, cy: middle, r: ring.radius, stroke_width: ring.width, stroke: tint.fill,
                        stroke_dasharray: ring.dashes(share),
                    }
                }
            }
        }
    }
}

/// One pill in two halves, the season over the series. They are parts of different wholes, so neither may cover the
/// other.
#[component]
fn Capsule(season: Figure, series: Figure, place: Place, said: String) -> Element {
    let edge = edge([&season, &series]);
    rsx! {
        div { class: if place == Place::Hero { "home-capsule over" } else { "home-capsule" }, style: "{edge}", role: "img",
            aria_label: said,
            for (share , tint) in [season, series].into_iter().flatten() {
                div { i { style: "width: {share * 100.0}%; background-color: {tint.fill}" } }
            }
        }
    }
}

#[component]
fn Chips(season: Figure, series: Figure, place: Place, said: String) -> Element {
    rsx! {
        div { class: if place == Place::Hero { "home-percents over" } else { "home-percents" }, role: "img", aria_label: said,
            for (share , tint) in [season, series].into_iter().flatten() {
                span { style: chip_style(&tint, place),
                    i { style: "background-color: {tint.fill}; {rim_of(&tint)}" }
                    {percent(share)}
                }
            }
        }
    }
}

fn rim_of(tint: &Tint) -> String {
    let rim = tint.rim.as_deref();
    rim.map_or_else(String::new, |rim| format!("box-shadow: 0 0 0 1px {rim};"))
}

/// Over a picture a chip has the stylesheet's dark ground: its own thin one would leave the text to whatever is behind.
fn chip_style(tint: &Tint, place: Place) -> String {
    if place == Place::Hero {
        return format!("color: {};", tint.over_picture);
    }
    let glow = tint.glow.as_deref();
    let glow = glow.map_or_else(String::new, |glow| {
        let around = ["-1px -1px", "1px -1px", "-1px 1px", "1px 1px"];
        let around = around.map(|at| format!("{at} 3px {glow}")).join(", ");
        format!("text-shadow: {around};")
    });
    format!(
        "background-color: {}; color: {}; {} {glow}",
        tint.soft,
        tint.text,
        rim_of(tint)
    )
}

#[cfg(test)]
mod tests {
    use renar_model_theme::{BuiltIn, Hex, Look};

    use dioxus::prelude::*;
    use renar_model_i18n::Lang;
    use renar_ui_shared::Words;

    use super::{Ring, chip_style, edge, in_words};
    use crate::colours::Tint;
    use crate::hero::Place;

    fn tint(colour: [u8; 3]) -> Tint {
        Tint::new(Hex(colour), &Look::from(BuiltIn::default_one()))
    }

    #[component]
    fn Said() -> Element {
        let words = Words::new(use_signal(|| Lang::English));
        let both = in_words([Some(0.5), Some(0.321)], words);
        assert_eq!(both, "Season progress: 50%, Series progress: 32%");
        assert_eq!(in_words([None, Some(1.0)], words), "Series progress: 100%");
        rsx! {}
    }

    #[test]
    fn a_screen_reader_hears_which_figure_is_which() {
        VirtualDom::new(Said).rebuild_in_place();
    }

    #[test]
    fn a_ring_draws_its_share_of_the_way_around() {
        let ring = Ring {
            radius: 10.0,
            width: 4.0,
        };
        assert_eq!(ring.dashes(0.5), "31.42 62.83");
        assert_eq!(ring.dashes(0.0), "0.00 62.83");
    }

    #[test]
    fn a_shape_has_an_edge_when_either_colour_could_vanish() {
        let (white, red) = (Some((0.5, tint([255; 3]))), Some((0.5, tint([255, 0, 0]))));
        assert!(edge([&red, &white]).contains("box-shadow"));
        assert_eq!(edge([&red, &None]), "");
    }

    #[test]
    fn a_chip_over_a_picture_has_light_text_in_a_light_theme_too() {
        let light = Look::from(BuiltIn::named("gruvbox_light").expect("a theme"));
        for accent in ["accent_yellow", "accent_blue"] {
            let tint = Tint::new(light.get(accent), &light);
            let text: Hex = tint.over_picture.parse().expect("a colour");
            assert!(text.contrast(Hex([0x39; 3])) >= 4.5, "{accent}: {text}");
            assert_eq!(chip_style(&tint, Place::Hero), format!("color: {text};"));
        }
    }

    #[test]
    fn a_white_chip_glows_and_a_red_one_doesnt() {
        assert!(chip_style(&tint([255; 3]), Place::Row).contains("text-shadow"));
        assert!(!chip_style(&tint([0xe5, 0x73, 0x73]), Place::Row).contains("text-shadow"));
    }
}
