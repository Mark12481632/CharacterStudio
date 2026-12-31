# CharacterStudio

A Python web app with local accounts for creating photographs from named character references. Store up to 100 portraits per account, write a scene, verify the automatically selected cast and save the result as a PNG. Organise shared images in named galleries and edit lettering locally. Arrange gallery images into A4 PDFs and keep them in the local PDF library. The app runs on your Mac. Image generation uses the paid OpenAI Image API.

## Quick start on macOS

Stop the previous server with Control-C. Before upgrading, privately back up the entire instance folder and keep the previous release for [rollback](docs/manual.md#backups). With Python 3.14 installed, run these commands in Terminal from the project folder.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m studio setup
.venv/bin/python -m studio
```

Run setup once. Enter the chosen temporary password for the protected manager `mdr` twice at the hidden prompts. Setup copies your existing library into that account. On subsequent launches use only the final command.

Optional one-time key setup — run `.venv/bin/python -m studio key` and paste your key at the hidden prompt. This saves a private plaintext file at `~/.config/characterstudio/openai-key`. Startup uses OPENAI_API_KEY first, then the file, then the interactive prompt. Visit [CharacterStudio](http://127.0.0.1:8765). Log in as `mdr` and replace the temporary password. Use Control-C to stop. All registered users can incur charges when a key is configured.

[User manual](docs/manual.md) · [Architecture and testing](docs/design.md) · [Handover](docs/handover.md)

The public repository contains code and documentation. Keep your local database, portraits, prompts, API key and generated images private.
