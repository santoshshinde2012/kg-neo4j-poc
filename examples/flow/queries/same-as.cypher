MATCH (a:Entity)-[r:SAME_AS]->(b:Entity)
RETURN a.name AS from_name, b.name AS to_name, r.layer AS layer, r.confidence AS confidence;
