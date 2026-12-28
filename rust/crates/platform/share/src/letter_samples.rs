/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:31:06.081546
+ Revised: 	2026/12/28 09:31:06.081546
*/

//! Cards with the letters Poppins lacks, left in a folder to be looked at. Nothing is checked here (see `faces`).

use std::io::Cursor;
use std::path::Path;

use image::{ImageFormat, RgbImage};

use crate::comment::comment_card_with;
use crate::device::{ANDROID, Device};
use crate::font::Fonts;
use crate::kit::Kit;
use crate::title_cards::title_card_with;
use crate::{Art, CommentArt, CommentCard, Source, TitleCard};

fn title(name: &str, kind: &str, facts: [&str; 2]) -> TitleCard {
    TitleCard {
        title: name.to_owned(),
        year: Some("2021".to_owned()),
        rating: Some(87),
        rating_source: Some(Source::Renar),
        kind: Some(kind.to_owned()),
        extra_meta: facts.map(str::to_owned).to_vec(),
        show_ended: Some(true),
        address: Some("renar.app/t/12".to_owned()),
        ..TitleCard::default()
    }
}

fn titles() -> Vec<(&'static str, TitleCard)> {
    let english = |name| title(name, "TV Show", ["3 seasons · 24 episodes", "Ended (2023)"]);
    let ended = ["3 sezonoj · 24 epizodoj", "Finiĝinta (2023)"];
    let mut episode = english("Ĥoro kaj ĵurnalo ĝis ŝi venos ĉi tien");
    episode.show_name = Some("ĈĜĤĴŜŬ ĉĝĥĵŝŭ".to_owned());
    episode.show_status = Some(("Finiĝinta (2019)".to_owned(), true));
    episode.kind = Some("Serio · Ĉapitro ĝĵŝĥ".to_owned());
    vec![
        (
            "esperanto",
            title("La ĝojo de la ĉielo", "Televida serio", ended),
        ),
        ("esperanto-letters", episode),
        ("japanese", english("千と千尋の神隠し")),
        (
            "japanese-long",
            english(
                "Re:ゼロから始める異世界生活「氷結の絆」と、とても長い題名がここに続いていく物語",
            ),
        ),
        ("korean", english("사랑의 불시착")),
        ("russian", english("Семнадцать мгновений весны")),
        ("greek", english("Το χώμα βάφτηκε κόκκινο")),
        ("chinese", english("霸王别姬")),
        ("vietnamese", english("Mùa hè chiều thẳng đứng")),
        ("arabic", english("جدایی نادر از سیمین")),
    ]
}

fn comments() -> Vec<(&'static str, CommentCard)> {
    let said = |name: &str, words: &str| CommentCard {
        title: name.to_owned(),
        comment_text: words.to_owned(),
        author_name: "reader".to_owned(),
        author_rating: Some(92),
        author_seen: true,
        created_at: Some("05 Jan 2022".to_owned()),
        likes: 12,
        kind: Some("Film".to_owned()),
        ..CommentCard::default()
    };
    vec![
        (
            "comment-emoji",
            said(
                "Winter Meridian",
                "Loved it 🔥🔥 so much 👍🏽! The ending ❤️ broke me 😭, best film of the year 🎬 ★★★★★",
            ),
        ),
        (
            "comment-japanese",
            said(
                "千と千尋の神隠し",
                "何度見ても新しい発見がある、本当に素晴らしい映画です。「湯屋」の場面が一番好き！音楽も最高で、最後の電車のシーンでは毎回泣いてしまいます。",
            ),
        ),
        ("comment-only-emoji", said("Winter Meridian", "🔥🔥🔥")),
    ]
}

/// A picture as pale as a snow field, on which light letters have only their halo.
fn pale() -> Vec<u8> {
    let picture = RgbImage::from_fn(640, 360, |x, y| {
        let grey = u8::try_from(255 - (x + y) % 24).unwrap_or(u8::MAX);
        image::Rgb([grey, grey, 250])
    });
    let mut file = Cursor::new(Vec::new());
    picture
        .write_to(&mut file, ImageFormat::Png)
        .expect("a PNG");
    file.into_inner()
}

#[test]
#[ignore = "writes cards into the folder RENAR_SHARE_OUT names; with RENAR_SHARE_ANDROID, a folder of Android's fonts, with those"]
fn sample_letters_are_written() {
    let out = std::env::var("RENAR_SHARE_OUT").expect("RENAR_SHARE_OUT names a folder");
    let android = std::env::var("RENAR_SHARE_ANDROID").ok();
    let kit = || {
        let device = android.as_deref().map_or_else(Device::here, |folder| {
            Device::at(Path::new(folder), &ANDROID)
        });
        Kit::of(Fonts::with(device).expect("the fonts"))
    };
    let write = |name: &str, card: Vec<u8>| {
        std::fs::write(Path::new(&out).join(format!("{name}.png")), card).expect("written");
    };
    let snow = Art {
        backdrop: Some(pale()),
        poster: None,
    };
    for (name, card) in titles() {
        let drawn = title_card_with(&kit(), card.clone(), &Art::default());
        write(name, drawn.expect("a card"));
        let drawn = title_card_with(&kit(), card, &snow);
        write(&format!("{name}-pale"), drawn.expect("a card"));
    }
    for (name, card) in comments() {
        let drawn = comment_card_with(&kit(), card, &CommentArt::default());
        write(name, drawn.expect("a card"));
    }
}
