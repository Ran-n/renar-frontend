/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.445452
+ Revised: 	2026/12/28 12:54:26.031392
*/

//! Someone's profile as it is loaded.

use dioxus::prelude::*;
use renar_model_api::PublicUser;
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_shared::Account;
use renar_ui_stats::List;
use renar_ui_watch::complain;

use crate::Social;
use crate::sources::Saved;

/// The screen's state.
#[derive(Clone, Copy, PartialEq)]
pub struct Person {
    username: Signal<String>,
    id: Signal<Option<i64>>,
    /// Who they are; `None` until the server has said it.
    pub user: Signal<Option<PublicUser>>,
    /// Why it didn't.
    pub problem: Signal<Option<ApiError>>,
    /// What they saved.
    pub library: List<Saved>,
    suspended: Signal<bool>,
    /// Counts loads: the newest wins.
    turn: Signal<u64>,
    /// Counts what the reader did to the profile: an answer on its way meanwhile may be from before it.
    edits: Signal<u64>,
}

/// Whether the account was suspended.
const fn is_gone(error: &ApiError) -> bool {
    matches!(error, ApiError::Refused { status: 410, .. })
}

/// The id of the person called exactly `username` among `found`.
fn id_in(found: &[PublicUser], username: &str) -> Option<i64> {
    let same = |user: &&PublicUser| user.username.to_lowercase() == username.to_lowercase();
    found.iter().find(same).map(|user| user.id)
}

fn nobody() -> ApiError {
    ApiError::Refused {
        status: 404,
        detail: "User not found".into(),
    }
}

impl Person {
    /// Nothing loaded yet. Call it inside a component.
    pub fn new(username: String) -> Self {
        let id = Signal::new(None);
        Self {
            username: Signal::new(username),
            id,
            user: Signal::new(None),
            problem: Signal::new(None),
            library: List::new(Saved(id)),
            suspended: Signal::new(false),
            turn: Signal::new(0),
            edits: Signal::new(0),
        }
    }

    /// Whether any answer said that the account is suspended; the caller is redrawn when it changes.
    pub fn is_suspended(self) -> bool {
        let gone = |problem: Signal<Option<ApiError>>| problem.read().as_ref().is_some_and(is_gone);
        (self.suspended)() || gone(self.library.problem) || gone(self.library.stuck)
    }

    /// Shows the account as suspended.
    pub fn suspend(mut self) {
        self.suspended.set(true);
    }

    /// Loads the profile and the library. What is on screen stays until the new ones come.
    pub fn load(mut self) {
        let (turn, edits) = (*self.turn.peek() + 1, *self.edits.peek());
        self.turn.set(turn);
        self.problem.set(None);
        spawn(async move {
            let answer = self.fetch().await;
            if *self.turn.peek() != turn {
                return;
            }
            match answer {
                Ok(_) if *self.edits.peek() != edits => self.load(), // it may be from before the edit
                Ok(user) => self.show(user),
                Err(error) if is_gone(&error) => self.suspend(),
                Err(error) => self.fail(error),
            }
        });
    }

    /// Shows what the reader just did to the profile, which the server has.
    pub fn edit(mut self, change: impl FnOnce(&mut PublicUser)) {
        if let Some(user) = self.user.write().as_mut() {
            change(user);
            *self.edits.write() += 1;
        }
    }

    async fn fetch(mut self) -> Result<PublicUser, ApiError> {
        let id = self.find().await?;
        if *self.id.peek() != Some(id) {
            self.id.set(Some(id));
        }
        // the first time both load at once; later the profile goes first, to say whether there still is a library
        if self.user.peek().is_none() {
            self.library.refresh();
        }
        consume_context::<Api>().user(id).await
    }

