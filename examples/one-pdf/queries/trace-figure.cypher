MATCH (s:Section)-[:HAS_FIGURE]->(f:Figure)
MATCH (c:Chunk)-[:SUMMARIZES]->(f)
RETURN s.title AS section, f.id AS figure, f.page AS page, f.box AS box, f.quality AS quality,
       f.data_json AS data, c.id AS summary_chunk;
