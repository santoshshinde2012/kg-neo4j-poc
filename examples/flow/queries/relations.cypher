MATCH (a:Entity)-[r]->(b:Entity)
WHERE type(r) IN ['PARTY_TO', 'HAS_CLAUSE', 'HAS_OBLIGATION', 'SUPPLIES', 'GOVERNED_BY', 'RELATED_TO']
RETURN type(r) AS relation, a.name AS source, b.name AS target
ORDER BY relation, source, target;
