MATCH p = (:Entity {name: 'Sensor-Y'})-[:SUPPLIES|SAME_AS*1..2]-(:Entity)
RETURN p;
