use std::time::Duration;

use uuid::Uuid;

use super::connector_control::ConnectionReasonV1;
use super::connector_control::{ConnectionBindingV1, ConnectionCauseV1};
use super::software_connection::{
    ConnectionCompletion, ConnectionOutcome, SoftwareConnectionController, SoftwareConnectionState,
};
use super::types::ConnectionRetryDispositionV1;

fn binding(generation: u64) -> ConnectionBindingV1 {
    ConnectionBindingV1 {
        package_id: "fixture-engineering".into(),
        release_digest: format!("sha256:{}", "a".repeat(64)),
        connector_instance_id: format!("ci_{}", "b".repeat(32)),
        generation,
        configuration_revision: 1,
        secret_revision: 0,
    }
}

#[test]
fn temporary_failure_jitter_stays_within_twenty_percent() {
    for (jitter, due_ms) in [(-200, 4000), (200, 6000)] {
        let mut controller = SoftwareConnectionController::with_jitter(binding(1), jitter);
        let id = Uuid::new_v4();
        assert!(controller.begin(ConnectionCauseV1::Startup, id, Duration::ZERO));
        assert!(controller.complete(
            &binding(1),
            id,
            ConnectionOutcome::Transient,
            None,
            Duration::ZERO
        ));
        assert!(!controller.due(Duration::from_millis(due_ms - 1)));
        assert!(controller.due(Duration::from_millis(due_ms)));
    }
}

#[test]
fn disconnect_from_previous_software_instance_cannot_clear_new_connection() {
    let mut controller = SoftwareConnectionController::with_jitter(binding(1), 0);
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Startup, id, Duration::ZERO));
    assert!(controller.complete(
        &binding(1),
        id,
        ConnectionOutcome::Confirmed,
        Some("si_new"),
        Duration::ZERO
    ));
    assert!(!controller.observe_disconnected("si_old", true, Duration::from_secs(1)));
    assert_eq!(
        controller.state(Duration::from_secs(1)),
        SoftwareConnectionState::Connected
    );
    assert!(controller.observe_disconnected("si_new", true, Duration::from_secs(1)));
    assert_eq!(
        controller.state(Duration::from_secs(1)),
        SoftwareConnectionState::Disconnected
    );
    assert!(!controller.due(Duration::from_secs(1000)));
}

#[test]
fn a_successful_connection_is_checked_again_after_120_seconds() {
    let mut controller = SoftwareConnectionController::with_jitter(binding(1), 0);
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Startup, id, Duration::ZERO));
    assert!(controller.complete(
        &binding(1),
        id,
        ConnectionOutcome::Confirmed,
        Some("si_fixture"),
        Duration::ZERO
    ));
    assert!(!controller.due(Duration::from_secs(119)));
    assert!(controller.due(Duration::from_secs(120)));
}

#[test]
fn hard_conditions_pause_until_explicit_manual_retry_even_after_wake() {
    let mut controller = SoftwareConnectionController::with_jitter(binding(1), 0);
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Startup, id, Duration::ZERO));
    assert!(controller.complete(
        &binding(1),
        id,
        ConnectionOutcome::Blocked,
        None,
        Duration::ZERO
    ));
    controller.wake(Duration::from_secs(3600));
    assert!(!controller.due(Duration::from_secs(3600)));
    assert!(controller.begin(
        ConnectionCauseV1::Manual,
        Uuid::new_v4(),
        Duration::from_secs(3600)
    ));
}

#[test]
fn old_generation_or_wrong_operation_cannot_overwrite_current_state() {
    let mut controller = SoftwareConnectionController::with_jitter(binding(1), 0);
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Startup, id, Duration::ZERO));
    assert!(!controller.complete(
        &binding(2),
        id,
        ConnectionOutcome::Confirmed,
        Some("si_fixture"),
        Duration::ZERO
    ));
    assert!(!controller.complete(
        &binding(1),
        Uuid::new_v4(),
        ConnectionOutcome::Confirmed,
        Some("si_fixture"),
        Duration::ZERO
    ));
    assert!(controller.complete(
        &binding(1),
        id,
        ConnectionOutcome::Confirmed,
        Some("si_fixture"),
        Duration::ZERO
    ));
}

#[test]
fn transient_failures_back_off_and_success_resets_the_sequence() {
    let mut controller = SoftwareConnectionController::with_jitter(binding(1), 0);
    let mut now = Duration::ZERO;
    for seconds in [5, 10, 20, 30, 60, 60] {
        let id = Uuid::new_v4();
        assert!(controller.begin(ConnectionCauseV1::Recovery, id, now));
        assert!(controller.complete(&binding(1), id, ConnectionOutcome::Transient, None, now));
        assert!(!controller.due(now + Duration::from_secs(seconds - 1)));
        now += Duration::from_secs(seconds);
        assert!(controller.due(now));
    }
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Recovery, id, now));
    assert!(controller.complete(
        &binding(1),
        id,
        ConnectionOutcome::Confirmed,
        Some("si_fixture"),
        now
    ));
    now += Duration::from_secs(120);
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Periodic, id, now));
    assert!(controller.complete(&binding(1), id, ConnectionOutcome::Transient, None, now));
    assert!(controller.due(now + Duration::from_secs(5)));
}

