//! Scheduling state for a connector's software connection.

use std::time::Duration;

use uuid::Uuid;

pub use super::connector_control::ConnectionOutcomeV1 as ConnectionOutcome;
use super::connector_control::{ConnectionBindingV1, ConnectionCauseV1, ConnectionReasonV1};
pub use super::types::SoftwareConnectionStateV1 as SoftwareConnectionState;
use super::types::{ConnectionRetryDispositionV1, SoftwareConnectionViewV1};

pub struct ConnectionCompletion<'a> {
    pub binding: &'a ConnectionBindingV1,
    pub operation_id: Uuid,
    pub outcome: ConnectionOutcome,
    pub reason: ConnectionReasonV1,
    pub software_instance_id: Option<&'a str>,
    pub now: Duration,
    pub checked_at: u64,
}

pub struct SoftwareConnectionController {
    binding: ConnectionBindingV1,
    in_flight: Option<(Uuid, ConnectionCauseV1)>,
    next_check: Duration,
    blocked: bool,
    failures: usize,
    last_success: Option<Duration>,
    attempted: bool,
    wake_pending: bool,
    fixed_jitter: Option<i16>,
    software_instance: Option<String>,
    reason: ConnectionReasonV1,
    last_checked_at: Option<u64>,
    last_verified_at: Option<u64>,
}

impl SoftwareConnectionController {
    pub fn new(binding: ConnectionBindingV1) -> Self {
        Self {
            binding,
            in_flight: None,
            next_check: Duration::ZERO,
            blocked: false,
            failures: 0,
            last_success: None,
            attempted: false,
            wake_pending: false,
            fixed_jitter: None,
            software_instance: None,
            reason: ConnectionReasonV1::None,
            last_checked_at: None,
            last_verified_at: None,
        }
    }

    #[cfg(test)]
    pub fn with_jitter(binding: ConnectionBindingV1, jitter_permille: i16) -> Self {
        let mut controller = Self::new(binding);
        controller.fixed_jitter = Some(jitter_permille.clamp(-200, 200));
        controller
    }

    pub fn due(&self, now: Duration) -> bool {
        !self.blocked && self.in_flight.is_none() && now >= self.next_check
    }

    pub fn begin(&mut self, cause: ConnectionCauseV1, id: Uuid, now: Duration) -> bool {
        if id.is_nil()
            || self.in_flight.is_some()
            || (cause != ConnectionCauseV1::Manual && !self.due(now))
        {
            return false;
        }
        if cause == ConnectionCauseV1::Manual {
            self.blocked = false;
        }
        self.in_flight = Some((id, cause));
        self.attempted = true;
        true
    }

    pub fn state(&self, now: Duration) -> SoftwareConnectionState {
        if self.blocked {
            return SoftwareConnectionState::Disconnected;
        }
        if self.wake_pending {
            return SoftwareConnectionState::Unconfirmed;
        }
        if self
            .in_flight
            .is_some_and(|(_, cause)| cause == ConnectionCauseV1::Manual)
        {
            return SoftwareConnectionState::Connecting;
        }
        if self
            .last_success
            .is_some_and(|success| now >= success && now - success <= Duration::from_secs(600))
        {
            return SoftwareConnectionState::Connected;
        }
        if self.in_flight.is_some() && self.last_success.is_none() {
            return SoftwareConnectionState::Connecting;
        }
        if self.attempted {
            SoftwareConnectionState::Unconfirmed
        } else {
            SoftwareConnectionState::Disconnected
        }
    }

