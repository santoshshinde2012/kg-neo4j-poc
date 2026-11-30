CALL db.index.fulltext.queryNodes('chunk_text', 'notice') YIELD node, score
RETURN node.id AS chunk, round(score * 100) / 100 AS score, substring(node.text, 0, 70) AS text
ORDER BY score DESC;
