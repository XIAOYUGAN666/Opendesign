use std::path::{Path, PathBuf};

pub(super) fn backend_dir() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .and_then(Path::parent)
        .expect("the Desktop crate is under apps/desktop/src-tauri")
        .join("backend")
}
