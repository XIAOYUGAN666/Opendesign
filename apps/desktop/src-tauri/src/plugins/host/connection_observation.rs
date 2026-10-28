//! Volatile evidence for presentation; it never authorizes an engineering call.

use std::time::Duration;

use super::types::{PluginConnectionFreshnessV1, PluginConnectionObservationV1};

const FRESH_FOR: Duration = Duration::from_secs(600);

#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) struct ConnectionIdentity {
    pub host_generation: String,
    pub connector_instance_id: String,
    pub provider_generation: u64,
    pub configuration_revision: u64,
    pub resource_revision: u64,
    pub secret_revision: u64,
    pub software_identity: String,
    pub release_digest: String,
    pub native_lease_generation: Option<u64>,
}

#[derive(Default)]
pub(crate) struct ConnectionObservation {
    identity: Option<ConnectionIdentity>,
    last_checked_at: Option<u64>,
    last_verified_at: Option<u64>,
    last_verified_monotonic: Option<Duration>,
    invalidated: bool,
}

impl ConnectionObservation {
    pub fn bind(&mut self, identity: ConnectionIdentity) {
        if self.identity.as_ref() != Some(&identity) {
            *self = Self {
                identity: Some(identity),
                ..Self::default()
            };
        }
    }

    pub fn record_success(
        &mut self,
        identity: &ConnectionIdentity,
        now: Duration,
        wall_ms: u64,
    ) -> bool {
        if self.identity.as_ref() != Some(identity) || wall_ms > super::types::MAX_REVISION {
            return false;
        }
        self.last_checked_at = Some(wall_ms);
        self.last_verified_at = Some(wall_ms);
        self.last_verified_monotonic = Some(now);
        self.invalidated = false;
        true
    }

    pub fn record_uncertain(&mut self, identity: &ConnectionIdentity, wall_ms: u64) -> bool {
        if self.identity.as_ref() != Some(identity) || wall_ms > super::types::MAX_REVISION {
            return false;
        }
        self.last_checked_at = Some(wall_ms);
        self.invalidated = true;
        true
    }

    pub fn invalidate(&mut self) {
        self.invalidated = true;
    }

    pub fn view(
        &self,
        identity: &ConnectionIdentity,
        now: Duration,
    ) -> PluginConnectionObservationV1 {
        if self.identity.as_ref() != Some(identity) {
            return PluginConnectionObservationV1 {
                freshness: PluginConnectionFreshnessV1::Unknown,
                last_checked_at: None,
                last_verified_at: None,
            };
        }
        let freshness = match self.last_verified_monotonic {
            Some(verified) if !self.invalidated && now >= verified => {
                if now - verified < FRESH_FOR {
                    PluginConnectionFreshnessV1::Fresh
                } else {
                    PluginConnectionFreshnessV1::Stale
                }
            }
            _ => PluginConnectionFreshnessV1::Unknown,
        };
        PluginConnectionObservationV1 {
            freshness,
            last_checked_at: self.last_checked_at,
            last_verified_at: self.last_verified_at,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{ConnectionIdentity, ConnectionObservation};
    use crate::plugins::host::types::PluginConnectionFreshnessV1;
    use std::time::Duration;

    fn identity() -> ConnectionIdentity {
        ConnectionIdentity {
            host_generation: "host-fixture".into(),
            connector_instance_id: "ci_11111111111111111111111111111111".into(),
            provider_generation: 1,
            configuration_revision: 2,
            resource_revision: 2,
            secret_revision: 3,
            software_identity: "software-fixture".into(),
            release_digest: "release-fixture".into(),
            native_lease_generation: None,
        }
    }

    #[test]
    fn fresh_rfem_observation_expires_after_600_seconds() {
        let identity = identity();
        let mut observation = ConnectionObservation::default();
        observation.bind(identity.clone());
        assert!(observation.record_success(&identity, Duration::from_secs(1), 1000));
        assert_eq!(
            observation
                .view(&identity, Duration::from_secs(600))
                .freshness,
            PluginConnectionFreshnessV1::Fresh
        );
        let expired = observation.view(&identity, Duration::from_secs(601));
        assert_eq!(expired.freshness, PluginConnectionFreshnessV1::Stale);
        assert_eq!(expired.last_verified_at, Some(1000));
    }

    #[test]
    fn changed_generation_or_secret_discards_old_success() {
        let old = identity();
        let mut observation = ConnectionObservation::default();
        observation.bind(old.clone());
        assert!(observation.record_success(&old, Duration::ZERO, 1000));
        let mut changed = old.clone();
        changed.secret_revision += 1;
        observation.bind(changed.clone());
        assert_eq!(
            observation.view(&changed, Duration::ZERO).freshness,
            PluginConnectionFreshnessV1::Unknown
        );
        assert!(!observation.record_success(&old, Duration::from_secs(1), 2000));
        changed.provider_generation += 1;
        observation.bind(changed.clone());
        assert_eq!(
            observation.view(&changed, Duration::ZERO).last_verified_at,
            None
        );
    }

    #[test]
    fn sleep_resume_invalidates_pre_sleep_evidence_without_erasing_time() {
        let identity = identity();
        let mut observation = ConnectionObservation::default();
        observation.bind(identity.clone());
        assert!(observation.record_success(&identity, Duration::ZERO, 1000));
        assert!(observation.record_uncertain(&identity, 1100));
        let view = observation.view(&identity, Duration::from_secs(1));
        assert_eq!(view.freshness, PluginConnectionFreshnessV1::Unknown);
        assert_eq!(view.last_verified_at, Some(1000));
        assert!(observation.record_success(&identity, Duration::from_secs(2), 2000));
        assert_eq!(
            observation
                .view(&identity, Duration::from_secs(2))
                .freshness,
            PluginConnectionFreshnessV1::Fresh
        );
    }
}
