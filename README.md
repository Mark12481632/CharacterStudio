# CharacterStudio

A single-user Python web app for creating photographs from named character references. Store up to ten portraits, write a scene, verify the automatically selected cast and save the result as a PNG. Organise shared images in named galleries and edit lettering locally. Arrange gallery images into A4 PDFs and keep them in the local PDF library. The app runs on your Mac. Image generation uses the paid OpenAI Image API.

## Quick start on macOS

With Python 3.14 installed, run these commands in Terminal from the project folder.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m studio
```

Paste your OpenAI API key at the hidden prompt or press Return for local use without generation. Visit [CharacterStudio](http://127.0.0.1:8765). Use Control-C to stop.

[User manual](docs/manual.md) · [Architecture and testing](docs/design.md) · [Handover](docs/handover.md)

The public repository contains code and documentation. Keep your local database, portraits, prompts, API key and generated images private.
