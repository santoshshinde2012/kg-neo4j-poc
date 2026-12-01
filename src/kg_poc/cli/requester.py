"""Who is asking: the signed-in user, or ``--user`` and ``--group`` (``KG_USER``, ``KG_GROUPS``) as stated.

``KG_AUTH`` picks the source. ``auto`` (the default) uses a stated name when one is given and the sign-in otherwise;
``oidc`` accepts only the sign-in; ``stated`` accepts only a typed name, for offline and development use. A stated
name is not proven, so it is labeled ``stated`` in the audit trail and a note says so on stderr.

Every command that reads the corpus for a person needs a requester. Without one nothing can be read, so the command
stops with a clear message instead of printing an empty answer.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from collections.abc import Callable

from kg_poc.auth.resolve import stated_requester
from kg_poc.config import ConfigError
from kg_poc.docint.access import Requester

USER_ENV = "KG_USER"
GROUPS_ENV = "KG_GROUPS"
SignedIn = Callable[[], Requester]


def add_requester_arguments(parser: argparse.ArgumentParser) -> None:
    """Add --user and --group to a command that reads the corpus."""
    parser.add_argument("--user", help=f"ask as this user, unverified (default: the sign-in, or ${USER_ENV})")
    parser.add_argument(
        "--group",
        action="append",
        default=None,
        help=f"a group of the stated user; repeat for more (default: ${GROUPS_ENV}, a comma-separated list)",
    )


def attach_sign_in(args: argparse.Namespace, mode: str, signed_in: SignedIn) -> None:
    """Give the command its identity source: the ``KG_AUTH`` mode and the signed-in requester (read on demand)."""
    args.auth_mode = mode
    args.signed_in = signed_in


def _local_account() -> str:
    try:
        return getpass.getuser()
    except (KeyError, OSError):
        return "unknown"


def requester_from(args: argparse.Namespace) -> Requester:
    """The requester of this command, or an error that says how to name one."""
    mode = getattr(args, "auth_mode", "stated")
    user = (getattr(args, "user", None) or os.environ.get(USER_ENV, "")).strip()
    if user and mode == "oidc":
        raise ConfigError(
            f"KG_AUTH=oidc accepts only a signed-in identity; remove --user and {USER_ENV}, "
            "and sign in with ./run.sh auth login"
        )
    if user:
        groups = getattr(args, "group", None)
        if groups is None:
            groups = os.environ.get(GROUPS_ENV, "").split(",")
        print(
            f"note: asking as '{user}' as stated (not verified; offline and development use). "
            "Sign in with ./run.sh auth login for a checked identity.",
            file=sys.stderr,
        )
        return stated_requester(user, groups, _local_account())
    signed_in: SignedIn | None = getattr(args, "signed_in", None)
    if mode == "stated" or signed_in is None:
        raise ConfigError(
            f"who is asking? Give --user NAME and, for each group, --group NAME (or set {USER_ENV} and {GROUPS_ENV}). "
            "Documents are readable only by the groups and users named in their access rules."
        )
    return signed_in()
