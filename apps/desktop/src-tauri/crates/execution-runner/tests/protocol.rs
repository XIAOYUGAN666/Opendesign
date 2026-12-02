use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Barrier};

use execution_runner::protocol::{ExecutionId, ExecutionState};
use execution_runner::receipts::Receipts;

fn id() -> ExecutionId {
    "c".repeat(64).parse().unwrap()
}

#[test]
fn same_execution_id_is_dispatched_once() {
    let directory = tempfile::tempdir().unwrap();
    let receipts = Arc::new(Receipts::open(directory.path()).unwrap());
    let ready = Arc::new(Barrier::new(2));
    let effects = AtomicUsize::new(0);
    std::thread::scope(|scope| {
        for _ in 0..2 {
            let receipts = Arc::clone(&receipts);
            let ready = Arc::clone(&ready);
            let effects = &effects;
            scope.spawn(move || {
                ready.wait();
                if receipts.claim(&id(), "operation-1").unwrap() {
                    effects.fetch_add(1, Ordering::SeqCst);
                    receipts
                        .finish(&id(), ExecutionState::Succeeded, None)
                        .unwrap();
                }
            });
        }
    });
    assert_eq!(effects.load(Ordering::SeqCst), 1);
    assert_eq!(
        receipts.get(&id()).unwrap().unwrap().state,
        ExecutionState::Succeeded
    );
    assert!(receipts.claim(&id(), "changed-operation").is_err());
}

#[test]
fn lost_result_is_unknown_after_restart() {
    let directory = tempfile::tempdir().unwrap();
    let receipts = Receipts::open(directory.path()).unwrap();
    assert!(receipts.claim(&id(), "operation-1").unwrap());
    assert!(Receipts::open(directory.path()).is_err());
    drop(receipts);

    let receipts = Receipts::open(directory.path()).unwrap();
    let update = receipts.get(&id()).unwrap().unwrap();
    assert_eq!(update.state, ExecutionState::Unknown);
    assert!(!receipts.claim(&id(), "operation-1").unwrap());
    assert!(
        receipts
            .finish(&id(), ExecutionState::Succeeded, None)
            .is_err()
    );
}
