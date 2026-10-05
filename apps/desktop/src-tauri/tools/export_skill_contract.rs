use desktop_core::skills::commands::SkillHostContractV1;

fn main() {
    let schema = schemars::schema_for!(SkillHostContractV1);
    println!(
        "{}",
        serde_json::to_string_pretty(&schema).expect("serialize skill Host schema")
    );
}
