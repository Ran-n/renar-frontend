/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:41.170628
+ Revised: 	2026/12/27 20:41:41.170628
*/

//! Sending what a form asks for, so that the reader learns what came of it also after closing the form.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_platform_api::ApiError;
use renar_ui_shared::{Toasts, Words, outlive};

/// Runs `work` to its end even when the form that asks closes meanwhile. The form hears the answer; once it is gone, a
/// failure is told in a notice instead, unless `is_over` says that there is nothing to show for it. What a success
/// changes or tells belongs in `work`, which finds the app's context.
pub fn send<T: 'static>(
    work: impl Future<Output = Result<T, ApiError>> + 'static,
    is_over: impl Fn(&ApiError) -> bool + 'static,
) -> impl Future<Output = Option<Result<T, ApiError>>> {
    let form = Rc::new(());
    let asks = Rc::downgrade(&form);
    let answer = outlive(async move {
        let answer = work.await;
        if let Err(error) = &answer
            && asks.strong_count() == 0
            && !is_over(error)
        {
            consume_context::<Toasts>().complain(consume_context::<Words>().error(error));
        }
        answer
    });
    async move {
        let answer = answer.await;
        drop(form); // held until here: it goes with the form's own task
        answer
    }
}

#[cfg(test)]
mod tests {
    use std::cell::RefCell;
    use std::future::poll_fn;
    use std::rc::Rc;
    use std::task::{Poll, Waker};

    use dioxus::prelude::*;
    use renar_platform_api::ApiError;
    use renar_ui_shared::Toasts;
    use renar_ui_shared::testing::{settle, use_app};

    use super::send;

    /// The server, which answers once the test wakes who waits.
    #[derive(Clone, Default)]
    struct Server(Rc<RefCell<Option<Waker>>>);

    impl Server {
        async fn fail(self) -> Result<(), ApiError> {
            poll_fn(|task| {
                let woken = self.0.replace(Some(task.waker().clone()));
                woken.map_or(Poll::Pending, |_| Poll::Ready(()))
            })
            .await;
            Err(ApiError::Unreachable)
        }

        fn answer(&self) {
            let asking = self.0.borrow().clone();
            asking.expect("something was asked").wake();
        }
    }

    /// What the reader does with the form while the answer is on its way.
    #[derive(Clone, Copy, PartialEq)]
    enum Then {
        Waits,
        Closes,
    }

    #[component]
    fn Form(then: Then, open: Signal<bool>, heard: Signal<bool>) -> Element {
        use_hook(|| {
            let sent = send(consume_context::<Server>().fail(), |_| false);
            let (mut open, mut heard) = (open, heard);
            spawn(async move {
                heard.set(sent.await.is_some());
            });
            if then == Then::Closes {
                open.set(false);
            }
        });
        rsx! {}
    }

    /// Whether the form heard of the failure, and what the notice says.
    fn failed(then: Then) -> (bool, Option<String>) {
        fn app(then: Then) -> Element {
            use_app();
            let open = use_signal(|| true);
            let heard = use_context_provider(|| Signal::new(false));
            rsx! {
                if open() {
                    Form { then, open, heard }
                }
            }
        }
        let server = Server::default();
        let mut dom = VirtualDom::new_with_props(app, then).with_root_context(server.clone());
        dom.rebuild_in_place();
        settle(&mut dom);
        server.answer();
        settle(&mut dom);
        dom.in_scope(ScopeId::APP, || {
            let heard = *consume_context::<Signal<bool>>().peek();
            (heard, consume_context::<Toasts>().now())
        })
    }

    #[test]
    fn a_failure_is_told_once_wherever_the_reader_is() {
        assert_eq!(failed(Then::Waits), (true, None));
        let told = "Cannot reach server".to_owned();
        assert_eq!(failed(Then::Closes), (false, Some(told)));
    }
}
