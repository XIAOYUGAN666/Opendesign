use anyhow::{anyhow, Result};
use serde::Serialize;

use crate::domain::mcp_server::McpVisibleToolsSnapshot;

use super::health_check::{parse_http_endpoint, send_http_json, HttpEndpoint};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct VisibilityRequestBody<'a> {
    tool_name: &'a str,
    enabled: bool,
}

pub fn visibility_control_path(_mcp_endpoint: &str) -> &'static str {
    "/opendesign/visibility/tools"
}

pub fn visibility_request_body(tool_name: &str, enabled: bool) -> String {
    serde_json::to_string(&VisibilityRequestBody { tool_name, enabled })
        .expect("visibility request body must serialize")
}

pub async fn list_visible_mcp_tools(endpoint: &str) -> Result<McpVisibleToolsSnapshot> {
    let endpoint = visibility_endpoint(endpoint)?;
    let response =
        tokio::task::spawn_blocking(move || send_http_json(&endpoint, "GET", None, None))
            .await??;
    if !(200..300).contains(&response.status_code) {
        return Err(anyhow!(
            "FastMCP visibility route returned HTTP {}",
            response.status_code
        ));
    }
    Ok(serde_json::from_str(&response.body)?)
}

pub async fn set_mcp_tool_visibility(
    endpoint: &str,
    tool_name: &str,
    enabled: bool,
) -> Result<McpVisibleToolsSnapshot> {
    let endpoint = visibility_endpoint(endpoint)?;
    let body = visibility_request_body(tool_name, enabled);
    let response = tokio::task::spawn_blocking(move || {
        send_http_json(&endpoint, "POST", Some(&body), None)
    })
    .await??;
    if !(200..300).contains(&response.status_code) {
        return Err(anyhow!(
            "FastMCP visibility route returned HTTP {}",
            response.status_code
        ));
    }
    let value: serde_json::Value = serde_json::from_str(&response.body)?;
    if value.get("ok").and_then(serde_json::Value::as_bool) == Some(false) {
        let error = value
            .get("error")
            .and_then(serde_json::Value::as_str)
            .unwrap_or("FastMCP visibility update failed");
        return Err(anyhow!(error.to_string()));
    }
    let snapshot = value.get("snapshot").cloned().unwrap_or(value);
    Ok(serde_json::from_value(snapshot)?)
}

fn visibility_endpoint(mcp_endpoint: &str) -> Result<HttpEndpoint> {
    let mut endpoint = parse_http_endpoint(mcp_endpoint)?;
    endpoint.path = visibility_control_path(mcp_endpoint).to_string();
    Ok(endpoint)
}
