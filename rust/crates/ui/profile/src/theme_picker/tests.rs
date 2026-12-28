/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 12:03:42.728851
+ Revised: 	2026/12/28 12:03:42.728851
*/

//! A theme picked while the one on screen changes.

use std::sync::Arc;
use std::sync::atomic::{AtomicBool, Ordering::SeqCst};
use std::thread;
use std::time::Duration;

use dioxus::prelude::*;
use renar_model_api::User;
use renar_model_theme::{BuiltIn, Custom, Mode};
use renar_platform_settings::Settings;
use renar_ui_shared::testing::{live, serve, use_app_on};
use renar_ui_shared::{Account, Theme, Words, outlive};

use super::pick;

#[component]
fn App(server: String) -> Element {
    use_app_on(&server);
    let settings = use_context_provider(Settings::default);
    use_context_provider(|| Signal::new(Theme::saved(&settings)));
    use_context_provider(|| Signal::new(false));
    rsx! {}
}

fn custom(name: &str) -> Theme {
    Theme::Custom(Box::new(Custom {
        id: Some(1),
        name: name.into(),
        mode: Mode::Dark,
        seed_color: "#336699".into(),
        theme_colors: [].into(),
        accents: [].into(),
    }))
}

fn nord() -> &'static BuiltIn {
    BuiltIn::named("nord").expect("a theme")
}

/// The address of a server that keeps every theme, and answers once `is_open`.
fn accounts(is_open: Arc<AtomicBool>) -> String {
    serve(move |_| {
        while !is_open.load(SeqCst) {
            thread::sleep(Duration::from_millis(1));
        }
        let user = User {
            theme: nord().name.into(),
            is_premium: true,
            ..User::default()
        };
        (200, serde_json::to_string(&user).expect("plain data"))
    })
}

fn put(theme: Theme) {
    theme.save(&consume_context::<Settings>());
    consume_context::<Signal<Theme>>().set(theme);
}

/// The theme on screen and the one of the next start, when "nord" was picked over `before` and the reader put on
/// `meanwhile` before the server answered.
async fn left_with(before: Option<Theme>, meanwhile: Option<Theme>) -> (Theme, Theme) {
    let is_open = Arc::new(AtomicBool::new(false));
    let server = accounts(is_open.clone());
    let mut dom = VirtualDom::new_with_props(App, AppProps { server });
    dom.rebuild_in_place();
    dom.in_scope(ScopeId::APP, || {
        consume_context::<Account>().set(Some(User::default()));
        before.into_iter().for_each(put);
        let picking = outlive(pick(nord(), consume_context::<Words>()));
        let mut done = consume_context::<Signal<bool>>();
        spawn(async move {
            picking.await;
            done.set(true);
        });
        meanwhile.into_iter().for_each(put);
    });
    is_open.store(true, SeqCst);
    let is_done =
        |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || *consume_context::<Signal<bool>>().peek());
    live(&mut dom, is_done).await;
    dom.in_scope(ScopeId::APP, || {
        let shown = consume_context::<Signal<Theme>>().peek().clone();
        (shown, Theme::saved(&consume_context::<Settings>()))
    })
}

/// The answer took off a custom theme that was put on after it was asked for.
#[tokio::test]
async fn a_custom_theme_put_on_while_another_is_saved_stays() {
    let nord = Theme::BuiltIn(nord());
    let (sea, sand) = (custom("Sea"), custom("Sand"));
    let own = |theme: &Theme| (theme.clone(), theme.clone());
    assert_eq!(left_with(None, None).await, own(&nord));
    assert_eq!(left_with(Some(sea.clone()), None).await, own(&nord));
    assert_eq!(left_with(None, Some(sea.clone())).await, own(&sea));
    assert_eq!(left_with(Some(sea), Some(sand.clone())).await, own(&sand));
}
