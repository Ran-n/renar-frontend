/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 23:00:12.965967
+ Revised: 	2026/12/28 05:36:11.134432
*/

//! A crash in the log: a release has no terminal, and without this one leaves no trace. On Android what is printed is in
//! the phone's log too, so a release prints no more than it logs.

use std::any::Any;
use std::backtrace::Backtrace;
use std::io::{Write, stderr};
use std::panic;

/// Where the message of a panic starts to quote what it was about, which can be the reader's: an error's own text, the
/// two sides of a comparison, the text that was cut.
const QUOTES: [&str; 5] = [": ", "\n", ";", " of `", " slicing `"];

/// What is printed of a panic.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Print {
    /// All of it, as Rust does.
    Whole,
    /// Nothing it quotes.
    Cut,
}

/// Logs every panic from now on, and prints it. What then becomes of the program isn't decided here.
pub fn log_each() {
    follow(if cfg!(debug_assertions) {
        Print::Whole
    } else {
        Print::Cut
    });
}

fn follow(print: Print) {
    let whole = panic::take_hook();
    panic::set_hook(Box::new(move |crash| {
        let place = crash.location().map(ToString::to_string);
        let place = place.unwrap_or_default();
        // a release has no names in it: its addresses tell something only beside one that is known
        let known = log_each as *const ();
        let trace = Backtrace::force_capture();
        let what = message_of(crash.payload());
        tracing::error!(what, place, log_each = ?known, "crashed\n{trace:#}");
        match print {
            Print::Whole => whole(crash),
            // without a terminal there is nowhere to print
            Print::Cut => drop(writeln!(stderr(), "crashed at {place}: {what}")),
        }
    }));
}

/// What a panic says, without anything it quotes.
fn message_of(payload: &(dyn Any + Send)) -> &str {
    if let Some(written) = payload.downcast_ref::<&'static str>() {
        return written;
    }
    let Some(filled) = payload.downcast_ref::<String>() else {
        return "something that isn't a text";
    };
    let ends = QUOTES.iter().filter_map(|quote| filled.find(quote));
    &filled[..ends.min().unwrap_or(filled.len())]
}

#[cfg(test)]
mod tests {
    use std::hint::black_box;
    use std::panic::catch_unwind;

    use super::{Print, follow, message_of};

    /// Set in the copy of the test that crashes.
    const CRASHES: &str = "RENAR_TEST_CRASHES";

    /// What is logged of a panic of `code`.
    fn told(code: fn()) -> String {
        let payload = catch_unwind(code).expect_err("it panics");
        message_of(&*payload).to_owned()
    }

    #[test]
    fn a_release_prints_nothing_a_crash_was_about_and_still_fails() {
        if std::env::var_os(CRASHES).is_some() {
            follow(Print::Cut);
            black_box(Err::<(), _>("segreda")).expect("the server answers");
        }
        let program = std::env::current_exe().expect("this program");
        let name = "a_release_prints_nothing_a_crash_was_about_and_still_fails";
        let crashed = std::process::Command::new(program)
            .args([name, "--nocapture"])
            .env(CRASHES, "1")
            .output()
            .expect("it ran");
        let printed = [crashed.stdout, crashed.stderr].concat();
        let printed = String::from_utf8_lossy(&printed);
        assert!(printed.contains("the server answers"), "{printed}");
        assert!(!printed.contains("segreda"), "{printed}");
        assert!(!crashed.status.success());
    }

    #[test]
    fn a_crash_tells_what_broke_and_nothing_it_was_about() {
        assert_eq!(told(|| panic!("a plain: message")), "a plain: message");
        let failed = || black_box(Err::<(), _>("segreda")).expect("the server answers");
        assert_eq!(told(failed), "the server answers");
        let texts: [fn(); 3] = [
            || drop(black_box("palabra segreda ñ")[..17].to_owned()),
            || drop(black_box("palabra segreda ñ")[black_box(9)..2].to_owned()),
            || assert_eq!(black_box("segreda"), "outra"),
        ];
        for code in texts {
            let line = told(code);
            assert!(!line.is_empty() && !line.contains("segreda"), "{line}");
        }
    }
}
