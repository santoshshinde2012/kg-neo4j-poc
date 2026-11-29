MATCH (a {release_id: 'R0001'})-[r]->(b)
WHERE type(r) <> 'NAMES'
RETURN labels(a)[0] AS from_label, type(r) AS relationship,
       labels(b)[0] AS to_label, count(*) AS count
ORDER BY relationship, from_label;
