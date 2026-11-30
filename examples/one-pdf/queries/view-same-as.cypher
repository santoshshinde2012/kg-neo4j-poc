MATCH p = (:Mention)-[:RESOLVES_TO]->(:Entity)-[:SAME_AS]-(:Entity)<-[:RESOLVES_TO]-(:Mention)
RETURN p;
