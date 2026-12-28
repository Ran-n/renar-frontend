/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 07:30:19.550422
+ Revised: 	2026/12/28 07:30:19.550422
*/

//! Renar's mark, breathing while an update comes down or goes in.

use dioxus::prelude::*;
use renar_platform_update::State;
use renar_ui_shared::{MARK, use_words};

use crate::state::Updates;
use crate::wording::downloading_text;

/// The mark, which tells a screen reader how far the download is, or that the update is going in.
#[component]
pub fn Working() -> Element {
    let updates = use_context::<Updates>();
    let lang = use_words().lang();
    let snapshot = updates.snapshot.read();
    let percent = (snapshot.state == State::Downloading).then_some(snapshot.percent);
    let said = percent.map_or_else(
        || lang.tr("Saving and updating…").to_owned(),
        |percent| downloading_text(percent, lang),
    );
    rsx! {
        span {
            class: "update-working working", role: "progressbar", aria_label: lang.tr("Progress"), aria_valuemin: "0",
            aria_valuemax: "100", aria_valuenow: percent, aria_valuetext: said, dangerous_inner_html: MARK,
        }
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_platform_update::{Snapshot, State};
    use renar_ui_shared::testing::{told, use_app};

    use super::Working;
    use crate::state::Updates;

    #[component]
    fn App(state: State) -> Element {
        use_app();
        let mut updates = use_context_provider(Updates::new);
        use_hook(|| {
            updates.snapshot.set(Snapshot {
                state,
                percent: 40,
                ..Snapshot::default()
            });
        });
        rsx! { Working {} }
    }

    /// What it says, and the percentage it is at.
    fn said(state: State) -> [Vec<String>; 2] {
        let mut dom = VirtualDom::new_with_props(App, AppProps { state });
        let drawn = dom.rebuild_to_vec();
        ["aria-valuetext", "aria-valuenow"].map(|name| told(&drawn, name))
    }

    #[test]
    fn a_download_says_how_far_it_is_and_an_installation_that_it_goes_on() {
        let download = said(State::Downloading);
        assert_eq!(download, [vec!["Downloading… 40%"], vec!["40"]]);
        let installation = said(State::Installing);
        assert_eq!(installation, [vec!["Saving and updating…"], vec![]]);
    }
}
