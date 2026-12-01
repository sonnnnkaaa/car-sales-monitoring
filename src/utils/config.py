from pathlib import Path
import yaml


# Root directory
ROOT_DIR = Path(__file__).resolve().parents[2]

# Configuration
CONFIG_PATH = ROOT_DIR / "config" / "config.yaml"


def load_config() -> dict:
    """Load project configuration from YAML file."""

    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    return config


def get_path(relative_path: str) -> Path:
    """Convert a relative project path to an absolute path."""

    return ROOT_DIR / relative_path
