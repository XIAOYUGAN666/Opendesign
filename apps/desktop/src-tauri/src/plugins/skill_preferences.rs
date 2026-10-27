//! Per-package desired skill choices. Package enablement is stored separately.

use std::collections::{BTreeMap, BTreeSet};

use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(transparent)]
pub struct SkillPreferences(BTreeMap<String, bool>);

impl SkillPreferences {
    pub fn is_empty(&self) -> bool {
        self.0.is_empty()
    }

    pub fn reconcile<'a>(&mut self, skill_ids: impl IntoIterator<Item = &'a str>) {
        let current: BTreeSet<_> = skill_ids.into_iter().collect();
        self.0.retain(|id, _| current.contains(id.as_str()));
        for id in current {
            self.0.entry(id.to_owned()).or_insert(true);
        }
    }

    pub fn contains(&self, skill_id: &str) -> bool {
        self.0.contains_key(skill_id)
    }

    pub fn ensure_verified(&mut self, skill_id: &str) {
        self.0.entry(skill_id.to_owned()).or_insert(true);
    }

    pub fn is_enabled(&self, skill_id: &str) -> bool {
        self.0.get(skill_id).copied().unwrap_or(false)
    }

    /// Only evaluates user preferences; trust and Agent synchronization remain separate gates.
    pub fn enabled_by_preferences(&self, skill_id: &str, package_enabled: bool) -> bool {
        package_enabled && self.is_enabled(skill_id)
    }

    pub fn set_enabled(&mut self, skill_id: &str, enabled: bool) -> bool {
        if let Some(value) = self.0.get_mut(skill_id) {
            *value = enabled;
            true
        } else {
            false
        }
    }
}
