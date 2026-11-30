MATCH (a:Entity)-[s:SAME_AS]->(b:Entity)
RETURN a.name AS merged, b.name AS into, s.layer AS layer, s.confidence AS confidence, s.method AS method, s.status AS status, s.decided_by AS decided_by;
