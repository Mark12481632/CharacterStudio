import argparse
import fcntl
import os
import sys
import warnings
from getpass import GetPassWarning, getpass

from waitress import serve

from . import create_app, keyfile, storage

parser = argparse.ArgumentParser()
parser.add_argument(
    "command", choices=["setup", "rollback", "serve", "key"], default="serve", nargs="?"
)
args = parser.parse_args()
warnings.simplefilter("error", GetPassWarning)

if args.command == "key":
    if not sys.stdin.isatty():
        parser.error("Use an interactive local Terminal.")
    try:
        keyfile.save(keyfile.KEY_FILE, getpass("OpenAI API key (hidden): "))
    except ValueError, OSError, EOFError:
        parser.error("Cannot save key. Check the key and directory permissions.")
    print(f"Saved {keyfile.KEY_FILE}. Restart CharacterStudio to use it.")
    sys.exit()

# Setup, rollback and the server must never share an active store.
storage.ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
process_lock = (storage.ROOT / ".studio.lock").open("a")
try:
    fcntl.flock(process_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    parser.error("CharacterStudio is already running. Stop it first.")

if args.command != "serve":
    if not sys.stdin.isatty():
        parser.error("Use an interactive local Terminal.")
    try:
        if args.command == "setup":
            password = getpass("Temporary password for mdr: ")
            if password != getpass("Repeat temporary password: "):
                parser.error("Passwords did not match.")
            storage.setup(storage.ROOT, password)
            print("Setup complete. Start CharacterStudio and sign in as mdr.")
        else:
            if (
                input(
                    "Stop the server first. Type ROLLBACK to archive all accounts and return to the original library: "
                )
                != "ROLLBACK"
            ):
                parser.error("Rollback cancelled.")
            storage.rollback(storage.ROOT)
            print("Accounts archived. Run the previous release.")
    except ValueError as error:
        parser.error(str(error))
    sys.exit()

if not (storage.ROOT / "accounts/users.sqlite").is_file():
    parser.error(
        "Stop the server, back up instance and run python -m studio setup first."
    )
if not os.getenv("OPENAI_API_KEY"):
    try:
        key = keyfile.load(keyfile.KEY_FILE)
    except ValueError, OSError:
        parser.error(
            "Cannot read private key file. Run python -m studio key to replace it."
        )
    if not key and sys.stdin.isatty():
        key = getpass("OpenAI API key (press Return for gallery only): ").strip()
    if key:
        os.environ["OPENAI_API_KEY"] = key

print("CharacterStudio • http://127.0.0.1:8765", flush=True)
serve(create_app(), host="127.0.0.1", port=8765, max_request_body_size=13 * 1024**2)
