SHOW INDEXES YIELD name, type, labelsOrTypes, properties, state
WHERE labelsOrTypes[0] IN ['Document', 'Section', 'Chunk', 'Table', 'Figure', 'Form', 'Mention', 'Entity', 'Community']
  AND type <> 'LOOKUP'
RETURN name, type, labelsOrTypes AS on, properties, state
ORDER BY name;
