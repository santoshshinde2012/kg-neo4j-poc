MATCH p = (u:UseInstruction)-[:FOR_FOOD|IN_MODE|FOR_APPLIANCE|STATED_IN]->()
WHERE u.release_id IN ['R0001', 'R0002', 'R0003']
RETURN p;
