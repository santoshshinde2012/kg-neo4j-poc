MATCH (c:Chunk {id: 'VENDOR-REVIEW@1:c009'})
OPTIONAL MATCH (c)-[:HAS_MENTION]->(m:Mention)-[:RESOLVES_TO]->(e:Entity)
RETURN c.id AS chunk, c.page AS page, e.type AS type, e.name AS entity
ORDER BY type, entity;
