CALL db.schema.nodeTypeProperties() YIELD nodeLabels, propertyName
WHERE nodeLabels[0] IN ['Document', 'Section', 'Chunk', 'Table', 'Figure', 'Mention', 'Entity', 'Community']
RETURN nodeLabels[0] AS label, collect(propertyName) AS properties
ORDER BY label;
