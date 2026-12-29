/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:29.146281
+ Revised: 	2026/12/29 20:30:03.510922
*/

//! The updater's words: the version row, the banner's line, and what each failure is called.

use std::time::SystemTime;

use jiff::Timestamp;
use jiff::tz::TimeZone;
use renar_model_i18n::{Lang, fill};
use renar_platform_update::target::{APK, SOURCE};
use renar_platform_update::{Handed, Notice, Outcome, Snapshot, State};

/// Where the releases are listed.
pub const RELEASES_PAGE: &str = "https://github.com/Ran-n/renar-frontend/releases";

/// What to tell the reader when a download didn't finish, or `None` for one that did or was cancelled.
#[must_use]
pub fn failure_text(outcome: Outcome, lang: Lang) -> Option<&'static str> {
    Some(match outcome {
        Outcome::Ok | Outcome::Cancelled => return None,
        Outcome::Damaged => {
            lang.tr("The download didn't match its checksum or size, so it wasn't installed. Try again.")
        }
        Outcome::Unsigned => lang.tr("The download isn't signed with Renar's release key, so it wasn't installed."),
        Outcome::Failed => lang.tr("Couldn't download the update. Check your connection and try again."),
        Outcome::TimedOut => lang.tr(
            "The download took longer than 30 minutes and was stopped. Tap Update to continue where it stopped.",
        ),
        Outcome::TooLarge => lang.tr("The update is larger than 200 MB, so it wasn't downloaded."),
        Outcome::NotHttps => lang.tr("The update's download address isn't https, so it wasn't downloaded."),
    })
}

/// What to tell the reader after the file went to the installer, and whether it is a failure; `None` when the
/// system's own screen says the rest.
#[must_use]
pub fn handed_text(handed: &Handed, lang: Lang) -> Option<(&'static str, bool)> {
    match handed {
        Handed::NeedsPermission => Some((
            lang.tr("Allow Renar to install updates, then tap Update again."),
            false,
        )),
        Handed::Error(_) => Some((lang.tr("Couldn't start the installer."), true)),
        Handed::Declined => Some((
            lang.tr("No permission to update Renar, so it wasn't changed."),
            true,
        )),
        Handed::Busy => Some((lang.tr("The update is already being installed."), false)),
        Handed::Gone => Some((
            lang.tr("No downloaded update is ready to install. Tap Update first."),
            true,
        )),
        Handed::Started | Handed::Closing => None,
    }
}

/// What to tell the reader of a computer's copy whose setup couldn't be started.
#[must_use]
pub fn setup_failed_text(lang: Lang) -> String {
    let line = lang
        .tr("Couldn't install the update, so Renar is unchanged. Get the new version from {url}.");
    fill(line, &[("url", RELEASES_PAGE)])
}

/// "Renar 0.31.0 was not installed", after a setup that stopped before it finished.
#[must_use]
pub fn stopped_title(version: &str, lang: Lang) -> String {
    fill(
        lang.tr("Renar {version} was not installed"),
        &[("version", version)],
    )
}

/// What stands under [`stopped_title`].
#[must_use]
pub fn stopped_text(lang: Lang) -> &'static str {
    lang.tr("The update wasn't installed, so Renar is unchanged. Get the new version from the releases page.")
}

/// The line for a standing notice. `version` is the newest one the feed named.
#[must_use]
pub fn notice_text(notice: Notice, version: &str, lang: Lang) -> String {
    let line =
        match notice {
            Notice::CheckFailed => lang.tr("Couldn't check for updates. Try again later."),
            Notice::ReleaseTooLarge => {
                lang.tr("A newer version is larger than 200 MB, so Renar can't download it here.")
            }
            Notice::ReleaseNotHttps => lang
                .tr("A newer version's download address isn't https, so Renar won't download it."),
            Notice::NoBuild => lang.tr("Renar {version} has no build for this system yet."),
            Notice::Unsigned => lang
                .tr("Renar {version} isn't signed with Renar's release key, so it isn't offered."),
        };
    fill(line, &[("version", version)])
}

/// "Downloading… 42%".
#[must_use]
pub fn downloading_text(percent: u8, lang: Lang) -> String {
    fill(
        lang.tr("Downloading… {percent}%"),
        &[("percent", &percent.to_string())],
    )
}

/// Once a verified file waits for Android's installer: what Google Play Protect may do, and which buttons let the
/// update through. It blocked a signed Renar update as a harmful app on a real phone.
#[must_use]
pub fn ready_text(lang: Lang) -> &'static str {
    lang.tr("Checked and ready. If Play Protect blocks it, tap More details, then Install anyway.")
}

/// "Renar 0.31.0 is available".
#[must_use]
pub fn available_text(version: &str, lang: Lang) -> String {
    fill(
        lang.tr("Renar {version} is available"),
        &[("version", version)],
    )
}

