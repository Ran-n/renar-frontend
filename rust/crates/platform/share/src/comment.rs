/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:16.002369
+ Revised: 	2026/12/28 12:03:41.117440
*/

//! Draws a comment's card: the sheet, the header with the poster, the author's row, the quote, its day, and the
//! reactions beside Renar's mark. The picture is the card itself, with no backdrop around it.

use crate::avatar::{Avatar, draw_avatar};
use crate::badges::mini_grade_pill;
use crate::canvas::{Canvas, Pen};
use crate::comment_layout::{
    AUTHOR_SIZE, CommentCard, EYEBROW_SIZE, Layout, META_SIZE, QUOTE_SIZE, SCALE, SUBTITLE_SIZE,
    THUMB, TITLE_SIZE, cs, measure_comment,
};
use crate::cover::poster_tile;
use crate::draw_text::{Halo, Look, write, write_tracked};
use crate::footer::branding_mark;
use crate::icons::{Reaction, Thumb, reaction_pill};
use crate::kit::Kit;
use crate::marks::{Circle, badge_mark, seen_mark};
use crate::measure::{Anchor, Measure, Weight};
use crate::num::px;
use renar_model_theme::Hex;

use crate::palette::{ACCENT, BG, FG, FG_DIM, PANEL, sheer, solid};
use crate::shapes::{Area, line, rounded};
use crate::soft::{Shadow, drop_shadow};
use crate::text::cut;
use crate::{CommentArt, Error};

/// How tall the orange strip along the sheet's top is.
const STRIP: f64 = 3.0;

/// The sheet over its shadow: nearly solid, round on every corner, with a thin orange strip along its top. What the
/// shadow has past the sheet is cut by the picture's edge.
fn paint_panel(canvas: &mut Canvas, layout: &Layout) {
    let m = &layout.metrics;
    let shadow = Shadow {
        blur: cs(30.0),
        alpha: 130,
    };
    if let Some((shadow, pad)) = drop_shadow(m.panel_w, layout.panel_h, m.radius, shadow) {
        canvas.paste(&shadow, (-pad, -pad + px(cs(16.0))), 1.0);
    }
    let whole = rounded(Area::new(0.0, 0.0, m.panel_w, layout.panel_h), m.radius);
    let sheet = rounded(
        Area::new(0.0, STRIP, m.panel_w, layout.panel_h - STRIP),
        m.radius,
    );
    // the strip is what the whole card has over the sheet: the sheet lets a little through, and must not turn orange
    canvas.fill_between(whole.as_ref(), sheet.as_ref(), solid(ACCENT));
    canvas.fill(sheet.as_ref(), PANEL);
}

/// The poster's tile top left, over its shadow.
fn paint_poster(canvas: &mut Canvas, pad: f64, poster: Option<&[u8]>) {
    let (wide, tall, radius) = (cs(THUMB.0), cs(THUMB.1), cs(14.0));
    let shadow = Shadow {
        blur: cs(16.0),
        alpha: 140,
    };
    if let Some((shadow, spread)) = drop_shadow(wide, tall, radius, shadow) {
        canvas.paste(
            &shadow,
            (px(pad) - spread, px(pad) - spread + px(cs(8.0))),
            1.0,
        );
    }
    poster_tile(canvas, poster, Area::new(pad, pad, wide, tall), radius);
}

