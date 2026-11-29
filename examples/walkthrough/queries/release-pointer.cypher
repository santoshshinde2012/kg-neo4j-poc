MATCH (r:Release)
OPTIONAL MATCH (ptr:ActivePointer {name: 'active', release_id: r.id})
RETURN r.id AS release, r.dataset AS dataset, r.status AS status, ptr IS NOT NULL AS readers_use_it
ORDER BY release;
MATCH (ptr:ActivePointer {name: 'active'})
RETURN ptr.release_id AS active_release, ptr.previous_release_id AS previous_release;
