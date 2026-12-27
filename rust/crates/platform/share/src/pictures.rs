/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:25.572828
+ Revised: 	2026/12/27 06:01:47.376671
*/

//! The cards drawn for real, from invented words and without pictures: that each has its size, and that the typeface
//! measures as the cards were designed with. `sample_cards_are_written` leaves them in a folder, to be looked at
//! beside the old app's (`scripts/share_samples.py` draws the same ones with it).

use image::RgbImage;

use crate::grid::grid_layout;
use crate::grid_card::grid_room;
use crate::kit::Kit;
use crate::measure::{Measure, Weight};
use crate::{
    Art, Badge, CommentArt, CommentCard, EpisodeAir, GridCard, SeasonAir, SeasonCard, SeasonGrades,
    Source, TitleCard, comment_card, grid_card, season_card, title_card,
};

fn read(png: &[u8]) -> RgbImage {
    image::load_from_memory(png).expect("a PNG").to_rgb8()
}

fn words(texts: &[&str]) -> Vec<String> {
    texts.iter().map(|&text| text.to_owned()).collect()
}

fn title() -> TitleCard {
    TitleCard {
        title: "Winter Meridian".to_owned(),
        year: Some("2021".to_owned()),
        rating: Some(87),
        rating_source: Some(Source::Renar),
        kind: Some("TV Show".to_owned()),
        extra_meta: words(&["3 seasons · 24 episodes", "Ended (2023)"]),
        show_ended: Some(true),
        ..TitleCard::default()
    }
}

fn episode() -> TitleCard {
    TitleCard {
        title: "The Long Night of the Harbour".to_owned(),
        air_date: Some("05 Jan 2022".to_owned()),
        rating: Some(100),
        rating_source: Some(Source::Tmdb),
        kind: Some("TV Show · Episode".to_owned()),
        show_name: Some("Winter Meridian".to_owned()),
        show_status: Some(("Airing".to_owned(), false)),
        episode_label: Some("3×01".to_owned()),
        extra_meta: words(&["Aired"]),
        episode_status: Some(EpisodeAir::Aired),
        ..TitleCard::default()
    }
}

fn season() -> SeasonCard {
    SeasonCard {
        season_label: "TV Show · Season".to_owned(),
        show_title: "Winter Meridian".to_owned(),
        show_status: Some(("Ended (2023)".to_owned(), true)),
        season_title: "Season 2".to_owned(),
        meta: Some("8 episodes".to_owned()),
        extra_meta: words(&["05 Jan 2022 – 23 Feb 2022", "Aired"]),
        season_status: Some(SeasonAir::Aired),
        rating: Some(99),
        address: Some("renar.app/t/1234567".to_owned()),
    }
}

fn grades() -> Vec<SeasonGrades> {
    let season = |number: i32| {
        let grade = |episode: i32| match (number * 7 + episode * 13) % 110 {
            over if over > 100 => None,
            grade => Some(grade),
        };
        (number, (1..=8 + number).map(grade).collect())
    };
    let mut seasons: Vec<SeasonGrades> = (1..=5).map(season).collect();
    seasons[0].1[0] = Some(75);
    seasons[0].1[1] = Some(100);
    seasons
}

fn grid() -> GridCard {
    GridCard {
        show_title: "Winter Meridian".to_owned(),
        kind: Some("TV Show · Episode grades".to_owned()),
        source_label: Some("Renar average".to_owned()),
    }
}

fn comment() -> CommentCard {
    CommentCard {
        title: "The Long Night of the Harbour".to_owned(),
        comment_text: "Slow, cold and worth every minute. The last scene on the pier is the best of the season."
            .to_owned(),
        author_name: "reader".to_owned(),
        author_ring: "#83a598".parse().ok(),
        author_name_colour: "#101010".parse().ok(),
        author_badge: Some(Badge::Verified),
        author_seen: true,
        author_rating: Some(92),
        created_at: Some("05 Jan 2022".to_owned()),
        likes: 12,
        dislikes: 1,
        kind: Some("TV Show · Episode".to_owned()),
        show_title: Some("Winter Meridian".to_owned()),
        episode_label: Some("3×01".to_owned()),
    }
}

