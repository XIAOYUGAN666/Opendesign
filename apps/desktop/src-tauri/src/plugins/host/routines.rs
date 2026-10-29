//! Closed native routine table, selected by signed kind/version rather than package name.

use super::types::{NativeRoutineKindV1, NativeRoutineV1, PluginError};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum NativeRoutineAdapter {
    ManagedConnector,
    YakBridge,
}

pub fn resolve_routine(routine: &NativeRoutineV1) -> Result<NativeRoutineAdapter, PluginError> {
    if routine.version != 1 || !cfg!(windows) {
        return Err(PluginError::UnsupportedOperation);
    }
    Ok(match routine.kind {
        NativeRoutineKindV1::ManagedConnector => NativeRoutineAdapter::ManagedConnector,
        NativeRoutineKindV1::RhinoYakBridge => NativeRoutineAdapter::YakBridge,
    })
}
