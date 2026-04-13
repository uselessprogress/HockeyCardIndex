"""
Pluggable card-database lookup layer.

The base CardAPIClient returns None for every lookup (no-op).
Drop in a subclass (e.g. TCDBClient) when an API key / integration is ready.

Lookup return shape:
    {
        "tcdb_id":          int | None,
        "estimated_value":  float | None,
        "confirmed_player": str | None,   # canonical name from external DB
        "set_name":         str | None,   # e.g. "Series 1"
        "series":           str | None,   # e.g. "Series 2"
        "parallel":         str | None,   # e.g. "Gold Foil", "Electric Ice"
    }
"""


class CardAPIClient:
    """Base class — no-op implementation used until a real client is configured."""

    def lookup(
        self,
        player: str,
        season: str,
        brand: str,
        card_number: str,
    ) -> dict | None:
        """Return enrichment data for a card, or None if not found / not configured."""
        return None

    def is_available(self) -> bool:
        """Return True if this client has credentials and can make requests."""
        return False


class TCDBClient(CardAPIClient):
    """
    Stub for future TCDB (Trading Card Database) integration.

    TCDB does not currently have a widely-documented public REST API.
    When an integration path is established (API key, CSV download, or
    scraping endpoint), implement lookup() here.
    """

    BASE_URL = "https://www.tcdb.com/api/"

    def __init__(self, api_key: str):
        self.api_key = api_key

    def is_available(self) -> bool:
        return bool(self.api_key)

    def lookup(self, player, season, brand, card_number) -> dict | None:
        # TODO: implement TCDB API call once endpoint is documented
        # Expected: GET /search?player=...&season=...&brand=...&number=...
        return None


def get_default_client() -> CardAPIClient:
    """Return the best available client (stub until configured)."""
    return CardAPIClient()
