"""Who is asking: the ``--user`` and ``--group`` options, with ``KG_USER`` and ``KG_GROUPS`` as the default.

Every command that reads the corpus for a person needs a requester. Without one nothing can be read, so the command
stops with a clear message instead of printing an empty answer.
"""

from __future__ import annotations

import argparse
import os

from kg_poc.config import ConfigError
from kg_poc.docint.access import Requester

USER_ENV = "KG_USER"
GROUPS_ENV = "KG_GROUPS"


def add_requester_arguments(parser: argparse.ArgumentParser) -> None:
    """Add --user and --group to a command that reads the corpus."""
    parser.add_argument("--user", help=f"who is asking (default: ${USER_ENV})")
    parser.add_argument(
        "--group",
        action="append",
        default=None,
        help=f"a group the user belongs to; repeat for more (default: ${GROUPS_ENV}, a comma-separated list)",
    )


def requester_from(args: argparse.Namespace) -> Requester:
    """The requester of this command, or a ConfigError that says how to name one."""
    user = (getattr(args, "user", None) or os.environ.get(USER_ENV, "")).strip()
    if not user:
        raise ConfigError(
            f"who is asking? Give --user NAME and, for each group, --group NAME (or set {USER_ENV} and {GROUPS_ENV}). "
            "Documents are readable only by the groups and users named in their access rules."
        )
    groups = getattr(args, "group", None)
    if groups is None:
        groups = os.environ.get(GROUPS_ENV, "").split(",")
    return Requester.of(user, groups)
