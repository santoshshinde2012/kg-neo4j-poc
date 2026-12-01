MATCH p = (a:Appliance {release_id: 'R0001', id: 'TO-100'})-[]-(x {release_id: 'R0001'})
RETURN p;
