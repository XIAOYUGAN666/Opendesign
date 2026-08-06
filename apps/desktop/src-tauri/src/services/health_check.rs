use std::{
    collections::HashMap,
    io::{Read, Write},
    net::{SocketAddr, TcpStream},
    time::Duration,
};

use anyhow::{anyhow, Result};
use serde_json::Value;

use tokio::{net::TcpStream as TokioTcpStream, time::Instant};

pub async fn wait_for_tcp_port(port: u16, timeout: Duration) -> bool {
    let deadline = Instant::now() + timeout;
    loop {
        if TokioTcpStream::connect(("127.0.0.1", port)).await.is_ok() {
            return true;
        }
        if Instant::now() >= deadline {
            return false;
        }
        tokio::time::sleep(Duration::from_millis(50)).await;
    }
}

pub async fn wait_for_http_endpoint(endpoint: &str) -> bool {
    let port = endpoint
        .split(':')
        .nth(2)
        .and_then(|value| value.split('/').next())
        .and_then(|value| value.parse::<u16>().ok());
    match port {
        Some(port) => wait_for_tcp_port(port, Duration::from_secs(10)).await,
        None => false,
    }
}

#[derive(Debug, Clone)]
pub struct HttpEndpoint {
    pub host: String,
    pub port: u16,
    pub path: String,
}

#[derive(Debug)]
pub struct HttpResponse {
    pub status_code: u16,
    pub headers: HashMap<String, String>,
    pub body: String,
}

pub async fn wait_for_mcp_tools_endpoint(endpoint: &str, timeout: Duration) -> bool {
    let endpoint = match parse_http_endpoint(endpoint) {
        Ok(endpoint) => endpoint,
        Err(_) => return false,
    };
    let deadline = Instant::now() + timeout;
    loop {
        let endpoint = endpoint.clone();
        let probe =
            tokio::task::spawn_blocking(move || mcp_tools_endpoint_healthy_blocking(&endpoint))
                .await;
        if matches!(probe, Ok(Ok(()))) {
            return true;
        }
        if Instant::now() >= deadline {
            return false;
        }
        tokio::time::sleep(Duration::from_millis(100)).await;
    }
}

fn mcp_tools_endpoint_healthy_blocking(endpoint: &HttpEndpoint) -> Result<()> {
    let initialize = serde_json::json!({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {
                "name": "opendesign-desktop-host",
                "version": env!("CARGO_PKG_VERSION"),
            },
        },
    })
    .to_string();
    let response = send_http_json(endpoint, "POST", Some(&initialize), None)?;
    ensure_success(&response)?;
    let initialized = parse_json_rpc_response(&response)?;
    if initialized.get("error").is_some() || initialized.get("result").is_none() {
        return Err(anyhow!("MCP initialize failed"));
    }

    let session_id = response.headers.get("mcp-session-id").cloned();
    let notification = serde_json::json!({
        "jsonrpc": "2.0",
        "method": "notifications/initialized",
    })
    .to_string();
    let notification_response =
        send_http_json(endpoint, "POST", Some(&notification), session_id.as_deref())?;
    if !(notification_response.status_code == 202
        || (200..300).contains(&notification_response.status_code))
    {
        return Err(anyhow!("MCP initialized notification failed"));
    }

    let tools_list = serde_json::json!({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list",
        "params": {},
    })
    .to_string();
    let response = send_http_json(endpoint, "POST", Some(&tools_list), session_id.as_deref())?;
    ensure_success(&response)?;
    let tools = parse_json_rpc_response(&response)?;
    tools
        .pointer("/result/tools")
        .and_then(Value::as_array)
        .ok_or_else(|| anyhow!("MCP tools/list did not return a tools array"))?;

    if session_id.is_some() {
        let _ = send_http_json(endpoint, "DELETE", None, session_id.as_deref());
    }
    Ok(())
}

pub fn send_http_json(
    endpoint: &HttpEndpoint,
    method: &str,
    body: Option<&str>,
    session_id: Option<&str>,
) -> Result<HttpResponse> {
    send_http_json_with_headers(endpoint, method, body, session_id, &[])
}

