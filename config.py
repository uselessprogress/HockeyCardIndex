import os

# ---------------------------------------------------------------------------
# Theme colors (matches HockeyCardInventory visual style)
# ---------------------------------------------------------------------------
BG      = "#0f0f1a"   # main window background
BG2     = "#1a1a2e"   # panel/card background
BG3     = "#16213e"   # slightly lighter panel
ACCENT  = "#00d4aa"   # teal accent
TEXT    = "#e0e0e0"   # primary text
MUTED   = "#888888"   # secondary/placeholder text
DANGER  = "#ff6b6b"   # delete / error
WARNING = "#ffaa44"   # warning / no API key
SUCCESS = "#44cc88"   # save confirmed / field populated
BORDER  = "#3a3a5c"   # widget borders
ENTRY_BG        = "#0d1b2a"   # entry field background
ENTRY_POPULATED = "#0d2a1e"   # green tint for auto-filled fields

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
DB_PATH      = os.path.join(_BASE_DIR, "inventory.db")
CAPTURES_DIR = os.path.join(_BASE_DIR, "captures")

os.makedirs(CAPTURES_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Anthropic API key
# ---------------------------------------------------------------------------
def load_api_key() -> str | None:
    """
    Returns the Anthropic API key if available, else None.
    Checks (in order):
      1. ANTHROPIC_API_KEY environment variable
      2. .env file in the project directory
    """
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        return key

    env_file = os.path.join(_BASE_DIR, ".env")
    if os.path.isfile(env_file):
        with open(env_file) as f:
            for line in f:
                line = line.strip()
                if line.startswith("ANTHROPIC_API_KEY"):
                    parts = line.split("=", 1)
                    if len(parts) == 2:
                        return parts[1].strip().strip('"').strip("'")
    return None


API_KEY: str | None = load_api_key()
API_KEY_AVAILABLE: bool = bool(API_KEY)
