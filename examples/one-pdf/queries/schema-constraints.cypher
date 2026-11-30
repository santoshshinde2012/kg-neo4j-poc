SHOW CONSTRAINTS YIELD name, type, labelsOrTypes, properties
WHERE labelsOrTypes[0] IN ['Document', 'Section', 'Chunk', 'Table', 'Figure', 'Form', 'Mention', 'Entity', 'Community']
RETURN name, type, labelsOrTypes AS on, properties
ORDER BY name;
