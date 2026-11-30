MATCH p = (:Entity {name: 'Sensor-Y'})-[:SUPPLIES|SAME_AS*1..2]-(n:Entity)
WITH n, min(length(p)) AS hops
OPTIONAL MATCH (n)<-[:RESOLVES_TO]-(:Mention)<-[:HAS_MENTION]-(c:Chunk)
RETURN hops, n.name AS neighbour, n.type AS type, collect(DISTINCT c.id) AS evidence_chunks
ORDER BY hops, neighbour;
