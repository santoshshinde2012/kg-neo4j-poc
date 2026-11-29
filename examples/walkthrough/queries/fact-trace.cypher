MATCH (u:UseInstruction {release_id: 'R0001'})-[:FOR_APPLIANCE]->(a),
      (u)-[:FOR_FOOD]->(f),
      (u)-[:IN_MODE]->(m),
      (u)-[:STATED_IN]->(d)
RETURN u.row AS row, u.assertion_id AS instruction, u.passage_id AS passage,
       a.id AS appliance, f.id AS food, m.id AS mode, d.version_id AS manual,
       u.temperature_text + ' ' + u.unit AS temperature, u.accessory AS accessory
ORDER BY row;
