MATCH (c:Chunk)
WHERE c.embedding IS NOT NULL
RETURN c;
