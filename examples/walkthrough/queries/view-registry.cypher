MATCH (r:Release)
OPTIONAL MATCH (ptr:ActivePointer {name: 'active', release_id: r.id})
RETURN r.id AS release, r.status AS status, r.dataset AS dataset, ptr IS NOT NULL AS pointer_here
ORDER BY release;
