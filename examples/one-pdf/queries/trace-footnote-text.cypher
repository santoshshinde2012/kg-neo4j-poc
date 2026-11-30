MATCH (c:Chunk {id: 'VENDOR-REVIEW@1:c004'})
RETURN c.id AS chunk, c.page AS page, c.text AS text;
