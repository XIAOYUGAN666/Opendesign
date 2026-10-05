use std::{
    io::{Read, Write},
    net::{Ipv4Addr, SocketAddr, TcpStream},
    time::Duration,
};

use serde_json::Value;

use super::ApiServerFuture;

const HTTP_TIMEOUT: Duration = Duration::from_millis(500);
const MAX_RESPONSE_BYTES: u64 = 64 * 1024;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ApiServerReadinessObservation {
    NotReady,
    Ready,
    UnexpectedResponder,
}

pub(crate) trait ApiServerReadinessPort: Send + Sync + 'static {
    fn probe(&self, address: SocketAddr) -> ApiServerFuture<'_, ApiServerReadinessObservation>;
}

#[derive(Debug, Clone, Copy, Default)]
pub(crate) struct LocalApiServerReadinessPort;

impl ApiServerReadinessPort for LocalApiServerReadinessPort {
    fn probe(&self, address: SocketAddr) -> ApiServerFuture<'_, ApiServerReadinessObservation> {
        Box::pin(async move {
            tokio::task::spawn_blocking(move || probe_api_server(address))
                .await
                .unwrap_or(ApiServerReadinessObservation::NotReady)
        })
    }
}

pub fn probe_api_server(address: SocketAddr) -> ApiServerReadinessObservation {
    if address.ip() != Ipv4Addr::LOCALHOST {
        return ApiServerReadinessObservation::UnexpectedResponder;
    }
    let mut stream = match TcpStream::connect_timeout(&address, HTTP_TIMEOUT) {
        Ok(stream) => stream,
        Err(_) => return ApiServerReadinessObservation::NotReady,
    };
    if stream.set_read_timeout(Some(HTTP_TIMEOUT)).is_err()
        || stream.set_write_timeout(Some(HTTP_TIMEOUT)).is_err()
    {
        return ApiServerReadinessObservation::NotReady;
    }
    if write!(
        stream,
        "GET /ok HTTP/1.1\r\nHost: {address}\r\nAccept: application/json\r\nConnection: close\r\n\r\n"
    )
    .is_err()
    {
        return ApiServerReadinessObservation::NotReady;
    }

    let mut raw = Vec::new();
    let mut limited = (&mut stream).take(MAX_RESPONSE_BYTES + 1);
    if limited.read_to_end(&mut raw).is_err() {
        return ApiServerReadinessObservation::NotReady;
    }
    if raw.len() as u64 > MAX_RESPONSE_BYTES {
        return ApiServerReadinessObservation::UnexpectedResponder;
    }
    let response = match String::from_utf8(raw) {
        Ok(response) => response,
        Err(_) => return ApiServerReadinessObservation::UnexpectedResponder,
    };
    let (headers, body) = match response.split_once("\r\n\r\n") {
        Some(parts) => parts,
        None => return ApiServerReadinessObservation::UnexpectedResponder,
    };
    let status = headers
        .lines()
        .next()
        .and_then(|line| line.split_whitespace().nth(1))
        .and_then(|value| value.parse::<u16>().ok());
    if status != Some(200) {
        return if matches!(status, Some(404 | 503) | None) {
            ApiServerReadinessObservation::NotReady
        } else {
            ApiServerReadinessObservation::UnexpectedResponder
        };
    }
    match serde_json::from_str::<Value>(body) {
        Ok(value)
            if value.get("ok").and_then(Value::as_bool) == Some(true)
                && value.get("service").and_then(Value::as_str) == Some("api-server")
                && value.get("schemaVersion").and_then(Value::as_u64) == Some(1) =>
        {
            // The health contract is extensible: capabilities and other safe
            // additive fields must not make a healthy API look unavailable.
            ApiServerReadinessObservation::Ready
        }
        Ok(_) | Err(_) => ApiServerReadinessObservation::UnexpectedResponder,
    }
}

#[cfg(test)]
mod tests {
    use std::{
        io::{Read, Write},
        net::{Ipv4Addr, TcpListener},
        thread,
    };

    use super::{probe_api_server, ApiServerReadinessObservation};

    #[test]
    fn accepts_the_api_server_health_check_with_additive_capabilities() {
        let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).expect("bind test listener");
        let address = listener.local_addr().expect("test listener address");
        let server = thread::spawn(move || {
            let (mut stream, _) = listener.accept().expect("accept readiness request");
            let mut request = Vec::new();
            loop {
                let mut chunk = [0_u8; 256];
                let bytes = stream.read(&mut chunk).expect("read readiness request");
                request.extend_from_slice(&chunk[..bytes]);
                if bytes == 0 || request.windows(4).any(|window| window == b"\r\n\r\n") {
                    break;
                }
            }
            let body = r#"{"ok":true,"service":"api-server","schemaVersion":1,"capabilities":{"knowledgeCatalog":"ready"}}"#;
            write!(
                stream,
                "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                body.len()
            )
            .expect("write readiness response");
            stream.flush().expect("flush readiness response");
        });

        assert_eq!(
            probe_api_server(address),
            ApiServerReadinessObservation::Ready
        );
        server.join().expect("readiness server thread");
    }
}