#[test]
fn simultaneous_requests_share_one_in_flight_check() {
    let mut controller = SoftwareConnectionController::with_jitter(binding(1), 0);
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Startup, id, Duration::ZERO));
    assert!(!controller.begin(ConnectionCauseV1::Manual, Uuid::new_v4(), Duration::ZERO));
    assert!(controller.complete(
        &binding(1),
        id,
        ConnectionOutcome::Deferred,
        None,
        Duration::ZERO
    ));
    assert!(!controller.due(Duration::from_secs(4)));
    assert!(controller.due(Duration::from_secs(5)));
}

#[test]
fn periodic_checks_do_not_flash_and_expired_evidence_is_unconfirmed() {
    let mut controller = SoftwareConnectionController::with_jitter(binding(1), 0);
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Startup, id, Duration::ZERO));
    assert_eq!(
        controller.state(Duration::ZERO),
        SoftwareConnectionState::Connecting
    );
    assert!(controller.complete(
        &binding(1),
        id,
        ConnectionOutcome::Confirmed,
        Some("si_fixture"),
        Duration::ZERO
    ));
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Periodic, id, Duration::from_secs(120)));
    assert_eq!(
        controller.state(Duration::from_secs(120)),
        SoftwareConnectionState::Connected
    );
    assert!(controller.complete(
        &binding(1),
        id,
        ConnectionOutcome::Deferred,
        None,
        Duration::from_secs(120)
    ));
    assert_eq!(
        controller.state(Duration::from_secs(599)),
        SoftwareConnectionState::Connected
    );
    assert_eq!(
        controller.state(Duration::from_secs(601)),
        SoftwareConnectionState::Unconfirmed
    );
}

#[test]
fn wake_invalidates_even_in_flight_evidence_without_overlapping_checks() {
    let mut controller = SoftwareConnectionController::with_jitter(binding(1), 0);
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Startup, id, Duration::ZERO));
    assert!(controller.complete(
        &binding(1),
        id,
        ConnectionOutcome::Confirmed,
        Some("si_fixture"),
        Duration::ZERO
    ));
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Periodic, id, Duration::from_secs(120)));
    controller.wake(Duration::from_secs(121));
    assert_eq!(
        controller.state(Duration::from_secs(121)),
        SoftwareConnectionState::Unconfirmed
    );
    assert!(!controller.due(Duration::from_secs(121)));
    assert!(!controller.complete(
        &binding(1),
        id,
        ConnectionOutcome::Confirmed,
        Some("si_fixture"),
        Duration::from_secs(122)
    ));
    assert!(controller.due(Duration::from_secs(122)));
}

#[test]
fn view_reports_current_reason_and_hard_condition_until_manual_success() {
    let mut controller = SoftwareConnectionController::with_jitter(binding(1), 0);
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Startup, id, Duration::ZERO));
    assert!(controller.complete_with_reason(ConnectionCompletion {
        binding: &binding(1),
        operation_id: id,
        outcome: ConnectionOutcome::Blocked,
        reason: ConnectionReasonV1::SoftwareNotRunning,
        software_instance_id: None,
        now: Duration::ZERO,
        checked_at: 100,
    }));
    let view = controller.view(Duration::ZERO);
    assert_eq!(view.state, SoftwareConnectionState::Disconnected);
    assert_eq!(view.reason, ConnectionReasonV1::SoftwareNotRunning);
    assert_eq!(
        view.retry_disposition,
        ConnectionRetryDispositionV1::UserAction
    );
    assert_eq!(view.last_checked_at, Some(100));
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Manual, id, Duration::from_secs(1)));
    assert!(controller.complete_with_reason(ConnectionCompletion {
        binding: &binding(1),
        operation_id: id,
        outcome: ConnectionOutcome::Confirmed,
        reason: ConnectionReasonV1::None,
        software_instance_id: Some("si_fixture"),
        now: Duration::from_secs(1),
        checked_at: 101,
    }));
    let view = controller.view(Duration::from_secs(1));
    assert_eq!(view.state, SoftwareConnectionState::Connected);
    assert_eq!(view.reason, ConnectionReasonV1::None);
    assert_eq!(view.last_verified_at, Some(101));
    assert_eq!(
        view.retry_disposition,
        ConnectionRetryDispositionV1::Automatic
    );
}

#[test]
fn connector_exit_invalidates_connected_evidence() {
    let mut controller = SoftwareConnectionController::with_jitter(binding(1), 0);
    let id = Uuid::new_v4();
    assert!(controller.begin(ConnectionCauseV1::Startup, id, Duration::ZERO));
    assert!(controller.complete_with_reason(ConnectionCompletion {
        binding: &binding(1),
        operation_id: id,
        outcome: ConnectionOutcome::Confirmed,
        reason: ConnectionReasonV1::None,
        software_instance_id: Some("si_fixture"),
        now: Duration::ZERO,
        checked_at: 100,
    }));
    controller.connector_exited(Duration::from_secs(1));
    let view = controller.view(Duration::from_secs(1));
    assert_eq!(view.state, SoftwareConnectionState::Unconfirmed);
    assert_eq!(view.reason, ConnectionReasonV1::TransportUnavailable);
}
