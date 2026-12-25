/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.530607
+ Revised: 	2026/12/25 02:17:11.530607
*/

//! Small things only the page can do.

use dioxus::prelude::*;

/// A page that isn't https (Android's) has no `navigator.clipboard`, so it copies from a field nobody sees.
const COPY: &str = r"
const text = await dioxus.recv();
const old = () => {
    const field = document.createElement('textarea');
    field.value = text;
    field.style.cssText = 'position:fixed;opacity:0';
    document.body.appendChild(field);
    field.select();
    const done = document.execCommand('copy');
    field.remove();
    return done;
};
let done;
try { await navigator.clipboard.writeText(text); done = true; } catch (refused) { done = old(); }
dioxus.send(done);
";

/// Copies `text`; `false` when the system refused.
pub async fn copy(text: &str) -> bool {
    let mut page = document::eval(COPY);
    if let Err(error) = page.send(text) {
        tracing::warn!(%error, "the page couldn't be given a text to copy");
        return false;
    }
    let done = page.recv::<bool>().await.unwrap_or(false);
    if !done {
        tracing::warn!("the system refused to copy");
    }
    done
}

/// Whether the system asks for light colours now, which the signed-out screens follow.
pub async fn system_is_light() -> bool {
    let answer = document::eval("return matchMedia('(prefers-color-scheme: light)').matches").await;
    answer.is_ok_and(|light| light.as_bool() == Some(true))
}
