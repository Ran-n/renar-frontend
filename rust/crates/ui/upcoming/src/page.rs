/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.529331
+ Revised: 	2026/12/25 02:50:47.529331
*/

//! What only the page can do for the list: keep the reader's place while the past grows above it, notice that they want
//! the past, and go back to today.

use dioxus::prelude::*;

/// The past, whose parent is what scrolls.
pub const PAST: &str = "upcoming-past";
/// Where what is to come starts.
pub const TODAY: &str = "upcoming-today";

/// Keeps the place, and answers `true` once the reader scrolls up at the top.
///
/// The place is kept in the same step that adds the rows, before anything is painted. The browser's own way of keeping it
/// does nothing at the very top, which is where the reader is, and is off meanwhile so that it isn't done twice.
const WATCH: &str = r"
const past = document.getElementById('upcoming-past');
if (!past) return false;
const list = past.parentElement;
const NEAR = 40;
let tall = past.offsetHeight;
new MutationObserver(() => {
    list.style.overflowAnchor = 'none';
    const grown = past.offsetHeight - tall;
    tall += grown;
    if (grown > 0) list.scrollTop += grown;
    requestAnimationFrame(() => requestAnimationFrame(() => { list.style.overflowAnchor = ''; }));
}).observe(past, { childList: true });
return await new Promise((found) => {
    const quiet = { passive: true };
    const isNear = () => list.scrollTop <= NEAR;
    let last = list.scrollTop, finger = 0;
    list.addEventListener('scroll', () => {
        if (list.scrollTop < last && isNear()) found(true);
        last = list.scrollTop;
        tall = past.offsetHeight;
    }, quiet);
    list.addEventListener('wheel', (event) => { if (event.deltaY < 0 && isNear()) found(true); }, quiet);
    list.addEventListener('touchstart', (event) => { finger = event.touches[0].clientY; }, quiet);
    list.addEventListener('touchmove', (event) => {
        if (event.touches[0].clientY > finger + 8 && isNear()) found(true);
    }, quiet);
    list.addEventListener('keydown', (event) => {
        if (['ArrowUp', 'PageUp', 'Home'].includes(event.key) && isNear()) found(true);
    });
});
";

const BACK: &str = r"
const today = document.getElementById('upcoming-today');
if (today) today.parentElement.scrollTo({ top: today.offsetTop, behavior: 'smooth' });
";

/// Looks after the list just drawn, and waits until the reader wants the past.
pub async fn past_is_sought() -> bool {
    match document::eval(WATCH).await {
        Ok(answer) => answer.as_bool() == Some(true),
        Err(error) => {
            tracing::warn!(%error, "the page can't look after the upcoming list; the way to the past just shows");
            true
        }
    }
}

/// Scrolls what is to come to the top.
pub fn back_to_today() {
    document::eval(BACK);
}

#[cfg(test)]
mod tests {
    use super::{BACK, PAST, TODAY, WATCH};

    #[test]
    fn the_scripts_look_for_the_parts_as_they_are_named() {
        assert!(WATCH.contains(&format!("'{PAST}'")));
        assert!(BACK.contains(&format!("'{TODAY}'")));
    }
}
