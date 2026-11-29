MATCH (d:Document)-[:HAS_SECTION]->(s:Section)
OPTIONAL MATCH (s)-[:HAS_CHUNK]->(c:Chunk)
RETURN d.id AS document, s.title AS section, count(c) AS chunks
ORDER BY document, s.order;
