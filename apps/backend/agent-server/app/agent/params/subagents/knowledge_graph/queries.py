from __future__ import annotations

from langchain_core.prompts import PromptTemplate


_CYPHER_SCHEMA_TYPES = (
    "Document",
    "Chunk",
    "__Entity__",
    "__Community__",
    "PART_OF",
    "HAS_ENTITY",
    "IN_COMMUNITY",
)

_KNOWLEDGE_TOOL_NAMES = (
    "search_document_evidence",
    "search_graph_evidence",
    "search_entity_neighborhood",
    "search_community_evidence",
    "query_knowledge_graph",
)

_DOCUMENT_RETRIEVAL_QUERY = """
WITH node AS chunk, score
MATCH (chunk)-[:PART_OF]->(document:Document)
WHERE document.status = 'Completed'
  AND coalesce(document.is_complete, false) = true
RETURN chunk.text AS text,
       score,
       {
         source: coalesce(
           document.fileSource,
           document.file_source,
           document.fileName,
           chunk.fileName
         ),
         document_id: coalesce(document.source_id, elementId(document)),
         file_name: document.fileName,
         chunk_id: coalesce(chunk.chunk_id, chunk.id, elementId(chunk)),
         page_start: coalesce(chunk.printed_page_start, chunk.page_start),
         page_end: coalesce(chunk.printed_page_end, chunk.page_end)
       } AS metadata
"""

_GRAPH_RETRIEVAL_QUERY = """
WITH node AS chunk, score
MATCH (chunk)-[:PART_OF]->(document:Document)
WHERE document.status = 'Completed'
  AND coalesce(document.is_complete, false) = true
OPTIONAL MATCH (chunk)-[:HAS_ENTITY]->(seed:__Entity__)
OPTIONAL MATCH path=(seed)-[*1..2]-(neighbor:__Entity__)
WITH chunk,
     score,
     document,
     collect(DISTINCT seed)[0..20] AS seeds,
     collect(DISTINCT neighbor)[0..20] AS neighbors,
     collect(DISTINCT path)[0..40] AS paths
WITH chunk,
     score,
     document,
     seeds,
     neighbors,
     reduce(
       unique_entities = [],
       path IN paths |
       reduce(
         path_entities = unique_entities,
         entity IN nodes(path) |
         CASE
           WHEN entity IS NULL OR NOT entity:__Entity__ OR entity IN path_entities
           THEN path_entities
           ELSE path_entities + entity
         END
       )
     ) AS path_entities,
     reduce(
       unique_relationships = [],
       path IN paths |
       reduce(
         path_relationships = unique_relationships,
         relationship IN relationships(path) |
         CASE
           WHEN relationship IS NULL OR relationship IN path_relationships
           THEN path_relationships
           ELSE path_relationships + relationship
         END
       )
     ) AS relationships
WITH chunk,
     score,
     document,
     relationships,
     reduce(
       unique_entities = [],
       entity IN seeds + neighbors + path_entities |
       CASE
         WHEN entity IS NULL OR entity IN unique_entities
         THEN unique_entities
         ELSE unique_entities + entity
       END
     ) AS entities
RETURN chunk.text
       + '\n\nEntities:\n'
       + reduce(
           output = '',
           entity IN entities |
           output
           + coalesce(entity.id, elementId(entity))
           + ': '
           + coalesce(entity.description, '')
           + '\n'
         )
       + '\nRelationships:\n'
       + reduce(
           output = '',
           relationship IN relationships |
           output
           + coalesce(startNode(relationship).id, elementId(startNode(relationship)))
           + ' -[' + type(relationship) + ']-> '
           + coalesce(endNode(relationship).id, elementId(endNode(relationship)))
           + '\n'
         ) AS text,
       score,
       {
         source: coalesce(
           document.fileSource,
           document.file_source,
           document.fileName,
           chunk.fileName
         ),
         document_id: coalesce(document.source_id, elementId(document)),
         chunk_id: coalesce(chunk.chunk_id, chunk.id, elementId(chunk)),
         entity_ids: [
           entity IN entities |
           coalesce(entity.id, elementId(entity))
         ]
       } AS metadata
"""

