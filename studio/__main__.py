import os
import sys
from getpass import getpass

from waitress import serve

from . import create_app

if sys.stdin.isatty() and not os.getenv("OPENAI_API_KEY"):
    key = getpass("OpenAI API key (press Return for gallery only): ").strip()
    if key:
        os.environ["OPENAI_API_KEY"] = key

print("CharacterStudio • http://127.0.0.1:8765", flush=True)
serve(create_app(), host="127.0.0.1", port=8765, max_request_body_size=13 * 1024**2)
