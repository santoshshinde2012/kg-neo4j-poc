MATCH (a)-[r]->(b)
RETURN labels(a)[0] AS from_label, type(r) AS relationship, labels(b)[0] AS to_label, count(*) AS relationships
ORDER BY from_label, relationship, to_label;
