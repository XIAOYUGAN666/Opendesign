use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Eq, Hash, PartialEq, Serialize, Deserialize)]
#[serde(try_from = "PathBuf")]
pub struct AbsolutePathBuf(PathBuf);

impl AbsolutePathBuf {
    pub fn as_path(&self) -> &Path {
        &self.0
    }

    pub fn to_string_lossy(&self) -> std::borrow::Cow<'_, str> {
        self.0.to_string_lossy()
    }
}

impl TryFrom<PathBuf> for AbsolutePathBuf {
    type Error = &'static str;

    fn try_from(path: PathBuf) -> Result<Self, Self::Error> {
        if path.is_absolute() {
            Ok(Self(path))
        } else {
            Err("expected an absolute executable path")
        }
    }
}

impl TryFrom<&str> for AbsolutePathBuf {
    type Error = &'static str;

    fn try_from(path: &str) -> Result<Self, Self::Error> {
        PathBuf::from(path).try_into()
    }
}

impl TryFrom<String> for AbsolutePathBuf {
    type Error = &'static str;

    fn try_from(path: String) -> Result<Self, Self::Error> {
        PathBuf::from(path).try_into()
    }
}
