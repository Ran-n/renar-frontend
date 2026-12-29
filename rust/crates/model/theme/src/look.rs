/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:19:06.516293
+ Revised: 	2026/12/29 18:00:33.792790
*/

//! Every colour a theme paints, by name.

use std::collections::BTreeMap;
use std::fmt::Write;

use material_colors::color::Argb;
use material_colors::hct::Hct;
use material_colors::scheme::Scheme;
use material_colors::scheme::variant::SchemeTonalSpot;

use crate::built_in::{BACKDROP_DARK, BACKDROP_LIGHT, PAGE_DARK, PAGE_LIGHT};
use crate::hex::Pole;
use crate::{BuiltIn, Custom, Hex, Mode, ROLES};

/// How much of a colour lies behind the text of a small mark, as the stylesheets draw it: the least and the most. Either
/// can be the harder one to read on, since a dark colour takes light from its ground and a light one gives it some.
const TINTS: [f64; 2] = [0.12, 0.16];

/// How much of the primary colour the row of something seen has.
const SEEN: f64 = 0.05;

/// The colours of a theme: `page`, Material's roles (`primary`, `on_surface`…), `accent_<colour>` for fills and
/// `text_<colour>` for the same as text, `text_primary` and `text_error`, `tinted_<role>` for the text of a mark thinly
/// filled with that role, `text_on_error`, and `banner` with `on_banner`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Look {
    /// Whether it is dark on light.
    pub light: bool,
    colours: BTreeMap<String, Hex>,
}

impl From<&BuiltIn> for Look {
    fn from(theme: &BuiltIn) -> Self {
        let mode = if theme.light { Mode::Light } else { Mode::Dark };
        let mut look = Self::seeded(mode, known(theme.seed), known(theme.page));
        for (role, colour) in theme.roles {
            look.set(role, known(colour));
        }
        let page = known(theme.page);
        let container = theme
            .roles
            .iter()
            .any(|(role, _)| *role == "primary_container");
        let banner = if container {
            (
                look.get("primary_container"),
                look.get("on_primary_container"),
            )
        } else {
            let away = if theme.light {
                Hex([0; 3])
            } else {
                Hex([255; 3])
            };
            (page.towards(look.far_pole(), 0.2), away)
        };
        look.set_banner(banner);
        let accents = theme
            .accents
            .iter()
            .map(|(key, colour)| (*key, known(colour)));
        let text: BTreeMap<_, _> = theme
            .text
            .iter()
            .map(|(key, colour)| (*key, known(colour)))
            .collect();
        look.finish(accents, &text);
        look
    }
}

impl From<&Custom> for Look {
    fn from(theme: &Custom) -> Self {
        let light = theme.mode == Mode::Light;
        let default = BuiltIn::default_one();
        let seed = theme
            .seed_color
            .parse()
            .unwrap_or_else(|_| known(default.seed));
        let mut look = Self::seeded(
            theme.mode,
            seed,
            known(if light { PAGE_LIGHT } else { PAGE_DARK }),
        );
        let mut text = BTreeMap::new();
        for role in ROLES {
            if let Some(Ok(colour)) = theme.theme_colors.get(role).map(|text| text.parse::<Hex>()) {
                look.set_own_role(role, colour);
                text.insert(role, colour.readable_on(look.backdrop()));
            }
        }
        let banner = seed.towards(look.far_pole(), 0.2);
        look.set_banner((banner, banner.text_on()));
        let accents = default.accents.iter().map(|(key, colour)| {
            let own = theme
                .accents
                .get(*key)
                .and_then(|colour| colour.parse().ok());
            (*key, own.unwrap_or_else(|| known(colour)))
        });
        look.finish(accents, &text);
        look
    }
}

impl Look {
    /// The scheme Material's rules make of `seed`.
    fn seeded(mode: Mode, seed: Hex, page: Hex) -> Self {
        let light = mode == Mode::Light;
        let [r, g, b] = seed.0;
        let source = Hct::new(Argb::new(255, r, g, b));
        let spot = SchemeTonalSpot::new(source, !light, None).scheme;
        let scheme = Scheme::from(spot.clone());
        let colours = scheme
            .into_iter()
            .map(|(role, colour)| (role, Hex([colour.red, colour.green, colour.blue])));
        let mut look = Self {
            light,
            colours: colours.collect(),
        };
        look.set("page", page);
        if light {
            // Flutter's version of the rules has these lighter than the crate's
            let palettes = [
                ("on_primary_container", &spot.primary_palette),
                ("on_secondary_container", &spot.secondary_palette),
                ("on_tertiary_container", &spot.tertiary_palette),
                ("on_error_container", &spot.error_palette),
            ];
            for (role, palette) in palettes {
                let colour = palette.tone(30);
                look.set(role, Hex([colour.red, colour.green, colour.blue]));
            }
        }
        look
    }

