//! Native folder import. The source folder is read once; all later preview and install operations
//! use only the validated private snapshot.

use std::{
    fs,
    io::Write,
    path::{Path, PathBuf},
};

use uuid::Uuid;

use super::catalog::{files_in, inspected_skill, BundledSkillV1, SkillCatalogError};

#[derive(Debug)]
pub struct PendingLocalSkill {
    pub token: String,
    pub skill: BundledSkillV1,
    pub root: PathBuf,
}

pub fn capture_local_import(
    source: &Path,
    staging: &Path,
) -> Result<PendingLocalSkill, SkillCatalogError> {
    // Validate before touching the managed root. The scan reads bounded bytes into memory,
    // so changing the user's source after this point cannot alter the pending digest.
    let (skill, contents) = inspected_skill(source)?;
    if contents.is_empty() || contents != files_in(source)? {
        return Err(SkillCatalogError::InvalidResource);
    }
    fs::create_dir_all(staging).map_err(|_| SkillCatalogError::Io)?;
    let token = Uuid::new_v4().to_string();
    let root = staging.join(&token);
    fs::create_dir(&root).map_err(|_| SkillCatalogError::Io)?;
    for (relative, bytes) in contents {
        let path = root.join(relative.replace('/', std::path::MAIN_SEPARATOR_STR));
        fs::create_dir_all(path.parent().ok_or(SkillCatalogError::InvalidResource)?)
            .map_err(|_| SkillCatalogError::Io)?;
        let mut file = fs::File::create(path).map_err(|_| SkillCatalogError::Io)?;
        file.write_all(&bytes).map_err(|_| SkillCatalogError::Io)?;
        file.sync_all().map_err(|_| SkillCatalogError::Io)?;
    }
    Ok(PendingLocalSkill { token, skill, root })
}
