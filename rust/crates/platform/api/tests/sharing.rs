/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:45:56.956314
+ Revised: 	2026/12/25 15:51:55.325627
*/

//! Reads that are asked for at the same moment go out once, and never bring an answer from before a change.

use std::time::Duration;

use futures_util::future::{join, join3};
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError};
use serde_json::json;
use wiremock::matchers::{method, path};
use wiremock::{Mock, MockServer, ResponseTemplate};

const UNREAD: &str = "/notifications/unread_count";
/// How long the server takes: the reads of a test overlap.
const SLOW: Duration = Duration::from_millis(300);
/// Long enough for a request to be on its way, and well before its answer.
const SOON: Duration = Duration::from_millis(100);

fn slow(count: i32) -> ResponseTemplate {
    ResponseTemplate::new(200)
        .set_body_json(json!({ "count": count }))
        .set_delay(SLOW)
}

/// A server whose first answer is `first`, and whose later ones count 2.
async fn server(first: ResponseTemplate) -> MockServer {
    let server = MockServer::start().await;
    Mock::given(path(UNREAD))
        .respond_with(first)
        .up_to_n_times(1)
        .mount(&server)
        .await;
    Mock::given(path(UNREAD))
        .respond_with(slow(2))
        .mount(&server)
        .await;
    Mock::given(method("POST"))
        .respond_with(ResponseTemplate::new(204))
        .mount(&server)
        .await;
    server
}

/// It has asked for something else already: making the client and its connection can take longer than [`SOON`] when every
/// test does so at once.
async fn signed_in(server: &MockServer) -> Api {
    let api = Api::at(&server.uri(), Some("token"));
    let missing = api.details(1, Lang::English).await;
    assert!(matches!(
        missing,
        Err(ApiError::Refused { status: 404, .. })
    ));
    api
}

/// How many times `server` was asked for `route`.
async fn asked(server: &MockServer, route: &str) -> usize {
    let requests = server.received_requests().await.expect("it records them");
    requests
        .iter()
        .filter(|request| request.url.path() == route)
        .count()
}

/// Asks `api` a little later.
async fn soon(api: &Api) -> Result<i32, ApiError> {
    tokio::time::sleep(SOON).await;
    api.unread().await
}

#[tokio::test]
async fn the_same_read_asked_for_at_once_goes_out_once() {
    let server = server(slow(1)).await;
    let api = signed_in(&server).await;
    let other = api.clone();
    let answers = join3(api.unread(), other.unread(), soon(&api)).await;
    assert_eq!(answers, (Ok(1), Ok(1), Ok(1)));
    assert_eq!(asked(&server, UNREAD).await, 1);
}

#[tokio::test]
async fn an_answer_is_not_kept() {
    let server = server(slow(1)).await;
    let api = signed_in(&server).await;
    assert_eq!(api.unread().await, Ok(1));
    assert_eq!(api.unread().await, Ok(2));
    assert_eq!(asked(&server, UNREAD).await, 2);
}

#[tokio::test]
async fn reads_that_differ_in_their_query_are_two() {
    let server = MockServer::start().await;
    let api = signed_in(&server).await;
    let _ = join(
        api.details(7, Lang::English),
        api.details(7, Lang::Galician),
    )
    .await;
    assert_eq!(asked(&server, "/catalog/7").await, 2);
}

#[tokio::test]
async fn everyone_who_waits_hears_of_a_failure() {
    let server = server(ResponseTemplate::new(500).set_delay(SLOW)).await;
    let api = signed_in(&server).await;
    let (one, other) = join(api.unread(), soon(&api)).await;
    assert!(matches!(one, Err(ApiError::Refused { status: 500, .. })));
    assert_eq!(one, other);
    assert_eq!(asked(&server, UNREAD).await, 1);
}

#[tokio::test]
async fn who_leaves_does_not_take_the_answer_from_the_others() {
    let server = server(slow(1)).await;
    let api = signed_in(&server).await;
    let leaving = tokio::time::timeout(SOON * 2, api.unread());
    let (left, stayed) = join(leaving, soon(&api)).await;
    assert!(left.is_err(), "it was to leave before the answer");
    assert_eq!(stayed, Ok(1));
    assert_eq!(asked(&server, UNREAD).await, 1);
}

#[tokio::test]
async fn a_read_everyone_left_is_not_waited_for_again() {
    let server = server(slow(1)).await;
    let api = signed_in(&server).await;
    let left = tokio::time::timeout(SOON, api.unread()).await;
    assert!(left.is_err(), "it was to leave before the answer");
    assert_eq!(api.unread().await, Ok(2));
    assert_eq!(asked(&server, UNREAD).await, 2);
}

#[tokio::test]
async fn a_read_after_a_write_does_not_join_one_from_before_it() {
    let server = server(slow(1)).await;
    let api = signed_in(&server).await;
    let writing = async {
        tokio::time::sleep(SOON).await;
        api.read_all_notifications().await.expect("written");
        api.unread().await
    };
    let (before, after) = join(api.unread(), writing).await;
    assert_eq!((before, after), (Ok(1), Ok(2)));
    assert_eq!(asked(&server, UNREAD).await, 2);
}

#[tokio::test]
async fn a_read_after_the_server_s_news_does_not_join_one_from_before_it() {
    let server = server(slow(1)).await;
    let news = ResponseTemplate::new(200)
        .set_body_string("event: library_changed\ndata: {}\n\n")
        .set_delay(SOON);
    Mock::given(path("/events"))
        .respond_with(news)
        .mount(&server)
        .await;
    let api = signed_in(&server).await;
    let (told, mut hears) = tokio::sync::mpsc::unbounded_channel();
    let after = async {
        hears.recv().await.expect("the news");
        api.unread().await
    };
    let both = join(api.unread(), after);
    let listening = api.listen(move |event| told.send(event).expect("the test still listens"));
    let answers = tokio::select! {
        answers = both => answers,
        () = listening => panic!("the session goes on"),
    };
    assert_eq!(answers, (Ok(1), Ok(2)));
}

#[tokio::test]
async fn another_session_s_read_is_not_joined() {
    let server = server(slow(1)).await;
    let api = signed_in(&server).await;
    let leaving = async {
        tokio::time::sleep(SOON).await;
        api.sign_out();
        api.unread().await
    };
    let (before, after) = join(api.unread(), leaving).await;
    assert_eq!((before, after), (Err(ApiError::SessionOver), Ok(2)));
}
