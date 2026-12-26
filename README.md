<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/07/07 13:28:52.220753
+ Revised: 	2026/12/26 23:49:29.500289
-->

<div align="center">

<img src="assets/renar-mark.svg" alt="The Renar mark: a line spiralling out from a point, inside two rings" width="160">

# Renar

### Everything you watch and read, in one place

Renar keeps track of your films, series and books: what you're on, what comes next and what you thought of it. For
anyone who has ever asked "which episode was I on?".

<a href="https://github.com/Ran-n/renar-frontend/releases/latest"><img src="assets/badges/download.svg" alt="Download Renar" height="40"></a>

[![GitHub-releases](assets/badges/github-releases.svg)](https://github.com/Ran-n/renar-frontend/releases)
[![GitLab-releases](assets/badges/gitlab-releases.svg)](https://gitlab.com/Ran-n/renar-frontend/-/releases)

[![Latest version](https://img.shields.io/github/v/release/Ran-n/renar-frontend?label=version)](https://github.com/Ran-n/renar-frontend/releases/latest)
[![Runs on Android and Windows](assets/badges/platforms.svg)](#download-and-install)
[![In English, Galego, Português (Portugal and Brazil), Español and Esperanto](assets/badges/languages.svg)](#questions)
[![Status: pre-release](assets/badges/status.svg)](CHANGELOG.md)
[![License: PBL v2.1](assets/badges/license.svg)](LICENSE)

<img src="assets/screenshots/home.svg" alt="Home on a phone: a large card for the series being watched, with one ring for the season's progress and one for the series', and a button to mark the next episode, and more titles in progress below" width="31%">
<img src="assets/screenshots/library.svg" alt="The Library on a phone: a grid of film, series and book posters, each with its status and progress" width="31%">
<img src="assets/screenshots/title.svg" alt="A film's page on a phone: its picture, status, grade, when and where it was watched, and a friend's comment" width="31%">

[Why](#why-renar) · [A closer look](#a-closer-look) · [An evening with Renar](#an-evening-with-renar) · [Download](#download-and-install) · [Getting started](#getting-started) · [Privacy](#privacy-and-your-data) · [Questions](#questions) · [Run from source](#run-from-source)

</div>

> [!NOTE]
> Pre-release: Renar works and is in daily use, but things may still change before 1.0, and it isn't open to everyone on
> Google Play yet. What's planned: [TODO.md](TODO.md). What changed: [CHANGELOG.md](CHANGELOG.md).

---

## Why Renar?

Films live in one app, series in another and books in a third, and none of them talk to each other. Renar puts them on
one shelf, with one profile, one diary and one set of stats.

### Keeps your place

- **Down to the episode.** Mark an episode with one tap; Home always shows the next one.
- **Books by the page.** Pick the edition you hold, or scan its barcode on Android, and the page count is right.
- **Nothing airs without you.** **Upcoming** counts down to the next episodes and premieres of what you follow.

### Remembers it for you

- **A diary of everything.** When you watched it, on what screen and on which service, rewatches included.
- **Your grade beside everyone's.** Rate from 1 to 100, a whole series, a season or a single episode.
- **Stats worth reading.** Hours, genres, streaks and the shows you gave most of your time to.

### Better with company, fine alone

- **Follow people.** See what they watch, comment and like, and block or report anyone who spoils it.
- **Yours to take away.** Bring your history from TV Time, and export everything whenever you want.

---

## A closer look

Five tabs along the bottom, and Home behind the logo:

| Where | What it's for |
|---|---|
| **Home** | What you're in the middle of, with the next episode one tap away |
| **Library** | Everything you've saved, by kind and by status |
| **Explore** | Search, trending and popular films, series and books |
| **Upcoming** | Countdowns to the next episodes and premieres |
| **Stats** | Your time, your genres, your diary |
| **Profile** | Your badges, lists, friends, themes and settings |

<table>
  <tr>
    <td width="25%" valign="top"><img src="assets/screenshots/upcoming.svg" alt="Upcoming: series with a countdown to each next episode" width="100%"><br><b>Upcoming</b><br>How long until the next episode.</td>
    <td width="25%" valign="top"><img src="assets/screenshots/stats.svg" alt="Stats: total watch time, films and episodes watched, and books read" width="100%"><br><b>Stats</b><br>What all those evenings add up to.</td>
    <td width="25%" valign="top"><img src="assets/screenshots/diary.svg" alt="The diary: each film, episode and book on its day, with its poster" width="100%"><br><b>Diary</b><br>Every film and episode, on its day.</td>
    <td width="25%" valign="top"><img src="assets/screenshots/badge.svg" alt="A badge just earned: Binge, silver, for ten episodes in 24 hours" width="100%"><br><b>Badges</b><br>Earned by watching: binges, premieres, finales and a daily streak.</td>
  </tr>
</table>

Every screenshot follows your light or dark mode. Signed in, Renar is dark; the light look, the other themes, custom
colours and your own posters are part of Renar Premium, which isn't on sale yet, and tracking is complete without it.
Your theme and your progress follow your account from one device to another.

---

## An evening with Renar

1. You open Renar and Home already shows the series you're on, with the next episode's name.
2. You watch it and tap **Mark next episode watched**. The ring fills a little more.
3. You give the episode a 90. The series' grade now counts it.
4. You add where you saw it, the TV and the service, so the diary has the whole story.
5. A friend finished the same season last week: you read their comment, now that it can't spoil anything.
6. Before you sleep you open your book's page and type the page you reached. **Stats** counts the pages.

---

## Download and install

Get Renar from the [latest release](https://github.com/Ran-n/renar-frontend/releases/latest), also on
[GitLab](https://gitlab.com/Ran-n/renar-frontend/-/releases).

| System | File | What it is |
|---|---|---|
| Android | `renar-<version>-arm64-v8a.apk` | **The app. Pick this one on Android**; it fits nearly every phone. |
| Android | `renar-<version>-universal.apk` | Runs on any phone, and is bigger. For a first install: it doesn't install over one of the others. |
| Android | `renar-<version>-armeabi-v7a.apk`, `-x86_64.apk` | For old 32-bit phones, and for emulators |
| Windows | `renar-<version>-windows-x86_64-setup.exe` | **The app. Pick this one on Windows.** An installer; the app then updates itself when you say so. |
| Windows | `renar-<version>-windows-x86_64-portable.zip` | Installs nothing: unpack it anywhere and open `renar-frontend.exe`. You update it by hand. |

The app tells you when a new version is out and installs it when you say so, over the Renar you have, keeping your
session, settings and themes. If you had the zip of an older Renar on Windows, install the new one and delete the old
folder; the new program picks up your session and settings the first time it opens. Your library is on your account, so
it survives updates, uninstalling and a new phone.

> [!NOTE]
> Pre-release: Renar works and is in daily use, but things may still change before 1.0, and it isn't open to everyone on
> Google Play yet. What's planned: [TODO.md](TODO.md). What changed: [CHANGELOG.md](CHANGELOG.md).

<details>
<summary><b>Check that a download is genuine</b></summary>

Every file comes with a `.b3` checksum and a `.minisig` signature. With
[b3sum](https://github.com/BLAKE3-team/BLAKE3) and [minisign](https://jedisct1.github.io/minisign/):

```sh
b3sum --check renar-<version>-arm64-v8a.apk.b3
minisign -Vm renar-<version>-arm64-v8a.apk -P <key>
```

`<key>` is the first of these two release keys. The second is kept offline and only signs a change of key:

```
RWSIa71sHn8EtiXMgSVRaGSxfGtC4dkmPVisavQM8dYLSgWMn2oZ2QIQ
RWTOaPFAcNjqH0p5utQGKexqnkoc9SlN3AmvkRCV/BjbDAcbFCNhXykG
```

The app checks every update the same way before it installs it.

</details>

---

## Getting started

1. Install Renar and open it.
2. Tap **No account? Register**, pick a username, and type the code that arrives by e-mail.
3. Coming from TV Time? **Profile › Import** reads its export.
4. Otherwise open **Explore**, search for what you're watching and tap **+**.
5. Mark the episodes you've seen. From then on, Home knows what's next.

Every screen in detail: the [user guide](docs/user-guide.md).

---

## Privacy and your data

- **No ads, no trackers.** Renar has no advertising, no third-party analytics, and never sells your data.
- **Your account lives on Renar's server.** That is what lets your library follow you between devices. The [privacy policy](https://renar.app/privacy) says what is kept and for how long.
- **What others can see.** Other signed-in users see your profile, library, ratings, reviews and comments. Your lists, your notes and your e-mail are yours alone.
- **The camera stays on your phone.** Scanning a book reads the barcode there; no picture is stored or sent.
- **Leave whenever you like.** **Profile › Export your data** gives you a copy, and **Delete account** removes it all after a grace period.

> [!WARNING]
> Custom themes you build stay on the device you made them on: uninstalling Renar deletes them. Export the ones you want
> to keep.

---

## Questions

<details><summary><b>Is it free?</b></summary>

Yes, for personal and non-commercial use, under the [PayBack License (PBL) v2.1](LICENSE). Tracking, stats, imports and
exports are free; Renar Premium adds looks and extras.

</details>

<details><summary><b>Do I need an account?</b></summary>

Yes, with a username and an e-mail address. You must be 14 or older. Your library is kept on your account, not on the
device.

</details>

<details><summary><b>Which devices does it run on?</b></summary>

Android phones and 64-bit Windows, from the downloads above.

</details>

<details><summary><b>Which languages is it in?</b></summary>

English, Galego, Português (Portugal), Português (Brasil), Español and Esperanto. Change it in **Profile › Language**.

</details>

<details><summary><b>Does it replace TV Time, Letterboxd or Goodreads?</b></summary>

It covers what they are for: series, films and books, with ratings, lists and friends. It imports TV Time's export; it
can't read the other two yet.

</details>

<details><summary><b>Can I use my own server?</b></summary>

Yes. The server is open too: [renar-backend](https://github.com/Ran-n/renar-backend) explains how to run it and point
the app at it.

</details>

<details><summary><b>How do I update it?</b></summary>

Use the notice when it appears, or **Profile**, where the app's version is. A copy from Google Play updates through Play.
The portable zip on Windows is replaced by hand with the new one.

</details>

<details><summary><b>Can I switch between the Play Store copy and a downloaded one?</b></summary>

Only by uninstalling first, because Google signs its copy with its own key. Your library comes back when you sign in;
custom themes on that phone don't.

</details>

<details><summary><b>Pictures or pages don't load</b></summary>

Check your connection first, then tap **Try again**. More in the user guide's
[Troubleshooting](docs/user-guide.md#troubleshooting).

</details>

<details><summary><b>What does the name mean?</b></summary>

*Ren* is the journey, the course of a life; *-ar* is the vessel that keeps it. It is an invented word, made to sound
Gallaecian. The whole story, spiral included: [the name and the mark](docs/name-and-mark.md).

</details>

<details><summary><b>How do I report a problem?</b></summary>

See [Reporting Bugs](CONTRIBUTING.md#reporting-bugs) and open an issue on
[GitHub](https://github.com/Ran-n/renar-frontend/issues) or
[GitLab](https://gitlab.com/Ran-n/renar-frontend/-/issues). **Profile › Report a problem** goes there too.

</details>

---

## Run from source

You need [Rust](https://rustup.rs) and a running [Renar server](https://github.com/Ran-n/renar-backend#run-from-source).

```sh
git clone https://github.com/Ran-n/renar-frontend.git
cd renar-frontend/rust
RENAR_API_URL=http://127.0.0.1:8000 cargo run -p renar-rust --features desktop
```

The server's address is read when the app is compiled.

**Test it:** `cargo test --workspace --features renar-rust/desktop`

**Build it:** `uv run python rust/packaging/android/release.py` and `uv run python rust/packaging/windows/portable.py`,
from the repository's root

The [development guide](docs/development.md) covers the builds, release signing, releasing and the tests.

---

## Contributing

Contributions are welcome; [CONTRIBUTING.md](CONTRIBUTING.md) explains how. Contributors are recorded in
[CONTRIBUTORS](CONTRIBUTORS), which is also the license's revenue-share record.

---

## Technical details

| Document | What's in it |
|---|---|
| [User guide](docs/user-guide.md) | Every screen in detail, troubleshooting, where to get help |
| [Development guide](docs/development.md) | Layout, set-up, builds, release signing, tests |
| [Design decisions](docs/design-decisions.md) | Why the app is built the way it is |
| [The name and the mark](docs/name-and-mark.md) | What "Renar" and the spiral mean, and the colours |
| [Play Store listing](docs/play-store-listing.md) | The store's texts, answers and closed test |
| [TODO.md](TODO.md) and [BACKLOG.md](BACKLOG.md) | Planned work, and ideas not yet scheduled |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each version |
| [CONTRIBUTORS](CONTRIBUTORS) | Who contributed, and the revenue-share record |

**Built with** Rust and [Dioxus](https://dioxuslabs.com).

**Credits:** film and TV data, posters and pictures, those in the screenshots included, from
[The Movie Database (TMDB)](https://www.themoviedb.org) (this product uses the TMDB API but is not endorsed or certified
by TMDB); the posters belong to their owners. Books and covers from [Open Library](https://openlibrary.org), which films
come from which books from [Wikidata](https://www.wikidata.org) (CC0). Badges made with [shields.io](https://shields.io),
with forge logos from [Simple Icons](https://simpleicons.org) (CC0). Every bundled package's license is readable in the
app, under **Profile › Third-party licenses**.

---

## License

[PayBack License (PBL) v2.1](LICENSE): free for personal and non-commercial use; commercial use needs a revenue-share agreement with the founder.

---

<div align="center">

<a href="https://breren.com"><img src="assets/breren-logo.svg" alt="Breren logo" width="56"></a>

Made by **[Breren](https://breren.com)**

</div>
