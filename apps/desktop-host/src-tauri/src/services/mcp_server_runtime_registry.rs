use std::{collections::HashMap, sync::Arc};

use anyhow::{anyhow, Result};

use super::{
    mcp_server_runtime::ProviderRuntimeAdapter, port_allocator::default_rfem_mcp_port,
    rfem_runtime::RfemProviderRuntimeAdapter,
};

#[derive(Default)]
pub struct ProviderRuntimeRegistry {
    adapters: HashMap<String, Arc<dyn ProviderRuntimeAdapter>>,
}

impl ProviderRuntimeRegistry {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn register(&mut self, adapter: Arc<dyn ProviderRuntimeAdapter>) -> Result<()> {
        let provider_id = adapter.provider_id().to_string();
        if self.adapters.contains_key(&provider_id) {
            return Err(anyhow!(
                "Provider runtime adapter is already registered: {provider_id}"
            ));
        }
        self.adapters.insert(provider_id, adapter);
        Ok(())
    }

    pub fn get(&self, provider_id: &str) -> Result<Arc<dyn ProviderRuntimeAdapter>> {
        self.adapters
            .get(provider_id)
            .cloned()
            .ok_or_else(|| anyhow!("Provider runtime adapter is not registered: {provider_id}"))
    }
}

pub fn default_mcp_server_runtime_registry() -> ProviderRuntimeRegistry {
    let mut registry = ProviderRuntimeRegistry::new();
    registry
        .register(Arc::new(RfemProviderRuntimeAdapter::from_environment(
            default_rfem_mcp_port(),
        )))
        .expect("built-in RFEM provider adapter must register");
    registry
}
