MATCH (p:Passage {release_id: 'R0001'})
RETURN p.passage_id AS passage, p.kind AS kind, p.page AS page,
       p.section AS section, p.row AS row, p.text AS text
ORDER BY passage;