    /// The person's id: the reader's own, one of somebody met, or what a search says. The search leaves the reader out.
    async fn find(self) -> Result<i64, ApiError> {
        if let Some(id) = *self.id.peek() {
            return Ok(id);
        }
        let username = self.username.peek().clone();
        let own = consume_context::<Account>().now();
        let own = own.filter(|user| user.username.to_lowercase() == username.to_lowercase());
        let known = own.map(|user| user.id);
        let met = || consume_context::<Social>().id_of(&username);
        if let Some(id) = known.or_else(met) {
            return Ok(id);
        }
        let found = consume_context::<Api>().search_users(&username).await?;
        id_in(&found, &username).ok_or_else(nobody)
    }

    fn show(mut self, user: PublicUser) {
        let is_first = self.user.peek().is_none();
        self.suspended.set(false);
        self.user.set(Some(user));
        if !is_first {
            self.library.refresh();
        }
    }

    /// A profile already on screen stays there, and the reader is told that it may be old.
    fn fail(mut self, error: ApiError) {
        if self.user.peek().is_some() {
            complain(&error, None);
        } else if error != ApiError::SessionOver && !ended(&error) {
            self.problem.set(Some(error));
        }
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;
    use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::SeqCst};
    use std::thread;
    use std::time::Duration;

    use dioxus::prelude::*;
    use renar_model_api::PublicUser;
    use renar_ui_shared::testing::{live, serve, use_app_on};
    use serde_json::json;

    use super::{Person, id_in};
    use crate::Social;

    #[component]
    fn Profile(server: String) -> Element {
        use_app_on(&server);
        use_context_provider(Social::new);
        let person = use_hook(|| {
            let _ = consume_context::<Social>().page_of(7, "ana");
            Person::new("ana".to_owned())
        });
        use_context_provider(|| person);
        rsx! {}
    }

    /// What the server has, and whether it keeps its answers back.
    #[derive(Default)]
    struct Server {
        asked: AtomicUsize,
        is_reported: AtomicBool,
        is_shut: AtomicBool,
    }

    fn open(there: Arc<Server>) -> String {
        serve(move |asked| {
            if asked != "GET /users/7" {
                return (200, "[]".to_owned());
            }
            let read = json!({
                "id": 7, "username": "ana", "created_at": "2026-01-01T00:00:00Z",
                "reported_by_me": there.is_reported.load(SeqCst)
            });
            there.asked.fetch_add(1, SeqCst);
            while there.is_shut.load(SeqCst) {
                thread::sleep(Duration::from_millis(1));
            }
            (200, read.to_string())
        })
    }

    /// The server had read the profile before the report, and its answer came after it.
    #[tokio::test]
    async fn a_report_made_while_the_profile_loads_again_stays() {
        let state = Arc::new(Server::default());
        let server = open(state.clone());
        let mut dom = VirtualDom::new_with_props(Profile, ProfileProps { server });
        dom.rebuild_in_place();
        let person = dom.in_scope(ScopeId::APP, consume_context::<Person>);
        let user = person.user;
        let shown = |dom: &VirtualDom| {
            let read = || user.peek().as_ref().map(|user| user.reported_by_me);
            dom.in_scope(ScopeId::APP, read)
        };
        dom.in_scope(ScopeId::APP, || person.load());
        live(&mut dom, |dom| shown(dom) == Some(false)).await;
        state.is_shut.store(true, SeqCst);
        dom.in_scope(ScopeId::APP, || person.load());
        live(&mut dom, |_| state.asked.load(SeqCst) == 2).await;
        state.is_reported.store(true, SeqCst);
        dom.in_scope(ScopeId::APP, || {
            person.edit(|user| user.reported_by_me = true);
        });
        state.is_shut.store(false, SeqCst);
        live(&mut dom, |dom| {
            assert_eq!(shown(dom), Some(true));
            state.asked.load(SeqCst) == 3
        })
        .await;
    }

    #[test]
    fn only_the_whole_name_is_the_person_in_any_case() {
        let person = |id, name: &str| PublicUser {
            id,
            username: name.into(),
            ..PublicUser::default()
        };
        let found = [person(1, "reader_two"), person(2, "Reader")];
        assert_eq!(id_in(&found, "reader"), Some(2));
        assert_eq!(id_in(&found, "read"), None);
    }
}