/// The poster top left over its shadow, then the eyebrow, the series and the title beside it, as one stack centred on
/// the poster's height.
fn paint_header(canvas: &mut Canvas, kit: &Kit, layout: &Layout, poster: Option<&[u8]>) {
    let (pad, header) = (layout.metrics.pad, &layout.header);
    paint_poster(canvas, pad, poster);
    let x = pad + cs(THUMB.0) + cs(24.0);
    let mut y = pad + (header.h - header.text_stack_h) / 2.0;
    if let Some(eyebrow) = &header.eyebrow {
        let font = kit.font(Weight::ExtraBold, cs(EYEBROW_SIZE));
        let look = Look::new(font, ACCENT, Anchor::LEFT_MIDDLE);
        write_tracked(
            canvas,
            (x, y + header.eyebrow_h / 2.0),
            eyebrow,
            (&look, 3.0),
        );
        y += header.eyebrow_h + header.eyebrow_gap;
    }
    if let Some(subtitle) = &header.subtitle {
        let font = kit.font(Weight::SemiBold, cs(SUBTITLE_SIZE));
        let look = Look::new(font, FG, Anchor::LEFT_MIDDLE);
        write(canvas, (x, y + header.subtitle_h / 2.0), subtitle, &look);
        y += header.subtitle_h + header.subtitle_gap;
    }
    let title = Look::new(
        kit.font(Weight::ExtraBold, cs(TITLE_SIZE)),
        FG,
        Anchor::LEFT_TOP,
    );
    for line in &header.title {
        write(canvas, (x, y), line, &title);
        y += header.title_line_h;
    }
}

/// The author's name in the colour they chose, moved until it reads on the dark sheet; a colour that could vanish
/// into it gets a light halo, since a dark one wouldn't show there. One longer than `max_width` is cut. Answers its
/// width.
fn paint_name(
    canvas: &mut Canvas,
    kit: &Kit,
    card: &CommentCard,
    (at, max_width): ((f64, f64), f64),
) -> f64 {
    let font = kit.font(Weight::SemiBold, cs(AUTHOR_SIZE));
    let name = cut(&font, &card.author_name, max_width);
    let wide = font.width(&name);
    let chosen = card.author_name_colour;
    let fill = chosen.map_or(FG, |colour| colour.readable_on(Hex(BG)).0);
    let mut look = Look::new(font, fill, Anchor::LEFT_MIDDLE);
    if chosen.is_some_and(Hex::needs_halo) {
        look.halo = Some(Halo {
            width: cs(3.0),
            colour: sheer(FG, 130),
        });
    }
    write(canvas, at, &name, &look);
    wide
}

/// The author's own grade at the right end of their row, and the tick of having seen it before that. Answers where they
/// start.
fn paint_verdict(canvas: &mut Canvas, kit: &Kit, card: &CommentCard, end: (f64, f64)) -> f64 {
    let (mut left, cy) = end;
    if let Some(rating) = card.author_rating {
        left -= mini_grade_pill(canvas, kit, (left, cy), (rating, cs(27.0)));
    }
    if card.author_seen {
        let r = cs(10.0);
        let right = if card.author_rating.is_some() {
            left - cs(14.0)
        } else {
            left
        };
        let cx = right - r;
        seen_mark(canvas, Circle { cx, cy, r });
        left = right - 2.0 * r;
    }
    left
}

/// The avatar, the name and the badge; and, from the right, the author's own grade and the tick of having seen it.
fn paint_author(
    canvas: &mut Canvas,
    kit: &Kit,
    pieces: (&CommentCard, &Layout),
    photo: Option<&[u8]>,
) {
    let (card, layout) = pieces;
    let (pad, r) = (layout.metrics.pad, layout.metrics.avatar_r);
    let cy = layout.flow.author_top + r;
    let avatar = Avatar {
        photo,
        name: &card.author_name,
        ring: card.author_ring,
    };
    draw_avatar(canvas, kit, &avatar, Circle { cx: pad + r, cy, r });
    let name_x = pad + 2.0 * r + cs(16.0);
    let verdict_x = paint_verdict(canvas, kit, card, (layout.metrics.panel_w - pad, cy));
    // air after the name: flush against its last letter the badge read as part of it
    let (badge_gap, badge_r) = (cs(26.0), cs(11.0));
    let after = card.author_badge.map_or(0.0, |_| badge_gap + badge_r);
    let room = verdict_x - cs(20.0) - after - name_x;
    let name_wide = paint_name(canvas, kit, card, ((name_x, cy), room));
    if let Some(badge) = card.author_badge {
        let spot = Circle {
            cx: name_x + name_wide + badge_gap,
            cy,
            r: badge_r,
        };
        badge_mark(canvas, spot, badge);
    }
}

