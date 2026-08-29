from __future__ import annotations

import os
from functools import lru_cache

from langchain_deepseek import ChatDeepSeek
from langchain_neo4j import GraphCypherQAChain, Neo4jGraph, Neo4jVector
from langchain_neo4j.vectorstores.neo4j_vector import SearchType
from langchain_openai import OpenAIEmbeddings

from app.agent.params.subagents.knowledge_graph.config import (
    CYPHER_TOP_K as _CYPHER_TOP_K,
    EFFECTIVE_SEARCH_RATIO as _EFFECTIVE_SEARCH_RATIO,
    EMBEDDING_DIMENSION as _EMBEDDING_DIMENSION,
    EMBEDDING_MODEL_ID as _EMBEDDING_MODEL_ID,
    MODEL_ID as _MODEL_ID,
    MODEL_MAX_RETRIES as _MODEL_MAX_RETRIES,
    MODEL_MAX_TOKENS as _MODEL_MAX_TOKENS,
    MODEL_TIMEOUT_SECONDS as _MODEL_TIMEOUT_SECONDS,
    NEO4J_TIMEOUT_SECONDS as _NEO4J_TIMEOUT_SECONDS,
    RETRIEVER_K as _RETRIEVER_K,
    load_neo4j_settings as _load_neo4j_settings,
)
from app.agent.params.subagents.knowledge_graph.queries import (
    _COMMUNITY_RETRIEVAL_QUERY,
    _CYPHER_PROMPT,
    _CYPHER_SCHEMA_TYPES,
    _DOCUMENT_RETRIEVAL_QUERY,
    _ENTITY_RETRIEVAL_QUERY,
    _GRAPH_RETRIEVAL_QUERY,
)


@lru_cache(maxsize=1)
def _get_embeddings() -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=_EMBEDDING_MODEL_ID,
        api_key=os.environ["OPENAI_API_KEY"],
    )


@lru_cache(maxsize=1)
def _get_model() -> ChatDeepSeek:
    return ChatDeepSeek(
        model=_MODEL_ID,
        api_key=os.environ["DEEPSEEK_API_KEY"],
        temperature=0,
        timeout=_MODEL_TIMEOUT_SECONDS,
        max_retries=_MODEL_MAX_RETRIES,
        max_tokens=_MODEL_MAX_TOKENS,
        extra_body={"thinking": {"type": "disabled"}},
    )


@lru_cache(maxsize=1)
def _get_graph() -> Neo4jGraph:
    settings = _load_neo4j_settings()
    return Neo4jGraph(
        url=settings.uri,
        username=settings.username,
        password=settings.password,
        database=settings.database,
        timeout=_NEO4J_TIMEOUT_SECONDS,
        sanitize=True,
        refresh_schema=True,
        # ``enhanced_schema`` invokes an APOC whole-graph inspection during
        # construction. The official base schema is enough for
        # GraphCypherQAChain and keeps a researcher request bounded.
        enhanced_schema=False,
    )


def _as_retriever(vector_store: Neo4jVector) -> object:
    return vector_store.as_retriever(
        search_type="similarity",
        search_kwargs={
            "k": _RETRIEVER_K,
            "effective_search_ratio": _EFFECTIVE_SEARCH_RATIO,
        },
    )


@lru_cache(maxsize=1)
def _get_document_retriever() -> object:
    vector_store = Neo4jVector.from_existing_index(
        _get_embeddings(),
        index_name="vector",
        keyword_index_name="keyword",
        search_type=SearchType.HYBRID,
        embedding_dimension=_EMBEDDING_DIMENSION,
        graph=_get_graph(),
        retrieval_query=_DOCUMENT_RETRIEVAL_QUERY,
    )
    return _as_retriever(vector_store)


@lru_cache(maxsize=1)
def _get_graph_retriever() -> object:
    vector_store = Neo4jVector.from_existing_index(
        _get_embeddings(),
        index_name="vector",
        keyword_index_name="keyword",
        search_type=SearchType.HYBRID,
        embedding_dimension=_EMBEDDING_DIMENSION,
        graph=_get_graph(),
        retrieval_query=_GRAPH_RETRIEVAL_QUERY,
    )
    return _as_retriever(vector_store)


@lru_cache(maxsize=1)
def _get_entity_retriever() -> object:
    vector_store = Neo4jVector.from_existing_index(
        _get_embeddings(),
        index_name="entity_vector",
        search_type=SearchType.VECTOR,
        embedding_dimension=_EMBEDDING_DIMENSION,
        graph=_get_graph(),
        retrieval_query=_ENTITY_RETRIEVAL_QUERY,
    )
    return _as_retriever(vector_store)


@lru_cache(maxsize=1)
def _get_community_retriever() -> object:
    vector_store = Neo4jVector.from_existing_index(
        _get_embeddings(),
        index_name="community_vector",
        keyword_index_name="community_keyword",
        search_type=SearchType.HYBRID,
        embedding_dimension=_EMBEDDING_DIMENSION,
        graph=_get_graph(),
        retrieval_query=_COMMUNITY_RETRIEVAL_QUERY,
    )
    return _as_retriever(vector_store)


@lru_cache(maxsize=1)
def _get_cypher_chain() -> GraphCypherQAChain:
    model = _get_model()
    return GraphCypherQAChain.from_llm(
        cypher_llm=model,
        qa_llm=model,
        graph=_get_graph(),
        validate_cypher=True,
        return_direct=True,
        return_intermediate_steps=True,
        top_k=_CYPHER_TOP_K,
        allow_dangerous_requests=True,
        cypher_prompt=_CYPHER_PROMPT,
        include_types=list(_CYPHER_SCHEMA_TYPES),
    )


def _clear_caches_for_tests() -> None:
    _get_model.cache_clear()
    _get_embeddings.cache_clear()
    _get_graph.cache_clear()
    _get_document_retriever.cache_clear()
    _get_graph_retriever.cache_clear()
    _get_entity_retriever.cache_clear()
    _get_community_retriever.cache_clear()
    _get_cypher_chain.cache_clear()

