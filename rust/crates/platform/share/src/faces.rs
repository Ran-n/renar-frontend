/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:31:06.023081
+ Revised: 	2026/12/28 09:43:48.532854
*/

//! The letters of the cards by the face that draws them: that every text of the app is there, on any device, and what
//! becomes of what Poppins lacks. The device's fonts are stood in for by two fonts of plain blocks, so nothing here
//! depends on this computer's; `the_fonts_of_windows_write_every_script_the_cards_take` asks those too where they are.

use std::fs;

use renar_model_i18n::Lang;
use tempfile::TempDir;

use crate::device::{ANDROID, Device, WINDOWS};
use crate::font::{Fonts, Ink};
use crate::measure::{Faces, Measure, Weight};
use crate::text::{LineFit, wrap};

const WEIGHTS: [Weight; 4] = [
    Weight::Regular,
    Weight::Medium,
    Weight::SemiBold,
    Weight::ExtraBold,
];
/// What the app writes on its buttons and in its explanations, but never on a card.
const NEVER_ON_A_CARD: [char; 3] = ['→', '✓', 'ˈ'];

/// The fonts on a device that has `files`, each with the letters of the block font given.
fn fonts(files: &[(&str, &[u8])]) -> (TempDir, Fonts) {
    let folder = tempfile::tempdir().expect("a scratch folder");
    for (name, bytes) in files {
        fs::write(folder.path().join(name), bytes).expect("written");
    }
    let fonts = Fonts::with(Device::at(folder.path(), &WINDOWS)).expect("the fonts");
    (folder, fonts)
}

const USUAL: &[u8] = include_bytes!("../assets/tests/blocks.ttf");
const COLLECTION: &[u8] = include_bytes!("../assets/tests/blocks.ttc");
const BOLD: &[u8] = include_bytes!("../assets/tests/blocks-bold.ttf");

fn settled(fonts: &Fonts, text: &str) -> String {
    let mut text = text.to_owned();
    fonts.settle([&mut text]);
    text
}

fn near(one: f64, other: f64) -> bool {
    (one - other).abs() < 1e-6
}

#[test]
fn every_text_of_every_language_has_its_letters_without_the_device() {
    let (_folder, fonts) = fonts(&[]);
    for lang in Lang::ALL {
        for (english, text) in lang.table() {
            let texts = [
                (*english).to_owned(),
                (*text).to_owned(),
                text.to_uppercase(),
            ];
            let letters = texts.iter().flat_map(|text| text.chars());
            let said =
                letters.filter(|letter| !NEVER_ON_A_CARD.contains(letter) && *letter != '\n');
            let lacking: String = said.filter(|letter| !fonts.has(*letter)).collect();
            assert!(
                lacking.is_empty(),
                "{lacking} of {text:?} in {}",
                lang.tag()
            );
        }
    }
}

#[test]
fn a_circumflex_is_as_wide_as_its_letter_and_stands_over_it() {
    let (_folder, fonts) = fonts(&[]);
    for weight in WEIGHTS {
        let font = fonts.face(weight, 1000.0);
        let raised = font.ink("Ê").top - font.ink("E").top;
        for (accented, base) in "ĉĝĥĵŝĈĜĤĴŜ".chars().zip("cghjsCGHJS".chars()) {
            let (accented, base) = (accented.to_string(), base.to_string());
            assert!(near(font.width(&accented), font.width(&base)), "{accented}");
            let (over, under) = (font.ink(&accented), font.ink(&base));
            // the j's own dot is as high as a circumflex nearly is
            assert!(
                over.top >= under.top - 15.0,
                "{accented}: {over:?} {under:?}"
            );
            assert!(near(over.below, under.below), "{accented}");
            let is_capital = accented.to_lowercase() != accented;
            if is_capital {
                assert!((over.top - under.top - raised).abs() <= 12.0, "{accented}");
            }
            let path = font.outline(&accented, (0.0, 0.0), 0.0).expect("ink");
            let top = f64::from(-path.bounds().top());
            assert!((top - over.top).abs() <= 1.0, "{accented}: {top} {over:?}");
        }
    }
}

#[test]
fn a_letter_no_font_has_draws_nothing_and_takes_no_room() {
    let (_folder, fonts) = fonts(&[]);
    let font = fonts.face(Weight::ExtraBold, 76.0);
    for text in ["🦄", "東京", "\u{301}\u{fe0f}\u{200d}", "ش", "अ"] {
        assert!(near(font.width(text), 0.0), "{text}");
        assert_eq!(font.ink(text), Ink::default());
        assert!(font.outline(text, (0.0, 80.0), 0.0).is_none(), "{text}");
    }
    assert!(near(font.width("a🦄b"), font.width("ab")));
}

#[test]
fn what_can_t_be_written_leaves_no_hole_and_never_nothing() {
    let (_folder, fonts) = fonts(&[]);
    let cases = [
        ("Loved it 🔥 so much", "Loved it so much"),
        ("Loved it 🔥!", "Loved it!"),
        ("🎬 Wow 👩🏽‍💻🇪🇸", "Wow"),
        ("❤️‍🔥", "…"),
        ("🔥🔥 !!", "…"),
        ("!!!", "!!!"),
        ("東京", "…"),
        ("cafe\u{301} soft\u{ad}ly", "café softly"),
        ("x\u{302} 1\u{fe0f}\u{20e3}", "x 1"),
        ("Finig\u{302}inta", "Finiĝinta"),
        ("two\nlines", "two\nlines"),
        ("", ""),
        ("  ", "  "),
    ];
    for (text, left) in cases {
        assert_eq!(settled(&fonts, text), left, "{text:?}");
    }
}

