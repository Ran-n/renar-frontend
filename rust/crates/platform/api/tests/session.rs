/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:40.265955
+ Revised: 	2026/12/28 05:36:12.558456
*/

//! Whose answer it is: retries, sessions that end or change under a request, and the server's news.

use std::io::Read;
use std::net::TcpListener;
use std::time::{Duration, Instant};

use renar_model_api::PasswordChange;
use renar_platform_api::{Api, ApiError, Credentials, Event};
use serde_json::json;
use wiremock::matchers::{header, method, path};
use wiremock::{Mock, MockServer, ResponseTemplate};

const WHO: Credentials<'_> = Credentials {
    username: "reader",
    password: "pass",
};

fn unread(count: i32) -> ResponseTemplate {
    ResponseTemplate::new(200).set_body_json(json!({ "count": count }))
}

#[test]
fn a_build_for_an_https_server_talks_to_no_plain_one() {
    let secure = option_env!("RENAR_API_URL").is_none_or(|base| base.starts_with("https://"));
    assert!(Api::may_use(" HTTPS://api.example.org/ "));
    assert_eq!(Api::may_use("http://192.168.0.50:8000"), !secure);
    assert_eq!(Api::may_use("192.168.0.50"), !secure);
}

#[tokio::test]
async fn a_sign_in_starts_the_session_its_requests_carry() {
    let server = MockServer::start().await;
    let token = json!({ "access_token": "new", "token_type": "bearer" });
    Mock::given(path("/auth/login"))
        .respond_with(ResponseTemplate::new(200).set_body_json(token))
        .mount(&server)
        .await;
    Mock::given(path("/notifications/unread_count"))
        .and(header("authorization", "Bearer new"))
        .respond_with(unread(3))
        .mount(&server)
        .await;
    let api = Api::at(&server.uri(), None);
    assert!(!api.has_session());
    api.sign_in(WHO).await.expect("signed in");
    assert_eq!(api.unread().await, Ok(3));
}

#[tokio::test]
async fn an_authenticator_is_asked_for_and_not_taken_for_a_wrong_password() {
    let server = MockServer::start().await;
    let body = json!({ "detail": "authenticator_required", "challenge": "proof" });
    Mock::given(path("/auth/login"))
        .respond_with(ResponseTemplate::new(403).set_body_json(body))
        .mount(&server)
        .await;
    let answer = Api::at(&server.uri(), None).sign_in(WHO).await;
    let Err(ApiError::Challenged(challenge)) = answer else {
        panic!("{answer:?}");
    };
    assert!(challenge.must_set_up);
}

#[tokio::test]
async fn an_answer_that_comes_after_signing_out_is_dropped() {
    let server = MockServer::start().await;
    Mock::given(path("/notifications/unread_count"))
        .respond_with(unread(3).set_delay(Duration::from_millis(200)))
        .mount(&server)
        .await;
    let api = Api::at(&server.uri(), Some("old"));
    let sign_out = async {
        tokio::time::sleep(Duration::from_millis(50)).await;
        api.sign_out();
    };
    let (answer, ()) = futures_util::future::join(api.unread(), sign_out).await;
    assert_eq!(answer, Err(ApiError::SessionOver));
}

#[tokio::test]
async fn a_request_refused_because_the_password_changed_meanwhile_is_sent_again() {
    let server = MockServer::start().await;
    Mock::given(path("/auth/change_password"))
        .respond_with(new_token())
        .mount(&server)
        .await;
    Mock::given(path("/notifications/unread_count"))
        .and(header("authorization", "Bearer old"))
        .respond_with(ResponseTemplate::new(401).set_delay(Duration::from_millis(300)))
        .mount(&server)
        .await;
    Mock::given(path("/notifications/unread_count"))
        .and(header("authorization", "Bearer new"))
        .respond_with(unread(5))
        .mount(&server)
        .await;
    let api = Api::at(&server.uri(), Some("old"));
    let change = PasswordChange::default();
    let (answer, changed) =
        futures_util::future::join(api.unread(), api.change_password(&change)).await;
    assert_eq!((answer, changed), (Ok(5), Ok(())));
}

/// A server where the password is being changed: it refuses the old token at once, and answers the change with
/// `changed` only later.
async fn changing_the_password(changed: ResponseTemplate) -> MockServer {
    let server = MockServer::start().await;
    Mock::given(path("/auth/change_password"))
        .respond_with(changed.set_delay(Duration::from_millis(300)))
        .mount(&server)
        .await;
    Mock::given(header("authorization", "Bearer old"))
        .respond_with(ResponseTemplate::new(401))
        .mount(&server)
        .await;
    server
}

