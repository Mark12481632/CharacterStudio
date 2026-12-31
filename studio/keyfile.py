"""Optional per-macOS-user key, outside the application and its backups."""

import os
import stat
from pathlib import Path
from tempfile import NamedTemporaryFile

KEY_FILE = Path.home() / ".config" / "characterstudio" / "openai-key"


def validate(value):
    value = value.strip()
    if not value or not value.isascii() or not value.isprintable() or " " in value:
        raise ValueError("Enter one non-empty API key without spaces.")
    return value


def save(path, value):
    key = validate(value)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as temporary:
        name = Path(temporary.name)
        try:
            temporary.write(key + "\n")
            temporary.flush()
            name.replace(path)
        finally:
            name.unlink(missing_ok=True)


def load(path):
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return ""
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
        ):
            raise ValueError("Use a private key file owned by your account (mode 600).")
        return validate(stream.read().decode("ascii"))
