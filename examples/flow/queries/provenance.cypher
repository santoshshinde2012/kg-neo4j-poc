MATCH (d:Document)-[:HAS_SECTION]->(s:Section)-[:HAS_CHUNK]->(c:Chunk {id: 'VENDOR-RISK-REVIEW@1:c007'})
RETURN d.id AS document, d.valid_from AS valid_from, s.title AS section, c.page AS page, c.box AS box, c.text AS text;
