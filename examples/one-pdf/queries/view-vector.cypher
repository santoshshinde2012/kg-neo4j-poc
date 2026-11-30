MATCH (q:Chunk {id: 'VENDOR-REVIEW@1:c010'})
CALL db.index.vector.queryNodes('chunk_vec', 4, q.embedding) YIELD node, score
MATCH p = (:Document)-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK]->(node)
RETURN p;
