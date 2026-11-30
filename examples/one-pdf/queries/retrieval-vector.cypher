MATCH (q:Chunk {id: 'VENDOR-REVIEW@1:c010'})
CALL db.index.vector.queryNodes('chunk_vec', 4, q.embedding) YIELD node, score
RETURN node.id AS chunk, node.page AS page, round(score * 1000) / 1000 AS score, substring(node.text, 0, 60) AS text
ORDER BY score DESC;
