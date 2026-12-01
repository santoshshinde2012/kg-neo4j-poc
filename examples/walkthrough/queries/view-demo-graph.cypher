MATCH (food:Food {name: 'Chicken wings', release_id: 'R0001'})
MATCH (mode:Mode {name: 'Convection', release_id: 'R0001'})
MATCH p = (u:UseInstruction {release_id: 'R0001'})-[:FOR_FOOD|IN_MODE|FOR_APPLIANCE|STATED_IN]->()
WHERE (u)-[:FOR_FOOD]->(food) AND (u)-[:IN_MODE]->(mode)
RETURN p;
