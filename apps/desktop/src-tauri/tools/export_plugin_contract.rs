use desktop_core::plugins::commands::HostContractV2;

fn main() {
    let schema = schemars::schema_for!(HostContractV2);
    println!(
        "{}",
        serde_json::to_string_pretty(&schema).expect("serialize plugin Host schema")
    );
}
