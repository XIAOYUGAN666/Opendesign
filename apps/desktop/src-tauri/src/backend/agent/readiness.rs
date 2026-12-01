use std::{
    io::{Read, Write},
    net::{Ipv4Addr, SocketAddr, TcpStream},
    time::Duration,
};

use serde_json::Value;

use super::AgentServerFuture;

const HTTP_TIMEOUT: Duration = Duration::from_millis(500);
const MAX_RESPONSE_BYTES: u64 = 64 * 1024;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ReadinessObservation {
    NotReady,
    Ready,
    UnexpectedResponder,
}

pub(crate) trait AgentServerReadinessPort: Send + Sync + 'static {
    fn probe(&self, address: SocketAddr) -> AgentServerFuture<'_, ReadinessObservation>;
}

#[derive(Debug, Clone, Copy, Default)]
pub(crate) struct LangGraphReadinessPort;

impl AgentServerReadinessPort for LangGraphReadinessPort {
    fn probe(&self, address: SocketAddr) -> AgentServerFuture<'_, ReadinessObservation> {
        Box::pin(async move {
            tokio::task::spawn_blocking(move || probe_langgraph_server(address))
                .await
                .unwrap_or(ReadinessObservation::NotReady)
        })
    }
}

pub fn probe_langgraph_server(address: SocketAddr) -> ReadinessObservation {
    if address.ip() != Ipv4Addr::LOCALHOST {
        return ReadinessObservation::UnexpectedResponder;
    }

    match get_local_json(address, "/ok") {
        HttpObservation::Json(value) if value.get("ok").and_then(Value::as_bool) == Some(true) => {}
        HttpObservation::Unavailable => return ReadinessObservation::NotReady,
        HttpObservation::Json(_) | HttpObservation::Unexpected => {
            return ReadinessObservation::UnexpectedResponder
        }
    }

    ReadinessObservation::Ready
}

enum HttpObservation {
    Json(Value),
    Unavailable,
    Unexpected,
}

fn get_local_json(address: SocketAddr, path: &str) -> HttpObservation {
    let mut stream = match TcpStream::connect_timeout(&address, HTTP_TIMEOUT) {
        Ok(stream) => stream,
        Err(_) => return HttpObservation::Unavailable,
    };
    if stream.set_read_timeout(Some(HTTP_TIMEOUT)).is_err()
        || stream.set_write_timeout(Some(HTTP_TIMEOUT)).is_err()
    {
        return HttpObservation::Unavailable;
    }
    if write!(
        stream,
        "GET {path} HTTP/1.1\r\nHost: {address}\r\nAccept: application/json\r\nConnection: close\r\n\r\n"
    )
    .is_err()
    {
        return HttpObservation::Unavailable;
    }

    let mut raw = Vec::new();
    let mut limited = (&mut stream).take(MAX_RESPONSE_BYTES + 1);
    if limited.read_to_end(&mut raw).is_err() {
        return HttpObservation::Unavailable;
    }
    if raw.len() as u64 > MAX_RESPONSE_BYTES {
        return HttpObservation::Unexpected;
    }
    let response = match String::from_utf8(raw) {
        Ok(response) => response,
        Err(_) => return HttpObservation::Unexpected,
    };
    let (headers, body) = match response.split_once("\r\n\r\n") {
        Some(parts) => parts,
        None => return HttpObservation::Unexpected,
    };
    let status = match headers
        .lines()
        .next()
        .and_then(|line| line.split_whitespace().nth(1))
        .and_then(|value| value.parse::<u16>().ok())
    {
        Some(status) => status,
        None => return HttpObservation::Unexpected,
    };
    if matches!(status, 404 | 503) {
        return HttpObservation::Unavailable;
    }
    if status != 200 {
        return HttpObservation::Unexpected;
    }
    match serde_json::from_str(body) {
        Ok(value) => HttpObservation::Json(value),
        Err(_) => HttpObservation::Unexpected,
    }
}

#[cfg(test)]
mod tests {
    use std::{
        io::{Read, Write},
        net::{SocketAddr, TcpListener},
        sync::{Arc, Mutex},
        thread,
    };

    use super::{probe_langgraph_server, ReadinessObservation};

    struct Fixture {
        address: SocketAddr,
        paths: Arc<Mutex<Vec<String>>>,
        join: Option<thread::JoinHandle<()>>,
    }

    fn response(status: u16, body: &'static str) -> (u16, &'static str) {
        (status, body)
    }

    fn serve(responses: Vec<(u16, &'static str)>) -> Fixture {
        let listener = TcpListener::bind("127.0.0.1:0").expect("bind readiness fixture");
        let address = listener.local_addr().expect("readiness fixture address");
        let paths = Arc::new(Mutex::new(Vec::new()));
        let captured_paths = paths.clone();
        let join = thread::spawn(move || {
            for (status, body) in responses {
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
                let request = String::from_utf8_lossy(&request);
                if let Some(path) = request.split_whitespace().nth(1) {
                    captured_paths
                        .lock()
                        .expect("paths lock")
                        .push(path.to_string());
                }
                let reason = if status == 200 { "OK" } else { "Unavailable" };
                write!(
                    stream,
                    "HTTP/1.1 {status} {reason}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                    body.len()
                )
                .expect("write readiness response");
                stream.flush().expect("flush readiness response");
            }
        });
        Fixture {
            address,
            paths,
            join: Some(join),
        }
    }

    impl Fixture {
        fn paths(&self) -> Vec<String> {
            self.paths.lock().expect("paths lock").clone()
        }
    }

    impl Drop for Fixture {
        fn drop(&mut self) {
            if let Some(join) = self.join.take() {
                join.join().expect("readiness fixture thread");
            }
        }
    }

    #[test]
    fn accepts_the_official_ok_health_check() {
        let server = serve(vec![response(200, r#"{"ok":true}"#)]);
        assert_eq!(
            probe_langgraph_server(server.address),
            ReadinessObservation::Ready
        );
        assert_eq!(server.paths(), ["/ok"]);
    }

    #[test]
    fn rejects_an_invalid_ok_body_as_an_unexpected_responder() {
        let server = serve(vec![response(200, r#"{"ok":false}"#)]);
        assert_eq!(
            probe_langgraph_server(server.address),
            ReadinessObservation::UnexpectedResponder
        );
    }
}
