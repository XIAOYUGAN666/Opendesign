use std::fs;
use std::io::{self, BufRead, Read, Write};
use std::path::{Component, Path, PathBuf};

use anyhow::{Context, Result, ensure};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

pub const HELPER_ARG: &str = "--file-helper";
const EVIDENCE_LIMIT: usize = 256 * 1024;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct MutationResult<'a> {
    occurrences: Option<usize>,
    before_text: Option<&'a str>,
    after_text: Option<&'a str>,
}

impl<'a> MutationResult<'a> {
    fn new(before: Option<&'a str>, after: &'a str, occurrences: Option<usize>) -> Self {
        let fits =
            before.is_none_or(|text| text.len() <= EVIDENCE_LIMIT) && after.len() <= EVIDENCE_LIMIT;
        Self {
            occurrences,
            before_text: before.filter(|_| fits),
            after_text: fits.then_some(after),
        }
    }
}

#[derive(Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "camelCase", deny_unknown_fields)]
pub enum FileOperation {
    List {
        path: PathBuf,
    },
    Read {
        path: PathBuf,
    },
    Write {
        path: PathBuf,
        content: String,
        expected_digest: Option<String>,
    },
    Edit {
        path: PathBuf,
        old_string: String,
        new_string: String,
        replace_all: bool,
    },
    Glob {
        path: PathBuf,
        pattern: String,
    },
    Grep {
        path: PathBuf,
        pattern: String,
        glob: Option<String>,
        max_count: Option<usize>,
    },
}

/// Resolve existing links before comparing paths. For a new file, resolve the
/// nearest existing parent and append the still-missing descendants.
pub fn resolve_path(root: &Path, path: &str) -> io::Result<PathBuf> {
    let parsed = Path::new(path);
    let candidate = if parsed.is_absolute() {
        parsed.to_path_buf()
    } else if matches!(parsed.components().next(), Some(Component::Prefix(_))) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "drive-relative path",
        ));
    } else {
        root.join(path.trim_start_matches(['/', '\\']))
    };
    let mut missing = Vec::new();
    let mut existing = candidate.as_path();
    let mut resolved = loop {
        match dunce::canonicalize(existing) {
            Ok(path) => break path,
            Err(error) if error.kind() == io::ErrorKind::NotFound => {
                if fs::symlink_metadata(existing).is_ok() {
                    return Err(error);
                }
                let Some(name) = existing.file_name() else {
                    return Err(error);
                };
                missing.push(name);
                existing = existing.parent().ok_or(error)?;
            }
            Err(error) => return Err(error),
        }
    };
    resolved.extend(missing.into_iter().rev());
    Ok(resolved)
}

pub fn run_helper(input: impl Read, mut output: impl Write) -> Result<()> {
    let operation: FileOperation =
        serde_json::from_reader(input).context("invalid file operation")?;
    match operation {
        FileOperation::List { path } => {
            let mut names = fs::read_dir(path)?
                .map(|item| {
                    let entry = item?;
                    let mut name = entry.file_name().to_string_lossy().into_owned();
                    if entry.file_type()?.is_dir() {
                        name.push('/');
                    }
                    Ok(name)
                })
                .collect::<io::Result<Vec<_>>>()?;
            names.sort_unstable();
            serde_json::to_writer(output, &names)?;
        }
        FileOperation::Read { path } => {
            io::copy(&mut fs::File::open(path)?, &mut output)?;
        }
        FileOperation::Edit {
            path,
            old_string,
            new_string,
            replace_all,
        } => {
            ensure!(!old_string.is_empty(), "text to replace cannot be empty");
            let before = fs::read_to_string(&path)?;
            let old_lf = old_string.replace("\r\n", "\n");
            let new_lf = new_string.replace("\r\n", "\n");
            let candidates = [
                (old_string, new_string),
                (old_lf.replace('\n', "\r\n"), new_lf.replace('\n', "\r\n")),
                (old_lf, new_lf),
            ];
            let (old_text, new_text, count) = candidates
                .iter()
                .find_map(|(old, new)| {
                    let found = before.matches(old).count();
                    (found > 0).then_some((old, new, found))
                })
                .context("the requested text could not be located")?;
            ensure!(
                count == 1 || replace_all && count > 0,
                "the requested text could not be uniquely located"
            );
            let after = before.replace(old_text, new_text);
            write_replacement(&path, after.as_bytes())?;
            serde_json::to_writer(
                output,
                &MutationResult::new(Some(&before), &after, Some(count)),
            )?;
        }
        FileOperation::Write {
            path,
            content,
            expected_digest,
        } => {
            let parent = path.parent().context("file has no parent directory")?;
            let before = if let Some(expected) = expected_digest {
                let current = fs::read(&path)?;
                ensure!(
                    hex::encode(Sha256::digest(&current)) == expected,
                    "file changed before it could be saved"
                );
                write_replacement(&path, content.as_bytes())?;
                Some(current)
            } else {
                fs::create_dir_all(parent)?;
                fs::OpenOptions::new()
                    .write(true)
                    .create_new(true)
                    .open(&path)?
                    .write_all(content.as_bytes())?;
                None
            };
            let evidence = match before.as_deref().map(std::str::from_utf8).transpose() {
                Ok(before) => MutationResult::new(before, &content, None),
                Err(_) => MutationResult {
                    occurrences: None,
                    before_text: None,
                    after_text: None,
                },
            };
            serde_json::to_writer(output, &evidence)?;
        }
        FileOperation::Glob { path, pattern } => {
            let filter = glob::Pattern::new(&pattern)?;
            let matches = files_under(&path)
                .filter(|file| matching_file(&path, file, &filter))
                .map(|file| relative_name(&path, &file))
                .collect::<Result<Vec<_>>>()?;
            serde_json::to_writer(output, &matches)?;
        }
        FileOperation::Grep {
            path,
            pattern,
            glob,
            max_count,
        } => {
            let filter = glob.map(|value| glob::Pattern::new(&value)).transpose()?;
            serde_json::to_writer(output, &grep(&path, &pattern, filter.as_ref(), max_count)?)?;
        }
    }
    Ok(())
}

