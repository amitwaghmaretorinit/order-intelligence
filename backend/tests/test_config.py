from oi.config import Settings
from oi.paths import REPO_ROOT


def test_settings_read_the_repository_root_env_file() -> None:
    env_files = Settings.model_config.get("env_file")
    assert isinstance(env_files, tuple)
    assert REPO_ROOT / ".env" in env_files


def test_backend_env_file_overrides_root() -> None:
    env_files = Settings.model_config.get("env_file")
    assert isinstance(env_files, tuple)
    assert env_files[-1] == REPO_ROOT / "backend" / ".env"
