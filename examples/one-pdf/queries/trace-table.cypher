MATCH (s:Section)-[:HAS_TABLE]->(t:Table)
MATCH (c:Chunk)-[:SUMMARIZES]->(t)
OPTIONAL MATCH (c)-[:HAS_MENTION]->(m:Mention)-[:RESOLVES_TO]->(e:Entity)
RETURN s.title AS section, t.id AS table, t.page AS page, t.box AS box, c.id AS summary_chunk,
       collect(DISTINCT e.name) AS entities, t.data_json AS rows;