fn files_under(path: &Path) -> impl Iterator<Item = PathBuf> + '_ {
    walkdir::WalkDir::new(path)
        .follow_links(false)
        .into_iter()
        .filter_map(Result::ok)
        .filter(|entry| entry.file_type().is_file())
        .map(walkdir::DirEntry::into_path)
}

fn relative_name(root: &Path, path: &Path) -> Result<String> {
    let name = path.strip_prefix(root)?;
    let name = if name.as_os_str().is_empty() {
        path.file_name()
            .context("missing filename")?
            .to_string_lossy()
    } else {
        name.to_string_lossy()
    };
    Ok(name.replace('\\', "/"))
}

fn matching_file(root: &Path, file: &Path, pattern: &glob::Pattern) -> bool {
    let Ok(name) = relative_name(root, file) else {
        return false;
    };
    let candidate = if pattern.as_str().contains('/') {
        name.as_str()
    } else {
        name.rsplit('/').next().unwrap_or(&name)
    };
    pattern.matches_with(
        candidate,
        glob::MatchOptions {
            case_sensitive: false,
            require_literal_separator: true,
            require_literal_leading_dot: true,
        },
    )
}

#[derive(Serialize)]
struct GrepMatch {
    path: String,
    line: usize,
    text: String,
}

#[derive(Serialize)]
struct GrepOutput {
    matches: Vec<GrepMatch>,
    truncated: bool,
}

fn grep(
    root: &Path,
    pattern: &str,
    filter: Option<&glob::Pattern>,
    max_count: Option<usize>,
) -> Result<GrepOutput> {
    let mut report = GrepOutput {
        matches: Vec::new(),
        truncated: false,
    };
    for file in files_under(root) {
        if filter.is_some_and(|filter| !matching_file(root, &file, filter)) {
            continue;
        }
        let Ok(file_handle) = fs::File::open(&file) else {
            continue;
        };
        for (line, value) in io::BufReader::new(file_handle).lines().enumerate() {
            let Ok(value) = value else { break };
            if value.contains(pattern) && !value.contains('\0') {
                if max_count.is_some_and(|limit| report.matches.len() >= limit) {
                    report.truncated = true;
                    return Ok(report);
                }
                report.matches.push(GrepMatch {
                    path: relative_name(root, &file)?,
                    line: line + 1,
                    text: value,
                });
            }
        }
    }
    Ok(report)
}

fn write_replacement(path: &Path, content: &[u8]) -> io::Result<()> {
    let buffer = path.with_file_name(format!(".edit-{}", uuid::Uuid::new_v4()));
    let result = (|| {
        let mut file = fs::OpenOptions::new()
            .create_new(true)
            .write(true)
            .open(&buffer)?;
        file.write_all(content)?;
        file.sync_data()?;
        drop(file);
        fs::rename(&buffer, path)
    })();
    if result.is_err() {
        let _ = fs::remove_file(buffer);
    }
    result
}