    pub fn complete(
        &mut self,
        binding: &ConnectionBindingV1,
        id: Uuid,
        outcome: ConnectionOutcome,
        software_instance: Option<&str>,
        now: Duration,
    ) -> bool {
        if binding != &self.binding || self.in_flight.map(|(active, _)| active) != Some(id) {
            return false;
        }
        self.in_flight = None;
        if self.wake_pending {
            self.wake_pending = false;
            self.next_check = now;
            return false;
        }
        if outcome == ConnectionOutcome::Confirmed && software_instance.is_none() {
            self.next_check = now.saturating_add(Duration::from_secs(5));
            return false;
        }
        match outcome {
            ConnectionOutcome::Confirmed => {
                self.failures = 0;
                self.last_success = Some(now);
                self.software_instance = software_instance.map(str::to_owned);
                self.next_check = now.saturating_add(Duration::from_secs(120));
            }
            ConnectionOutcome::Blocked => {
                self.blocked = true;
                self.last_success = None;
                self.software_instance = None;
            }
            ConnectionOutcome::Transient | ConnectionOutcome::Unconfirmed => {
                const RETRY: [u64; 5] = [5, 10, 20, 30, 60];
                let delay = RETRY[self.failures.min(RETRY.len() - 1)];
                self.failures = self.failures.saturating_add(1);
                let jitter = self
                    .fixed_jitter
                    .unwrap_or_else(super::runtime::retry_jitter);
                let factor = (1000 + jitter.clamp(-200, 200)) as u64;
                self.next_check =
                    now.saturating_add(Duration::from_millis((delay * factor).min(60_000)));
            }
            ConnectionOutcome::Deferred => {
                self.next_check = now.saturating_add(Duration::from_secs(5))
            }
        }
        true
    }

    pub fn complete_with_reason(&mut self, completion: ConnectionCompletion<'_>) -> bool {
        if !self.complete(
            completion.binding,
            completion.operation_id,
            completion.outcome,
            completion.software_instance_id,
            completion.now,
        ) {
            return false;
        }
        self.last_checked_at = Some(completion.checked_at);
        self.reason = completion.reason;
        if completion.outcome == ConnectionOutcome::Confirmed {
            self.last_verified_at = Some(completion.checked_at);
        }
        true
    }

    pub fn view(&self, now: Duration) -> SoftwareConnectionViewV1 {
        SoftwareConnectionViewV1 {
            state: self.state(now),
            reason: self.reason,
            retry_disposition: if self.blocked {
                ConnectionRetryDispositionV1::UserAction
            } else if self.attempted {
                ConnectionRetryDispositionV1::Automatic
            } else {
                ConnectionRetryDispositionV1::None
            },
            last_checked_at: self.last_checked_at,
            last_verified_at: self.last_verified_at,
        }
    }

    pub fn connector_exited(&mut self, now: Duration) {
        self.last_success = None;
        self.software_instance = None;
        self.in_flight = None;
        self.wake_pending = false;
        self.attempted = true;
        self.reason = ConnectionReasonV1::TransportUnavailable;
        if !self.blocked {
            self.next_check = now;
        }
    }

    pub fn observe_disconnected(&mut self, instance: &str, blocked: bool, now: Duration) -> bool {
        if self.software_instance.as_deref() != Some(instance) {
            return false;
        }
        self.last_success = None;
        self.software_instance = None;
        self.blocked = blocked;
        self.wake_pending = self.in_flight.is_some();
        self.next_check = now;
        true
    }

    pub fn observe_disconnect_reason(
        &mut self,
        instance: &str,
        blocked: bool,
        reason: ConnectionReasonV1,
        now: Duration,
    ) -> bool {
        if !self.observe_disconnected(instance, blocked, now) {
            return false;
        }
        self.reason = reason;
        true
    }

    pub fn observe_change(
        &mut self,
        outcome: ConnectionOutcome,
        reason: ConnectionReasonV1,
        instance: Option<&str>,
        now: Duration,
    ) -> bool {
        match outcome {
            ConnectionOutcome::Confirmed => false,
            ConnectionOutcome::Deferred => {
                self.reason = reason;
                true
            }
            ConnectionOutcome::Blocked => {
                self.last_success = None;
                self.software_instance = None;
                self.blocked = true;
                self.wake_pending = self.in_flight.is_some();
                self.attempted = true;
                self.reason = reason;
                self.next_check = now;
                true
            }
            ConnectionOutcome::Transient | ConnectionOutcome::Unconfirmed => {
                let disconnected = instance
                    .filter(|value| self.software_instance.as_deref() == Some(*value))
                    .is_some_and(|value| self.observe_disconnected(value, false, now));
                if disconnected || self.software_instance.is_none() {
                    self.reason = reason;
                    if !self.blocked {
                        self.next_check = now;
                    }
                    true
                } else {
                    false
                }
            }
        }
    }

    pub fn wake(&mut self, now: Duration) {
        if !self.blocked {
            self.last_success = None;
            self.software_instance = None;
            self.wake_pending = self.in_flight.is_some();
            self.next_check = now;
        }
    }
}
