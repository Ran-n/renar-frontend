/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.284447
+ Revised: 	2026/12/25 02:50:35.284447
*/

//! Links in a notification, which open outside the app.

use dioxus::prelude::*;
use renar_ui_shared::{Toasts, Words};

/// Follows an address as a press on a link does: the app hands every one that isn't its own to the system.
const FOLLOW: &str = r"
const link = document.createElement('a');
link.href = await dioxus.recv();
document.body.appendChild(link);
link.click();
link.remove();
";

/// The first web address in `text`.
pub fn first_link(text: &str) -> Option<&str> {
    let start = text.find("https://")?;
    let link = text[start..].split(char::is_whitespace).next()?;
    (link.len() > "https://".len()).then_some(link)
}

/// Whether `link` leads to a host. What came in a text must never reach the system as anything else.
fn has_host(link: &str) -> bool {
    let rest = link.strip_prefix("https://").unwrap_or_default();
    let host = rest.split(['/', '?', '#']).next().unwrap_or_default();
    !host.is_empty() && !link.contains(char::is_control)
}

/// Opens `link` outside the app.
pub fn open(link: &str) {
    let sent = has_host(link) && document::eval(FOLLOW).send(link).is_ok();
    if !sent {
        tracing::warn!("refused to open a link from a notification");
        let words = consume_context::<Words>();
        consume_context::<Toasts>().complain(words.tr("Something went wrong"));
    }
}

#[cfg(test)]
mod tests {
    use super::{first_link, has_host};

    #[test]
    fn the_first_https_address_is_the_one_opened() {
        let text = "Read http://a.example, then\nhttps://b.example/terms and https://c.example";
        assert_eq!(first_link(text), Some("https://b.example/terms"));
        assert_eq!(first_link("Nothing here, not even https:// alone"), None);
    }

    #[test]
    fn an_address_without_a_host_is_refused() {
        assert!(has_host("https://a.example/b?c#d"));
        for bad in [
            "https:///path",
            "https://?a",
            "https://a\u{7}b",
            "file:///a",
        ] {
            assert!(!has_host(bad), "{bad}");
        }
    }
}
