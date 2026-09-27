//! Signed, deterministic, offline skill resources. This trust root is separate from Provider releases.

use std::{
    collections::BTreeSet,
    fs,
    path::{Path, PathBuf},
};

use ed25519_dalek::{Signature, Signer, SigningKey, VerifyingKey};
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};

const PUBLISHER_KEY_ID: &str = "skills-publisher-v1";
const PUBLISHER_PUBLIC_KEY_HEX: &str =
    "c9881dac0ce0d2d0eb6dd00a428659585ac6b689ae45b357e856c9644db53727";
const MAX_FILES: usize = 256;
const MAX_TOTAL_BYTES: u64 = 8 * 1024 * 1024;
const MAX_SKILL_BYTES: u64 = 512 * 1024;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SkillCatalogError {
    InvalidResource,
    UntrustedPublisher,
    DigestMismatch,
    SourceMismatch,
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
pub struct BundledSkillV1 {
    pub id: String,
    pub name: String,
    pub description: String,
    pub digest: String,
    pub files: Vec<SkillFileV1>,
}

pub(crate) type SkillContents = Vec<(String, Vec<u8>)>;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct CatalogManifestV1 {
    schema_version: u32,
    publisher_key_id: String,
    skills: Vec<BundledSkillV1>,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct SignedCatalogV1 {
    manifest: CatalogManifestV1,
    signature: String,
}

pub struct SkillCatalogTrust {
    publisher_key_id: String,
    public_key: [u8; 32],
}

impl SkillCatalogTrust {
    pub fn production() -> Self {
        Self {
            publisher_key_id: PUBLISHER_KEY_ID.into(),
            public_key: decode_hex::<32>(PUBLISHER_PUBLIC_KEY_HEX).expect("checked publisher key"),
        }
    }

    pub fn from_key(publisher_key_id: String, public_key: [u8; 32]) -> Self {
        Self {
            publisher_key_id,
            public_key,
        }
    }
}

fn decode_hex<const N: usize>(text: &str) -> Result<[u8; N], SkillCatalogError> {
    if text.len() != N * 2 || !text.as_bytes().iter().all(u8::is_ascii_hexdigit) {
        return Err(SkillCatalogError::InvalidResource);
    }
    let mut bytes = [0_u8; N];
    for (index, slot) in bytes.iter_mut().enumerate() {
        *slot = u8::from_str_radix(&text[index * 2..index * 2 + 2], 16)
            .map_err(|_| SkillCatalogError::InvalidResource)?;
    }
    Ok(bytes)
}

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

fn safe_relative_path(value: &str) -> bool {
    value.len() <= 255
        && value.split('/').count() <= 8
        && value.split('/').all(|segment| {
            !segment.is_empty()
                && segment != "."
                && segment != ".."
                && !segment.contains(['\\', ':', '\0'])
        })
}

pub(crate) fn files_in(root: &Path) -> Result<Vec<(String, Vec<u8>)>, SkillCatalogError> {
    let root_meta = fs::symlink_metadata(root).map_err(|_| SkillCatalogError::Io)?;
    if !root_meta.is_dir() || root_meta.file_type().is_symlink() {
        return Err(SkillCatalogError::InvalidResource);
    }
    #[cfg(windows)]
    {
        use std::os::windows::fs::MetadataExt;
        if root_meta.file_attributes() & 0x400 != 0 {
            return Err(SkillCatalogError::InvalidResource);
        }
    }
    let mut pending = vec![(root.to_path_buf(), String::new())];
    let mut files = Vec::new();
    let mut total = 0_u64;
    while let Some((dir, prefix)) = pending.pop() {
        for entry in fs::read_dir(&dir).map_err(|_| SkillCatalogError::Io)? {
            let entry = entry.map_err(|_| SkillCatalogError::Io)?;
            let name = entry
                .file_name()
                .into_string()
                .map_err(|_| SkillCatalogError::InvalidResource)?;
            let relative = if prefix.is_empty() {
                name
            } else {
                format!("{prefix}/{name}")
            };
            if !safe_relative_path(&relative) {
                return Err(SkillCatalogError::InvalidResource);
            }
            let kind = entry.file_type().map_err(|_| SkillCatalogError::Io)?;
            if kind.is_symlink() {
                return Err(SkillCatalogError::InvalidResource);
            }
            #[cfg(windows)]
            {
                use std::os::windows::fs::MetadataExt;
                let metadata =
                    fs::symlink_metadata(entry.path()).map_err(|_| SkillCatalogError::Io)?;
                if metadata.file_attributes() & 0x400 != 0 {
                    return Err(SkillCatalogError::InvalidResource);
                }
            }
            if kind.is_dir() {
                pending.push((entry.path(), relative));
            } else if kind.is_file() {
                let size = entry.metadata().map_err(|_| SkillCatalogError::Io)?.len();
                if size > MAX_TOTAL_BYTES || (relative == "SKILL.md" && size > MAX_SKILL_BYTES) {
                    return Err(SkillCatalogError::InvalidResource);
                }
                total = total
                    .checked_add(size)
                    .ok_or(SkillCatalogError::InvalidResource)?;
                if total > MAX_TOTAL_BYTES || files.len() >= MAX_FILES {
                    return Err(SkillCatalogError::InvalidResource);
                }
                let content = fs::read(entry.path()).map_err(|_| SkillCatalogError::Io)?;
                if content.len() as u64 != size {
                    return Err(SkillCatalogError::InvalidResource);
                }
                files.push((relative, content));
            } else {
                return Err(SkillCatalogError::InvalidResource);
            }
        }
    }
    files.sort_by(|a, b| a.0.cmp(&b.0));
    Ok(files)
}

pub(crate) fn frontmatter(
    files: &[(String, Vec<u8>)],
) -> Result<(String, String), SkillCatalogError> {
    let content = files
        .iter()
        .find(|(path, _)| path == "SKILL.md")
        .ok_or(SkillCatalogError::InvalidResource)?;
    let text = std::str::from_utf8(&content.1).map_err(|_| SkillCatalogError::InvalidResource)?;
    let mut lines = text.lines();
    if lines.next() != Some("---") {
        return Err(SkillCatalogError::InvalidResource);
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
                .ok_or(SkillCatalogError::InvalidResource)?;
            if !desc.is_empty() {
                desc.push(' ');
            }
            desc.push_str(line.trim());
        }
    }
    let name = name.ok_or(SkillCatalogError::InvalidResource)?;
    let description = description.ok_or(SkillCatalogError::InvalidResource)?;
    if !closed || !safe_component(&name) || description.is_empty() || description.len() > 2048 {
        return Err(SkillCatalogError::InvalidResource);
    }
    Ok((name, description))
}

pub(crate) fn inspected_skill(
    root: &Path,
) -> Result<(BundledSkillV1, SkillContents), SkillCatalogError> {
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
        digest(&serde_json::to_vec(&entries).map_err(|_| SkillCatalogError::InvalidResource)?);
    Ok((
        BundledSkillV1 {
            id: id.clone(),
            name: display_name,
            description,
            digest,
            files: entries,
        },
        files,
    ))
}

fn manifest_from_source(source: &Path) -> Result<CatalogManifestV1, SkillCatalogError> {
    let mut skills = Vec::new();
    let mut ids = BTreeSet::new();
    for entry in fs::read_dir(source).map_err(|_| SkillCatalogError::Io)? {
        let entry = entry.map_err(|_| SkillCatalogError::Io)?;
        if !entry
            .file_type()
            .map_err(|_| SkillCatalogError::Io)?
            .is_dir()
        {
            return Err(SkillCatalogError::InvalidResource);
        }
        let id = entry
            .file_name()
            .into_string()
            .map_err(|_| SkillCatalogError::InvalidResource)?;
        if !safe_component(&id) || !ids.insert(id.clone()) {
            return Err(SkillCatalogError::InvalidResource);
        }
        let (skill, _) = inspected_skill(&entry.path())?;
        if skill.id != id {
            return Err(SkillCatalogError::InvalidResource);
        }
        skills.push(skill);
    }
    skills.sort_by(|a, b| a.id.cmp(&b.id));
    if skills.is_empty() {
        return Err(SkillCatalogError::InvalidResource);
    }
    Ok(CatalogManifestV1 {
        schema_version: 1,
        publisher_key_id: PUBLISHER_KEY_ID.into(),
        skills,
    })
}

pub fn generate_catalog(
    source: &Path,
    resources: &Path,
    signing_key: &[u8; 32],
) -> Result<Vec<u8>, SkillCatalogError> {
    let manifest = manifest_from_source(source)?;
    let signing = SigningKey::from_bytes(signing_key);
    if signing.verifying_key().to_bytes() != SkillCatalogTrust::production().public_key {
        return Err(SkillCatalogError::UntrustedPublisher);
    }
    let manifest_bytes =
        serde_json::to_vec(&manifest).map_err(|_| SkillCatalogError::InvalidResource)?;
    let signature = hex(&signing.sign(&manifest_bytes).to_bytes());
    for skill in &manifest.skills {
        for file in &skill.files {
            let source_file = source.join(&skill.id).join(
                file.relative_path
                    .replace('/', std::path::MAIN_SEPARATOR_STR),
            );
            let dest = resources.join(&skill.id).join(
                file.relative_path
                    .replace('/', std::path::MAIN_SEPARATOR_STR),
            );
            fs::create_dir_all(dest.parent().ok_or(SkillCatalogError::InvalidResource)?)
                .map_err(|_| SkillCatalogError::Io)?;
            fs::copy(source_file, dest).map_err(|_| SkillCatalogError::Io)?;
        }
    }
    fs::create_dir_all(resources).map_err(|_| SkillCatalogError::Io)?;
    let signed = SignedCatalogV1 {
        manifest,
        signature,
    };
    let bytes = serde_json::to_vec(&signed).map_err(|_| SkillCatalogError::InvalidResource)?;
    fs::write(resources.join("catalog.v1.json"), &bytes).map_err(|_| SkillCatalogError::Io)?;
    Ok(bytes)
}

pub fn verify_catalog(
    resources: &Path,
    trust: &SkillCatalogTrust,
) -> Result<Vec<BundledSkillV1>, SkillCatalogError> {
    let bytes = fs::read(resources.join("catalog.v1.json")).map_err(|_| SkillCatalogError::Io)?;
    if bytes.len() as u64 > MAX_TOTAL_BYTES {
        return Err(SkillCatalogError::InvalidResource);
    }
    let signed: SignedCatalogV1 =
        serde_json::from_slice(&bytes).map_err(|_| SkillCatalogError::InvalidResource)?;
    if signed.manifest.schema_version != 1
        || signed.manifest.publisher_key_id != trust.publisher_key_id
    {
        return Err(SkillCatalogError::UntrustedPublisher);
    }
    let manifest_bytes =
        serde_json::to_vec(&signed.manifest).map_err(|_| SkillCatalogError::InvalidResource)?;
    let key = VerifyingKey::from_bytes(&trust.public_key)
        .map_err(|_| SkillCatalogError::UntrustedPublisher)?;
    let signature = Signature::from_bytes(&decode_hex::<64>(&signed.signature)?);
    key.verify_strict(&manifest_bytes, &signature)
        .map_err(|_| SkillCatalogError::UntrustedPublisher)?;
    let mut ids = BTreeSet::new();
    for skill in &signed.manifest.skills {
        if !safe_component(&skill.id) || !ids.insert(&skill.id) {
            return Err(SkillCatalogError::InvalidResource);
        }
        let (inspected, entries) = inspected_skill(&resources.join(&skill.id))?;
        if skill != &inspected || entries.len() != skill.files.len() {
            return Err(SkillCatalogError::DigestMismatch);
        }
        for ((path, content), file) in entries.iter().zip(&skill.files) {
            if path != &file.relative_path
                || file.size_bytes != content.len() as u64
                || file.sha256 != digest(content)
            {
                return Err(SkillCatalogError::DigestMismatch);
            }
        }
        let file_bytes =
            serde_json::to_vec(&skill.files).map_err(|_| SkillCatalogError::InvalidResource)?;
        if skill.digest != digest(&file_bytes) {
            return Err(SkillCatalogError::DigestMismatch);
        }
    }
    let mut resource_ids = BTreeSet::new();
    for entry in fs::read_dir(resources).map_err(|_| SkillCatalogError::Io)? {
        let entry = entry.map_err(|_| SkillCatalogError::Io)?;
        let name = entry
            .file_name()
            .into_string()
            .map_err(|_| SkillCatalogError::InvalidResource)?;
        if name == "catalog.v1.json" {
            continue;
        }
        if !entry
            .file_type()
            .map_err(|_| SkillCatalogError::Io)?
            .is_dir()
        {
            return Err(SkillCatalogError::InvalidResource);
        }
        resource_ids.insert(name);
    }
    if resource_ids != ids.into_iter().cloned().collect() {
        return Err(SkillCatalogError::InvalidResource);
    }
    Ok(signed.manifest.skills)
}

pub fn build_signed_catalog(
    source: &Path,
    resources: &Path,
    trust: &SkillCatalogTrust,
) -> Result<Vec<u8>, SkillCatalogError> {
    let expected = manifest_from_source(source)?;
    let actual = verify_catalog(resources, trust)?;
    if expected.skills != actual {
        return Err(SkillCatalogError::SourceMismatch);
    }
    fs::read(resources.join("catalog.v1.json")).map_err(|_| SkillCatalogError::Io)
}

pub fn default_roots() -> (PathBuf, PathBuf) {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    (
        root.join("../../backend/agent-server/skills"),
        root.join("resources/skills"),
    )
}
