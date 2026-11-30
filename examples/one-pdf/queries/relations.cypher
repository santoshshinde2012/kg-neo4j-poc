MATCH (a:Entity)-[r]->(b:Entity)
WHERE type(r) <> 'IN_COMMUNITY'
RETURN type(r) AS relation, a.name AS source, b.name AS target, r.confidence AS confidence
ORDER BY relation, source, target;
