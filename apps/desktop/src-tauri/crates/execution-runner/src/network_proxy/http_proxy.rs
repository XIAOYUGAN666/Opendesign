//! HTTP/CONNECT adapter for destination approval. Authority validation follows
//! Codex `network-proxy/src/http_proxy.rs` and `http_proxy/host_header_tests.rs`.

use std::convert::Infallible;
use std::sync::Arc;

use base64::Engine;
use http_body_util::{BodyExt, Empty, combinators::UnsyncBoxBody};
use hyper::body::{Bytes, Incoming};
use hyper::header::{HOST, PROXY_AUTHORIZATION};
use hyper::service::service_fn;
use hyper::{Method, Request, Response, StatusCode, Uri};
use hyper_util::rt::TokioIo;
use subtle::ConstantTimeEq;
use tokio::net::{TcpListener, TcpStream};
use uuid::Uuid;

use super::{Destination, NetworkApprovals, domain_matcher::normalize_host};
use crate::protocol::NetworkProtocol;

type Reply = Response<UnsyncBoxBody<Bytes, hyper::Error>>;

pub struct HttpProxy {
    pub endpoint: String,
}

impl HttpProxy {
    pub async fn start(approvals: Arc<NetworkApprovals>) -> std::io::Result<Self> {
        let listener = TcpListener::bind((std::net::Ipv4Addr::LOCALHOST, 0)).await?;
        let address = listener.local_addr()?;
        let credential = format!("execution:{}", Uuid::new_v4().simple());
        let authorization = Arc::new(format!(
            "Basic {}",
            base64::engine::general_purpose::STANDARD.encode(&credential)
        ));
        tokio::spawn(async move {
            loop {
                let connection = tokio::select! {
                    _ = approvals.cancel.cancelled() => break,
                    connection = listener.accept() => connection,
                };
                let Ok((stream, _)) = connection else { break };
                let approvals = Arc::clone(&approvals);
                let authorization = Arc::clone(&authorization);
                tokio::spawn(async move {
                    let cancel = approvals.cancel.clone();
                    let handler = service_fn(move |request| {
                        forward(request, Arc::clone(&approvals), Arc::clone(&authorization))
                    });
                    tokio::select! {
                        _ = cancel.cancelled() => {},
                        _ = hyper::server::conn::http1::Builder::new().keep_alive(false)
                            .serve_connection(TokioIo::new(stream), handler).with_upgrades() => {},
                    }
                });
            }
        });
        Ok(Self {
            endpoint: format!("http://{credential}@{address}"),
        })
    }
}

async fn forward(
    mut request: Request<Incoming>,
    approvals: Arc<NetworkApprovals>,
    authorization: Arc<String>,
) -> Result<Reply, Infallible> {
    let authenticated = request
        .headers()
        .get(PROXY_AUTHORIZATION)
        .is_some_and(|value| bool::from(value.as_bytes().ct_eq(authorization.as_bytes())));
    if !authenticated {
        let mut reply = empty(StatusCode::PROXY_AUTHENTICATION_REQUIRED);
        reply.headers_mut().insert(
            "proxy-authenticate",
            hyper::header::HeaderValue::from_static("Basic realm=execution"),
        );
        return Ok(reply);
    }
    let Some(target) = destination(&request) else {
        return Ok(empty(StatusCode::BAD_REQUEST));
    };
    if !approvals.authorize(target.clone()).await {
        return Ok(empty(StatusCode::FORBIDDEN));
    }
    let connection = tokio::select! {
        _ = approvals.cancel.cancelled() => return Ok(empty(StatusCode::FORBIDDEN)),
        result = TcpStream::connect((target.host.as_str(), target.port)) => result,
    };
    let Ok(stream) = connection else {
        return Ok(empty(StatusCode::BAD_GATEWAY));
    };
    if request.method() == Method::CONNECT {
        tokio::spawn(async move {
            let tunnel = async {
                if let Ok(client) = hyper::upgrade::on(request).await {
                    let _ =
                        tokio::io::copy_bidirectional(&mut TokioIo::new(client), &mut { stream })
                            .await;
                }
            };
            tokio::select! { _ = approvals.cancel.cancelled() => {}, _ = tunnel => {} }
        });
        return Ok(empty(StatusCode::OK));
    }

    strip_hop_headers(request.headers_mut());
    *request.uri_mut() = request
        .uri()
        .path_and_query()
        .map(|path| path.as_str())
        .unwrap_or("/")
        .parse::<Uri>()
        .expect("validated path and query");
    let Ok((mut sender, connection)) =
        hyper::client::conn::http1::handshake(TokioIo::new(stream)).await
    else {
        return Ok(empty(StatusCode::BAD_GATEWAY));
    };
    let cancel = approvals.cancel.clone();
    tokio::spawn(async move {
        tokio::select! { _ = cancel.cancelled() => {}, _ = connection => {} }
    });
    match sender.send_request(request).await {
        Ok(mut reply) => {
            strip_hop_headers(reply.headers_mut());
            Ok(reply.map(BodyExt::boxed_unsync))
        }
        Err(_) => Ok(empty(StatusCode::BAD_GATEWAY)),
    }
}

fn destination<B>(request: &Request<B>) -> Option<Destination> {
    let authority = request.uri().authority()?;
    if authority.as_str().contains('@') {
        return None;
    }
    let (protocol, default_port) = if request.method() == Method::CONNECT {
        if request.uri().scheme().is_some() {
            return None;
        }
        (NetworkProtocol::Https, authority.port_u16()?)
    } else if request.uri().scheme_str() == Some("http") {
        (NetworkProtocol::Http, 80)
    } else {
        return None;
    };
    let host = normalize_host(authority.host());
    let port = authority.port_u16().unwrap_or(default_port);
    if host.is_empty() || port == 0 {
        return None;
    }
    let hosts = request.headers().get_all(HOST);
    let mut values = hosts.iter();
    if let Some(value) = values.next() {
        let declared = value
            .to_str()
            .ok()?
            .parse::<hyper::http::uri::Authority>()
            .ok()?;
        if declared.as_str().contains('@')
            || normalize_host(declared.host()) != host
            || declared.port_u16().unwrap_or(default_port) != port
            || values.next().is_some()
        {
            return None;
        }
    } else if request.method() != Method::CONNECT {
        return None;
    }
    Some(Destination {
        protocol,
        host,
        port,
    })
}

fn strip_hop_headers(headers: &mut hyper::HeaderMap) {
    let nominated = headers
        .get_all("connection")
        .iter()
        .filter_map(|value| value.to_str().ok())
        .flat_map(|value| value.split(','))
        .filter_map(|name| name.trim().parse::<hyper::header::HeaderName>().ok())
        .collect::<Vec<_>>();
    for header in nominated {
        headers.remove(header);
    }
    for header in [
        "connection",
        "proxy-connection",
        "proxy-authorization",
        "proxy-authenticate",
        "upgrade",
        "keep-alive",
        "te",
        "trailer",
    ] {
        headers.remove(header);
    }
}

fn empty(status: StatusCode) -> Reply {
    let body = Empty::new().map_err(|never| match never {}).boxed_unsync();
    let mut reply = Response::new(body);
    *reply.status_mut() = status;
    reply
}
