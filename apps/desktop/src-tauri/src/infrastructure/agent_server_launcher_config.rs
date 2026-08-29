use std::{collections::HashMap, path::Path};

use crate::domain::agent_server::{
    invalid_launcher_config, AgentServerLauncherConfig, AgentServerPublicError,
};

const HOST_KEY: &str = "OPENDESIGN_AGENT_SERVER_HOST";
const PORT_KEY: &str = "OPENDESIGN_AGENT_SERVER_PORT";
const ASSISTANT_ID_KEY: &str = "OPENDESIGN_AGENT_SERVER_ASSISTANT_ID";
const READINESS_TIMEOUT_KEY: &str = "OPENDESIGN_AGENT_SERVER_READINESS_TIMEOUT_MS";

pub fn load_agent_server_launcher_config(
) -> Result<AgentServerLauncherConfig, AgentServerPublicError> {
    load_agent_server_launcher_config_from_path(Path::new(env!("CARGO_MANIFEST_DIR")).join(".env"))
}

fn load_agent_server_launcher_config_from_path(
    path: impl AsRef<Path>,
) -> Result<AgentServerLauncherConfig, AgentServerPublicError> {
    let values = dotenvy::from_path_iter(path)
        .map_err(|_| invalid_launcher_config())?
        .collect::<Result<HashMap<_, _>, _>>()
        .map_err(|_| invalid_launcher_config())?;

    AgentServerLauncherConfig::try_from_values(
        required_value(&values, HOST_KEY)?,
        required_value(&values, PORT_KEY)?,
        required_value(&values, ASSISTANT_ID_KEY)?,
        required_value(&values, READINESS_TIMEOUT_KEY)?,
    )
}

fn required_value<'a>(
    values: &'a HashMap<String, String>,
    key: &str,
) -> Result<&'a str, AgentServerPublicError> {
    values
        .get(key)
        .map(String::as_str)
        .ok_or_else(invalid_launcher_config)
}

#[cfg(test)]
mod tests {
    use super::load_agent_server_launcher_config_from_path;
    use crate::domain::agent_server::AgentServerErrorCategory;

    #[test]
    fn loads_only_the_supported_launcher_values_from_a_dotenv_file() {
        let directory = tempfile::tempdir().expect("temp directory");
        let path = directory.path().join(".env");
        std::fs::write(
            &path,
            concat!(
                "OPENDESIGN_AGENT_SERVER_HOST=localhost\n",
                "OPENDESIGN_AGENT_SERVER_PORT=2025\n",
                "OPENDESIGN_AGENT_SERVER_ASSISTANT_ID=agent_test\n",
                "OPENDESIGN_AGENT_SERVER_READINESS_TIMEOUT_MS=45000\n",
                "UNRELATED_SECRET=must-not-be-returned\n",
            ),
        )
        .expect("write dotenv fixture");

        let config = load_agent_server_launcher_config_from_path(&path).expect("load valid config");

        assert_eq!(
            config.connection().agent_server_url,
            "http://localhost:2025"
        );
        assert_eq!(config.connection().assistant_id, "agent_test");
        assert_eq!(config.readiness_timeout_ms(), 45_000);
        assert!(!format!("{config:?}").contains("must-not-be-returned"));
    }

    #[test]
    fn maps_missing_or_invalid_dotenv_values_to_a_safe_category() {
        let directory = tempfile::tempdir().expect("temp directory");
        let missing_path = directory.path().join("missing.env");

        assert_invalid(load_agent_server_launcher_config_from_path(&missing_path));

        let incomplete_path = directory.path().join("incomplete.env");
        std::fs::write(&incomplete_path, "OPENDESIGN_AGENT_SERVER_HOST=127.0.0.1\n")
            .expect("write incomplete dotenv fixture");
        assert_invalid(load_agent_server_launcher_config_from_path(
            &incomplete_path,
        ));
    }

    fn assert_invalid(
        result: Result<
            crate::domain::agent_server::AgentServerLauncherConfig,
            crate::domain::agent_server::AgentServerPublicError,
        >,
    ) {
        let error = result.expect_err("launcher values should be rejected");
        assert_eq!(
            error.category,
            AgentServerErrorCategory::InvalidLauncherConfig
        );
        assert!(!error.retryable);
    }
}
