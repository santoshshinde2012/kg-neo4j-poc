MATCH (c:Chunk {id: 'VENDOR-REVIEW@1:c009'})
RETURN c.id AS chunk, c.embedding_model AS model, size(c.embedding) AS dimensions,
       [x IN c.embedding[0..6] | round(x * 1000) / 1000] AS first_values;
