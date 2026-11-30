MATCH (e:Entity)
RETURN e.type AS type, e.name AS name, e.mention_count AS mentions, coalesce(e.merged_into, '') AS merged_into
ORDER BY type, name;
