/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:40.192671
+ Revised: 	2026/12/29 09:25:36.357733
*/

//! Every call asks for a route the server has, with a query and a body it takes, and every route the app needs has a
//! call. `routes.json` is the server's own list, written by `scripts/wire.py`.

use std::collections::{BTreeMap, BTreeSet};

use jiff::civil::date;
use renar_model_api::{
    DiaryKind, EntryChange, EpisodeBulk, EpisodeSet, Kind, NewEntry, PasswordChange, PremiumStyle,
    ProfileUpdate, Registration, Status, WatchScreen,
};
use renar_model_i18n::Lang;
use renar_platform_api::{
    Api, ArtworkKind, Credentials, DiaryFilter, EpisodeRef, LibraryFilter, Mark, NewPicture, Order,
    Owner, Part, PictureOf, Post, Proof, Span, Thread, TitleRef, UpcomingFilter, Watch, WatchPlace,
    When,
};
use serde::Deserialize;
use wiremock::matchers::any;
use wiremock::{Mock, MockServer, Request, ResponseTemplate};

/// What the app doesn't ask through a call: pictures and files are loaded by their address, the news is `listen`, the
/// sign-up check and the code step are tested on their own, and the rest no screen uses.
const WITHOUT_A_CALL: [&str; 18] = [
    "GET /app-releases/{release_id}/download",
    "GET /auth/turnstile-token/{session_id}",
    "GET /badges/catalog",
    "GET /badges/progress",
    "GET /events",
    "GET /health",
    "GET /images/artwork/{artwork_id}",
    "GET /images/covers/{cover_id}",
    "GET /images/editions/{edition_id}",
    "GET /images/people/{person_id}",
    "GET /images/titles/{title_id}/backdrop",
    "GET /images/titles/{title_id}/poster",
    "GET /images/titles/{title_id}/seasons/{season}/episodes/{episode}/still",
    "GET /images/{hash_}",
    "GET /media/{item_id}/status-history",
    "POST /auth/login/code",
    "PUT /badges/showcase",
    "POST /auth/turnstile-session",
];

#[derive(Debug, Deserialize)]
struct Route {
    #[serde(rename = "route")]
    name: String,
    query: BTreeSet<String>,
    query_needed: BTreeSet<String>,
    body: BTreeSet<String>,
    body_needed: BTreeSet<String>,
}

/// Only the Rust server has it, so the Python server's list doesn't.
fn streak_days() -> Route {
    let names = |names: &[&str]| names.iter().map(|name| (*name).to_owned()).collect();
    Route {
        name: "GET /badges/streak/days".to_owned(),
        query: names(&["from", "to", "utc_offset"]),
        query_needed: names(&["from", "to"]),
        body: BTreeSet::new(),
        body_needed: BTreeSet::new(),
    }
}

/// Only the Rust server takes `lang` in these; the Python server passes it over.
const IN_A_LANGUAGE: [&str; 6] = [
    "GET /feed",
    "GET /lists/{list_id}",
    "GET /media/keys",
    "GET /upcoming",
    "GET /upcoming/history",
    "GET /users/{user_id}/media",
];

impl Route {
    /// How many of its parts are named outright, or `None` when `asked` isn't it.
    fn fits(&self, asked: &str) -> Option<usize> {
        let (mine, theirs): (Vec<_>, Vec<_>) =
            (self.name.split('/').collect(), asked.split('/').collect());
        let same = |(mine, theirs): (&&str, &&str)| mine.starts_with('{') || mine == theirs;
        let fits = mine.len() == theirs.len() && mine.iter().zip(&theirs).all(same);
        fits.then(|| mine.iter().filter(|part| !part.starts_with('{')).count())
    }

    /// What is wrong with a request for it.
    fn refuses(&self, request: &Request) -> Vec<String> {
        let query: BTreeSet<String> = request
            .url
            .query_pairs()
            .map(|(name, _)| name.into_owned())
            .collect();
        let mut wrong = compare("query", &query, &self.query, &self.query_needed);
        if let Ok(body) =
            serde_json::from_slice::<BTreeMap<String, serde_json::Value>>(&request.body)
        {
            let body = body.into_keys().collect();
            wrong.extend(compare("body", &body, &self.body, &self.body_needed));
        } else if request.body.is_empty() && !self.body_needed.is_empty() {
            wrong.push("no body".to_owned());
        }
        wrong
    }
}

