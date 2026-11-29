MATCH (c:Chunk {id: 'ACME-SUPPLY@2:c003'})
RETURN c.id AS chunk, c.embedding_model AS model, size(c.embedding) AS dimensions, [x IN c.embedding[0..8] | round(x * 1000) / 1000] AS first_values;
