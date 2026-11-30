MATCH (c:Community)
OPTIONAL MATCH (e:Entity)-[:IN_COMMUNITY]->(c)
RETURN c.id AS community, c.title AS title, count(e) AS entities
ORDER BY community;