_ENTITY_RETRIEVAL_QUERY = """
WITH node AS entity, score
OPTIONAL MATCH (entity)<-[:HAS_ENTITY]-(chunk:Chunk)-[:PART_OF]->(document:Document)
WHERE document IS NULL
   OR (
     document.status = 'Completed'
     AND coalesce(document.is_complete, false) = true
   )
WITH entity,
     score,
     collect(DISTINCT {
       source: coalesce(
         document.fileSource,
         document.file_source,
         document.fileName,
         chunk.fileName
       ),
       chunk_id: coalesce(chunk.chunk_id, chunk.id, elementId(chunk)),
       text: chunk.text
     })[0..5] AS chunks
OPTIONAL MATCH (entity)-[relationship]-(neighbor:__Entity__)
WITH entity,
     score,
     chunks,
     collect(DISTINCT neighbor)[0..20] AS neighbors,
     collect(DISTINCT relationship)[0..40] AS relationships
OPTIONAL MATCH (entity)-[:IN_COMMUNITY]->(community:__Community__)
WITH entity,
     score,
     chunks,
     neighbors,
     relationships,
     collect(DISTINCT community.summary)[0..5] AS community_summaries
RETURN 'Entity: '
       + coalesce(entity.id, elementId(entity))
       + '\nDescription: ' + coalesce(entity.description, '')
       + '\nChunks:\n'
       + reduce(
           output = '',
           chunk IN chunks |
           output + coalesce(chunk.text, '') + '\n'
         )
       + '\nNeighbors:\n'
       + reduce(
           output = '',
           neighbor IN neighbors |
           output
           + coalesce(neighbor.id, elementId(neighbor))
           + ': ' + coalesce(neighbor.description, '') + '\n'
         )
       + '\nRelationships:\n'
       + reduce(
           output = '',
           relationship IN relationships |
           output
           + coalesce(startNode(relationship).id, elementId(startNode(relationship)))
           + ' -[' + type(relationship) + ']-> '
           + coalesce(endNode(relationship).id, elementId(endNode(relationship)))
           + '\n'
         )
       + '\nCommunity summaries:\n'
       + reduce(
           output = '',
           summary IN community_summaries |
           output + coalesce(summary, '') + '\n'
         ) AS text,
       score,
       {
         source: coalesce(
           head([chunk IN chunks WHERE chunk.source IS NOT NULL | chunk.source]),
           'knowledge graph'
         ),
         chunk_ids: [chunk IN chunks | chunk.chunk_id],
         entity_ids: [coalesce(entity.id, elementId(entity))]
           + [neighbor IN neighbors | coalesce(neighbor.id, elementId(neighbor))],
         entity_labels: labels(entity)
       } AS metadata
"""

_COMMUNITY_RETRIEVAL_QUERY = """
WITH node AS community, score
OPTIONAL MATCH (community)<-[:IN_COMMUNITY]-(entity:__Entity__)<-[:HAS_ENTITY]-(chunk:Chunk)-[:PART_OF]->(document:Document)
WHERE document IS NULL
   OR (
     document.status = 'Completed'
     AND coalesce(document.is_complete, false) = true
   )
WITH community,
     score,
     collect(DISTINCT coalesce(
       document.fileSource,
       document.file_source,
       document.fileName,
       chunk.fileName
     ))[0..10] AS sources,
     collect(DISTINCT coalesce(chunk.chunk_id, chunk.id, elementId(chunk)))[0..10] AS chunk_ids
RETURN coalesce(community.summary, community.description, '') AS text,
       score,
       {
         source: coalesce(head([source IN sources WHERE source IS NOT NULL | source]), 'knowledge graph'),
         sources: [source IN sources WHERE source IS NOT NULL],
         chunk_ids: [chunk_id IN chunk_ids WHERE chunk_id IS NOT NULL],
         community_id: coalesce(community.id, elementId(community)),
         rank: community.rank,
         weight: community.weight
       } AS metadata
"""

_CYPHER_PROMPT = PromptTemplate.from_template(
    """You generate one read-only Cypher query for the supplied Neo4j schema.
Return only Cypher.
Use Document.status = 'Completed' and coalesce(Document.is_complete, false) = true
when answering from imported documents.
Use Chunk-[:PART_OF]->Document and Chunk-[:HAS_ENTITY]->__Entity__.
Never use CREATE, MERGE, DELETE, DETACH, SET, REMOVE, DROP, LOAD CSV, CALL dbms,
CALL apoc.periodic, schema changes, user administration, or transaction control.
Always apply a finite LIMIT no greater than 8 unless the query returns one aggregate row.

Schema:
{schema}

Question: How many completed documents are available?
Cypher:
MATCH (d:Document)
WHERE d.status = 'Completed' AND coalesce(d.is_complete, false) = true
RETURN count(d) AS completed_documents

Question: Which entities are connected to a chunk mentioning RFEM?
Cypher:
MATCH (c:Chunk)-[:HAS_ENTITY]->(e:__Entity__)
WHERE toLower(c.text) CONTAINS 'rfem'
RETURN DISTINCT e.id AS entity_id, e.description AS description
LIMIT 8

Question: {question}
Cypher:"""
)

