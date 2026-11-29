MATCH (n {release_id: 'R0001'})
WHERE n:Appliance OR n:Feature OR n:Food OR n:Mode OR n:Manual OR n:UseInstruction
RETURN labels(n)[0] AS label, count(*) AS nodes
ORDER BY label;
