/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.087241
+ Revised: 	2026/12/25 02:50:32.087241
*/

//! Putting a title on one of the reader's lists, or on a new one.

use std::cell::RefCell;
use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::TitleList;
use renar_model_i18n::fill;
use renar_platform_api::{Api, ApiError, TitleRef};
use renar_ui_shared::{Dialog, Loading, Symbol, Toasts, Words, use_words};

use crate::naming::NameDialog;
use crate::saving::{Saving, is_over, use_saving};
use crate::{Failure, MenuItem};

/// The list a first try made, when putting the title on it failed: trying again fills that one, not another.
#[derive(Debug, Clone, PartialEq, Eq)]
struct Made {
    id: i64,
    name: String,
}

#[derive(Clone, Copy, PartialEq)]
struct Picker {
    title: CopyValue<TitleRef>,
    /// Every list, or that they didn't load; `None` while they are on their way.
    lists: Signal<Option<Result<Vec<TitleList>, ()>>>,
    /// The name of a new list is being asked for.
    naming: Signal<bool>,
    made: CopyValue<Rc<RefCell<Option<Made>>>>,
    saving: Saving,
    onclose: EventHandler,
}

impl Picker {
    fn load(mut self) {
        self.lists.set(None);
        let api = consume_context::<Api>();
        self.saving.stay(async move {
            match api.all_lists().await {
                Ok(lists) => self.lists.set(Some(Ok(lists))),
                Err(error) if is_over(&error) => {}
                Err(error) => {
                    tracing::warn!(%error, "could not load the lists to pick one from");
                    self.lists.set(Some(Err(())));
                }
            }
        });
    }

    fn add_to(self, list: Made) {
        let (api, title) = (consume_context::<Api>(), self.title.cloned());
        let work = async move {
            api.add_to_list(list.id, &title).await?;
            say_added(&list.name);
            Ok(())
        };
        self.saving.run(work, move |()| self.onclose.call(()));
    }

    fn add_to_new(self, name: String) {
        let (api, title) = (consume_context::<Api>(), self.title.cloned());
        let made = self.made.cloned();
        let work = async move {
            let list = named(&api, &made, &name).await?;
            api.add_to_list(list, &title).await?;
            say_added(&name);
            Ok(())
        };
        self.saving.run(work, move |()| self.onclose.call(()));
    }
}

/// The id of a list called `name`: a new one, or the one `made` before under the name it has now.
async fn named(api: &Api, made: &RefCell<Option<Made>>, name: &str) -> Result<i64, ApiError> {
    let before = made.borrow().clone();
    let id = match before {
        Some(list) if list.name == name => return Ok(list.id),
        Some(list) => api.rename_list(list.id, name).await?.id,
        None => api.create_list(name).await?.id,
    };
    made.replace(Some(Made {
        id,
        name: name.to_owned(),
    }));
    Ok(id)
}

fn say_added(name: &str) {
    let words = consume_context::<Words>();
    let text = fill(words.tr(r#"Added to "{name}""#), &[("name", name)]);
    consume_context::<Toasts>().say(text);
}

/// Asks which list `title` goes on, for as long as it is drawn; `onclose` when it is done or put away. `title` carries
/// the name as the reader sees it.
#[component]
pub fn AddToList(title: TitleRef, onclose: EventHandler) -> Element {
    let saving = use_saving();
    let picker = Picker {
        title: use_hook(|| CopyValue::new(title)),
        lists: use_signal(|| None),
        naming: use_signal(|| false),
        made: use_hook(|| CopyValue::new(Rc::default())),
        saving,
        onclose,
    };
    use_hook(|| picker.load());
    if *picker.naming.read() {
        return rsx! {
            NameDialog { label: "New list", busy: saving.busy(), onclose,
                onsubmit: move |name: String| picker.add_to_new(name),
            }
        };
    }
    rsx! { Pick { picker } }
}

#[component]
fn Pick(picker: Picker) -> Element {
    let words = use_words();
    let mut naming = picker.naming;
    let close = move |()| picker.onclose.call(());
    rsx! {
        Dialog {
            title: words.tr("Add to list"), onclose: close,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| close(()), {words.tr("Close")} }
            },
            match &*picker.lists.read() {
                None => rsx! { div { class: "lists-wait", Loading {} } },
                Some(Err(())) => rsx! {
                    Failure { text: words.tr("Could not load lists"), onretry: move |()| picker.load() }
                },
                Some(Ok(lists)) => rsx! {
                    div { class: "options lists-pick",
                        for list in lists.iter() {
                            Choice { key: "{list.id}", id: list.id, name: list.name.clone(), picker }
                        }
                        MenuItem { symbol: Symbol::Add, text: words.tr("New list…"), onpick: move |()| naming.set(true) }
                    }
                },
            }
        }
    }
}

#[component]
fn Choice(id: i64, name: String, picker: Picker) -> Element {
    rsx! {
        MenuItem {
            symbol: Symbol::ListPlay, text: name.clone(),
            onpick: move |()| picker.add_to(Made { id, name: name.clone() }),
        }
    }
}
