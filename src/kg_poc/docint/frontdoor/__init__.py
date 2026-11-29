"""The front door: five jobs every file passes before a reader sees it.

True file type from the content (not the extension), a signature check for malware, a check for password protection,
duplicate removal, and archive expansion. Each job is its own small class behind ``IntakeCheck``, so a new job is
added to the list in the composition root without editing the others.
"""

from kg_poc.docint.frontdoor.checks import (
    IntakeCheck,
    MalwareSignatureCheck,
    PasswordProtectionCheck,
    SizeLimitCheck,
)
from kg_poc.docint.frontdoor.door import FrontDoor, Intake, sha256_of
from kg_poc.docint.frontdoor.types import MagicTypeDetector, TypeDetector

__all__ = [
    "FrontDoor",
    "Intake",
    "IntakeCheck",
    "MagicTypeDetector",
    "MalwareSignatureCheck",
    "PasswordProtectionCheck",
    "SizeLimitCheck",
    "TypeDetector",
    "sha256_of",
]
