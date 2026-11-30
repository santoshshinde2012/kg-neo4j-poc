MATCH (n)
WHERE n:Document OR n:GraphRun
RETURN n;
