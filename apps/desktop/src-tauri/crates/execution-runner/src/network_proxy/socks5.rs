use std::io;
use std::net::{Ipv4Addr, Ipv6Addr};
use std::sync::Arc;

use subtle::ConstantTimeEq;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use uuid::Uuid;

use super::{Destination, NetworkApprovals, domain_matcher::normalize_host};
use crate::protocol::NetworkProtocol;

pub struct SocksProxy {
    pub endpoint: String,
}

impl SocksProxy {
    pub async fn start(approvals: Arc<NetworkApprovals>) -> io::Result<Self> {
        let listener = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).await?;
        let address = listener.local_addr()?;
        let password = Arc::new(Uuid::new_v4().simple().to_string());
        let endpoint = format!("socks5h://execution:{password}@{address}");
        tokio::spawn(async move {
            loop {
                let incoming = tokio::select! {
                    _ = approvals.cancel.cancelled() => break,
                    incoming = listener.accept() => incoming,
                };
                let Ok((socket, _)) = incoming else { break };
                let approvals = Arc::clone(&approvals);
                let password = Arc::clone(&password);
                tokio::spawn(async move {
                    tokio::select! {
                        _ = approvals.cancel.cancelled() => {},
                        _ = serve(socket, &approvals, &password) => {},
                    }
                });
            }
        });
        Ok(Self { endpoint })
    }
}

async fn serve(mut client: TcpStream, policy: &NetworkApprovals, password: &str) -> io::Result<()> {
    if client.read_u8().await? != 5 {
        return Ok(());
    }
    let offered = read_bytes(&mut client).await?;
    let accepted = offered.contains(&2);
    client
        .write_all(&[5, if accepted { 2 } else { 255 }])
        .await?;
    if !accepted || client.read_u8().await? != 1 {
        return Ok(());
    }
    let user = read_bytes(&mut client).await?;
    let secret = read_bytes(&mut client).await?;
    let accepted = user == b"execution" && bool::from(secret.ct_eq(password.as_bytes()));
    client.write_all(&[1, u8::from(!accepted)]).await?;
    if !accepted {
        return Ok(());
    }

    let mut head = [0; 4];
    client.read_exact(&mut head).await?;
    if head[0] != 5 || head[2] != 0 {
        return Ok(());
    }
    if head[1] != 1 {
        return reply(&mut client, 7).await;
    }
    let host = match head[3] {
        1 => Ipv4Addr::from(client.read_u32().await?).to_string(),
        3 => {
            let raw = read_bytes(&mut client).await?;
            let host = std::str::from_utf8(&raw).map_err(io::Error::other)?;
            let normalized = url::Host::parse(host)
                .map_err(io::Error::other)?
                .to_string();
            normalize_host(&normalized)
        }
        4 => Ipv6Addr::from(client.read_u128().await?).to_string(),
        _ => return reply(&mut client, 8).await,
    };
    let port = client.read_u16().await?;
    if port == 0 {
        return reply(&mut client, 8).await;
    }
    if !policy
        .authorize(Destination {
            protocol: NetworkProtocol::Socks5,
            host: host.clone(),
            port,
        })
        .await
    {
        return reply(&mut client, 2).await;
    }
    let Ok(mut peer) = TcpStream::connect((host.as_str(), port)).await else {
        return reply(&mut client, 5).await;
    };
    reply(&mut client, 0).await?;
    tokio::io::copy_bidirectional(&mut client, &mut peer).await?;
    Ok(())
}

async fn read_bytes(stream: &mut TcpStream) -> io::Result<Vec<u8>> {
    let count = stream.read_u8().await?;
    let mut bytes = vec![0; usize::from(count)];
    stream.read_exact(&mut bytes).await?;
    Ok(bytes)
}

async fn reply(stream: &mut TcpStream, status: u8) -> io::Result<()> {
    stream.write_all(&[5, status, 0, 1, 0, 0, 0, 0, 0, 0]).await
}
