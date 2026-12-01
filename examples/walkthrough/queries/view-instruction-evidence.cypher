MATCH p = (u:UseInstruction {release_id: 'R0001', accessory: 'Wire rack'})-[:FOR_FOOD|IN_MODE|FOR_APPLIANCE|STATED_IN]->()
MATCH (ev:Passage {release_id: u.release_id, passage_id: u.passage_id})
RETURN p, ev;