    /// One colour, by name.
    ///
    /// # Panics
    /// For a name no theme has.
    #[must_use]
    pub fn get(&self, name: &str) -> Hex {
        self.colours[name]
    }

    /// `colour` as the text of a mark thinly filled with that same colour.
    #[must_use]
    pub fn tinted(&self, colour: Hex) -> Hex {
        self.on_tint(colour, colour)
    }

    /// `text` moved until it reads on the grounds such a mark has: `fill`, thin, over a card.
    fn on_tint(&self, text: Hex, fill: Hex) -> Hex {
        let card = self.get("surface_container_highest");
        TINTS.into_iter().fold(text, |text, share| {
            text.readable_on(card.mixed_with(fill, share))
        })
    }

    /// The purple of small text on a row that was seen, whose ground has a little of the primary colour.
    #[must_use]
    pub fn purple_on_seen(&self) -> Hex {
        let ground = self.get("page").mixed_with(self.get("primary"), SEEN);
        self.get("text_purple").readable_on(ground)
    }

    /// The theme as CSS declarations: every colour as a variable (`--on-surface: #ebdbb2;`), and which of the mark's two
    /// drawings and of the system's own controls go with it.
    #[must_use]
    pub fn css(&self) -> String {
        let mut css = String::with_capacity(self.colours.len() * 32);
        for (name, colour) in &self.colours {
            let name = name.replace('_', "-");
            write!(css, "--{name}: {colour}; ").expect("a string takes any text");
        }
        let [r, g, b] = self.get("primary").0;
        let (scheme, on_light, on_dark) = if self.light {
            ("light", "inline", "none")
        } else {
            ("dark", "none", "inline")
        };
        write!(
            css,
            "--seen: rgb({r} {g} {b} / {SEEN}); --purple-on-seen: {}; --mark-on-light: {on_light}; --mark-on-dark: {on_dark}; \
             color-scheme: {scheme};",
            self.purple_on_seen()
        )
        .expect("a string takes any text");
        css
    }

    fn set(&mut self, name: &str, colour: Hex) {
        self.colours.insert(name.to_owned(), colour);
    }

    fn set_banner(&mut self, (fill, text): (Hex, Hex)) {
        self.set("banner", fill);
        self.set("on_banner", text);
    }

    /// A role a custom theme names, and the three that have to go with it.
    fn set_own_role(&mut self, role: &str, colour: Hex) {
        let near = match self.far_pole() {
            Pole::Black => Pole::White,
            Pole::White => Pole::Black,
        };
        let container = colour.towards(near, 0.55);
        self.set(role, colour);
        self.set(&format!("on_{role}"), colour.text_on());
        self.set(&format!("{role}_container"), container);
        self.set(&format!("on_{role}_container"), container.text_on());
    }

    /// The accents, and every colour that is used as text. `text` holds the shades the theme names for it.
    fn finish<'a>(
        &mut self,
        accents: impl Iterator<Item = (&'a str, Hex)>,
        text: &BTreeMap<&str, Hex>,
    ) {
        let backdrop = self.backdrop();
        for (key, colour) in accents {
            let shade = text.get(key).copied().unwrap_or(colour);
            self.set(&format!("accent_{key}"), colour);
            self.set(&format!("text_{key}"), shade.readable_on(backdrop));
        }
        for role in ["primary", "error"] {
            let shade = text.get(role).copied().unwrap_or_else(|| self.get(role));
            self.set(&format!("text_{role}"), shade);
        }
        let marks = [
            ("primary", "text_primary"),
            ("secondary", "secondary"),
            ("error", "text_error"),
            ("on_surface_variant", "on_surface_variant"),
        ];
        for (fill, text) in marks {
            let shade = self.on_tint(self.get(text), self.get(fill));
            self.set(&format!("tinted_{fill}"), shade);
        }
        let on_error = self.get("on_error").readable_on(self.get("error"));
        self.set("text_on_error", on_error);
    }

    /// The hardest surface its text has to read on.
    fn backdrop(&self) -> Hex {
        backdrop(if self.light { Mode::Light } else { Mode::Dark })
    }

    /// Where a surface goes to stand out from the page.
    const fn far_pole(&self) -> Pole {
        if self.light { Pole::Black } else { Pole::White }
    }
}

/// The hardest surface text has to read on in a theme of `mode`.
fn backdrop(mode: Mode) -> Hex {
    known(match mode {
        Mode::Light => BACKDROP_LIGHT,
        Mode::Dark => BACKDROP_DARK,
    })
}

/// A colour somebody chose (a name's, a status's), as text on the surfaces of a theme of `mode`.
#[must_use]
pub fn readable_in_app(colour: Hex, mode: Mode) -> Hex {
    colour.readable_on(backdrop(mode))
}

/// A colour of the built-in tables.
fn known(colour: &str) -> Hex {
    colour.parse().expect("themes.py writes hex colours")
}
