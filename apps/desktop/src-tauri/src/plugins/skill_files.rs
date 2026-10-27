//! Bounded, validated skill package files.

use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::{fs, path::Path};

const MAX_FILES: usize = 256;
const MAX_TOTAL_BYTES: u64 = 8 * 1024 * 1024;
const MAX_SKILL_BYTES: u64 = 512 * 1024;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SkillFileError {
    InvalidResource,
    DigestMismatch,
    Io,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct SkillFileV1 {
    pub relative_path: String,
    pub sha256: String,
    pub size_bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct InspectedSkillV1 {
    pub id: String,
    pub name: String,
    pub description: String,
    pub digest: String,
    pub files: Vec<SkillFileV1>,
}

pub(crate) type SkillContents = Vec<(String, Vec<u8>)>;

fn hex(bytes: &[u8]) -> String {
    const DIGITS: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        out.push(DIGITS[(byte >> 4) as usize] as char);
        out.push(DIGITS[(byte & 15) as usize] as char);
    }
    out
}

fn digest(bytes: &[u8]) -> String {
    format!("sha256:{}", hex(&Sha256::digest(bytes)))
}

pub(crate) fn sha256_bytes(bytes: &[u8]) -> String {
    digest(bytes)
}

fn safe_component(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 64
        && value.as_bytes().first().is_some_and(u8::is_ascii_lowercase)
        && value
            .bytes()
            .all(|byte| byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-')
}

pub(crate) fn safe_relative_path(value: &str) -> bool {
    value.len() <= 255
        && value.split('/').count() <= 8
        && value.split('/').all(|segment| {
            !segment.is_empty()
                && segment != "."
                && segment != ".."
                && !segment.contains(['\\', ':', '\0'])
        })
}

pub(crate) fn files_in(root: &Path) -> Result<Vec<(String, Vec<u8>)>, SkillFileError> {
    let root_meta = fs::symlink_metadata(root).map_err(|_| SkillFileError::Io)?;
    if !root_meta.is_dir() || root_meta.file_type().is_symlink() {
        return Err(SkillFileError::InvalidResource);
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if root_meta.file_attributes() & 0x400 != 0 {
            return Err(SkillFileError::InvalidResource);
        }
    }
    let mut pending = vec![(root.to_path_buf(), String::new())];
    let mut files = Vec::new();
    let mut total = 0_u64;
    while let Some((dir, prefix)) = pending.pop() {
        for entry in fs::read_dir(&dir).map_err(|_| SkillFileError::Io)? {
            let entry = entry.map_err(|_| SkillFileError::Io)?;
            let name = entry
                .file_name()
                .into_string()
                .map_err(|_| SkillFileError::InvalidResource)?;
            let relative = if prefix.is_empty() {
                name
            } else {
                format!("{prefix}/{name}")
            };
            if !safe_relative_path(&relative) {
                return Err(SkillFileError::InvalidResource);
            }
            let kind = entry.file_type().map_err(|_| SkillFileError::Io)?;
            if kind.is_symlink() {
                return Err(SkillFileError::InvalidResource);
            }
            #[cfg(windows)]
            {
                use std::os::windows::fs::MetadataExt;
                let metadata =
                    fs::symlink_metadata(entry.path()).map_err(|_| SkillFileError::Io)?;
                if metadata.file_attributes() & 0x400 != 0 {
                    return Err(SkillFileError::InvalidResource);
                }
            }
            if kind.is_dir() {
                pending.push((entry.path(), relative));
            } else if kind.is_file() {
                let size = entry.metadata().map_err(|_| SkillFileError::Io)?.len();
                if size > MAX_TOTAL_BYTES || (relative == "SKILL.md" && size > MAX_SKILL_BYTES) {
                    return Err(SkillFileError::InvalidResource);
                }
                total = total
                    .checked_add(size)
                    .ok_or(SkillFileError::InvalidResource)?;
                if total > MAX_TOTAL_BYTES || files.len() >= MAX_FILES {
                    return Err(SkillFileError::InvalidResource);
                }
                let content = fs::read(entry.path()).map_err(|_| SkillFileError::Io)?;
                if content.len() as u64 != size {
                    return Err(SkillFileError::InvalidResource);
                }
                files.push((relative, content));
            } else {
                return Err(SkillFileError::InvalidResource);
            }
        }
    }
    files.sort_by(|a, b| a.0.cmp(&b.0));
    Ok(files)
}

pub(crate) fn frontmatter(files: &[(String, Vec<u8>)]) -> Result<(String, String), SkillFileError> {
    let content = files
        .iter()
        .find(|(path, _)| path == "SKILL.md")
        .ok_or(SkillFileError::InvalidResource)?;
    let text = std::str::from_utf8(&content.1).map_err(|_| SkillFileError::InvalidResource)?;
    let mut lines = text.lines();
    if lines.next() != Some("---") {
        return Err(SkillFileError::InvalidResource);
    }
    let mut name = None;
    let mut description = None;
    let mut continuation = false;
    let mut closed = false;
    for line in lines {
        if line == "---" {
            closed = true;
            break;
        }
        if let Some(value) = line.strip_prefix("name: ") {
            name = Some(value.trim().to_string());
            continuation = false;
        } else if let Some(value) = line.strip_prefix("description: ") {
            description = Some(if value == ">-" {
                String::new()
            } else {
                value.trim().to_string()
            });
            continuation = value == ">-";
        } else if continuation && line.starts_with("  ") {
            let desc = description
                .as_mut()
                .ok_or(SkillFileError::InvalidResource)?;
            if !desc.is_empty() {
                desc.push(' ');
            }
            desc.push_str(line.trim());
        }
    }
    let name = name.ok_or(SkillFileError::InvalidResource)?;
    let description = description.ok_or(SkillFileError::InvalidResource)?;
    if !closed || !safe_component(&name) || description.is_empty() || description.len() > 2048 {
        return Err(SkillFileError::InvalidResource);
    }
    Ok((name, description))
}

pub(crate) fn inspected_skill(
    root: &Path,
) -> Result<(InspectedSkillV1, SkillContents), SkillFileError> {
    let files = files_in(root)?;
    let (id, description) = frontmatter(&files)?;
    let display_name = files
        .iter()
        .find(|(path, _)| path == "SKILL.md")
        .and_then(|(_, bytes)| std::str::from_utf8(bytes).ok())
        .and_then(|text| {
            let mut delimiters = 0;
            text.lines().find_map(|line| {
                if line.trim() == "---" && delimiters < 2 {
                    delimiters += 1;
                    return None;
                }
                if delimiters != 2 {
                    return None;
                }
                line.strip_prefix("# ").map(str::trim).filter(|title| {
                    !title.is_empty() && title.len() <= 80 && !title.chars().any(char::is_control)
                })
            })
        })
        .unwrap_or(&id)
        .to_owned();
    let entries: Vec<_> = files
        .iter()
        .map(|(relative_path, bytes)| SkillFileV1 {
            relative_path: relative_path.clone(),
            sha256: digest(bytes),
            size_bytes: bytes.len() as u64,
        })
        .collect();
    let digest =
        digest(&serde_json::to_vec(&entries).map_err(|_| SkillFileError::InvalidResource)?);
    Ok((
        InspectedSkillV1 {
            id: id.clone(),
            name: display_name,
            description,
            digest,
            files: entries,
        },
        files,
    ))
}