#[test]
fn the_typeface_measures_as_the_cards_were_designed_with() {
    let kit = Kit::load().expect("the fonts");
    let big = kit.font(Weight::ExtraBold, 78.0);
    assert_eq!((big.ascent(), big.descent()), (82.0, 28.0));
    assert!((big.width("87") - 91.73).abs() < 0.5, "{}", big.width("87"));
    assert!((big.width("Winter Meridian") - 655.6).abs() < 1.0);
    let ink = big.ink("87");
    assert!(
        (ink.top - 58.0).abs() <= 1.0 && (ink.below - 1.0).abs() <= 1.0,
        "{ink:?}"
    );
    assert!((ink.width - 92.0).abs() <= 1.0, "{ink:?}");
    let dash = big.ink("—");
    assert!(
        (dash.top - 35.0).abs() <= 1.0 && dash.below.abs() < 1e-9,
        "{dash:?}"
    );
    let small = kit.font(Weight::Regular, 38.0);
    assert_eq!((small.ascent(), small.descent()), (40.0, 14.0));
    assert!((small.width("Winter Meridian") - 297.3).abs() < 1.0);
}

#[test]
fn a_title_s_an_episode_s_and_a_season_s_card_are_2160_by_1200() {
    let none = Art::default();
    let cards = [
        title_card(&title(), &none),
        title_card(&episode(), &none),
        season_card(&season(), &none),
    ];
    for card in cards {
        assert_eq!(read(&card.expect("a card")).dimensions(), (2160, 1200));
    }
}

#[test]
fn a_picture_that_can_t_be_read_gives_way_to_its_stand_in() {
    let broken = Art {
        backdrop: Some(b"<html>".to_vec()),
        poster: Some(Vec::new()),
    };
    let card = title_card(&title(), &broken).expect("a card");
    assert_eq!(read(&card).dimensions(), (2160, 1200));
}

#[test]
fn the_grid_s_cells_take_their_grades_colours() {
    let seasons = grades();
    let card = read(&grid_card(&grid(), &seasons, &Art::default()).expect("a card"));
    assert_eq!(card.dimensions(), (2160, 1200));
    let grid = grid_layout(grid_room(), 5, 13).expect("a grid");
    let (x, y) = (
        u32::try_from(grid.x0 + 4),
        u32::try_from(grid.top + grid.cell / 2),
    );
    let first = card.get_pixel(x.expect("on the card"), y.expect("on the card"));
    assert_eq!(first.0, [76, 175, 80]);
}

#[test]
fn a_comment_s_card_is_as_tall_as_what_it_holds_and_has_its_strip() {
    let kit = Kit::load().expect("the fonts");
    let layout = crate::comment_layout::measure_comment(&kit.fonts, &comment());
    let card = read(&comment_card(&comment(), &CommentArt::default()).expect("a card"));
    assert_eq!(card.dimensions(), (1440, crate::num::size(layout.panel_h)));
    assert_eq!(card.get_pixel(720, 1).0, [254, 128, 25]);
}

#[test]
#[ignore = "writes the sample cards into the folder RENAR_SHARE_OUT names, to compare with the old app's"]
fn sample_cards_are_written() {
    let folder = std::env::var("RENAR_SHARE_OUT").expect("RENAR_SHARE_OUT names a folder");
    let folder = std::path::Path::new(&folder);
    let (none, plain) = (Art::default(), CommentArt::default());
    let cards = [
        ("title.png", title_card(&title(), &none)),
        ("episode.png", title_card(&episode(), &none)),
        ("season.png", season_card(&season(), &none)),
        ("grid.png", grid_card(&grid(), &grades(), &none)),
        ("comment.png", comment_card(&comment(), &plain)),
    ];
    for (name, card) in cards {
        std::fs::write(folder.join(name), card.expect("a card")).expect("the folder takes it");
    }
}
