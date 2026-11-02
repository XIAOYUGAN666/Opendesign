#[allow(dead_code)]
mod api_contract_generated;
mod client;
mod commands;
mod dialog;
mod types;

pub use commands::{pick_knowledge_chunk_image, pick_knowledge_files, save_knowledge_document};
pub use types::{
    KnowledgeCommandError, KnowledgeErrorCategory, KnowledgeFileIntakeOutcome,
    KnowledgeIngestionErrorCategory, KnowledgeIngestionStage, KnowledgeIngestionView,
    KnowledgeSourceKind,
};
