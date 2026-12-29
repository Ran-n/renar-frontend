/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.307886
+ Revised: 	2026/12/29 20:30:02.098027
*/

//! Asking again and again how a long job goes, over a connection that may drop.

use std::time::Duration;

use renar_platform_api::ApiError;

/// How long to wait before asking again after the server couldn't be reached.
const RETRY: Duration = Duration::from_secs(3);
/// How many times in a row it may not be reached.
const LIMIT: u32 = 5;

/// Counts the answers that didn't come.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Patience(u32);

impl Patience {
    /// Whether asking again after `error` can help. A server that answered, whatever it said, would say it again.
    pub fn allows(&mut self, error: &ApiError) -> bool {
        if *error != ApiError::Unreachable {
            return false;
        }
        self.0 += 1;
        self.0 <= LIMIT
    }

    /// Waits before the next try.
    pub async fn rest(self) {
        tracing::warn!(
            failures = self.0,
            "the server couldn't say how the job goes"
        );
        renar_platform_time::sleep(RETRY).await;
    }
}

#[cfg(test)]
mod tests {
    use renar_platform_api::ApiError;

    use super::Patience;

    #[test]
    fn a_lost_connection_is_waited_for_five_times_and_a_refusal_never() {
        let mut patience = Patience::default();
        let tries = (0..9).filter(|_| patience.allows(&ApiError::Unreachable));
        assert_eq!(tries.count(), 5);
        let refused = ApiError::Refused {
            status: 500,
            detail: String::new(),
        };
        assert!(!Patience::default().allows(&refused));
    }
}
