"""Constants for the ViewSonic Controller integration."""

from . import lfd

DOMAIN = "viewsonic_controller"

# Config entry keys (the names are stored in existing entries, so don't rename them)
CONF_HOST = "host"
CONF_NAME = "name"
CONF_MODEL = "model"
CONF_REDUCE_TRAFFIC = "reduce traffic"
CONF_MAC = "mac"

DEFAULT_NAME = "ViewSonic"
DEFAULT_PROJECTOR_MODEL = "unknown"
DEFAULT_DISPLAY_MODEL = "display-unknown"

# Projector model -> supported sources (names from projector.SOURCES)
PROJECTOR_MODELS = {
    "unknown": [
        "Component",
        "Composite",
        "DVI",
        "HDMI1",
        "HDMI2",
        "HDMI3",
        "HDMI4/MHL",
        "HDbaseT",
        "LAN/WiFi",
        "S-Video",
        "SmartSystem",
        "USB-C",
        "USB1",
        "USB2",
        "USBDisplay",
        "VGA1",
        "VGA2",
    ],
    "ls510w": ["HDMI1", "VGA1"],
    "ls510wh": ["HDMI1"],
    "ls560w": ["HDMI1", "VGA1"],
    "ls560wh": ["HDMI1"],
    "ls610hdh": ["HDMI1", "HDMI2"],
    "ls610wh": ["HDMI1", "HDMI2"],
    "ls832wu": ["HDMI1", "HDMI2", "VGA1"],
    "pa504w": ["Composite", "HDMI1", "HDMI2", "VGA1"],
    "pa700s": ["HDMI1", "HDMI2", "USB1", "VGA1"],
    "pa700w": ["HDMI1", "HDMI2", "USB1", "VGA1"],
    "pa700x": ["HDMI1", "HDMI2", "USB1", "VGA1"],
    "ps502w": ["HDMI1", "HDMI2", "USB1", "VGA1"],
    "ps502x": ["HDMI1", "HDMI2", "USB1", "VGA1"],
    "px701-4ke": ["HDMI1", "HDMI2"],
    "px704hd": ["HDMI1", "HDMI2"],
    "px728-4k": ["HDMI1", "HDMI2", "USB-C"],
    "px748-4k": ["HDMI1", "HDMI2", "USB-C"],
    "px749-4k": ["HDMI1", "HDMI2", "USB-C"],
}

# Commercial display (CDE/LFD series) model -> input codes (from lfd.INPUTS),
# used if the display can't report its inputs itself
DISPLAY_MODELS = {
    "cde75g3-1c": ["004", "014", "024", "019", "006", "008"],
    "display-unknown": list(lfd.INPUTS),
}

MODELS = [*PROJECTOR_MODELS, *DISPLAY_MODELS]

# Polling interval in seconds, normal and with "reduce traffic" enabled
UPDATE_INTERVAL = 5
SLOW_UPDATE_INTERVAL = 30

# Settings of displays are polled every n-th update (always when reducing traffic)
SETTINGS_POLL_EVERY = 6

# Seconds to wait for a reply
TIMEOUT = 5.0

# Seconds to keep an optimistic power state after turning a device on/off, as
# displays take a while to wake up and projectors to warm up / cool down
DISPLAY_POWER_GRACE = 30
PROJECTOR_POWER_GRACE = 60


def is_display(model: str | None) -> bool:
    return model in DISPLAY_MODELS


def host_unique_id(host: str) -> str:
    """Unique ID of the device (and prefix of its entities) for a host."""
    return f"viewsonic_{host.replace('.', '_')}"
