MATCH (d:Document {id: 'VENDOR-REVIEW@1'})
RETURN d.id AS id, d.type AS type, d.parser AS parser, d.valid_from AS valid_from, substring(d.sha256, 0, 12) AS sha256, d.path AS path;
