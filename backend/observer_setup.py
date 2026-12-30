"""Prepare the same-machine CS2 observer. Never edit another integration."""
import os
import re
import secrets
from pathlib import Path

FILENAME = "gamestate_integration_autocaster.cfg"
TEMPLATE = Path(__file__).resolve().parents[1] / "configs" / (FILENAME + ".example")
DEFAULT_GAME = "Counter-Strike Global Offensive"


def locate_cfg(directory=None):
    if directory:
        root = Path(directory.strip().strip('"')).expanduser()
    else:
        root = Path(os.getenv("ProgramFiles(x86)", r"C:\Program Files (x86)"))
        root = root / "Steam" / "steamapps" / "common" / DEFAULT_GAME
    for path in (root / "game/csgo/cfg", root):
        if path.is_dir() and [p.lower() for p in path.parts[-3:]] == ["game", "csgo", "cfg"]:
            return path.resolve()
    raise ValueError("CS2 not found. Use --cs2-dir with the folder opened by Steam > Browse local files.")


def configure_gsi(directory, port, token=None):
    """Reuse a verified local CFG, or exclusively create one with a private token."""
    path = directory / FILENAME
    template = TEMPLATE.read_text(encoding="ascii").replace("127.0.0.1:8000/", f"127.0.0.1:{port}/")
    placeholder = "REPLACE_WITH_PRIVATE_GSI_TOKEN"
    if path.is_symlink():
        raise ValueError("Refusing a linked GSI file")
    if path.exists():
        existing = path.read_text(encoding="ascii")
        match = re.fullmatch(re.escape(template).replace(placeholder, r"([a-zA-Z0-9_-]{16,128})"), existing)
        if not match or match[1] == placeholder or (token and not secrets.compare_digest(token, match[1])):
            raise ValueError("Different AutoCaster CFG or port. Check AUTOCAST_PORT and the existing CFG. No changes made.")
        return match[1], False
    token = token or secrets.token_urlsafe(32)
    if token == placeholder or not re.fullmatch(r"[a-zA-Z0-9_-]{16,128}", token):
        raise ValueError("Use 16-128 URL-safe characters for AUTOCAST_GSI_TOKEN")
    with open(path, "x", encoding="ascii", newline="\n", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
        f.write(template.replace(placeholder, token))
    return token, True


def prepare_live(directory, port):
    os.environ["AUTOCAST_MODE"] = "live"
    directory = locate_cfg(directory or os.getenv("AUTOCAST_CS2_DIR"))
    private = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if private and private in (os.getenv("AUTOCAST_GSI_TOKEN"), os.getenv("AUTOCAST_ADMIN_TOKEN"),
                                os.getenv("AUTOCAST_HUD_TOKEN")):
        raise ValueError("Use separate local tokens and DeepSeek API key")
    token, created = configure_gsi(directory, port, os.getenv("AUTOCAST_GSI_TOKEN"))
    os.environ["AUTOCAST_GSI_TOKEN"] = token
    print("已创建观战配置，请重启 CS2 观战客户端。" if created else "已复用观战配置，可直接接收正在进行的比赛。")
    print("请使用授权观战席或 CSTV。不要在直播画面中展示此终端。")
    for role, label in (("ADMIN", "管理令牌"), ("HUD", "HUD 令牌")):
        key = f"AUTOCAST_{role}_TOKEN"
        if not os.getenv(key):
            os.environ[key] = secrets.token_urlsafe(24)
            print(f"{label}（本次启动有效） {os.environ[key]}")
