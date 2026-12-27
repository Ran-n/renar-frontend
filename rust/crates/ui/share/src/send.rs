/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:30.054085
+ Revised: 	2026/12/27 06:01:47.622267
*/

//! From a card's words to the share sheet: its pictures are fetched side by side, the card is drawn off the screen's
//! thread, and the PNG is handed to the system. Whatever fails, the reader is told.

use dioxus::prelude::*;
use futures_util::future::join;
use renar_platform_api::{Api, PictureSize, sized};
use renar_platform_files::{File, Shared, share};
use renar_share::{Art, Error};
use renar_ui_profile::aside;
use renar_ui_shared::{Toasts, Words};

use crate::made::Ready;

/// The size a backdrop is fetched in: it fills the whole card, and a smaller one would be stretched soft.
const WHOLE: PictureSize = PictureSize("original");

/// Where a card's pictures are, as the server names them.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Paths {
    /// The poster.
    pub poster: Option<String>,
    /// What fills the card: a title's backdrop, or an episode's still.
    pub backdrop: Option<String>,
}

/// The file of the picture at `path`. One that can't be had is left out, and the card draws its stand-in.
pub(crate) async fn picture(path: Option<String>) -> Option<Vec<u8>> {
    let path = path.filter(|path| path.starts_with('/'))?;
    let answer = consume_context::<Api>().load_picture(&path).await;
    answer
        .inspect_err(
            |error| tracing::warn!(%error, "a picture for a share card couldn't be fetched"),
        )
        .ok()
}

/// Both pictures of a card, fetched at the same time.
pub(crate) async fn art(paths: Paths) -> Art {
    let backdrop = paths.backdrop.map(|path| sized(&path, WHOLE).into_owned());
    let (poster, backdrop) = join(picture(paths.poster), picture(backdrop)).await;
    Art { backdrop, poster }
}

/// Tells the reader `text`, a text to translate.
pub(crate) fn complain(text: &'static str) {
    let words = consume_context::<Words>();
    consume_context::<Toasts>().complain(words.tr(text));
}

/// Says that the card couldn't be made.
pub(crate) fn not_made() {
    complain("Could not create share image");
}

/// Draws a card with `draw`, away from the screen, and opens the share sheet on it as `renar-<kind>.png`.
pub(crate) async fn hand_over(
    kind: &'static str,
    draw: impl FnOnce() -> Result<Vec<u8>, Error> + Send + 'static,
) {
    let bytes = match aside(draw).await {
        Some(Ok(bytes)) => bytes,
        Some(Err(error)) => {
            tracing::warn!(%error, kind, "a share card couldn't be drawn");
            return not_made();
        }
        None => return not_made(),
    };
    hand(kind, Some(bytes), None);
}

/// Opens the system's share sheet on what the reader chose.
pub(crate) fn send(kind: &'static str, ready: &Ready) {
    hand(kind, ready.picture.clone(), ready.text.clone());
}

fn hand(kind: &'static str, picture: Option<Vec<u8>>, text: Option<String>) {
    let file = picture.map(|bytes| File {
        name: format!("renar-{kind}.png"),
        bytes,
    });
    if let Err(error) = share(&Shared { file, text }, "image/png") {
        tracing::warn!(%error, kind, "something couldn't be handed to the share sheet");
        complain("Sharing images isn't supported on this device");
    }
}