/// How a channel is called in the version row.
#[must_use]
pub fn channel_label(channel: &str, lang: Lang) -> String {
    match channel.trim() {
        APK => lang.tr("Sideloaded APK").to_owned(),
        "aab" => lang.tr("Google Play").to_owned(),
        "web" => lang.tr("Web").to_owned(),
        SOURCE => lang.tr("Built from source").to_owned(),
        "" | "unknown" => lang.tr("Unknown").to_owned(),
        other => capitalised(other),
    }
}

fn capitalised(name: &str) -> String {
    let mut letters = name.chars();
    letters.next().map_or_else(String::new, |first| {
        first.to_uppercase().chain(letters).collect()
    })
}

/// What stands for the build in the version row: Android's build number, with the commit it was built from when
/// the build stamped one.
#[must_use]
pub fn build_text(number: Option<u64>, commit: &str) -> String {
    match (number, commit) {
        (Some(number), "unknown" | "") => number.to_string(),
        (Some(number), commit) => format!("{number} ({commit})"),
        (None, commit) => commit.to_owned(),
    }
}

/// What a copy is, for the version row.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Stamp<'a> {
    /// Its version.
    pub version: &'a str,
    /// Android's build number of the installed copy.
    pub number: Option<u64>,
    /// The commit it was built from.
    pub commit: &'a str,
    /// How it reached the device.
    pub channel: &'a str,
}

/// "0.31.0 · build 5100 (1a2b3c4) · Sideloaded APK".
#[must_use]
pub fn version_label(stamp: Stamp, lang: Lang) -> String {
    let build = build_text(stamp.number, stamp.commit);
    let channel = channel_label(stamp.channel, lang);
    let values = [
        ("version", stamp.version),
        ("build", build.as_str()),
        ("channel", channel.as_str()),
    ];
    fill(lang.tr("{version} · build {build} · {channel}"), &values)
}

/// The version row's second line on a phone: the label until an update is offered, then how far it is.
#[must_use]
pub fn phone_line(label: &str, snapshot: &Snapshot, lang: Lang) -> String {
    let downloading = snapshot.state == State::Downloading;
    let Some(offer) = &snapshot.offer else {
        return match snapshot.notice.filter(|_| !downloading) {
            Some(notice) => {
                let version = snapshot.newest.as_deref().unwrap_or_default();
                format!("{label}\n{}", notice_text(notice, version, lang))
            }
            None => label.to_owned(),
        };
    };
    match snapshot.state {
        State::Downloading => downloading_text(snapshot.percent, lang),
        State::Ready => ready_text(lang).to_owned(),
        _ => {
            let values = [
                ("current", snapshot.current.as_str()),
                ("latest", offer.version.as_str()),
            ];
            fill(lang.tr("{current} · {latest} available"), &values)
        }
    }
}

/// A moment as the status line shows it: the hour and minute on this device's clock.
#[must_use]
pub fn clock(moment: SystemTime) -> String {
    Timestamp::try_from(moment).map_or_else(
        |_| String::new(),
        |moment| {
            moment
                .to_zoned_datetime(TimeZone::system())
                .strftime("%H:%M")
                .to_string()
        },
    )
}

/// What a computer's copy knows beyond the snapshot.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Desk<'a> {
    /// The version the reader chose to skip.
    pub skipped: Option<&'a str>,
    /// When the feed last answered, as [`clock`] writes it.
    pub answered: Option<&'a str>,
}

/// The status line of a computer's copy.
#[must_use]
pub fn status_text(snapshot: &Snapshot, desk: Desk, lang: Lang) -> String {
    let version = snapshot.offer.as_ref().map(|offer| offer.version.as_str());
    let version = version.or(snapshot.newest.as_deref()).unwrap_or_default();
    let line = match snapshot.state {
        State::Installing => return lang.tr("Saving and updating…").to_owned(),
        State::Downloading => return downloading_text(snapshot.percent, lang),
        State::Ready => lang.tr("Ready to install"),
        State::Available if desk.skipped == Some(version) => lang.tr("Renar {version} is skipped."),
        State::Available => lang.tr("Renar {version} is available"),
        State::Idle => return idle_text(snapshot, desk, lang),
    };
    fill(line, &[("version", version)])
}

fn idle_text(snapshot: &Snapshot, desk: Desk, lang: Lang) -> String {
    let version = snapshot.newest.as_deref().unwrap_or_default();
    match (snapshot.notice, desk.answered) {
        (Some(notice), _) => notice_text(notice, version, lang),
        (None, Some(time)) => fill(lang.tr("Up to date. Checked at {time}."), &[("time", time)]),
        (None, None) => lang.tr("Not checked yet").to_owned(),
    }
}

/// The line of a copy that was built from source, which never updates itself.
#[must_use]
pub fn source_text(lang: Lang) -> &'static str {
    lang.tr("This copy was built from source. Update it with git pull and a new build.")
}

#[cfg(test)]
mod tests;
