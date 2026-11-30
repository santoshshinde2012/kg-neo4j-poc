MATCH (s:Section)-[:HAS_CHUNK]->(c:Chunk {id: 'VENDOR-REVIEW@1:c001'})
RETURN s.title AS section, c.id AS chunk, c.page AS page, c.box AS box, c.text AS text;
