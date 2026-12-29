/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:26.696340
+ Revised: 	2026/12/29 20:30:01.368853
*/

//! The mark that draws itself: a press draws it again, two turn it once around.

use std::time::Duration;

use dioxus::prelude::*;
use renar_ui_shared::MARK;

/// How long a press waits for a second one.
const SECOND_PRESS: Duration = Duration::from_millis(300);

/// What it is doing. While it moves, a press does nothing.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Doing {
    Nothing,
    /// It was pressed once.
    Waiting,
    Drawing,
    Turning,
}

impl Doing {
    const fn class(self) -> &'static str {
        match self {
            Self::Nothing | Self::Waiting => "about-mark",
            Self::Drawing => "about-mark about-drawing",
            Self::Turning => "about-mark about-turning",
        }
    }

    /// What a press starts.
    const fn pressed(self) -> Self {
        match self {
            Self::Nothing => Self::Waiting,
            Self::Waiting => Self::Turning,
            moving => moving,
        }
    }
}

/// Renar's mark, `size` pixels square. With `draws` it draws itself when it appears.
#[component]
pub fn LivingMark(size: u32, #[props(default)] draws: bool) -> Element {
    let mut doing = use_signal(|| {
        if draws {
            Doing::Drawing
        } else {
            Doing::Nothing
        }
    });
    let press = move |_: MouseEvent| {
        let next = doing.peek().pressed();
        doing.set(next);
        if next == Doing::Waiting {
            spawn(async move {
                renar_platform_time::sleep(SECOND_PRESS).await;
                if *doing.peek() == Doing::Waiting {
                    doing.set(Doing::Drawing);
                }
            });
        }
    };
    rsx! {
        div { class: doing().class(), style: "width: {size}px; height: {size}px;", onclick: press,
            onanimationend: move |event| {
                // the point's own ends earlier
                if ["about-draw", "about-turn"].contains(&event.animation_name().as_str()) {
                    doing.set(Doing::Nothing);
                }
            },
            dangerous_inner_html: MARK,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::Doing;

    #[test]
    fn a_press_never_interrupts_what_moves() {
        assert_eq!(Doing::Nothing.pressed(), Doing::Waiting);
        assert_eq!(Doing::Waiting.pressed(), Doing::Turning);
        assert_eq!(Doing::Drawing.pressed(), Doing::Drawing);
        assert_eq!(Doing::Turning.pressed(), Doing::Turning);
    }
}
