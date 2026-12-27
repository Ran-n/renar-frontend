/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:18.758184
+ Revised: 	2026/12/27 06:01:47.273186
*/

//! Draws a hero card, back to front: the backdrop and its shade, the poster over its shadow, the grade, the texts,
//! and Renar's mark.

use crate::badges::grade_badge;
use crate::canvas::Canvas;
use crate::cover::{backdrop, poster_tile, shade};
use crate::draw_text::{Look, write, write_parts, write_tracked};
use crate::footer::{addressed_mark, branding_mark};
use crate::hero::{
    EYEBROW_SIZE, HeroCard, HeroText, META_LINE, META_SIZE, SUBTITLE_SIZE, Subtitle, TITLE_LINE,
    TITLE_SIZE, measure_hero, poster_size,
};
use crate::kit::Kit;
use crate::measure::{Anchor, Weight};
use crate::num::px;
use crate::palette::{ACCENT, BADGE_R, CARD_H, CARD_W, FG, FG_DIM, GREEN, MARGIN, RED};
use crate::shapes::Area;
use crate::soft::{Shadow, drop_shadow};
use crate::{Art, Error};

const POSTER_RADIUS: f64 = 28.0;

/// The poster top left, over a shadow that falls a little under it.
fn paste_poster(canvas: &mut Canvas, poster: Option<&[u8]>, text_top: f64) {
    let (wide, tall) = poster_size(text_top);
    let shadow = Shadow {
        blur: 38.0,
        alpha: 150,
    };
    if let Some((shadow, pad)) = drop_shadow(wide, tall, POSTER_RADIUS, shadow) {
        canvas.paste(&shadow, (px(MARGIN) - pad, px(MARGIN) - pad + 14), 1.0);
    }
    poster_tile(
        canvas,
        poster,
        Area::new(MARGIN, MARGIN, wide, tall),
        POSTER_RADIUS,
    );
}

/// The series' name, then a dim " · " and its status: red when it ended, green while it goes on.
fn paint_subtitle(canvas: &mut Canvas, kit: &Kit, subtitle: &Subtitle, middle: f64) {
    let font = kit.font(Weight::SemiBold, SUBTITLE_SIZE);
    let look = Look::new(font, FG, Anchor::LEFT_MIDDLE).dark_halo(2.0, 150);
    let mut parts = vec![(subtitle.name.as_str(), FG)];
    if let Some((status, ended)) = &subtitle.status {
        parts.push((" · ", FG_DIM));
        parts.push((status.as_str(), if *ended { RED } else { GREEN }));
    }
    write_parts(canvas, (MARGIN, middle), &parts, &look);
}

/// The stack of texts, top to bottom: eyebrow, subtitle, the title's lines, the facts.
fn paint_text(canvas: &mut Canvas, kit: &Kit, text: &HeroText) {
    let mut y = text.text_top;
    if let Some(eyebrow) = &text.eyebrow {
        let font = kit.font(Weight::ExtraBold, EYEBROW_SIZE);
        let look = Look::new(font, ACCENT, Anchor::LEFT_MIDDLE).dark_halo(2.0, 170);
        write_tracked(
            canvas,
            (MARGIN, y + text.eyebrow_h / 2.0),
            eyebrow,
            (&look, 3.0),
        );
        y += text.eyebrow_h;
    }
    if let Some(subtitle) = &text.subtitle {
        paint_subtitle(canvas, kit, subtitle, y + text.subtitle_h / 2.0);
        y += text.subtitle_h;
    }
    let title = kit.font(Weight::ExtraBold, TITLE_SIZE);
    let title = Look::new(title, FG, Anchor::LEFT_TOP).dark_halo(3.0, 150);
    for line in &text.lines {
        write(canvas, (MARGIN, y), line, &title);
        y += TITLE_LINE;
    }
    for (fact, colour) in &text.facts {
        let font = kit.font(Weight::Regular, META_SIZE);
        let look = Look::new(font, *colour, Anchor::LEFT_TOP).dark_halo(2.0, 130);
        write(canvas, (MARGIN, y), fact, &look);
        y += META_LINE;
    }
}

/// Draws `card` over `art` and answers the PNG.
///
/// # Errors
/// [`Error`] when the fonts can't be read or the picture can't be made.
pub fn hero_card(card: &HeroCard, art: &Art) -> Result<Vec<u8>, Error> {
    let kit = Kit::load()?;
    let mut canvas = backdrop(art.backdrop.as_deref(), &kit, (CARD_W, CARD_H))?;
    shade(&mut canvas);
    let text = measure_hero(&kit.fonts, card);
    paste_poster(&mut canvas, art.poster.as_deref(), text.text_top);
    if let Some(grade) = card.badge {
        grade_badge(
            &mut canvas,
            &kit,
            (CARD_W - MARGIN, MARGIN),
            (grade, BADGE_R),
        );
    }
    paint_text(&mut canvas, &kit, &text);
    let corner = (CARD_W - MARGIN, CARD_H - MARGIN);
    match &card.address {
        Some(address) => addressed_mark(&mut canvas, &kit, corner, address),
        None => branding_mark(&mut canvas, &kit, corner, 1.0),
    }
    canvas.png()
}
