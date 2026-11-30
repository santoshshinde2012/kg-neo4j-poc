MATCH p = (d:Document)-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK]->(:Chunk)-[:HAS_MENTION]->(:Mention)-[:RESOLVES_TO]->(e:Entity)
WHERE e.name IN ['ABC Ltd', 'ABC Limited']
OPTIONAL MATCH q = (e)-[:SAME_AS]-(:Entity)
RETURN p, q;