fn new_token() -> ResponseTemplate {
    ResponseTemplate::new(200)
        .set_body_json(json!({ "access_token": "new", "token_type": "bearer" }))
}

/// The change of the password on `server`, and what a request sent just after it answers.
async fn changed_and_read(server: &MockServer) -> (Result<(), ApiError>, Result<i32, ApiError>) {
    let api = Api::at(&server.uri(), Some("old"));
    let change = PasswordChange::default();
    let both = futures_util::future::join(api.change_password(&change), api.unread());
    tokio::time::timeout(Duration::from_secs(5), both)
        .await
        .expect("neither waits for the other forever")
}

#[tokio::test]
async fn a_request_refused_before_the_new_token_is_here_waits_for_it() {
    let server = changing_the_password(new_token()).await;
    Mock::given(path("/notifications/unread_count"))
        .and(header("authorization", "Bearer new"))
        .respond_with(unread(5))
        .mount(&server)
        .await;
    assert_eq!(changed_and_read(&server).await, (Ok(()), Ok(5)));
}

#[tokio::test]
async fn a_change_the_server_refuses_leaves_other_refusals_as_they_were() {
    let detail = json!({ "detail": "Current password is incorrect" });
    let mistyped = ResponseTemplate::new(401).set_body_json(detail);
    let server = changing_the_password(mistyped).await;
    let refused = |detail: &str| ApiError::Refused {
        status: 401,
        detail: detail.into(),
    };
    let (changed, read) = changed_and_read(&server).await;
    assert_eq!(changed, Err(refused("Current password is incorrect")));
    assert_eq!(read, Err(refused("")));
}

#[tokio::test]
async fn the_news_go_on_with_the_token_of_a_password_change() {
    let server = changing_the_password(new_token()).await;
    let news = ResponseTemplate::new(200).set_body_string("event: badge_earned\ndata: {}\n\n");
    for answer in [news, ResponseTemplate::new(401)] {
        Mock::given(path("/events"))
            .and(header("authorization", "Bearer new"))
            .respond_with(answer)
            .up_to_n_times(1)
            .mount(&server)
            .await;
    }
    let api = Api::at(&server.uri(), Some("old"));
    let (change, mut heard) = (PasswordChange::default(), Vec::new());
    let both = futures_util::future::join(
        api.change_password(&change),
        api.listen(|event| heard.push(event)),
    );
    let (changed, ()) = tokio::time::timeout(Duration::from_secs(10), both)
        .await
        .expect("it stops when the new token is refused");
    assert_eq!((changed, heard), (Ok(()), vec![Event::Badge]));
}

#[tokio::test]
async fn an_ended_session_is_told_from_a_lost_connection() {
    let server = MockServer::start().await;
    Mock::given(path("/auth/me"))
        .respond_with(ResponseTemplate::new(401))
        .mount(&server)
        .await;
    let api = Api::at(&server.uri(), Some("old"));
    assert!(api.me().await.is_err_and(|error| error.is_signed_out()));
    let gone = Api::at("http://127.0.0.1:1", Some("old"));
    let error = gone.follow(7).await.expect_err("nobody listens there");
    assert_eq!(error, ApiError::Unreachable);
}

#[tokio::test]
async fn only_a_write_that_got_through_moves_home() {
    let server = MockServer::start().await;
    Mock::given(method("DELETE"))
        .and(path("/media/7"))
        .respond_with(ResponseTemplate::new(204))
        .mount(&server)
        .await;
    let api = Api::at(&server.uri(), Some("token"));
    assert!(api.remove_entry(8).await.is_err());
    assert_eq!(api.home_version(), 0);
    api.remove_entry(7).await.expect("removed");
    assert_eq!(api.home_version(), 1);
    assert!(api.wrote_recently());
    assert_eq!(api.writes_under_way(), 0);
}