fn compare(
    what: &str,
    sent: &BTreeSet<String>,
    taken: &BTreeSet<String>,
    needed: &BTreeSet<String>,
) -> Vec<String> {
    let unknown = sent
        .difference(taken)
        .map(|name| format!("{what} {name} is unknown"));
    let missing = needed
        .difference(sent)
        .map(|name| format!("{what} {name} is missing"));
    unknown.chain(missing).collect()
}

fn title(id: Option<i64>) -> TitleRef {
    TitleRef {
        kind: Kind::TvShow,
        id,
        name: "Winter Meridian".into(),
    }
}

const EPISODE: EpisodeRef = EpisodeRef {
    of: 7,
    season: 1,
    episode: 2,
};
const WHO: Credentials<'_> = Credentials {
    username: "reader",
    password: "pass",
};

async fn sign_in_calls(api: &Api) {
    let form = Registration {
        username: "reader".into(),
        email: "reader@example.com".into(),
        password: "pass".into(),
        ..Registration::default()
    };
    drop(api.sign_in(WHO).await);
    drop(api.registration_status().await);
    drop(api.username_available("reader").await);
    drop(api.register(&form).await);
    for who in [None, Some(WHO)] {
        drop(api.confirm_email(who, "123456").await);
        drop(api.resend_confirmation(who).await);
    }
    let owner = Owner {
        password: "pass",
        code: Some("1"),
    };
    drop(api.correct_email("a@example.com", owner).await);
    drop(api.correct_email_of(WHO, "a@example.com", Some("1")).await);
    drop(api.authenticator().await);
    drop(api.begin_authenticator(Proof::Password("pass")).await);
    drop(api.confirm_authenticator(None, "1").await);
    drop(api.new_recovery_codes("1").await);
    drop(api.disable_authenticator("1").await);
}

async fn account_calls(api: &Api) {
    let theme = ProfileUpdate {
        theme: Some("nord".into()),
        ..ProfileUpdate::default()
    };
    let style = PremiumStyle {
        ring_color: Some(None),
        ..PremiumStyle::default()
    };
    drop(api.me().await);
    drop(api.update_profile(&theme).await);
    drop(api.change_password(&PasswordChange::default()).await);
    drop(api.request_deletion().await);
    drop(api.cancel_deletion().await);
    drop(api.premium_palette().await);
    drop(api.update_premium_style(&style).await);
    drop(api.request_verification().await);
    drop(api.withdraw_verification().await);
    drop(api.server().await);
}

async fn catalog_calls(api: &Api, lang: Lang) {
    drop(api.search("winter", Kind::TvShow, lang).await);
    drop(api.trending(Kind::Film, lang).await);
    drop(api.popular(Kind::Book, lang).await);
    drop(api.details(7, lang).await);
    drop(api.credits(7).await);
    drop(api.season(7, 1, lang).await);
    drop(api.artwork(7, ArtworkKind::Poster).await);
    drop(api.artwork(7, ArtworkKind::Backdrop).await);
    drop(api.episode_artwork(EPISODE).await);
    drop(api.editions(7, lang, 50).await);
    drop(api.isbn("978-0-00-000000-2", lang).await);
    drop(api.adaptations(7).await);
}

