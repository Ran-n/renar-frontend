/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.035997
+ Revised: 	2026/12/25 02:50:46.035997
*/

//! A theme as a code or a file to hand to somebody else, and reading one back. Whatever comes in is checked first: it
//! was written by someone else.

use std::collections::BTreeMap;

use base64::Engine;
use base64::alphabet::URL_SAFE;
use base64::engine::{DecodePaddingMode, GeneralPurpose, GeneralPurposeConfig};
use renar_model_theme::{ACCENTS, Custom, Hex, Mode, ROLES};
use serde::{Deserialize, Serialize};

const CODE: GeneralPurpose = GeneralPurpose::new(
    &URL_SAFE,
    GeneralPurposeConfig::new().with_decode_padding_mode(DecodePaddingMode::Indifferent),
);

type Colours = BTreeMap<String, String>;

/// What is handed on: a theme without its number.
#[derive(Serialize, Deserialize)]
struct Shared {
    #[serde(default)]
    label: String,
    #[serde(default = "dark")]
    mode: Mode,
    seed_color: String,
    #[serde(default)]
    accents: Option<Colours>,
    #[serde(default)]
    theme_colors: Option<Colours>,
}

const fn dark() -> Mode {
    Mode::Dark
}

impl From<&Custom> for Shared {
    fn from(theme: &Custom) -> Self {
        Self {
            label: theme.name.clone(),
            mode: theme.mode,
            seed_color: theme.seed_color.clone(),
            accents: Some(theme.accents.clone()),
            theme_colors: Some(theme.theme_colors.clone()),
        }
    }
}

/// `theme` as a code to paste.
pub fn code(theme: &Custom) -> String {
    let text = serde_json::to_vec(&Shared::from(theme)).expect("a theme is plain data");
    CODE.encode(text)
}

/// `theme` as a file.
pub fn file(theme: &Custom) -> Vec<u8> {
    serde_json::to_vec_pretty(&Shared::from(theme)).expect("a theme is plain data")
}

/// The theme of a pasted code, or `None` when it isn't a whole, valid one.
pub fn from_code(pasted: &str) -> Option<Custom> {
    let code: String = pasted
        .chars()
        .filter(|letter| !letter.is_whitespace())
        .map(|letter| match letter {
            '+' => '-',
            '/' => '_',
            letter => letter,
        })
        .collect();
    from_file(&CODE.decode(code).ok()?)
}

/// The theme in a file, or `None` when it isn't a valid one.
pub fn from_file(bytes: &[u8]) -> Option<Custom> {
    let shared: Shared = serde_json::from_slice(bytes).ok()?;
    Hex::whole(&shared.seed_color)?;
    Some(Custom {
        id: None,
        name: shared.label,
        mode: shared.mode,
        seed_color: shared.seed_color,
        theme_colors: checked(shared.theme_colors, &ROLES)?,
        accents: checked(shared.accents, &ACCENTS)?,
    })
}

/// `colours` when each has a name of `known` and is a colour.
fn checked(colours: Option<Colours>, known: &[&str]) -> Option<Colours> {
    let colours = colours.unwrap_or_default();
    let is_valid = |(name, colour): (&String, &String)| {
        known.contains(&name.as_str()) && Hex::whole(colour).is_some()
    };
    colours.iter().all(is_valid).then_some(colours)
}

#[cfg(test)]
mod tests {
    use renar_model_theme::{Custom, Mode};

    use super::{code, file, from_code, from_file};

    fn sea() -> Custom {
        Custom {
            id: None,
            name: "Mar e céu".into(),
            mode: Mode::Light,
            seed_color: "#336699".into(),
            theme_colors: [("primary".to_owned(), "#0000ff".to_owned())].into(),
            accents: [("blue".to_owned(), "#112233".to_owned())].into(),
        }
    }

    #[test]
    fn a_shared_theme_comes_back_the_same_without_its_number() {
        let numbered = Custom {
            id: Some(4),
            ..sea()
        };
        assert_eq!(from_code(&code(&numbered)), Some(sea()));
        assert_eq!(from_file(&file(&numbered)), Some(sea()));
        let wrapped = format!(" {}\n", code(&sea()).trim_end_matches('='));
        assert_eq!(from_code(&wrapped), Some(sea()));
    }

    #[test]
    fn a_code_of_the_flet_app_is_read() {
        let made_there = "eyJsYWJlbCI6IlNlYSIsIm1vZGUiOiJkYXJrIiwic2VlZF9jb2xvciI6IiMzMzY2OTkiLCJhY2NlbnRzIjp7fSwidGhlbWVfY29sb3JzIjp7fX0=";
        let theme = from_code(made_there).expect("a theme");
        assert_eq!((theme.name.as_str(), theme.mode), ("Sea", Mode::Dark));
    }

    #[test]
    fn anything_the_builder_can_t_show_is_refused() {
        for wrong in [
            r##"{"seed_color": "#fff"}"##,
            r##"{"seed_color": "red"}"##,
            r##"{"label": "x"}"##,
            r##"{"seed_color": "#336699", "mode": "purple"}"##,
            r##"{"seed_color": "#336699", "label": 3}"##,
            r##"{"seed_color": "#336699", "accents": {"pink": "#336699"}}"##,
            r##"{"seed_color": "#336699", "theme_colors": {"primary": "#33669900"}}"##,
            "[]",
            "",
        ] {
            assert_eq!(from_file(wrong.as_bytes()), None, "{wrong}");
        }
        let least = from_file(br##"{"seed_color": "#336699", "accents": null}"##);
        assert_eq!(
            least.map(|theme| (theme.name, theme.mode)),
            Some((String::new(), Mode::Dark))
        );
        assert_eq!(from_code("not a code"), None);
    }
}