pub fn send_http_json_with_headers(
    endpoint: &HttpEndpoint,
    method: &str,
    body: Option<&str>,
    session_id: Option<&str>,
    additional_headers: &[(&str, &str)],
) -> Result<HttpResponse> {
    if additional_headers.iter().any(|(name, value)| {
        name.contains('\r')
            || name.contains('\n')
            || value.contains('\r')
            || value.contains('\n')
    }) {
        return Err(anyhow!("invalid local HTTP header"));
    }
    let addr: SocketAddr = format!("{}:{}", endpoint.host, endpoint.port).parse()?;
    let timeout = Duration::from_secs(2);
    let mut stream = TcpStream::connect_timeout(&addr, timeout)?;
    stream.set_read_timeout(Some(timeout))?;
    stream.set_write_timeout(Some(timeout))?;

    let body = body.unwrap_or("");
    let session_header = session_id
        .map(|session_id| format!("Mcp-Session-Id: {session_id}\r\n"))
        .unwrap_or_default();
    let extra_headers = additional_headers
        .iter()
        .map(|(name, value)| format!("{name}: {value}\r\n"))
        .collect::<String>();
    let request = format!(
        "{method} {} HTTP/1.1\r\nHost: {}:{}\r\nContent-Type: application/json\r\nAccept: application/json, text/event-stream\r\nMCP-Protocol-Version: 2025-03-26\r\n{session_header}{extra_headers}Content-Length: {}\r\nConnection: close\r\n\r\n{body}",
        endpoint.path,
        endpoint.host,
        endpoint.port,
        body.as_bytes().len(),
    );
    stream.write_all(request.as_bytes())?;

    let mut raw = Vec::new();
    stream.read_to_end(&mut raw)?;
    parse_http_response(&raw)
}

fn parse_http_response(raw: &[u8]) -> Result<HttpResponse> {
    let raw = String::from_utf8_lossy(raw);
    let (headers, body) = raw
        .split_once("\r\n\r\n")
        .ok_or_else(|| anyhow!("Invalid HTTP response"))?;
    let mut lines = headers.lines();
    let status_line = lines
        .next()
        .ok_or_else(|| anyhow!("Missing HTTP status line"))?;
    let status_code = status_line
        .split_whitespace()
        .nth(1)
        .ok_or_else(|| anyhow!("Missing HTTP status code"))?
        .parse::<u16>()?;
    let mut parsed_headers = HashMap::new();
    for line in lines {
        if let Some((name, value)) = line.split_once(':') {
            parsed_headers.insert(name.trim().to_ascii_lowercase(), value.trim().to_string());
        }
    }
    let body = if parsed_headers
        .get("transfer-encoding")
        .is_some_and(|value| value.to_ascii_lowercase().contains("chunked"))
    {
        decode_chunked_body(body)
    } else {
        body.to_string()
    };
    Ok(HttpResponse {
        status_code,
        headers: parsed_headers,
        body,
    })
}

fn decode_chunked_body(body: &str) -> String {
    let mut rest = body;
    let mut decoded = String::new();
    while let Some((size_hex, after_size)) = rest.split_once("\r\n") {
        let size = match usize::from_str_radix(size_hex.trim(), 16) {
            Ok(size) => size,
            Err(_) => return body.to_string(),
        };
        if size == 0 {
            return decoded;
        }
        if after_size.len() < size + 2 {
            return body.to_string();
        }
        decoded.push_str(&after_size[..size]);
        rest = &after_size[size + 2..];
    }
    body.to_string()
}

fn ensure_success(response: &HttpResponse) -> Result<()> {
    if (200..300).contains(&response.status_code) {
        Ok(())
    } else {
        Err(anyhow!("HTTP status {}", response.status_code))
    }
}

fn parse_json_rpc_response(response: &HttpResponse) -> Result<Value> {
    let body = response.body.trim();
    let json = if body.starts_with('{') {
        body.to_string()
    } else {
        body.lines()
            .filter_map(|line| line.trim().strip_prefix("data:"))
            .map(str::trim)
            .find(|line| line.starts_with('{'))
            .ok_or_else(|| anyhow!("MCP response did not contain JSON data"))?
            .to_string()
    };
    Ok(serde_json::from_str(&json)?)
}

pub fn parse_http_endpoint(endpoint: &str) -> Result<HttpEndpoint> {
    let without_scheme = endpoint
        .strip_prefix("http://")
        .ok_or_else(|| anyhow!("Only local HTTP MCP endpoints are supported"))?;
    let (host_port, path) = match without_scheme.split_once('/') {
        Some((host_port, path)) => (host_port, format!("/{path}")),
        None => (without_scheme, "/".to_string()),
    };
    let (host, port) = host_port
        .rsplit_once(':')
        .ok_or_else(|| anyhow!("MCP endpoint is missing a port"))?;
    Ok(HttpEndpoint {
        host: host.to_string(),
        port: port.parse()?,
        path,
    })
}
