MATCH (c:Chunk {id: 'VENDOR-REVIEW@1:c007'})
OPTIONAL MATCH (c)-[:HAS_MENTION]->(m:Mention)
RETURN c.id AS chunk, c.page AS page, c.text AS text, count(m) AS mentions;
