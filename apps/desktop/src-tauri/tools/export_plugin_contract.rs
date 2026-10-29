use desktop_core::plugins::{
    commands::HostContractV3,
    host::{
        connector_control::{ConnectorBootstrapV3, ConnectorReadyV3, ConnectorWireContractV1},
        types::{NativeExtensionV1, PluginConfigurationV1},
    },
    rhino::bridge_control::BridgeReadyV2,
};

fn main() {
    let argument = std::env::args().nth(1);
    let schema = match argument.as_deref() {
        Some("--v3") => schemars::schema_for!(HostContractV3),
        Some("--native") => schemars::schema_for!(NativeExtensionV1),
        Some("--configuration") => schemars::schema_for!(PluginConfigurationV1),
        Some("--bridge-control") => schemars::schema_for!(BridgeReadyV2),
        Some("--connector-control") => schemars::schema_for!(ConnectorWireContractV1),
        Some("--connector-bootstrap") => schemars::schema_for!(ConnectorBootstrapV3),
        Some("--connector-ready") => schemars::schema_for!(ConnectorReadyV3),
        None => schemars::schema_for!(HostContractV3),
        _ => panic!("unsupported contract export"),
    };
    println!(
        "{}",
        serde_json::to_string_pretty(&schema).expect("serialize plugin Host schema")
    );
}
