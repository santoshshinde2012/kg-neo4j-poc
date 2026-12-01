CYPHER 25 MATCH (p:Passage)
SEARCH p IN (FULLTEXT INDEX passage_text FOR 'bagel OR toast' LIMIT 10) SCORE AS score
WHERE p.release_id = 'R0001'
RETURN p.passage_id AS passage, round(score, 3) AS score, p.kind AS kind, left(p.text, 90) AS text
ORDER BY score DESC, passage LIMIT 5;
