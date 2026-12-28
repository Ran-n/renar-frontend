/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 00:34:53.557315
+ Revised: 	2026/12/28 04:18:27.222075
*/

//! What a test tells a debug build when it starts (`rust/window-tests`): which server on this computer to use, and a
//! folder of its own. Everything the app keeps then goes into that folder and under a name of its own, so a run touches
//! neither the installed app nor a copy somebody is trying by hand. A release build has none of this, not even the
//! folder's variable: `packaging/release_env.py` looks for its name in every finished artifact.

use std::path::Path;

/// The address of the server the test runs, when it is one on this computer.
#[must_use]
pub fn server() -> Option<&'static str> {
    given::told().server.as_deref()
}

/// The folder the test gave this run. Without a server of the test's there is none.
#[must_use]
pub fn folder() -> Option<&'static Path> {
    given::told().folder.as_deref()
}

/// The run's name, its folder's: what else has to be told apart is named after it.
#[must_use]
pub fn name() -> Option<&'static str> {
    folder()?.file_name()?.to_str()
}

/// What the test said.
#[derive(Debug, Default)]
struct Told {
    server: Option<String>,
    folder: Option<std::path::PathBuf>,
}

#[cfg(debug_assertions)]
mod given {
    use std::path::PathBuf;
    use std::sync::OnceLock;

    use super::Told;
    use crate::is_local;

    impl Told {
        pub fn read(said: impl Fn(&str) -> Option<String>) -> Self {
            let server = said("RENAR_API_URL").filter(|address| is_local(Some(address)));
            let folder = said("RENAR_TEST_FOLDER").map(PathBuf::from);
            Self {
                folder: folder.filter(|folder| server.is_some() && folder.is_absolute()),
                server,
            }
        }
    }

    pub fn told() -> &'static Told {
        static TOLD: OnceLock<Told> = OnceLock::new();
        TOLD.get_or_init(|| Told::read(|name| std::env::var(name).ok()))
    }
}

#[cfg(not(debug_assertions))]
mod given {
    use super::Told;

    pub fn told() -> &'static Told {
        static NOTHING: Told = Told {
            server: None,
            folder: None,
        };
        &NOTHING
    }
}

#[cfg(all(test, debug_assertions))]
mod tests {
    use std::path::Path;

    use super::Told;

    const FOLDER: &str = if cfg!(windows) {
        "C:/runs/one"
    } else {
        "/runs/one"
    };

    fn told(server: &str, folder: &str) -> Told {
        Told::read(|name| match name {
            "RENAR_API_URL" => Some(server.to_owned()),
            "RENAR_TEST_FOLDER" => Some(folder.to_owned()),
            _ => None,
        })
    }

    #[test]
    fn a_run_has_the_server_and_the_folder_it_was_given() {
        let told = told("http://127.0.0.1:8011", FOLDER);
        assert_eq!(told.server.as_deref(), Some("http://127.0.0.1:8011"));
        assert_eq!(told.folder.as_deref(), Some(Path::new(FOLDER)));
    }

    #[test]
    fn a_server_elsewhere_is_never_a_test_s() {
        let told = told("https://api.example.org", FOLDER);
        assert_eq!((told.server, told.folder), (None, None));
    }

    #[test]
    fn a_folder_that_depends_on_where_the_app_was_started_is_refused() {
        assert_eq!(told("http://localhost:1", "runs/one").folder, None);
    }
}

/// `scripts/ci.sh` runs this one without debug assertions, with both variables set.
#[cfg(all(test, not(debug_assertions)))]
mod tests {
    #[test]
    fn a_release_listens_to_no_test() {
        assert!(super::server().is_none() && super::folder().is_none());
        assert!(super::name().is_none());
    }
}
