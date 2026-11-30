CALL db.index.fulltext.queryNodes('chunk_text', 'notice period') YIELD node, score
WITH node ORDER BY score DESC LIMIT 3
WITH collect(node) AS keyword_hits
UNWIND keyword_hits[0..1] AS best
CALL db.index.vector.queryNodes('chunk_vec', 5, best.embedding) YIELD node AS near
WITH keyword_hits, collect(near) AS neighbours
UNWIND keyword_hits + neighbours AS hit
MATCH p = (:Document)-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK]->(hit)
RETURN DISTINCT p;
