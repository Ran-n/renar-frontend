/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:57:07.845970
+ Revised: 	2026/12/28 19:22:32.376368
*/

//! The window's size and place, remembered between runs under the Flet app's key. It opens where it was as long as a
//! strip of it would still be on a screen; without that, the system places it.

use std::time::Duration;

use dioxus::core::Task;
use dioxus::desktop::tao::dpi::{LogicalSize, PhysicalPosition};
use dioxus::desktop::tao::event::{Event, WindowEvent};
use dioxus::desktop::tao::monitor::MonitorHandle;
use dioxus::desktop::tao::window::Window;
use dioxus::desktop::{WindowCloseBehaviour, use_wry_event_handler, window};
use dioxus::prelude::*;
use renar_platform_api::Api;
use renar_platform_settings::Settings;
use renar_ui_shared::{Unsent, unsent};
use serde::{Deserialize, Serialize};

/// The size of the page the first time, a phone's.
pub const FIRST: LogicalSize<f64> = LogicalSize::new(480.0, 850.0);
const KEY: &str = "renar.window";
/// A saved size outside these is taken for damage.
const NARROWEST: f64 = 360.0;
const LOWEST: f64 = 480.0;
const LARGEST: f64 = 10_000.0;
/// How much of the window a screen must show, both ways.
const STRIP: f64 = 100.0;
/// A drag sends many events: the place is saved once the window has been still this long.
const STILL: Duration = Duration::from_millis(500);
/// How long a closed app goes on, out of sight, for what it is saving. Less than a new start waits for it (`PATIENCE` in
/// crates/platform/update/src/install/windows/single.rs).
const LAST_WRITES: Duration = Duration::from_secs(4);

/// Where the window was: its page's size in the page's own pixels, and its corner in the screen's.
#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
struct Place {
    width: f64,
    height: f64,
    left: f64,
    top: f64,
    /// Whether it filled the screen; the rest is what it goes back to.
    #[serde(default)]
    maximized: bool,
}

/// A rectangle in the screens' pixels.
#[derive(Debug, Clone, Copy)]
struct Area {
    left: f64,
    top: f64,
    width: f64,
    height: f64,
}

/// A screen, whose pixels are `scale` times the page's.
#[derive(Debug, Clone, Copy)]
struct Shown {
    area: Area,
    scale: f64,
}

impl Shown {
    fn of(monitor: &MonitorHandle) -> Self {
        Self {
            area: Area::of(monitor),
            scale: monitor.scale_factor(),
        }
    }

    /// How much of a window at `place` it shows, 0 to 1, with the size the window has on it.
    fn part_of(self, place: Place) -> f64 {
        let window = place.area(self.scale);
        window.shared_with(self.area) / (window.width * window.height)
    }
}

impl Area {
    fn of(monitor: &MonitorHandle) -> Self {
        let (corner, size) = (monitor.position(), monitor.size());
        Self {
            left: corner.x.into(),
            top: corner.y.into(),
            width: size.width.into(),
            height: size.height.into(),
        }
    }

    /// How much of it is on `screen`, in pixels.
    fn shared_with(self, screen: Self) -> f64 {
        let shown = |start: f64, length: f64, from: f64, room: f64| {
            ((start + length).min(from + room) - start.max(from)).max(0.0)
        };
        shown(self.left, self.width, screen.left, screen.width)
            * shown(self.top, self.height, screen.top, screen.height)
    }

    /// Whether enough of it is on `screen` to be found and dragged.
    fn shows_on(self, screen: Self) -> bool {
        let shown = |start: f64, length: f64, from: f64, room: f64| {
            (start + length).min(from + room) - start.max(from) >= STRIP
        };
        shown(self.left, self.width, screen.left, screen.width)
            && shown(self.top, self.height, screen.top, screen.height)
    }
}