#[test]
fn a_name_is_written_only_with_all_its_words() {
    let (_folder, bare) = fonts(&[]);
    assert!(bare.writes("Winter Meridian") && bare.writes("Ĝis la revido") && bare.writes("Up 🎈"));
    for name in ["東京", "東京 2020", "Привет", "جدایی", "हिन्दी", "🦄"]
    {
        assert!(!bare.writes(name), "{name}");
    }
    let (_folder, fonts) = fonts(&[("msyh.ttc", USUAL)]);
    assert!(fonts.writes("東京") && fonts.writes("東京 2020"));
    assert!(!fonts.writes("東京 جدایی"));
}

#[test]
fn each_letter_is_measured_and_drawn_by_the_face_it_is_from() {
    let (_folder, fonts) = fonts(&[
        ("segoeui.ttf", USUAL),
        ("YuGothM.ttc", USUAL),
        ("YuGothB.ttc", BOLD),
    ]);
    settled(&fonts, "東あ");
    let font = fonts.face(Weight::Regular, 100.0);
    assert!(near(font.width("東"), 100.0) && near(font.width("Я"), 60.0));
    assert!(near(font.width("Aあ"), font.width("A") + 100.0));
    let ink = font.ink("東");
    assert_eq!((ink.top, ink.below, ink.width), (80.0, 10.0, 100.0));
    let wide = |weight| {
        let path = fonts.face(weight, 100.0).outline("東", (0.0, 0.0), 0.0);
        f64::from(path.expect("ink").bounds().width())
    };
    assert!(near(wide(Weight::Medium), 45.0), "the usual one");
    assert!(near(wide(Weight::SemiBold), 50.0), "the bold one");
    // no bold Cyrillic here: the usual one stands in
    let bold = fonts.face(Weight::ExtraBold, 100.0);
    assert!(near(bold.width("Я"), 60.0));
    // a letter and its mark become the one letter there is
    assert_eq!(settled(&fonts, "и\u{306}"), "й");
}

#[test]
fn no_font_of_the_device_is_opened_until_a_letter_needs_it() {
    let (_folder, fonts) = fonts(&[
        ("segoeui.ttf", USUAL),
        ("YuGothM.ttc", USUAL),
        ("msyh.ttc", USUAL),
    ]);
    settled(&fonts, "Winter Meridian: ĉio finiĝis…");
    assert!(fonts.device().opened().is_empty());
    settled(&fonts, "東 あ");
    assert_eq!(fonts.device().opened(), ["YuGothM.ttc"]);
}

#[test]
fn a_title_without_spaces_fills_its_lines() {
    let (_folder, fonts) = fonts(&[("YuGothM.ttc", USUAL)]);
    let title = settled(&fonts, &"東京あ".repeat(20));
    let font = fonts.face(Weight::ExtraBold, 50.0);
    let lines = wrap(&font, &title, LineFit::new(500.0, 2));
    assert_eq!(lines[0].chars().count(), 10);
    assert!(lines[1].ends_with('…') && font.width(&lines[1]) <= 500.0);
}

#[test]
fn a_phone_s_one_file_gives_the_shapes_of_the_card_s_language() {
    let folder = tempfile::tempdir().expect("a scratch folder");
    let fonts = || Fonts::with(Device::at(folder.path(), &ANDROID)).expect("the fonts");
    assert!(!fonts().writes("東京"));
    fs::write(folder.path().join("NotoSansCJK-Regular.ttc"), COLLECTION).expect("written");
    // blocks 700, 800 and 900 wide for Japan, Korea and China, in the file's order
    for (others, wide) in [("あ", 35.0), ("한", 40.0), ("", 45.0)] {
        let fonts = fonts();
        let (mut name, mut others) = ("東京".to_owned(), others.to_owned());
        fonts.settle([&mut name, &mut others]);
        let path = fonts
            .face(Weight::ExtraBold, 100.0)
            .outline("東", (0.0, 0.0), 0.0);
        let drawn = f64::from(path.expect("ink").bounds().width());
        assert!(near(drawn, wide), "{others}: {drawn}");
    }
}

/// Windows has all of these from version 10 on; a server may lack some, and then there is nothing to ask.
#[test]
#[cfg(windows)]
fn the_fonts_of_windows_write_every_script_the_cards_take() {
    let fonts = Fonts::bundled().expect("the fonts");
    let names = [
        ("YuGothB.ttc", "千と千尋の神隠し"),
        ("malgunbd.ttf", "기생충"),
        ("msyhbd.ttc", "霸王别姬"),
        ("segoeuib.ttf", "Сталкер"),
        ("segoeuib.ttf", "Κυνόδοντας"),
        ("segoeuib.ttf", "Mùa hè chiều thẳng đứng"),
        ("segoeuib.ttf", "მონანიება"),
    ];
    let windows = std::env::var_os("WINDIR").expect("Windows says where it is");
    // these fonts have marks too, but one by itself would stand beside its letter
    let mut marked = "x\u{302} Z\u{351}a\u{489}".to_owned();
    fonts.settle([&mut marked]);
    assert_eq!(marked, "x Za");
    for (file, name) in names {
        if !std::path::Path::new(&windows)
            .join("Fonts")
            .join(file)
            .exists()
        {
            continue;
        }
        assert!(fonts.writes(name), "{name}");
        let font = fonts.face(Weight::ExtraBold, 76.0);
        assert!(
            font.width(name) > 76.0 && font.ink(name).top > 30.0,
            "{name}"
        );
        assert!(font.outline(name, (0.0, 0.0), 0.0).is_some(), "{name}");
        assert!(fonts.device().opened().contains(&file), "{name}: {file}");
    }
}
