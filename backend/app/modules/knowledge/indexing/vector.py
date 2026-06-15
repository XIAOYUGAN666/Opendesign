from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document

from app.modules.knowledge.models import KnowledgeChunkRecord


class ChromaVectorIndex:
    def __init__(
        self,
        persist_directory: str | Path,
        embedding_model: str,
        collection_name: str = "opendesign_knowledge",
    ) -> None:
        from langchain_chroma import Chroma
        from langchain_openai import OpenAIEmbeddings

        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self.embeddings = OpenAIEmbeddings(model=embedding_model)
        self.store = Chroma(
            collection_name=collection_name,
            persist_directory=str(self.persist_directory),
            embedding_function=self.embeddings,
        )

    def upsert_chunks(self, chunks: list[KnowledgeChunkRecord]) -> None:
        if not chunks:
            return
        ids = [chunk.id for chunk in chunks]
        documents = [
            Document(
                page_content=chunk.content,
                metadata={**chunk.metadata, "chunk_id": chunk.id},
            )
            for chunk in chunks
        ]
        self.store.add_documents(documents, ids=ids)

    def delete_chunks(self, chunk_ids: list[str]) -> None:
        if chunk_ids:
            self.store.delete(ids=chunk_ids)

    def search(self, query: str, *, k: int) -> list[dict[str, float | str]]:
        results = self.store.similarity_search_with_score(query, k=k)
        hits: list[dict[str, float | str]] = []
        for doc, score in results:
            chunk_id = str(doc.metadata.get("chunk_id") or "")
            if not chunk_id:
                continue
            hits.append(
                {
                    "chunk_id": chunk_id,
                    "vector_score": max(0.0, 1.0 - float(score)),
                }
            )
        return hits
