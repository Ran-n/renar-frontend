/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 23:00:12.965967
+ Revised: 	2026/12/27 23:00:12.965967
*/

//! A crash in the log: a release has no terminal, and without this one leaves no trace.

use std::any::Any;
use std::backtrace::Backtrace;
use std::panic;

/// Where the message of a panic starts to quote what it was about, which can be the reader's: an error's own text, the
/// two sides of a comparison, the text that was cut.
const QUOTES: [&str; 5] = [": ", "\n", ";", " of `", " slicing `"];

/// Logs every panic from now on, and then does with it what was done before.
pub fn log_each() {
    let before = panic::take_hook();
    panic::set_hook(Box::new(move |crash| {
        let place = crash.location().map(ToString::to_string);
        let place = place.unwrap_or_default();
        // a release has no names in it: its addresses tell something only beside one that is known
        let known = log_each as *const ();
        let trace = Backtrace::force_capture();
        let what = message_of(crash.payload());
        tracing::error!(what, place, log_each = ?known, "crashed\n{trace:#}");
        before(crash);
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

    use super::message_of;

    /// What is logged of a panic of `code`.
    fn told(code: fn()) -> String {
        let payload = catch_unwind(code).expect_err("it panics");
        message_of(&*payload).to_owned()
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
