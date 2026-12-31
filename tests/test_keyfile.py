import pytest

from studio import keyfile


def test_private_key(tmp_path):
    path = tmp_path / "config/openai-key"
    assert keyfile.load(path) == ""
    keyfile.save(path, "dummy-one")
    assert path.stat().st_mode & 0o777 == 0o600
    assert keyfile.load(path) == "dummy-one"
    for invalid in ("", "a\nb", "a b"):
        with pytest.raises(ValueError):
            keyfile.save(path, invalid)
    assert keyfile.load(path) == "dummy-one"
    keyfile.save(path, "dummy-two")
    assert keyfile.load(path) == "dummy-two"
    path.chmod(0o644)
    with pytest.raises(ValueError):
        keyfile.load(path)
    link = tmp_path / "link"
    link.symlink_to(path)
    with pytest.raises(OSError):
        keyfile.load(link)
