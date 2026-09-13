use desktop_core::plugins::commands::HostContractV1;

fn main() {
    let schema = schemars::schema_for!(HostContractV1);
    println!(
        "{}",
        serde_json::to_string_pretty(&schema).expect("serialize plugin Host schema")
    );
}
