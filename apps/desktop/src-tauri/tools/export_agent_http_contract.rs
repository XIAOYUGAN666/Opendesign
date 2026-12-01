use desktop_core::backend::agent::http_transport::AgentHttpContract;

fn main() {
    let mut schema = schemars::schema_for!(AgentHttpContract);
    schema.insert("$id".into(), serde_json::json!("agent-http"));
    println!(
        "{}",
        serde_json::to_string_pretty(&schema).expect("serialize Agent HTTP contract")
    );
}