impl Place {
    /// The place in `text`, unless its size can't be a window's.
    fn read(text: &str) -> Option<Self> {
        let place: Self = serde_json::from_str(text)
            .inspect_err(|error| tracing::warn!(%error, "the window's place can't be read"))
            .ok()?;
        let fits = (NARROWEST..=LARGEST).contains(&place.width)
            && (LOWEST..=LARGEST).contains(&place.height);
        fits.then_some(place)
    }

    /// What a window that fills `screen` goes back to: the place it was at, if it shows on this screen and none of
    /// `screens` has more of it: a window lying across two is filled out on the one that has. The keys that move a window to
    /// another screen leave the old place behind.
    fn to_go_back_to(known: Option<Self>, screen: Shown, screens: &[Shown]) -> Self {
        let known = known.filter(|known| {
            let here = screen.part_of(*known);
            let is_most = screens.iter().all(|other| other.part_of(*known) <= here);
            is_most && known.is_seen_on(screen.area, screen.scale)
        });
        known.unwrap_or_else(|| Self::first_on(screen.area, screen.scale))
    }

    /// The first size in the middle of `screen`, whose pixels are `scale` times the page's.
    fn first_on(screen: Area, scale: f64) -> Self {
        let (width, height) = (FIRST.width, FIRST.height);
        Self {
            width,
            height,
            left: screen.left + (screen.width - width * scale).max(0.0) / 2.0,
            top: screen.top + (screen.height - height * scale).max(0.0) / 2.0,
            maximized: false,
        }
    }

    fn filling_the_screen(self) -> Self {
        Self {
            maximized: true,
            ..self
        }
    }

    fn save(self, settings: &Settings) {
        let text = serde_json::to_string(&self).expect("numbers are plain data");
        settings.set(KEY, &text);
    }

    /// What it covers of the screens, whose pixels are `scale` times the page's.
    fn area(self, scale: f64) -> Area {
        Area {
            left: self.left,
            top: self.top,
            width: self.width * scale,
            height: self.height * scale,
        }
    }

    /// Whether it would be seen on `screen`, whose pixels are `scale` times the page's.
    fn is_seen_on(self, screen: Area, scale: f64) -> bool {
        self.area(scale).shows_on(screen)
    }
}

/// Puts the new `window` where the last one was.
pub fn restore(window: &Window, settings: &Settings) {
    let saved = settings.get::<String>(KEY);
    let Some(place) = saved.as_deref().and_then(Place::read) else {
        return;
    };
    let seen = window
        .available_monitors()
        .any(|monitor| place.is_seen_on(Area::of(&monitor), monitor.scale_factor()));
    if seen {
        window.set_outer_position(PhysicalPosition::new(place.left, place.top));
    }
    // after moving: the screen it is on now says how large the page's pixels are
    window.set_inner_size(LogicalSize::new(place.width, place.height));
    if place.maximized {
        window.set_maximized(true);
    }
}

/// Saves where the window is each time it has been moved or resized, and when it closes. Closing loses nothing that is
/// being saved, nor what a field or a tap still kept back.
pub fn use_remembered() {
    let (settings, api) = (use_context::<Settings>(), use_context::<Api>());
    let unsent = use_hook(unsent);
    let mut waiting: Option<Task> = None;
    use_wry_event_handler(move |event, _| {
        let Event::WindowEvent { event, .. } = event else {
            return;
        };
        match event {
            WindowEvent::Moved(_) | WindowEvent::Resized(_) => {
                if let Some(task) = waiting.take() {
                    task.cancel();
                }
                let settings = settings.clone();
                waiting = Some(spawn(async move {
                    tokio::time::sleep(STILL).await;
                    remember(&window(), &settings);
                }));
            }
            WindowEvent::CloseRequested => {
                remember(&window(), &settings);
                send_and_save(&unsent, &settings);
                if unsent.is_waiting(&api) {
                    window().set_close_behavior(WindowCloseBehaviour::WindowHides);
                    let unsent = unsent.clone();
                    spawn(close_when_saved(unsent, api.clone(), settings.clone()));
                }
            }
            _ => {}
        }
    });
}

