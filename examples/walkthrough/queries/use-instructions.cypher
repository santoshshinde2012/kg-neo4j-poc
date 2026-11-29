MATCH (u:UseInstruction {release_id: 'R0001'})-[:FOR_APPLIANCE]->(a),
      (u)-[:FOR_FOOD]->(f),
      (u)-[:IN_MODE]->(m)
RETURN a.name AS appliance, f.name AS food, m.name AS mode,
       u.temperature_text + ' ' + u.unit AS temperature,
       u.accessory AS accessory, u.doc_version_id AS manual,
       u.page AS page, u.row AS row
ORDER BY row;
