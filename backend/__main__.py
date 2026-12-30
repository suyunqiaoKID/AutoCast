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
    args = parser.parse_args()
    if args.deepseek or args.audition:
        os.environ["AUTOCAST_DEEPSEEK"] = "1"
    if os.getenv("AUTOCAST_DEEPSEEK") == "1":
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
    print(f"Studio http://127.0.0.1:{port}/")
    print(f"HUD    http://127.0.0.1:{port}/?hud")
    uvicorn.run("backend.app.main:app", host="127.0.0.1", port=port, ws_max_size=4096)


if __name__ == "__main__":
    main()
