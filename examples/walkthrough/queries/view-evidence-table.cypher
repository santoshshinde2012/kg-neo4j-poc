MATCH (u:UseInstruction {release_id: 'R0001', accessory: 'Wire rack'})
MATCH (ev:Passage {release_id: u.release_id, passage_id: u.passage_id})
RETURN u.assertion_id AS assertion, u.passage_id AS passage_id, u.temperature_text + ' ' + u.unit AS temperature, ev.text AS passage_text;
