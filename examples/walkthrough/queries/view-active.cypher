MATCH (ptr:ActivePointer {name: 'active'}) WITH ptr.release_id AS rid
MATCH p = (u:UseInstruction {release_id: rid})-[:FOR_FOOD|IN_MODE|FOR_APPLIANCE|STATED_IN]->()
RETURN p;
