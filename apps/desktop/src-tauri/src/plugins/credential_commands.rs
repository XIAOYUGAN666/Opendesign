use super::credentials::{delete_slot, write_slot};
use zeroize::Zeroizing;

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ValidatedSlot {
    source: String,
    package_id: String,
    slot_id: String,
}

#[tauri::command]
pub(crate) async fn write_plugin_credential(
    state: tauri::State<'_, crate::backend::agent::AgentServerLifecycleState>,
    package_id: String,
    slot_id: String,
    value: Option<String>,
) -> Result<(), &'static str> {
    let valid_id = |id: &str| {
        !id.is_empty()
            && id.len() <= 128
            && id.as_bytes()[0].is_ascii_alphanumeric()
            && id.bytes().all(|byte| {
                byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'-' || byte == b'.'
            })
    };
    let value = value.map(|secret| Zeroizing::new(secret.into_bytes()));
    if !valid_id(&package_id)
        || !valid_id(&slot_id)
        || value.as_ref().is_some_and(|secret| {
            secret.is_empty()
                || secret.len() > 4096
                || secret.iter().any(|byte| byte.is_ascii_control())
        })
    {
        return Err("invalidCredentialInput");
    }
    let connection = state
        .control_connection()
        .await
        .map_err(|_| "agentUnavailable")?;
    let client = reqwest::Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .timeout(std::time::Duration::from_secs(5))
        .build()
        .map_err(|_| "agentUnavailable")?;
    let url = format!(
        "{}/plugin-runtime/packages/{}/credential-slots/{}/validate",
        connection.agent_server_url(),
        package_id,
        slot_id
    );
    let slot: ValidatedSlot = client
        .post(&url)
        .bearer_auth(connection.control_token().secret())
        .send()
        .await
        .map_err(|_| "agentUnavailable")?
        .error_for_status()
        .map_err(|_| "invalidCredentialSlot")?
        .json()
        .await
        .map_err(|_| "invalidCredentialSlot")?;
    if slot.package_id != package_id || slot.slot_id != slot_id {
        return Err("invalidCredentialSlot");
    }
    tauri::async_runtime::spawn_blocking(move || match value {
        Some(secret) => write_slot(&slot.source, &slot.package_id, &slot.slot_id, secret),
        None => delete_slot(&slot.source, &slot.package_id, &slot.slot_id),
    })
    .await
    .map_err(|_| "credentialStoreUnavailable")?
    .map_err(|_| "credentialStoreUnavailable")?;
    client
        .put(url)
        .bearer_auth(connection.control_token().secret())
        .send()
        .await
        .map_err(|_| "credentialRefreshFailed")?
        .error_for_status()
        .map_err(|_| "credentialRefreshFailed")?;
    Ok(())
}
