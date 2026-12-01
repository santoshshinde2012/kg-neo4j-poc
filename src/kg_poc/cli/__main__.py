"""``python -m kg_poc.cli`` runs the command line, as it did when ``cli`` was one module."""

from __future__ import annotations

import sys

from kg_poc.cli import main

sys.exit(main())
