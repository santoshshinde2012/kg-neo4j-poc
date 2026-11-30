MATCH p = (d:Document)-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK|HAS_TABLE|HAS_FIGURE]->()
RETURN p;
