MATCH (c:Chunk {id: 'VENDOR-REVIEW@1:c004'})-[:HAS_MENTION]->(m:Mention)-[:RESOLVES_TO]->(e:Entity)
OPTIONAL MATCH (e)-[s:SAME_AS]->(canonical:Entity)
RETURN m.name AS mention, e.name AS entity, e.merged_into AS merged_into,
       canonical.name AS same_as, s.layer AS layer, s.confidence AS confidence
ORDER BY entity;
