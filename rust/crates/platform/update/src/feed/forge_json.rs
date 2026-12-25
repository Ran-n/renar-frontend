/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.437953
+ Revised: 	2026/12/25 14:19:27.437953
*/

//! A release as a forge reports it: the readers of GitHub's and GitLab's answers.

use serde_json::Value;

/// A release on a forge.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ForgeRelease {
    /// The version, from the tag (`v0.31.0` or `0.31.0`).
    pub version: String,
    /// Whether the forge marks it as not final.
    pub prerelease: bool,
    /// Its files: name and address.
    pub assets: Vec<(String, String)>,
}

impl ForgeRelease {
    /// Where the file named `name` is, if the release has it.
    #[must_use]
    pub fn asset(&self, name: &str) -> Option<&str> {
        let (_, address) = self.assets.iter().find(|(known, _)| known == name)?;
        Some(address)
    }
}

/// What an answer that isn't a release lacks.
#[derive(Debug, Clone, Copy, PartialEq, Eq, thiserror::Error)]
#[error("the server's answer is not a release (no {0})")]
pub struct NotARelease(pub &'static str);

fn text<'a>(value: &'a Value, field: &'static str) -> Result<&'a str, NotARelease> {
    value
        .get(field)
        .and_then(Value::as_str)
        .ok_or(NotARelease(field))
}

/// `v0.28.0` is `0.28.0`: forges tag releases with a leading v.
fn version_of_tag(tag: &str) -> String {
    tag.strip_prefix('v').unwrap_or(tag).to_owned()
}

fn flag(value: &Value, field: &str) -> bool {
    value.get(field).and_then(Value::as_bool).unwrap_or(false)
}

/// A release from GitHub's `releases/latest` answer.
///
/// # Errors
/// [`NotARelease`] naming the missing field.
pub fn parse_github(answer: &Value) -> Result<ForgeRelease, NotARelease> {
    let assets = answer.get("assets").and_then(Value::as_array);
    let assets = assets
        .ok_or(NotARelease("assets"))?
        .iter()
        .map(|asset| {
            Ok((
                text(asset, "name")?.to_owned(),
                text(asset, "browser_download_url")?.to_owned(),
            ))
        })
        .collect::<Result<_, NotARelease>>()?;
    Ok(ForgeRelease {
        version: version_of_tag(text(answer, "tag_name")?),
        prerelease: flag(answer, "prerelease"),
        assets,
    })
}

/// A release from GitLab's `releases/permalink/latest` answer.
///
/// # Errors
/// [`NotARelease`] naming the missing field.
pub fn parse_gitlab(answer: &Value) -> Result<ForgeRelease, NotARelease> {
    let links = answer.get("assets").and_then(|assets| assets.get("links"));
    let assets = links
        .and_then(Value::as_array)
        .ok_or(NotARelease("assets.links"))?
        .iter()
        .map(|link| {
            let direct = link.get("direct_asset_url").and_then(Value::as_str);
            let address = direct.map_or_else(|| text(link, "url"), Ok)?;
            Ok((text(link, "name")?.to_owned(), address.to_owned()))
        })
        .collect::<Result<_, NotARelease>>()?;
    Ok(ForgeRelease {
        version: version_of_tag(text(answer, "tag_name")?),
        prerelease: flag(answer, "upcoming_release"),
        assets,
    })
}

#[cfg(test)]
mod tests {
    use serde_json::json;

    use super::*;

    #[test]
    fn githubs_answer_gives_the_version_and_each_files_address() {
        let answer = json!({
            "tag_name": "v0.31.0",
            "prerelease": false,
            "assets": [{"name": "renar-0.31.0-windows-x86_64-setup.exe",
                        "browser_download_url": "https://github.example/setup.exe", "size": 5}],
        });
        let release = parse_github(&answer).expect("a release");
        assert_eq!(release.version, "0.31.0");
        assert!(!release.prerelease);
        assert_eq!(
            release.asset("renar-0.31.0-windows-x86_64-setup.exe"),
            Some("https://github.example/setup.exe")
        );
        assert_eq!(
            release.asset("renar-0.31.0-windows-x86_64-setup.exe.b3"),
            None
        );
    }

    #[test]
    fn gitlabs_answer_prefers_the_direct_address() {
        let answer = json!({
            "tag_name": "0.31.0",
            "upcoming_release": true,
            "assets": {"links": [
                {"name": "a", "url": "https://gitlab.example/a", "direct_asset_url": "https://gitlab.example/direct/a"},
                {"name": "b", "url": "https://gitlab.example/b"},
            ]},
        });
        let release = parse_gitlab(&answer).expect("a release");
        assert_eq!(release.version, "0.31.0");
        assert!(release.prerelease);
        assert_eq!(release.asset("a"), Some("https://gitlab.example/direct/a"));
        assert_eq!(release.asset("b"), Some("https://gitlab.example/b"));
    }

    #[test]
    fn an_answer_that_is_not_a_release_names_what_it_lacks() {
        assert_eq!(
            parse_github(&json!({"tag_name": "v1.0.0"})),
            Err(NotARelease("assets"))
        );
        assert_eq!(
            parse_github(&json!({"assets": []})),
            Err(NotARelease("tag_name"))
        );
        assert_eq!(
            parse_github(&json!({"tag_name": "v1", "assets": [{"name": "a"}]})),
            Err(NotARelease("browser_download_url"))
        );
        assert_eq!(
            parse_gitlab(&json!({"tag_name": "v1.0.0", "assets": {}})),
            Err(NotARelease("assets.links"))
        );
        assert_eq!(parse_gitlab(&json!([])), Err(NotARelease("assets.links")));
    }
}
