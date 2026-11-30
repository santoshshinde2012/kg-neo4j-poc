MATCH p = (:Document {id: 'VENDOR-REVIEW@1'})-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK|HAS_TABLE|HAS_FIGURE]->()
RETURN p
UNION
MATCH p = (:Document {id: 'VENDOR-REVIEW@1'})-[:HAS_SECTION]->(:Section)-[:HAS_CHUNK]->(:Chunk)-[:HAS_MENTION]->(:Mention)-[:RESOLVES_TO]->(:Entity)
RETURN p
UNION
MATCH p = (:Entity)-[:SUPPLIES|SAME_AS]->(:Entity)
RETURN p
UNION
MATCH p = (:Entity)-[:IN_COMMUNITY]->(:Community)
RETURN p;
