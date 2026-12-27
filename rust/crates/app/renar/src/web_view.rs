/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 23:00:13.233061
+ Revised: 	2026/12/27 23:00:13.233061
*/

//! What the app draws with on Windows, Microsoft's `WebView2` runtime. Windows 11 has it and nearly every Windows 10; on
//! a computer without it no window can open, so a box of Windows' own says so.

use renar_model_i18n::Lang;
use rfd::{MessageButtons, MessageDialog, MessageDialogResult, MessageLevel};

/// Microsoft's page for whoever only wants to install it. The installer opens the same one (packaging/windows/update.iss).
const PAGE: &str = "https://developer.microsoft.com/microsoft-edge/webview2/consumer/";
const MISSING: &str = "Renar draws its screens with Microsoft Edge WebView2, which this computer doesn't have. Press OK to open Microsoft's download page, install it, then open Renar again.";

/// Whether this computer lacks it, asked as the window library will.
pub fn is_missing() -> bool {
    dioxus::desktop::wry::webview_version()
        .inspect_err(|error| tracing::error!(%error, "this computer has no WebView2"))
        .is_err()
}

/// Says so, and opens the page that has it if the reader wants.
pub fn tell(lang: Lang) {
    let answer = MessageDialog::new()
        .set_level(MessageLevel::Warning)
        .set_title("Renar")
        .set_description(lang.tr(MISSING))
        .set_buttons(MessageButtons::OkCancel)
        .show();
    if answer == MessageDialogResult::Ok
        && let Err(error) = webbrowser::open(PAGE)
    {
        tracing::error!(%error, "the page of WebView2 couldn't be opened");
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn it_is_said_in_every_language() {
        for lang in Lang::ALL {
            assert_eq!(lang.tr(MISSING) == MISSING, lang == Lang::English);
            assert!(lang.tr(MISSING).contains("WebView2"));
        }
    }

    #[test]
    fn the_installer_opens_the_same_page() {
        let code = include_str!(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../../../packaging/windows/update.iss"
        ));
        assert!(code.contains(PAGE));
    }
}
