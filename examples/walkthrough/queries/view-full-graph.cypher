MATCH p = (n {release_id: 'R0001'})-[r]->(m {release_id: 'R0001'})
WHERE NOT n:Alias AND NOT m:Alias
RETURN p;
