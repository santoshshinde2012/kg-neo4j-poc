MATCH p1 = (:Document {id: 'VENDOR-REVIEW@1'})-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK]->(c:Chunk {id: 'VENDOR-REVIEW@1:c009'})
MATCH p2 = (c)-[:HAS_MENTION]->(:Mention)-[:RESOLVES_TO]->(:Entity {name: 'Orion Ltd'})-[:SUPPLIES]->(:Entity {name: 'Sensor-Y'})
RETURN p1, p2;
