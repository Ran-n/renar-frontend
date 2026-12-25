/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:48:07.316369
+ Revised: 	2026/12/25 13:48:07.316369
*/

//! The server's news on the wire: lines of text that name each event.

use super::Event;

impl Event {
    fn named(name: &str) -> Option<Self> {
        Some(match name {
            "library_changed" => Self::Library,
            "settings_changed" => Self::Settings,
            "comment_changed" => Self::Comments,
            "notification_changed" => Self::Notifications,
            "badge_earned" => Self::Badge,
            _ => return None,
        })
    }
}

/// Cuts the lines out of a stream that arrives in pieces.
#[derive(Default)]
pub(super) struct Lines(Vec<u8>);

impl Lines {
    /// The events `piece` completes. Other lines (heartbeats, empty data) are passed over.
    pub(super) fn events(&mut self, piece: &[u8]) -> Vec<Event> {
        self.0.extend_from_slice(piece);
        let Some(end) = self.0.iter().rposition(|&byte| byte == b'\n') else {
            return Vec::new();
        };
        let whole: Vec<u8> = self.0.drain(..=end).collect();
        String::from_utf8_lossy(&whole)
            .lines()
            .filter_map(|line| Event::named(line.strip_prefix("event:")?.trim()))
            .collect()
    }
}

#[cfg(test)]
mod tests {
    use super::{Event, Lines};

    #[test]
    fn an_event_is_heard_once_however_the_stream_is_cut() {
        let sent = b": heartbeat\n\nevent: library_changed\ndata: {}\n\nevent: new_kind\n\nevent: badge_earned\r\n\n";
        for size in 1..=sent.len() {
            let mut lines = Lines::default();
            let heard: Vec<_> = sent
                .chunks(size)
                .flat_map(|piece| lines.events(piece))
                .collect();
            assert_eq!(heard, [Event::Library, Event::Badge], "in pieces of {size}");
        }
    }
}
