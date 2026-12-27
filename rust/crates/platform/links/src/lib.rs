/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 06:31:23.265575
+ Revised: 	2026/12/27 06:31:23.265575
*/

//! The addresses of titles on renar.app: written for whoever a title is shared with, and read when the system opens the
//! app with one. Android hands them over (packaging/android/LinkActivity.kt); elsewhere the browser keeps them. Which
//! screen an address opens belongs to the workspace.

#[cfg(target_os = "android")]
mod android;

/// Where the pages of titles are, which anyone can see: the server's id follows.
const PAGES: &str = "renar.app/t/";

/// The short address of the title `id`, as it is drawn on a picture; `https://` goes before it in a message.
#[must_use]
pub fn address(id: i64) -> String {
    format!("{PAGES}{id}")
}

/// The id of the title at `link`, a whole address. Whatever a chat or a site added after it is left out.
#[must_use]
pub fn title_at(link: &str) -> Option<i64> {
    let after = link.strip_prefix("https://")?.strip_prefix(PAGES)?;
    let id = after.split(['?', '#', '/']).next()?;
    if !id.bytes().all(|digit| digit.is_ascii_digit()) {
        return None;
    }
    id.parse().ok().filter(|id| *id > 0)
}

/// The title the system last opened the app for, once: asking again answers `None` until another is opened.
#[must_use]
pub fn take_opened() -> Option<i64> {
    #[cfg(target_os = "android")]
    let link = android::take_opened();
    #[cfg(not(target_os = "android"))]
    let link: Option<String> = None;
    title_at(&link?)
}

#[cfg(test)]
mod tests {
    use super::{address, title_at};

    #[test]
    fn a_shared_address_is_read_back() {
        assert_eq!(title_at(&format!("https://{}", address(12))), Some(12));
    }

    #[test]
    fn what_a_chat_adds_is_left_out() {
        for added in ["/", "?fbclid=x", "#top", "/?a=1"] {
            let link = format!("https://renar.app/t/12{added}");
            assert_eq!(title_at(&link), Some(12), "{link}");
        }
    }

    #[test]
    fn anything_else_opens_nothing() {
        let others = [
            "https://renar.app/t/",
            "https://renar.app/t/0",
            "https://renar.app/t/-3",
            "https://renar.app/t/+3",
            "https://renar.app/t/12x",
            "https://renar.app/t/99999999999999999999",
            "https://renar.app/terms/",
            "https://renar.app.example/t/12",
            "http://renar.app/t/12",
            "renar.app/t/12",
            "",
        ];
        for link in others {
            assert_eq!(title_at(link), None, "{link}");
        }
    }
}
