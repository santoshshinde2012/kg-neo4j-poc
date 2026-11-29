"""One icon per concept, everywhere.

Every figure asks for an icon by concept key, never by raw icon name. `tests/unit/test_docs.py` checks that no two
concepts share an icon, so the same picture always means the same thing across the README and the docs.
Icons are Tabler (MIT), vendored in assets/vendor/tabler-icons.
"""

from __future__ import annotations

CONCEPTS: dict[str, str] = {
    # the ask path
    "question": "help-circle",
    "graph": "topology-star-3",
    "passage": "file-text",
    "support": "shield-check",
    "answer": "message-circle",
    "ask": "message-question",
    # answer statuses
    "needs-context": "checklist",
    "ambiguous": "tag",
    "unknown-name": "zoom-question",
    "not-found": "search-off",
    "withheld": "eye-off",
    "evidence-unavailable": "database-off",
    "unsupported": "message-off",
    # releases
    "release": "package-export",
    "manual": "book",
    "candidate": "git-branch",
    "gates": "clipboard-check",
    "live": "rocket",
    "rollback": "arrow-back-up",
    "kept-out": "ban",
    "pointer": "pin",
    "pass": "circle-check",
    "fail": "circle-x",
    "held": "alert-triangle",
    # the six gates
    "gate-coverage": "files",
    "gate-review": "clipboard-list",
    "gate-integrity": "schema",
    "gate-alignment": "git-compare",
    "gate-visibility": "file-search",
    "gate-golden": "flag-3",
    # the graph model
    "instruction": "table",
    "appliance": "cooker",
    "food": "chef-hat",
    "mode": "wind",
    "feature": "bolt",
    "vocabulary": "category-2",
    # the use case
    "accessory": "tools-kitchen-2",
    "region": "world",
    "footnote": "notes",
    "version": "versions",
    "markdown": "markdown",
    "pdf": "file-type-pdf",
    "image": "photo",
    "unreadable": "photo-off",
    "split-table": "layout-list",
    # extraction and ingest
    "ingest": "file-import",
    "table-guide": "table-column",
    "consolidate": "layers-intersect",
    "validate": "filter",
    "resolve": "zoom-check",
    "discover": "folder-search",
    "ocr": "scan-eye",
    "permission": "lock",
    "validity": "clock",
    "dry-run": "report-search",
    # the machine
    "core": "box",
    "ports": "plug",
    "registry": "history",
    "release-manager": "git-merge",
    "database": "database",
    "files": "folder",
    "memory": "cpu",
    "runner": "terminal-2",
    "cli": "device-desktop",
    "host": "device-laptop",
    "loopback": "home",
    "container": "server",
    "cluster": "server-2",
    # operations
    "config": "settings",
    "shell-var": "code",
    "env-file": "file-settings",
    "default": "adjustments",
    "health": "heart-rate-monitor",
    "backup": "device-floppy",
    "restore": "restore",
    "unreachable": "plug-x",
    "memory-limit": "memory",
    "cpu-limit": "cpu-2",
    "process-limit": "list-numbers",
    "no-privileges": "shield-half",
    "tls": "shield-lock",
    "stop-grace": "clock-stop",
    "logs": "logs",
    "secrets": "key",
    "roles": "users",
    "metrics": "chart-line",
    "offline": "cloud-off",
    # tests and extending
    "contracts": "checks",
    "unit-tests": "flask",
    "integration-tests": "plug-connected",
    "swap": "arrows-exchange",
    "demo": "player-play",
    "check": "microscope",
    "reset": "refresh",
    "dataset": "folders",
    "production": "building",
    "login": "user",
    "hosted": "cloud",
    "constraints": "database-search",
    "seed": "database-import",
    # how Neo4j holds the data
    "node": "circle-dot",
    "label": "tags",
    "relationship": "link",
    "property": "list-details",
    "indexes": "list-search",
    "full-text": "search",
    "atomic-switch": "switch-horizontal",
    "release-tag": "bookmark",
    "vector": "vector",
    "algorithms": "chart-dots-3",
    # states and steps of a running system
    "stopped": "player-stop",
    "discarded": "trash",
    "retry": "repeat",
    "archive": "archive",
    "release-notes": "file-description",
}


def icon_name(key: str) -> str:
    try:
        return CONCEPTS[key]
    except KeyError:
        raise KeyError(f"unknown concept {key!r}; add it to scripts/visuals/concepts.py") from None
