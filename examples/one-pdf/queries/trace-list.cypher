MATCH (c:Chunk {id: 'VENDOR-REVIEW@1:c002'})-[:HAS_MENTION]->(m:Mention)-[:RESOLVES_TO]->(e:Entity)
OPTIONAL MATCH (e)-[r:SUPPLIES]->(p:Entity)
RETURN c.id AS chunk, e.type AS type, e.name AS entity, type(r) AS relation, p.name AS target
ORDER BY entity, target;
