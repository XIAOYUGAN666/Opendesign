#[tauri::command]
pub async fn resume_interrupt(_decision: serde_json::Value) -> Result<(), String> {
    Ok(())
}
