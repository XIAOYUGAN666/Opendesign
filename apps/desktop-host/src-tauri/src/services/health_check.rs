use std::time::Duration;

use tokio::{net::TcpStream, time::Instant};

pub async fn wait_for_tcp_port(port: u16, timeout: Duration) -> bool {
    let deadline = Instant::now() + timeout;
    loop {
        if TcpStream::connect(("127.0.0.1", port)).await.is_ok() {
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
