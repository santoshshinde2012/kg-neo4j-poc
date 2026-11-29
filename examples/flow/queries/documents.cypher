MATCH (d:Document)
RETURN d.id AS id, d.type AS type, d.parser AS parser, d.valid_from AS valid_from, d.valid_to AS valid_to, substring(d.sha256, 0, 12) AS sha256
ORDER BY id;
