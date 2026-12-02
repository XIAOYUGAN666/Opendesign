#[cfg(windows)]
mod launcher;

#[cfg(windows)]
pub(crate) use launcher::ExecutionRunner;

#[derive(Clone)]
pub(crate) struct RunnerConnection {
    pub endpoint: String,
    pub token: String,
}

impl std::fmt::Debug for RunnerConnection {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter
            .debug_struct("RunnerConnection")
            .finish_non_exhaustive()
    }
}
