CALL db.index.fulltext.queryNodes('chunk_text', 'notice') YIELD node, score
WITH node, score ORDER BY score DESC LIMIT 3
MATCH p = (:Document)-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK]->(node)
RETURN p;