async fn library_calls(api: &Api) {
    let filter = LibraryFilter {
        kind: Some(Kind::Film),
        status: Some(Status::Watching),
        search: "winter".into(),
        favorites: true,
        last_watched_first: true,
    };
    let entry = NewEntry {
        media_type: Kind::Film,
        ..serde_json::from_str(r#"{"media_type": "film"}"#).expect("a new entry")
    };
    let change = EntryChange {
        rating: Some(None),
        ..EntryChange::default()
    };
    drop(
        api.library(&filter, Lang::English, Span { from: 60, size: 60 })
            .await,
    );
    drop(api.library_keys(Lang::English).await);
    drop(api.entry(7).await);
    drop(api.entry_of(7).await);
    drop(api.add_entry(&entry).await);
    drop(api.change_entry(7, &change).await);
    drop(api.remove_entry(7).await);
    for of in [PictureOf::Poster(7), PictureOf::Backdrop(7)] {
        drop(api.set_picture(of, NewPicture::File("aa".into())).await);
        drop(api.clear_picture(of).await);
    }
    drop(
        api.set_still(EPISODE, NewPicture::Artwork("a".into()))
            .await,
    );
    drop(api.clear_still(EPISODE).await);
    drop(api.ratings(&title(Some(7))).await);
    drop(api.ratings_of(&[7]).await);
    drop(api.episode_ratings(EPISODE).await);
    drop(api.all_episode_ratings(7).await);
}

async fn watching_calls(api: &Api) {
    let several = EpisodeBulk {
        season: 1,
        episodes: vec![1, 2],
        watched: Some(true),
        ..EpisodeBulk::default()
    };
    let when = When(date(2026, 12, 24).in_tz("Europe/Madrid").expect("a day"));
    let place = WatchPlace {
        screen: Some(WatchScreen::Tv),
        provider: None,
    };
    drop(api.watched(7).await);
    drop(api.set_episode(EPISODE, &EpisodeSet::default()).await);
    drop(api.set_episodes(7, &several).await);
    drop(api.rate_season(7, 1, 80).await);
    drop(api.unrate_season(7, 1).await);
    for part in [Part::Whole, Part::Season(1), Part::Episode(1, 2)] {
        drop(api.rewatch(7, part).await);
        drop(api.undo_rewatch(7, part).await);
        drop(api.watch_events(7, part).await);
    }
    drop(api.remove_watch(7, 9).await);
    drop(api.rate_watch(7, 9, None).await);
    for watch in [Watch::Of(Part::Episode(1, 2)), Watch::Event(9)] {
        drop(api.set_watch_date(7, watch, &when).await);
        drop(api.set_watch_place(7, watch, place).await);
    }
    drop(api.platforms(&["ES".into(), "PT".into()]).await);
}

async fn other_calls(api: &Api) {
    let filter = DiaryFilter {
        kind: Some(DiaryKind::Episode),
        since: Some(date(2026, 1, 1)),
        until: Some(date(2026, 12, 31)),
        offset: Some(60),
        offset_until: Some(60),
    };
    drop(api.stats(Some(60)).await);
    drop(api.ranking(Some("films")).await);
    drop(api.ranking_metrics().await);
    drop(api.diary(&filter, Lang::Spanish, 1).await);
    let filter = UpcomingFilter {
        status: Some(Status::Watching),
        kind: Some(Kind::TvShow),
    };
    drop(api.upcoming(filter, Lang::English).await);
    drop(
        api.already_out(filter, Lang::English, (Some("2026-01-01"), 20))
            .await,
    );
    drop(api.import_sources().await);
    drop(
        api.import("a.csv".into(), vec![1], Some("imdb".into()))
            .await,
    );
    drop(api.import_status().await);
    drop(api.request_export().await);
    drop(api.export_status().await);
    drop(api.download_export().await);
    drop(api.latest_release("android-arm64-v8a").await);
}

async fn list_calls(api: &Api) {
    drop(api.lists(60).await);
    drop(api.list(7, Lang::English).await);
    drop(api.create_list("Winter").await);
    drop(api.rename_list(7, "Summer").await);
    drop(api.delete_list(7).await);
    drop(api.add_to_list(7, &title(Some(7))).await);
    drop(api.remove_from_list(7, 9).await);
    drop(api.reorder_list(7, &[9, 8]).await);
    drop(api.notifications(50).await);
    drop(api.unread().await);
    drop(api.read_notification(7).await);
    drop(api.read_all_notifications().await);
    drop(api.delete_notification(7).await);
    drop(api.delete_all_notifications().await);
}

async fn people_calls(api: &Api) {
    drop(api.search_users("reader").await);
    drop(api.user(7).await);
    drop(api.user_library(7, Lang::English, 100).await);
    drop(api.feed(Lang::English, 50).await);
    drop(api.following(7, 0).await);
    drop(api.followers(7, 60).await);
    drop(api.blocked(0).await);
    drop(api.follow(7).await);
    drop(api.unfollow(7).await);
    drop(api.block(7).await);
    drop(api.unblock(7).await);
    drop(api.my_badges().await);
    drop(api.unseen_badges().await);
    drop(api.mark_badges_seen(&[7]).await);
    drop(api.badges_of(7).await);
    for post in [Post::Comment(7), Post::Review(7)] {
        for mark in [Mark::Like, Mark::Dislike, Mark::Report] {
            drop(api.mark(post, mark).await);
            drop(api.unmark(post, mark).await);
        }
    }
    drop(api.mark(Post::Profile(7), Mark::Report).await);
    drop(api.unmark(Post::Profile(7), Mark::Report).await);
    for (id, episode) in [(Some(7), None), (None, Some((1, 2)))] {
        let thread = Thread {
            title: title(id),
            episode,
        };
        drop(api.comments(&thread, 100).await);
        drop(api.comments_by(&thread, Order::OldestFirst, 0).await);
        drop(api.post_comment(&thread, "Good", Some(9)).await);
    }
    drop(api.delete_comment(7).await);
    drop(api.reviews(&title(None)).await);
    drop(api.post_review(&title(Some(7)), "Good", 80).await);
    drop(api.edit_review(7, "Better", 90).await);
    drop(api.delete_review(7).await);
}

/// The routes `requests` ask for, and what is wrong with them.
fn compare_all<'a>(requests: &[Request], routes: &'a [Route]) -> (BTreeSet<&'a str>, Vec<String>) {
    let (mut called, mut wrong) = (BTreeSet::new(), Vec::new());
    for request in requests {
        let asked = format!("{} {}", request.method, request.url.path());
        let fitting = routes
            .iter()
            .filter_map(|route| Some((route.fits(&asked)?, route)));
        let Some((_, route)) = fitting.max_by_key(|(named, _)| *named) else {
            wrong.push(format!("{asked}: no such route"));
            continue;
        };
        let refused = route.refuses(request).into_iter();
        wrong.extend(refused.map(|why| format!("{asked}: {why}")));
        called.insert(route.name.as_str());
    }
    (called, wrong)
}

