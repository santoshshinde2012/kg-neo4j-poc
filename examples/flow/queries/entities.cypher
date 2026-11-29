MATCH (e:Entity)
WHERE coalesce(e.merged_into, '') = ''
RETURN e.type AS type, e.name AS name, e.mention_count AS mentions
ORDER BY type, name;
