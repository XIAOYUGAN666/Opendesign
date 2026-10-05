use std::net::{Ipv4Addr, SocketAddr, TcpListener};

pub(crate) trait PortAllocator: Send + Sync + 'static {
    fn reserve(&self, preferred: Option<u16>) -> std::io::Result<ReservedPort>;
}

#[derive(Debug, Clone, Copy, Default)]
pub(crate) struct LoopbackPortAllocator;

pub(crate) struct ReservedPort {
    listener: TcpListener,
    address: SocketAddr,
}

impl ReservedPort {
    #[cfg(test)]
    pub(crate) fn address(&self) -> SocketAddr {
        self.address
    }

    pub(crate) fn release(self) -> SocketAddr {
        drop(self.listener);
        self.address
    }
}

impl PortAllocator for LoopbackPortAllocator {
    fn reserve(&self, preferred: Option<u16>) -> std::io::Result<ReservedPort> {
        let listener = match preferred {
            Some(port) => match TcpListener::bind((Ipv4Addr::LOCALHOST, port)) {
                Ok(listener) => listener,
                Err(error) if error.kind() == std::io::ErrorKind::AddrInUse => {
                    TcpListener::bind((Ipv4Addr::LOCALHOST, 0))?
                }
                Err(error) => return Err(error),
            },
            None => TcpListener::bind((Ipv4Addr::LOCALHOST, 0))?,
        };
        let address = listener.local_addr()?;
        Ok(ReservedPort { listener, address })
    }
}

#[cfg(test)]
mod tests {
    use std::net::{Ipv4Addr, TcpListener};

    use super::{LoopbackPortAllocator, PortAllocator};

    #[test]
    fn uses_an_available_preferred_loopback_port() {
        let probe = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).expect("probe port");
        let preferred = probe.local_addr().expect("probe address").port();
        drop(probe);

        let reservation = LoopbackPortAllocator
            .reserve(Some(preferred))
            .expect("preferred reservation");
        assert_eq!(reservation.address().ip(), Ipv4Addr::LOCALHOST);
        assert_eq!(reservation.address().port(), preferred);
    }

    #[test]
    fn keeps_an_occupied_preferred_port_external() {
        let occupied = TcpListener::bind((Ipv4Addr::LOCALHOST, 0)).expect("occupied port");
        let preferred = occupied.local_addr().expect("occupied address").port();

        let reservation = LoopbackPortAllocator
            .reserve(Some(preferred))
            .expect("fallback reservation");
        assert_ne!(reservation.address().port(), preferred);
        assert_eq!(reservation.address().ip(), Ipv4Addr::LOCALHOST);
    }
}
