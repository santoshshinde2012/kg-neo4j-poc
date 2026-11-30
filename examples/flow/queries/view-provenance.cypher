MATCH p = (:Document)-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK]->(:Chunk {id: 'VENDOR-RISK-REVIEW@1:c007'})
RETURN p;
