"""The catalog and the manual can disagree about which appliance the manual is for. Keep both and say so."""

from __future__ import annotations

from collections.abc import Sequence

from kg_poc.domain.model import Page
from kg_poc.ingest.catalog import CatalogEntry


class ApplianceNameAgreement:
    """Compares the 'Appliance:' line in the manual with the catalog; people decide which source wins."""

    def check(self, entry: CatalogEntry, pages: Sequence[Page]) -> list[str]:
        """Return the problems when the page names a different appliance than the catalog."""
        for page in pages:
            for line in page.text.splitlines():
                if line.strip().lower().startswith("appliance:"):
                    in_manual = line.split(":", 1)[1].strip()
                    if in_manual != entry.appliance.name:
                        return [
                            f"{entry.manual_id}@{entry.manual_version}: manual names '{in_manual}', catalog names "
                            f"'{entry.appliance.name}'; catalog identity used, manual text kept as evidence"
                        ]
                    return []
        return [f"{entry.manual_id}@{entry.manual_version}: no 'Appliance:' line found to compare with the catalog"]
