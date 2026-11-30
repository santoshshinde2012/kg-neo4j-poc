MATCH p = (d:Document {id: 'VENDOR-REVIEW@1'})-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK]->(:Chunk)-[:HAS_MENTION]->(:Mention)-[:RESOLVES_TO]->(:Entity)
RETURN p;
