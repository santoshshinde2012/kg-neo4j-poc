MATCH (c:Chunk {id: 'ACME-SUPPLY@2:c004'})
RETURN c.id AS chunk, c.text AS text_as_stored;
