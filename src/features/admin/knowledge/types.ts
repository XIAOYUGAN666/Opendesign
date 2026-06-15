export type SourceType = "file" | "directory" | "url";

export type SourceStatus =
  | "pending"
  | "uploading"
  | "uploaded"
  | "parsing"
  | "indexed"
  | "failed"
  | "disabled";

export type KnowledgeSource = {
  id: string;
  source_type: SourceType;
  uri: string;
  display_name: string;
  enabled: boolean;
  status: SourceStatus;
  metadata?: Record<string, unknown>;
  chunk_count?: number;
  size_bytes?: number | null;
  updated_at?: string;
  error_message?: string | null;
};

export type KnowledgeSummary = {
  file: number;
  directory: number;
  url: number;
};

export type KnowledgeJob = {
  id: string;
  source_id?: string | null;
  job_type: string;
  status: string;
  progress: number;
  started_at: string;
  finished_at?: string | null;
  error_message?: string | null;
};

export type KnowledgeConfig = {
  chunk_size: number;
  chunk_overlap: number;
  similarity_threshold: number;
  vector_weight: number;
  top_k: number;
};

export type RetrievalHit = {
  chunk_id: string;
  content: string;
  citation: string;
  keyword_score?: number;
  vector_score?: number;
  combined_score: number;
};

export type RetrievalResult = {
  query: string;
  hits: RetrievalHit[];
};
