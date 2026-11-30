MATCH p = (d:Document {id: 'VENDOR-REVIEW@1'})-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK|HAS_TABLE|HAS_FIGURE]->()
RETURN p;
