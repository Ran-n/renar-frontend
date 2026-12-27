/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.104263
+ Revised: 	2026/12/27 23:47:13.169284
*/

//! How a place looks: the platform's logo or icon, and the screen's.

use dioxus::prelude::*;
use renar_model_api::{StreamingProvider, WatchScreen};
use renar_ui_shared::{Icon, Picture, Symbol, Words, use_words};

use super::known::{Known, Services};
use super::services::{Mark, mark, name};
use crate::Place;

/// A screen's icon, and its name, a text to translate.
pub const fn look_of(screen: WatchScreen) -> (Symbol, &'static str) {
    match screen {
        WatchScreen::Tv => (Symbol::Tv, "TV"),
        WatchScreen::Computer => (Symbol::Computer, "Computer"),
        WatchScreen::Tablet => (Symbol::Tablet, "Tablet"),
        WatchScreen::Phone => (Symbol::Phone, "Phone"),
        WatchScreen::Cinema => (Symbol::Cinema, "Cinema"),
    }
}

/// The platform `place` names, among `services`.
pub fn service_of(place: Place, services: Option<&Services>) -> Option<StreamingProvider> {
    let id = place.provider?;
    services?.iter().find(|service| service.id == id).cloned()
}

/// What the platform and the screen of `place` are called, those that are said. A platform nobody can name yet is
/// "Streaming".
pub fn names(place: Place, services: Option<&Services>, words: Words) -> [Option<String>; 2] {
    let platform = place.provider.map(|_| {
        let service = service_of(place, services);
        service.map_or_else(
            || words.tr("Streaming").to_owned(),
            |service| name(&service, words),
        )
    });
    let screen = place
        .screen
        .map(|screen| words.tr(look_of(screen).1).to_owned());
    [platform, screen]
}

/// A platform's logo, or the icon that stands for it.
#[component]
pub fn ServiceMark(service: Option<StreamingProvider>, size: u32) -> Element {
    let logo = service
        .as_ref()
        .and_then(|service| service.logo_url.clone());
    let side = format!("width: {size}px; height: {size}px");
    match (logo, mark(service.as_ref())) {
        (Some(logo), _) => rsx! {
            span { class: "watch-logo", style: side, Picture { path: logo, fallback: Symbol::Streaming } }
        },
        (None, Mark::Logo(svg)) => {
            rsx! { span { class: "watch-logo", style: side, dangerous_inner_html: svg } }
        }
        (None, Mark::Icon(symbol)) => rsx! { Icon { symbol, size } },
    }
}

/// The marks of `place`: the platform's and after it the screen's, small; the screen's alone without a platform.
#[component]
pub fn Marks(
    place: Place,
    services: Option<Services>,
    size: u32,
    #[props(default)] children: Element,
) -> Element {
    let screen = place.screen.map(|screen| look_of(screen).0);
    rsx! {
        if place.provider.is_some() {
            ServiceMark { service: service_of(place, services.as_ref()), size }
        } else {
            Icon { symbol: screen.unwrap_or(Symbol::AddPlace), size }
        }
        {children}
        if let Some(symbol) = screen.filter(|_| place.provider.is_some()) {
            Icon { symbol, size: size - 4 }
        }
    }
}

/// Where something was watched, as a diary's row shows it; nothing when it wasn't said.
#[component]
pub fn PlaceMarks(place: Place) -> Element {
    let words = use_words();
    let services = use_services(place.provider);
    if place == Place::default() {
        return rsx! {};
    }
    let said = names(place, services.read().as_ref(), words)
        .into_iter()
        .flatten()
        .collect::<Vec<_>>()
        .join(" · ");
    rsx! {
        span { class: "watch-marks", role: "img", title: said.clone(), aria_label: said,
            Marks { place, services: services(), size: 18 }
        }
    }
}

/// The platforms, brought once there is a `provider` to name among them.
fn use_services(provider: Option<i64>) -> Signal<Option<Services>> {
    let known = use_root_context(Known::default);
    let mut services = use_signal(|| known.now());
    // a list hands its rows other watches, so another platform is asked for too
    use_effect(use_reactive((&provider,), move |(provider,)| {
        if services.peek().is_some() || provider.is_none() {
            return;
        }
        let known = known.clone();
        spawn(async move {
            match known.ask().await {
                Ok(came) => services.set(Some(came)),
                Err(error) => tracing::warn!(%error, "a watch's platform couldn't be named"),
            }
        });
    }));
    services
}

#[cfg(test)]
mod tests {
    use std::rc::Rc;

    use dioxus::prelude::*;
    use renar_model_api::StreamingProvider;
    use renar_ui_shared::testing::{settle, use_app};

    use super::use_services;
    use crate::place::known::{Known, Services};

    /// Whose platform the row has.
    type Provider = Signal<Option<i64>>;
    type Named = Signal<Option<Signal<Option<Services>>>>;

    #[component]
    fn Row(provider: Option<i64>) -> Element {
        let services = use_services(provider);
        let mut named = use_context::<Named>();
        use_hook(|| named.set(Some(services)));
        rsx! {}
    }

    /// A row drawn for a watch without a platform kept "Streaming" for the next one it was given.
    #[test]
    fn a_row_given_another_watch_names_its_platform() {
        fn app() -> Element {
            use_app();
            use_root_context(Known::default);
            use_context_provider(|| Named::new(None));
            let provider = use_context_provider(|| Provider::new(None));
            rsx! { Row { provider: provider() } }
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        settle(&mut dom);
        dom.in_scope(ScopeId::APP, || {
            let service = StreamingProvider {
                id: 8,
                ..StreamingProvider::default()
            };
            consume_context::<Known>().keep(Rc::new(vec![service]));
            consume_context::<Provider>().set(Some(8));
        });
        settle(&mut dom);
        dom.in_scope(ScopeId::APP, || {
            let named = consume_context::<Named>();
            let services = named.peek().expect("the row was drawn");
            assert!(services.peek().is_some());
        });
    }
}