#[tokio::test]
async fn a_brazilian_reader_s_calls_ask_for_the_portuguese_the_server_knows() {
    let server = MockServer::start().await;
    let api = Api::at(&server.uri(), Some("token"));
    let lang = Lang::Brazilian;
    catalog_calls(&api, lang).await;
    let whole = Span { from: 0, size: 60 };
    drop(api.library(&LibraryFilter::default(), lang, whole).await);
    drop(api.diary(&DiaryFilter::default(), lang, 1).await);
    drop(api.library_keys(lang).await);
    drop(api.upcoming(UpcomingFilter::default(), lang).await);
    drop(
        api.already_out(UpcomingFilter::default(), lang, (None, 20))
            .await,
    );
    drop(api.list(7, lang).await);
    drop(api.user_library(7, lang, 0).await);
    drop(api.feed(lang, 0).await);

    let requests = server.received_requests().await.expect("they are recorded");
    let asked: Vec<_> = requests
        .iter()
        .flat_map(|request| request.url.query_pairs())
        .filter(|(name, _)| name == "language" || name == "lang")
        .map(|(_, code)| code.into_owned())
        .collect();
    assert_eq!(asked, ["pt"; 15]);
}

#[tokio::test]
async fn every_call_fits_a_route_and_every_route_has_a_call() {
    let server = MockServer::start().await;
    let nothing = ResponseTemplate::new(200).set_body_string("null");
    Mock::given(any())
        .respond_with(nothing)
        .mount(&server)
        .await;
    let api = Api::at(&server.uri(), Some("token"));
    sign_in_calls(&api).await;
    account_calls(&api).await;
    catalog_calls(&api, Lang::Galician).await;
    library_calls(&api).await;
    watching_calls(&api).await;
    other_calls(&api).await;
    list_calls(&api).await;
    people_calls(&api).await;
    let days = (date(2026, 1, 1), date(2026, 1, 31));
    drop(api.streak_days(days, Some(60)).await);

    let mut routes: Vec<Route> =
        serde_json::from_str(include_str!("routes.json")).expect("wire.py wrote it");
    routes.push(streak_days());
    for name in IN_A_LANGUAGE {
        let route = routes.iter_mut().find(|route| route.name == name);
        let query = &mut route.expect("the server's own name for it").query;
        assert!(query.insert("lang".to_owned()), "{name} has it by now");
    }
    let requests = server.received_requests().await.expect("they are recorded");
    let (called, wrong) = compare_all(&requests, &routes);
    let without: Vec<_> = routes
        .iter()
        .map(|route| route.name.as_str())
        .filter(|route| !called.contains(route) && !WITHOUT_A_CALL.contains(route))
        .collect();
    assert!(wrong.is_empty(), "{wrong:#?}");
    assert!(without.is_empty(), "no call asks for {without:#?}");
}