/// The big opening mark, the quote's lines, and the day on its own line under them.
fn paint_quote(canvas: &mut Canvas, kit: &Kit, card: &CommentCard, layout: &Layout) {
    let (x, m) = (layout.metrics.pad, &layout.metrics);
    let mut mark = Look::new(
        kit.font(Weight::ExtraBold, cs(82.0)),
        ACCENT,
        Anchor::LEFT_TOP,
    );
    mark.fill = sheer(ACCENT, 150);
    write(
        canvas,
        (x - cs(6.0), layout.flow.quote_top - cs(16.0)),
        "“",
        &mark,
    );
    let quote = Look::new(
        kit.font(Weight::SemiBold, cs(QUOTE_SIZE)),
        FG,
        Anchor::LEFT_TOP,
    );
    let mut y = layout.flow.quote_top + m.quote_mark_h;
    for line in &layout.quote_lines {
        write(canvas, (x, y), line, &quote);
        y += m.quote_line_h;
    }
    if let (Some(day), Some(date_y)) = (&card.created_at, layout.flow.date_y) {
        let look = Look::new(
            kit.font(Weight::Medium, cs(META_SIZE)),
            FG_DIM,
            Anchor::LEFT_TOP,
        );
        write(canvas, (x, date_y), day, &look);
    }
}

/// The faint rule under the header, then the likes and dislikes bottom left and Renar's mark bottom right.
fn paint_rule_and_foot(canvas: &mut Canvas, kit: &Kit, card: &CommentCard, layout: &Layout) {
    let (m, x) = (&layout.metrics, layout.metrics.pad);
    let rule_y = layout.flow.rule_y + 0.5;
    let rule = line(&[(x, rule_y), (m.panel_w - x, rule_y)]);
    let pen = Pen {
        width: 1.0,
        colour: sheer(FG, 25),
    };
    canvas.stroke(rule.as_ref(), pen);
    let cy = layout.flow.bottom_y + m.bottom_band_h / 2.0;
    let like = Reaction {
        x,
        cy,
        thumb: Thumb::Up,
        count: card.likes,
        scale: SCALE,
    };
    let liked_wide = reaction_pill(canvas, kit, like);
    let dislike = Reaction {
        x: x + liked_wide + cs(24.0),
        thumb: Thumb::Down,
        count: card.dislikes,
        ..like
    };
    reaction_pill(canvas, kit, dislike);
    let corner = (m.panel_w - x, layout.flow.bottom_y + m.bottom_band_h);
    branding_mark(canvas, kit, corner, m.brand_scale);
}

/// The card of a comment or a review, as a PNG. Its header leads with the title's poster (never an episode's still: a
/// wide picture forced into the upright tile reads soft); `art` holds that and the author's photo.
///
/// # Errors
/// [`Error`] when the picture can't be made.
pub fn comment_card(card: &CommentCard, art: &CommentArt) -> Result<Vec<u8>, Error> {
    comment_card_with(&Kit::load()?, card.clone(), art)
}

/// The same, written with the fonts of `kit`.
pub(crate) fn comment_card_with(
    kit: &Kit,
    mut card: CommentCard,
    art: &CommentArt,
) -> Result<Vec<u8>, Error> {
    let mut none = String::new();
    kit.fonts.settle([
        &mut card.title,
        card.show_title.as_mut().unwrap_or(&mut none),
        &mut card.comment_text,
        &mut card.author_name,
    ]);
    let card = &card;
    let layout = measure_comment(&kit.fonts, card);
    let mut canvas = Canvas::new(layout.metrics.panel_w, layout.panel_h, BG)?;
    paint_panel(&mut canvas, &layout);
    paint_header(&mut canvas, kit, &layout, art.poster.as_deref());
    paint_author(&mut canvas, kit, (card, &layout), art.avatar.as_deref());
    paint_quote(&mut canvas, kit, card, &layout);
    paint_rule_and_foot(&mut canvas, kit, card, &layout);
    canvas.png()
}
