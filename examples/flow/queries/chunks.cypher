MATCH (c:Chunk)
WHERE c.doc_id = 'VENDOR-RISK-REVIEW@1'
RETURN c.id AS chunk, c.kind AS kind, c.page AS page, c.context_line AS where_am_i
ORDER BY c.order;
