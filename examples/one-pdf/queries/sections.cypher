MATCH (d:Document {id: 'VENDOR-REVIEW@1'})-[:HAS_SECTION]->(s:Section)
OPTIONAL MATCH (s)-[:HAS_CHUNK]->(c:Chunk)
OPTIONAL MATCH (s)-[:HAS_TABLE]->(t:Table)
OPTIONAL MATCH (s)-[:HAS_FIGURE]->(f:Figure)
RETURN s.order AS n, s.level AS level, s.page_start AS page, s.title AS section,
       count(DISTINCT c) AS chunks, count(DISTINCT t) AS tables, count(DISTINCT f) AS figures
ORDER BY n;
