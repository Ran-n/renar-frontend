/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 20:41:41.080768
+ Revised: 	2026/12/28 08:39:25.008119
*/

//! What the tests of the screens' crates drive a part of the app with: everything it finds in the context, no window,
//! and a server that no request reaches, or one that answers as the test says ([`serve`]). Only built for tests (the feature `testing`).

use std::io::{BufRead, BufReader, Read, Write, copy, sink};
use std::net::{TcpListener, TcpStream};
use std::pin::pin;
use std::sync::Arc;
use std::task::{Context, Waker};
use std::thread;
use std::time::Duration;

use dioxus::core::{AttributeValue, Mutation, Mutations};
use dioxus::prelude::*;
use renar_model_i18n::Lang;
use renar_platform_api::Api;

use crate::{Account, Changes, Dialogs, Nav, Screen, Toasts, Trail, Words};

/// More rounds than any test needs: one that never settles fails instead of hanging.
const ROUNDS: u32 = 1000;
/// Longer than any test waits for its server.
const PATIENCE: Duration = Duration::from_secs(20);
/// How often a test looks whether what it waits for is there.
const LOOK: Duration = Duration::from_millis(10);

/// Provides what the app gives its screens, in English, with the Library open. Every request fails at once, before it
/// leaves the device, and never as an ended session: that would touch what is saved.
pub fn use_app() {
    use_app_on("nowhere");
}

/// As [`use_app`], with the server at `address`.
pub fn use_app_on(address: &str) {
    use_context_provider(|| Api::at(address, Some("token")));
    let lang = use_signal(|| Lang::English);
    use_context_provider(|| Words::new(lang));
    use_context_provider(Account::new);
    use_context_provider(Changes::new);
    use_context_provider(Dialogs::new);
    use_context_provider(Toasts::new);
    let trail = use_signal(|| Trail::new(Screen::Library));
    use_context_provider(|| Nav::new(trail));
}

/// The values the attribute `name` got in `drawn`, in the order it is drawn. Not those that are written out in the markup
/// itself, which never change.
#[must_use]
pub fn told(drawn: &Mutations, name: &str) -> Vec<String> {
    let attributes = drawn.edits.iter().filter_map(|edit| match edit {
        Mutation::SetAttribute {
            name: told, value, ..
        } if *told == name => Some(value),
        _ => None,
    });
    let texts = attributes.filter_map(|value| match value {
        AttributeValue::Text(text) => Some(text.clone()),
        AttributeValue::Bool(is_so) => Some(is_so.to_string()),
        AttributeValue::Int(number) => Some(number.to_string()),
        _ => None,
    });
    texts.collect()
}

/// Draws `dom` and runs its tasks until nothing moves any more.
///
/// # Panics
/// When it never does.
pub fn settle(dom: &mut VirtualDom) {
    for _ in 0..ROUNDS {
        let mut context = Context::from_waker(Waker::noop());
        if pin!(dom.wait_for_work()).poll(&mut context).is_pending() {
            return;
        }
        dom.render_immediate_to_vec();
    }
    panic!("the app never comes to rest");
}

/// The address of a server that gives each request the status and the body `answer` has for it, asked as
/// `GET /media/7?size=2`. Each has a thread of its own, so an answer can wait for another request.
///
/// # Panics
/// When this computer has no free port.
pub fn serve(answer: impl Fn(&str) -> (u16, String) + Send + Sync + 'static) -> String {
    let listener = TcpListener::bind("127.0.0.1:0").expect("a free port");
    let address = listener.local_addr().expect("its address");
    let answer = Arc::new(answer);
    thread::spawn(move || {
        for line in listener.incoming().flatten() {
            let answer = answer.clone();
            // whoever asked may be gone by then
            thread::spawn(move || drop(reply(&line, &*answer)));
        }
    });
    format!("http://{address}")
}

fn reply(mut line: &TcpStream, answer: &dyn Fn(&str) -> (u16, String)) -> std::io::Result<()> {
    let mut request = BufReader::new(line);
    let mut first = String::new();
    request.read_line(&mut first)?;
    let mut length = 0;
    loop {
        let mut header = String::new();
        request.read_line(&mut header)?;
        let Some((name, value)) = header.split_once(':') else {
            break; // the empty line after the last one
        };
        if name.eq_ignore_ascii_case("content-length") {
            length = value.trim().parse().unwrap_or(0);
        }
    }
    copy(&mut request.take(length), &mut sink())?;
    let asked = first.rsplit_once(' ').map_or("", |(asked, _)| asked);
    let (status, body) = answer(asked);
    let length = body.len();
    write!(
        line,
        "HTTP/1.1 {status} Said\r\ncontent-type: application/json\r\ncontent-length: {length}\r\nconnection: close\r\n\r\n{body}"
    )
}

/// Draws `dom` and runs its tasks, over a server of [`serve`], until `is_done`. Call it in a `tokio::test`.
///
/// # Panics
/// When it never is.
pub async fn live(dom: &mut VirtualDom, is_done: impl Fn(&VirtualDom) -> bool) {
    let living = async {
        while !is_done(dom) {
            // work that redraws nothing doesn't end the wait
            drop(tokio::time::timeout(LOOK, dom.wait_for_work()).await);
            dom.render_immediate_to_vec();
        }
    };
    let ended = tokio::time::timeout(PATIENCE, living).await;
    ended.expect("what the test waits for never happens");
}