/// Sends what is kept back, and has everything on this device before it returns: the app may end right after. Sending comes
/// first, because it can change what is saved: a sign-in nobody saw the recovery codes of ends with it, and its session
/// left in the system's store would open the account at the next start.
fn send_and_save(unsent: &Unsent, settings: &Settings) {
    unsent.send();
    settings.flush();
}

/// Closes the hidden window for good once everything is sent.
async fn close_when_saved(unsent: Unsent, api: Api, settings: Settings) {
    unsent.settle(&api, LAST_WRITES).await;
    settings.flush();
    window().set_close_behavior(WindowCloseBehaviour::WindowCloses);
    window().close();
}

fn remember(window: &Window, settings: &Settings) {
    if window.is_minimized() {
        return; // Windows keeps it far off every screen meanwhile
    }
    if window.is_maximized() {
        let known = settings.get::<String>(KEY);
        let known = known.as_deref().and_then(Place::read);
        let place = match window.current_monitor() {
            Some(monitor) => {
                let screens = window.available_monitors();
                let screens: Vec<_> = screens.map(|monitor| Shown::of(&monitor)).collect();
                Some(Place::to_go_back_to(known, Shown::of(&monitor), &screens))
            }
            None => known,
        };
        if let Some(place) = place {
            place.filling_the_screen().save(settings);
        }
        return;
    }
    let corner = match window.outer_position() {
        Ok(corner) => corner,
        Err(error) => return tracing::warn!(%error, "the window's place isn't known"),
    };
    let size = window.inner_size().to_logical::<f64>(window.scale_factor());
    let place = Place {
        width: size.width,
        height: size.height,
        left: corner.x.into(),
        top: corner.y.into(),
        maximized: false,
    };
    place.save(settings);
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;
    use std::sync::atomic::{AtomicBool, Ordering};
    use std::time::Duration;

    use dioxus::prelude::*;
    use renar_platform_settings::Settings;
    use renar_ui_shared::{unsent, use_unsent};

    use super::{Area, KEY, Place, Shown, send_and_save};

    const SCREEN: Area = Area {
        left: 0.0,
        top: 0.0,
        width: 1920.0,
        height: 1080.0,
    };

    const FIRST: Shown = Shown {
        area: SCREEN,
        scale: 1.0,
    };

    fn at(left: f64, top: f64) -> Place {
        Place {
            width: 480.0,
            height: 850.0,
            left,
            top,
            maximized: false,
        }
    }

    #[test]
    fn what_the_flet_app_saved_is_read() {
        let text = r#"{"width": 480.0, "height": 850, "left": -8, "top": 12.0}"#;
        assert_eq!(Place::read(text), Some(at(-8.0, 12.0)));
    }

    #[test]
    fn the_first_place_is_the_middle_of_the_screen_at_any_scale() {
        assert_eq!(Place::first_on(SCREEN, 1.0), at(720.0, 115.0));
        assert_eq!(Place::first_on(SCREEN, 1.5), at(600.0, 0.0));
    }

    /// A write to the secret store that takes its time.
    fn write_slowly(done: Arc<AtomicBool>) {
        renar_platform_vault::later(move || {
            std::thread::sleep(Duration::from_millis(100));
            done.store(true, Ordering::SeqCst);
        });
    }

    /// The sign-in without its codes was forgotten in the background, which the end of the app could cut short.
    #[test]
    fn what_sending_leaves_to_be_saved_is_saved_before_the_window_closes() {
        fn app() -> Element {
            let done = use_context_provider(|| Arc::new(AtomicBool::new(false)));
            use_unsent(move |()| write_slowly(done.clone()));
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            send_and_save(&unsent(), &Settings::default());
            assert!(consume_context::<Arc<AtomicBool>>().load(Ordering::SeqCst));
        });
    }

    /// It opened on the first screen, though it had been left filling the second.
    #[test]
    fn a_window_filling_another_screen_goes_back_to_a_place_on_that_one() {
        let second = Shown {
            area: Area {
                left: 1920.0,
                ..SCREEN
            },
            ..FIRST
        };
        let known = Some(at(10.0, 20.0).filling_the_screen());
        let back = |known, screen| Place::to_go_back_to(known, screen, &[FIRST, second]);
        assert_eq!(Some(back(known, FIRST)), known);
        let moved = back(known, second);
        assert_eq!(moved, at(2640.0, 115.0));
        let across = Some(at(1600.0, 20.0)); // more of it on the first
        assert_eq!(back(across, second), moved);
        assert_eq!(back(None, FIRST), at(720.0, 115.0));
    }

    /// Twice as large there, the window would reach over from the place it had on the first screen.
    #[test]
    fn a_window_moved_to_a_denser_screen_goes_back_to_a_place_on_that_one() {
        let dense = Shown {
            area: Area {
                left: 1920.0,
                top: 0.0,
                width: 3840.0,
                height: 2160.0,
            },
            scale: 2.0,
        };
        let known = Some(at(1440.0, 20.0));
        let back = |screen| Place::to_go_back_to(known, screen, &[FIRST, dense]);
        assert_eq!(back(dense), at(3360.0, 230.0));
        assert_eq!(Some(back(FIRST)), known);
    }

    /// It came back in the middle of the only screen, in the first size.
    #[test]
    fn a_window_mostly_over_the_edge_goes_back_to_where_it_was() {
        let back = |known| Place::to_go_back_to(known, FIRST, &[FIRST]);
        let over = Some(at(1700.0, 20.0));
        assert_eq!(Some(back(over)), over);
        assert_eq!(
            back(Some(at(1900.0, 20.0))),
            at(720.0, 115.0),
            "out of reach"
        );
    }

    #[test]
    fn a_window_that_filled_the_screen_is_known_to_with_the_size_it_had_before() {
        let settings = Settings::default();
        at(10.0, 20.0).filling_the_screen().save(&settings);
        let saved = settings.get::<String>(KEY).expect("saved");
        assert_eq!(
            Place::read(&saved),
            Some(at(10.0, 20.0).filling_the_screen())
        );
    }

    #[test]
    fn a_size_no_window_has_is_not_used() {
        for (width, height) in [("359", "850"), ("480", "479"), ("10001", "850")] {
            let text = format!(r#"{{"width": {width}, "height": {height}, "left": 0, "top": 0}}"#);
            assert_eq!(Place::read(&text), None, "{text}");
        }
        assert_eq!(Place::read(r#"{"width": 480}"#), None);
        assert_eq!(Place::read("{half"), None);
    }

    #[test]
    fn a_window_opens_where_it_was_only_if_a_strip_of_it_shows() {
        assert!(at(-380.0, 0.0).is_seen_on(SCREEN, 1.0));
        assert!(!at(-381.0, 0.0).is_seen_on(SCREEN, 1.0));
        assert!(at(1820.0, 980.0).is_seen_on(SCREEN, 1.0));
        assert!(!at(1820.0, 981.0).is_seen_on(SCREEN, 1.0));
        assert!(!at(-32_000.0, -32_000.0).is_seen_on(SCREEN, 1.0));
    }

    #[test]
    fn a_window_left_on_a_screen_that_is_gone_is_not_seen() {
        let second = Area {
            left: -1920.0,
            ..SCREEN
        };
        let place = at(-1500.0, 100.0);
        assert!(place.is_seen_on(second, 1.0) && !place.is_seen_on(SCREEN, 1.0));
        assert!(
            at(-700.0, 0.0).is_seen_on(SCREEN, 2.0),
            "a larger scale makes it wider"
        );
    }
}
