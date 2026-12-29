# Architecture

Waitress binds 127.0.0.1 on port 8765. Flask renders Jinja templates and serves same-origin JavaScript and CSS. This is a trusted local, single-user application without login. Never expose it via a public interface, proxy or tunnel. Other local processes can access the service.

## Request flow

- GET / displays names and the newest twelve gallery records for the requested page. GET /characters/:id and /gallery/:id return binary JPEG and PNG content respectively.
- POST /gallery/:id/delete removes one gallery row after browser confirmation. Repeated requests succeed harmlessly. The gallery returns to the previous page when the last entry on a later page is deleted.
- POST /characters validates input and uses Pillow to decode, resize, orient and re-encode a fresh RGB image without original metadata. An immediate SQLite transaction serialises capacity and case-insensitive uniqueness checks. POST /remove/:id deletes one reference.
- POST /matches runs the same escaped regular expression matcher as POST /generate. The latter takes a fresh snapshot, maps numbered references in first-mention order and applies photographic instructions. Keep the library stable while composing.
- The framework-independent studio/images.py calls [generations](https://developers.openai.com/api/reference/resources/images/methods/generate) or [edits](https://developers.openai.com/api/reference/resources/images/methods/edit) over HTTPS with a bearer key. Edits use JSON data URLs and disable stored edit continuation. Both request gpt-image-2.6-sunburst, the selected quality preset, PNG and explicit moderation. Verify these settings against the [image guide](https://developers.openai.com/api/docs/guides/image-generation) when upgrading.
- A process lock rejects simultaneous generations with HTTP 409. Network connect/read timeouts are 10/300 seconds. There are no automatic retries. A successful base64 PNG is verified before insertion. A crash after billing but before commit can lose a result.

The provider extracts selected fields from [OpenAI rejection responses](https://developers.openai.com/api/docs/guides/image-generation). It redacts the configured key and credential patterns, skips HTTP 401 bodies and falls back to local guidance for unreadable errors. The browser renders plain text in a persistent alert above the generation button. No rejection record is saved.

## Local lettering

Both attachment preview and generation parse the marked dialogue with studio/lettering.py. Names in the scene and speaker labels determine reference order. The provider receives face positions and a request for continuous edge-to-edge scenery independent of lettering size, with no quoted lettering or visible placeholder glyphs. Pillow checks fit before a paid call and composites the shapes and text after it. Images without directives pass through unchanged. Default positions are layout estimates without face recognition.

New lettered images keep their clean PNG, directions, positions and targets in originals. Startup adds a nullable positions column to existing databases. Null positions use the original layout. Items are ordered by captions first, then bubbles in prompt order. An image without a clean original has no editing controls. Gallery deletion cascades to originals.

The editor loads GET /gallery/:id/original and requests transparent Pillow layers from POST /gallery/:id/preview. Preview never writes. The canvas maps drag coordinates to a 1024-square workspace. Body drags change only the rectangle and handle drags change only the target. The renderer attaches the pointer on the side facing its target. Editor guides stay on the canvas. POST /gallery/:id/save validates the items, composites onto the original and commits the PNG and updated lettering together. The original generation prompt stays in gallery. The older /aim endpoint remains available for pointer updates. No editor route calls the image provider.

## Storage and trust

The application creates instance/studio.sqlite on first launch. Characters contain an integer ID, name and JPEG blob. Gallery rows contain an ID, original prompt, mode, name snapshot, UTC timestamp and PNG blob. No foreign keys link history to mutable references. Startup adds the quality column to older galleries with a High default. High maps to max at 1024 × 1024 and Low to low at 816 × 816 on both endpoints. Pillow scales the lettering layer to the returned image size. Bubble targets remain in 1024-square coordinates. Back up before schema changes.

Host restrictions, a required X-Studio header on writes, no cross-origin permissions, a same-origin content security policy and no-store responses limit browser exposure. Never log keys, request bodies or raw provider errors. API keys stay on the server. Local disk access and trusted local programs remain outside this boundary.

## Development

From the repository root activate the environment with `source .venv/bin/activate`. Run the same checks as CI.

```sh
ruff check .
ruff format --check .
node --check studio/static/studio.js
node --check studio/static/editor.js
node --test tests/studio.test.js
python -m pytest -q
```

Tests use in-memory synthetic photos, temporary databases and mocked HTTP responses. They check matching, upload constraints, host and write guards, provider payloads, errors, persistence and downloads. Node tests exercise form submission with simulated browser controls, including older cached templates. Flask checks templates for changes on each render. The browser aborts its wait after 330 seconds without cancelling server work. For a manual smoke test start without a key, upload two permitted photos, check the preview and remove both. A live generation requires billing approval and a configured key. Verify the resulting PNG and gallery after restart.

Use Python 3.14 and Node.js for development. Update requirements.in and regenerate pins with `uv pip compile requirements.in -o requirements.txt`. Review dependency changes and run all checks in a fresh environment.
