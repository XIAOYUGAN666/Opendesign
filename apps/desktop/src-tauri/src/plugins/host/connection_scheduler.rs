//! A single scheduler for one enabled connector. No page owns this clock.
use std::time::Duration;

#[derive(Default)]
pub(crate) struct ConnectionScheduler {
    identity: Option<String>,
    next: Duration,
    blocked: bool,
}

impl ConnectionScheduler {
    pub fn wake(&mut self) {
        self.identity = None;
        self.blocked = false;
    }
    pub fn due(&mut self, identity: Option<String>, now: Duration) -> bool {
        if self.identity != identity {
            self.identity = identity;
            self.next = now;
            self.blocked = false;
        }
        self.identity.is_some() && !self.blocked && now >= self.next
    }

    pub fn finish(&mut self, now: Duration, blocked: bool) {
        self.next = now.saturating_add(Duration::from_secs(300));
        self.blocked = blocked;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn enabled_checks_immediately_then_every_five_minutes() {
        let mut scheduler = ConnectionScheduler::default();
        assert!(scheduler.due(Some("identity".into()), Duration::ZERO));
        scheduler.finish(Duration::from_secs(2), false);
        assert!(!scheduler.due(Some("identity".into()), Duration::from_secs(301)));
        assert!(scheduler.due(Some("identity".into()), Duration::from_secs(302)));
        assert!(!scheduler.due(None, Duration::from_secs(302)));
    }

    #[test]
    fn blocked_waits_for_identity_change() {
        let mut scheduler = ConnectionScheduler::default();
        assert!(scheduler.due(Some("one".into()), Duration::ZERO));
        scheduler.finish(Duration::ZERO, true);
        assert!(!scheduler.due(Some("one".into()), Duration::from_secs(600)));
        assert!(scheduler.due(Some("two".into()), Duration::from_secs(600)));
    }

    #[test]
    fn wake_checks_again_and_disabled_never_dispatches() {
        let mut scheduler = ConnectionScheduler::default();
        assert!(scheduler.due(Some("enabled".into()), Duration::ZERO));
        scheduler.finish(Duration::from_secs(4), false);
        assert!(!scheduler.due(Some("enabled".into()), Duration::from_secs(5)));
        scheduler.wake();
        assert!(scheduler.due(Some("enabled".into()), Duration::from_secs(6)));
        scheduler.finish(Duration::from_secs(6), false);
        assert!(!scheduler.due(None, Duration::from_secs(1000)));
        assert!(!scheduler.due(None, Duration::from_secs(2000)));
    }
}