#[tokio::test]
async fn the_news_is_heard_until_the_server_refuses_the_session() {
    let server = MockServer::start().await;
    let news =
        "event: library_changed\ndata: {}\n\n: heartbeat\n\nevent: badge_earned\ndata: {}\n\n";
    Mock::given(path("/events"))
        .respond_with(ResponseTemplate::new(200).set_body_string(news))
        .up_to_n_times(2)
        .mount(&server)
        .await;
    Mock::given(path("/events"))
        .respond_with(ResponseTemplate::new(401))
        .mount(&server)
        .await;
    let api = Api::at(&server.uri(), Some("token"));
    let mut all = Vec::new();
    let started = Instant::now();
    let listening = api.listen(|event| all.push(event));
    tokio::time::timeout(Duration::from_secs(10), listening)
        .await
        .expect("it stops when the session is refused");
    // half of two seconds, then half of four: a line that closes at once doesn't start the waits over
    assert!(started.elapsed() >= Duration::from_secs(3));
    api.worth_asking_again().await;
    let once = [Event::Library, Event::Badge];
    let again = [Event::Reconnected, Event::Library, Event::Badge];
    assert_eq!(all, [&once[..], &again].concat());
}

/// What is heard when the line answers with each of `statuses` in turn, and the reader comes back twice.
async fn heard_on_coming_back(statuses: [u16; 3]) -> Vec<Event> {
    let server = MockServer::start().await;
    for status in statuses {
        Mock::given(path("/events"))
            .respond_with(ResponseTemplate::new(status))
            .up_to_n_times(1)
            .mount(&server)
            .await;
    }
    let api = Api::at(&server.uri(), Some("token"));
    let mut heard = Vec::new();
    let coming_back = async {
        for tries in 1..=2 {
            // on a busy computer the line may take longer than any fixed time to be refused
            while server.received_requests().await.map_or(0, |all| all.len()) < tries {
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
            tokio::time::sleep(Duration::from_millis(300)).await;
            api.note_return();
        }
    };
    let both = futures_util::future::join(api.listen(|event| heard.push(event)), coming_back);
    let ended = tokio::time::timeout(Duration::from_millis(1900), both).await;
    assert!(ended.is_ok(), "it waited its two seconds");
    heard
}

#[tokio::test]
async fn a_reader_who_comes_back_does_not_wait_for_the_next_try() {
    let heard = heard_on_coming_back([503, 200, 401]).await;
    assert_eq!(heard, [Event::Reconnected]);
}

#[tokio::test]
async fn a_reader_who_comes_back_is_answered_when_no_line_opens() {
    let heard = heard_on_coming_back([503, 503, 401]).await;
    assert_eq!(heard, [Event::Unheard]);
}

/// How often a server that drops every line at once is asked by `ask`.
async fn asked_when_dropped<T>(ask: impl AsyncFnOnce(Api) -> Result<T, ApiError>) -> usize {
    let listener = TcpListener::bind("127.0.0.1:0").expect("a free port");
    let address = listener.local_addr().expect("its address");
    let (asked, asks) = std::sync::mpsc::channel();
    std::thread::spawn(move || {
        for mut line in listener.incoming().flatten() {
            let read = line.read(&mut [0; 1024]);
            // counted before the line is dropped, which is what the reader hears
            if asked.send(read.is_ok()).is_err() {
                return;
            }
        }
    });
    let answer = ask(Api::at(&format!("http://{address}"), Some("token"))).await;
    assert!(matches!(answer, Err(ApiError::Unreachable)));
    asks.try_iter().count()
}

#[tokio::test]
async fn a_read_is_tried_three_times_and_a_file_once() {
    let read = asked_when_dropped(async |api| api.unread().await).await;
    let file = asked_when_dropped(async |api| api.download_export().await).await;
    assert_eq!((read, file), (3, 1));
}

#[tokio::test]
async fn a_return_makes_what_failed_worth_asking_for_again() {
    let api = Api::at("http://127.0.0.1:1", None);
    let soon = || tokio::time::timeout(Duration::from_millis(50), api.worth_asking_again());
    assert!(soon().await.is_err());
    api.note_return();
    assert!(soon().await.is_ok());
    assert!(soon().await.is_err(), "one return is one time");
}

#[tokio::test]
async fn closing_waits_for_a_write_but_not_forever() {
    let server = MockServer::start().await;
    Mock::given(method("DELETE"))
        .respond_with(ResponseTemplate::new(204).set_delay(Duration::from_millis(400)))
        .mount(&server)
        .await;
    let api = Api::at(&server.uri(), Some("token"));
    let closing = async {
        tokio::time::sleep(Duration::from_millis(100)).await;
        api.finish_writes(Duration::from_millis(100)).await;
        let given_up = api.writes_under_way();
        api.finish_writes(Duration::from_secs(10)).await;
        (given_up, api.writes_under_way())
    };
    let (removed, left) = futures_util::future::join(api.remove_entry(7), closing).await;
    assert_eq!((removed, left), (Ok(()), (1, 0)));
}
