"""Default constants for Nerdit configuration."""

from pathlib import Path

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 9321
DEFAULT_DATA_DIR = Path("~/.nerdit")
DEFAULT_DB_NAME = "nerdit.db"
DEFAULT_PID_FILE = "nerditd.pid"
DEFAULT_LOG_LEVEL = "info"

DEFAULT_IMAGE = "nerdit-runtime:0.1"
DEFAULT_RUNTIME = "docker"
DEFAULT_CACHE_DIR = "~/.nerdit/cache"

DEFAULT_PRIORITY = 5
DEFAULT_MAX_CONCURRENT_JOBS = 0  # 0 = auto (number of GPUs)
DEFAULT_TIMEOUT = 0  # 0 = no timeout
DEFAULT_MAX_RETRIES = 3

DEFAULT_MONITOR_INTERVAL = 5  # seconds
DEFAULT_GPU_TEMP_WARNING = 80  # °C
DEFAULT_GPU_TEMP_CRITICAL = 90  # °C

DAEMON_URL = f"http://{DEFAULT_HOST}:{DEFAULT_PORT}"

# Upload / ZIP constants (v0.2)
DEFAULT_UPLOAD_DIR = Path("~/.nerdit/uploads")
DEFAULT_MAX_UPLOAD_BYTES = 500 * 1024 * 1024  # 500 MB
UPLOAD_WARNING_BYTES = 100 * 1024 * 1024  # 100 MB
ZIP_EXCLUDE_PATTERNS = {".git", "data/", "*.pyc", "__pycache__", ".venv", "node_modules"}
