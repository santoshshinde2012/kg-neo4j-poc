SHOW INDEXES YIELD name, type, labelsOrTypes, state
WHERE type IN ['VECTOR', 'FULLTEXT'] AND labelsOrTypes IN [['Chunk'], ['Entity']]
RETURN name, type, labelsOrTypes AS on, state
ORDER BY name;
