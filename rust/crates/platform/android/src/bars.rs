/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 01:24:02.572829
+ Revised: 	2026/12/25 01:24:02.572829
*/

//! The phone's own bars, above and under the app.

use jni::objects::{JObject, JValue};

use crate::{JniError, with_activity};

/// The colour of the bars.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Bars {
    /// The page's, as `#rrggbb`.
    pub colour: String,
    /// Whether it is light, so the icons on it are dark.
    pub light: bool,
}

/// Paints the phone's bars, now and at every start; `None` follows the phone's light or dark mode.
///
/// # Errors
/// [`JniError`] when the activity can't be reached.
pub fn paint_bars(bars: Option<&Bars>) -> Result<(), JniError> {
    with_activity(|env, activity| {
        let colour = match bars {
            Some(bars) => env.new_string(&bars.colour)?.into(),
            None => JObject::null(),
        };
        let light = bars.is_some_and(|bars| bars.light);
        env.call_method(
            activity,
            "setBars",
            "(Ljava/lang/String;Z)V",
            &[JValue::Object(&colour), JValue::from(light)],
        )?;
        Ok(())
    })
}
