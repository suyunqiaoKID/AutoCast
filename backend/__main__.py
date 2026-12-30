"""Start a single loopback-only broadcast instance."""
import argparse
import asyncio
import os
from getpass import getpass

import uvicorn


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--control", action="store_true", help="Set an admin token interactively")
    parser.add_argument("--deepseek", action="store_true",
                        help="Enable metered DeepSeek commentary for this session")
    parser.add_argument("--audition", action="store_true",
                        help="Try one metered DeepSeek exchange on a simulated round and exit")
    parser.add_argument("--live", action="store_true",
                        help="Install or reuse the local CS2 observer CFG and start Live mode")
    parser.add_argument("--cs2-dir", help="Steam CS2 install directory or game/csgo/cfg")
    args = parser.parse_args()
    if args.cs2_dir and not args.live:
        parser.error("--cs2-dir requires --live")
    if args.live and args.audition:
        parser.error("--audition is a simulated round, not a live session")
    if args.live and not os.isatty(1) and not (
            os.getenv("AUTOCAST_ADMIN_TOKEN") and os.getenv("AUTOCAST_HUD_TOKEN")):
        parser.error("Live auto-setup needs a private terminal or preset admin and HUD tokens")
    if args.deepseek or args.audition:
        os.environ["AUTOCAST_DEEPSEEK"] = "1"
    if os.getenv("AUTOCAST_DEEPSEEK") == "1":
        if args.live or os.getenv("AUTOCAST_MODE") == "live":
            print("Live match summaries will be sent to DeepSeek. Use only with tournament permission.")
        print("DeepSeek enabled. Requests may incur API charges. Never paste a key in chat.")
        if not os.getenv("DEEPSEEK_API_KEY"):
            if not os.isatty(0):
                parser.error("Set DEEPSEEK_API_KEY when running without a terminal")
            key = getpass("DeepSeek API key (hidden, current process only): ").strip()
            if not key:
                parser.error("A key is required for --deepseek")
            os.environ["DEEPSEEK_API_KEY"] = key
    if args.audition:
        from .app.deepseek import run_audition
        raise SystemExit(asyncio.run(run_audition()))
    if args.control and not os.getenv("AUTOCAST_ADMIN_TOKEN"):
        secret = getpass("Local admin token (16+ ASCII characters): ")
        if len(secret) < 16 or not secret.isascii() or not secret.isprintable() or secret.strip() != secret:
            parser.error("Use at least 16 printable ASCII characters, without outer spaces")
        os.environ["AUTOCAST_ADMIN_TOKEN"] = secret
    value = os.getenv("AUTOCAST_PORT", "8000")
    if not value.isascii() or not value.isdigit() or len(value) > 5 or not 1 <= int(value) <= 65535:
        parser.error("AUTOCAST_PORT must be between 1 and 65535")
    port = int(value)
    if args.live:
        from .observer_setup import prepare_live
        try:
            prepare_live(args.cs2_dir, port)
        except (OSError, ValueError) as exc:
            parser.error(str(exc))
    print(f"Studio http://127.0.0.1:{port}/")
    print(f"HUD    http://127.0.0.1:{port}/?hud")
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=port, ws_max_size=4096,
                access_log=os.getenv("AUTOCAST_MODE") != "live")


if __name__ == "__main__":
    main()
