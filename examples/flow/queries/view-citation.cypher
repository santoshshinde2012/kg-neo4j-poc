MATCH p = (:Document {id: 'VENDOR-RISK-REVIEW@1'})-[:HAS_SECTION]->(s:Section)-[:HAS_CHUNK|HAS_TABLE]->()
WHERE s.title STARTS WITH '2. Spend by vendor'
RETURN p;
