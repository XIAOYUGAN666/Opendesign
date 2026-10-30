use desktop_core::plugins::host::types::PluginError;
use std::sync::Arc;

#[tokio::test]
async fn ready_read_ahead_and_each_following_frame_are_preserved_and_bounded() {
    use desktop_core::plugins::host::runtime::read_bounded_frame;
    let frame = vec![b'x'; 12 * 1024];
    let mut input = b"ready\n".to_vec();
    for _ in 0..4 {
        input.extend_from_slice(&frame);
        input.push(b'\n');
    }
    let mut reader = tokio::io::BufReader::new(input.as_slice());
    assert_eq!(
        read_bounded_frame(&mut reader, 64 * 1024).await.unwrap(),
        b"ready\n"
    );
    for _ in 0..4 {
        assert_eq!(
            read_bounded_frame(&mut reader, 16 * 1024)
                .await
                .unwrap()
                .len(),
            frame.len() + 1
        );
    }
    assert!(read_bounded_frame(&mut reader, 16 * 1024).await.is_err());
    let oversize = vec![b'x'; 16 * 1024 + 1];
    assert!(read_bounded_frame(
        &mut tokio::io::BufReader::new(oversize.as_slice()),
        16 * 1024
    )
    .await
    .is_err());
}

#[test]
fn status_generation_sequence_eof_and_stale_never_invent_idle() {
    use desktop_core::plugins::host::runtime::{
        ConnectorExecutionViewV1, ExecutionState, StatusObservation,
    };
    use std::time::Duration;
    let mut status = StatusObservation::new(7);
    assert_eq!(
        status.view(Duration::from_secs(5)).state,
        ExecutionState::Unknown
    );
    status
        .accept(ConnectorExecutionViewV1 {
            generation: 7,
            sequence: 1,
            state: ExecutionState::Idle,
        })
        .unwrap();
    assert_eq!(
        status.view(Duration::from_secs(5)).state,
        ExecutionState::Idle
    );
    assert_eq!(
        status.view(Duration::ZERO).state,
        ExecutionState::Unverifiable
    );
    assert!(status
        .accept(ConnectorExecutionViewV1 {
            generation: 7,
            sequence: 3,
            state: ExecutionState::Idle
        })
        .is_err());
    assert_eq!(
        status.view(Duration::from_secs(5)).state,
        ExecutionState::Unverifiable
    );
    for (generation, sequence) in [(8, 1), (7, 0)] {
        let mut status = StatusObservation::new(7);
        assert!(status
            .accept(ConnectorExecutionViewV1 {
                generation,
                sequence,
                state: ExecutionState::Idle
            })
            .is_err());
        assert_eq!(
            status.view(Duration::from_secs(5)).state,
            ExecutionState::Unverifiable
        );
    }
}

#[tokio::test]
async fn missing_owner_decoder_and_eof_are_unverifiable() {
    use desktop_core::plugins::host::runtime::{
        consume_connector_status, ExecutionState, StatusObservation,
    };
    use std::sync::Mutex;
    let status = Arc::new(Mutex::new(StatusObservation::new(1)));
    consume_connector_status(
        tokio::io::BufReader::new(b"opaque-owner-frame\n".as_slice()),
        status.clone(),
        None,
    )
    .await;
    assert_eq!(
        status
            .lock()
            .unwrap()
            .view(std::time::Duration::from_secs(5))
            .state,
        ExecutionState::Unverifiable
    );
}

#[test]
fn recovery_is_bounded_and_never_replays_action() {
    use desktop_core::plugins::host::runtime::{transport_probe_delay, RecoveryBudget};
    use std::time::Duration;
    let mut budget = RecoveryBudget::default();
    for (attempt, seconds) in [1, 2, 4, 8, 30].into_iter().enumerate() {
        assert_eq!(
            budget.crash_delay(Duration::from_secs(attempt as u64), 0),
            Some(Duration::from_secs(seconds))
        );
    }
    assert_eq!(budget.crash_delay(Duration::from_secs(5), 0), None);
    assert_eq!(
        budget.crash_delay(Duration::from_secs(600), -200),
        Some(Duration::from_millis(24_000))
    );
    assert_eq!(transport_probe_delay(0, -200), Duration::from_secs(4));
    assert_eq!(transport_probe_delay(99, 200), Duration::from_secs(36));
}

#[tokio::test]
async fn signed_owner_decoder_consumes_many_bounded_frames_then_eof_invalidates_idle() {
    use desktop_core::plugins::host::runtime::{
        consume_connector_status, ConnectorExecutionViewV1, ConnectorStatusDecoder, ExecutionState,
        StatusObservation,
    };
    use std::sync::{
        atomic::{AtomicUsize, Ordering},
        Mutex,
    };
    struct FixtureDecoder(Arc<AtomicUsize>);
    impl ConnectorStatusDecoder for FixtureDecoder {
        fn decode(&self, frame: &[u8]) -> Result<ConnectorExecutionViewV1, PluginError> {
            self.0.fetch_add(1, Ordering::SeqCst);
            let sequence = std::str::from_utf8(frame)
                .unwrap()
                .split(':')
                .next()
                .unwrap()
                .parse()
                .unwrap();
            Ok(ConnectorExecutionViewV1 {
                generation: 1,
                sequence,
                state: ExecutionState::Idle,
            })
        }
    }
    // Fixture format is intentionally not a production lifecycle schema.
    let mut input = String::new();
    for sequence in 1..=20 {
        input.push_str(&format!("{sequence}:{}\n", "x".repeat(2048)));
    }
    let status = Arc::new(Mutex::new(StatusObservation::new(1)));
    let calls = Arc::new(AtomicUsize::new(0));
    consume_connector_status(
        tokio::io::BufReader::new(input.as_bytes()),
        status.clone(),
        Some(Arc::new(FixtureDecoder(calls.clone()))),
    )
    .await;
    assert_eq!(calls.load(Ordering::SeqCst), 20);
    let view = status
        .lock()
        .unwrap()
        .view(std::time::Duration::from_secs(5));
    assert_eq!(view.sequence, 20);
    assert_eq!(view.state, ExecutionState::Unverifiable);
}

#[tokio::test]
async fn cancelling_status_reader_invalidates_previous_idle() {
    use desktop_core::plugins::host::runtime::{
        consume_connector_status, ConnectorExecutionViewV1, ConnectorStatusDecoder, ExecutionState,
        StatusObservation,
    };
    use std::{sync::Mutex, time::Duration};
    use tokio::io::AsyncWriteExt;
    struct FixtureDecoder;
    impl ConnectorStatusDecoder for FixtureDecoder {
        fn decode(&self, _: &[u8]) -> Result<ConnectorExecutionViewV1, PluginError> {
            Ok(ConnectorExecutionViewV1 {
                generation: 1,
                sequence: 1,
                state: ExecutionState::Idle,
            })
        }
    }
    let (mut writer, reader) = tokio::io::duplex(64);
    let state = Arc::new(Mutex::new(StatusObservation::new(1)));
    let task = tokio::spawn(consume_connector_status(
        tokio::io::BufReader::new(reader),
        state.clone(),
        Some(Arc::new(FixtureDecoder)),
    ));
    writer.write_all(b"fixture-frame\n").await.unwrap();
    tokio::time::timeout(Duration::from_secs(1), async {
        loop {
            if state.lock().unwrap().view(Duration::from_secs(5)).state == ExecutionState::Idle {
                break;
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    task.abort();
    assert!(task.await.unwrap_err().is_cancelled());
    assert_eq!(
        state.lock().unwrap().view(Duration::from_secs(5)).state,
        ExecutionState::Unverifiable
    );
}
