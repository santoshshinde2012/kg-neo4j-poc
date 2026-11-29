MATCH (n)
WHERE any(l IN labels(n) WHERE l IN ['Document', 'Section', 'Chunk', 'Table', 'Figure', 'Entity', 'Mention', 'Community'])
RETURN labels(n)[0] AS label, count(*) AS nodes
ORDER BY label;
