"""Shell for address-to-precinct lookup.

This module is a placeholder. The actual implementation will depend on
how Travis County maps addresses to precincts (e.g., a geocoding API,
a local shapefile/CSV, or the county's own lookup service).
"""


def lookup_precinct(address: str) -> str | None:
    """Given a street address, return the precinct number.

    Returns None if the precinct cannot be determined.

    TODO: Implement actual lookup. Options include:
      - Travis County GIS API
      - Local shapefile with precinct boundaries + geocoding
      - CSV mapping of address ranges to precincts
      - Texas Secretary of State voter lookup
    """
    # SHELL: return None until real implementation is wired up
    return None
