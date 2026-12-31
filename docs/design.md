# Architecture

Waitress binds 127.0.0.1 on port 8765. Flask renders Jinja templates and serves same-origin JavaScript and CSS. This application supports local accounts on one trusted Mac. Never expose it via a public interface, proxy or tunnel. Other local processes can access the service.

## Request flow

- GET /?album=1&page=1 displays the requested gallery, counts and up to twelve records, clamping empty trailing pages. GET /characters/:id and /gallery/:id return binary JPEG and PNG content respectively.
- GET /galleries manages names and counts. POST /galleries creates, renames and deletes subgalleries. POST /galleries/images handles bulk actions. POST /gallery/:id/delete removes a single membership. Both deletion paths require the source album and explicit confirmation IDs for final removals.
- POST /characters validates input and uses Pillow to decode, resize, orient and re-encode a fresh RGB image without original metadata. An immediate SQLite transaction serialises capacity and case-insensitive uniqueness checks. POST /remove/:id deletes one reference.
- POST /matches runs the same escaped regular expression matcher as POST /generate. The latter takes a fresh snapshot, maps numbered references in first-mention order and applies photographic instructions. The parser retains the order of scene fragments and speaker labels in a separate matching string while excluding marked dialogue. One ordered list of (one-based index, name, portrait) drives the prompt, attachment array and debug mapping. Keep the library stable while composing.
- The framework-independent studio/images.py calls [generations](https://developers.openai.com/api/reference/resources/images/methods/generate) or [edits](https://developers.openai.com/api/reference/resources/images/methods/edit) over HTTPS with a bearer key. Edits use JSON data URLs and disable stored edit continuation. Both request gpt-image-2.6-sunburst, the selected quality preset, PNG and explicit moderation. Verify these settings against the [image guide](https://developers.openai.com/api/docs/guides/image-generation) when upgrading.
- A process lock rejects simultaneous generations with HTTP 409. Network connect/read timeouts are 10/300 seconds. There are no automatic retries. A successful base64 PNG is verified before insertion. A crash after billing but before commit can lose a result.

The provider extracts selected fields from [OpenAI rejection responses](https://developers.openai.com/api/docs/guides/image-generation). It redacts the configured key and credential patterns, skips HTTP 401 bodies and falls back to local guidance for unreadable errors. The browser renders plain text in a persistent alert above the generation button. No rejection record is saved.

## Local lettering

Both attachment preview and generation parse the marked dialogue with studio/lettering.py. Names in the scene and speaker labels determine reference order. The provider receives face positions and a request for continuous edge-to-edge scenery independent of lettering size, with no quoted lettering or visible placeholder glyphs. Pillow checks fit before a paid call and composites the shapes and text after it. Images without directives pass through unchanged. Default positions are layout estimates without face recognition.

New lettered images keep their clean PNG, directions, positions and targets in originals. Library initialization adds a nullable positions column to existing databases. Null positions use the original layout. Items are ordered by captions, bubbles, then effects, retaining prompt order within each group. SFX and BELL directives are excluded from character matching and inference. Only BELL permits empty text. Their stored line arrays have an optional fourth element containing size, colour and clockwise rotation. Pillow draws the bell and ringing lines without relying on emoji fonts, rotates each transparent layer and composites it at the saved position. Legacy three-element directions remain readable. An image without a clean original has no editing controls. Gallery deletion cascades to originals.

The editor loads GET /gallery/:id/original and requests transparent Pillow layers from POST /gallery/:id/preview. Preview never writes. The canvas maps drag coordinates to a 1024-square workspace. Body drags change only the rectangle and handle drags change only the target. The renderer attaches the pointer on the side facing its target. Editor guides stay on the canvas. POST /gallery/:id/save validates the items, composites onto the original and commits the PNG and updated lettering together. The original generation prompt stays in gallery. The older /aim endpoint remains available for pointer updates. No editor route calls the image provider.

## Gallery storage

The gallery table holds one image record. The albums table reserves ID 1 for Gallery. A normalised case-folded key enforces unique names. The memberships table links images and albums with a composite primary key. A trigger adds new images to Gallery. Library initialization assigns only unfiled legacy records to Gallery. Restarting preserves moves.

An immediate transaction spans every batch. A move inserts the destination membership before removing the source. An image deletion removes its gallery record and cascades to originals only after the last membership disappears. A stale confirmation rolls back the whole operation. Deleting a subgallery first assigns exclusive members to Gallery, then cascades that album's membership removals. Editing and downloading use the same image ID across galleries.

## PDF library

The pdf_routes blueprint provides /pdfs, /pdfs/new?album=ID, /pdfs/ID/edit and inline or attachment delivery at /pdfs/ID. Generation and deletion are protected POSTs. The framework-independent pdfs module renders saved PNGs with ReportLab, one per portrait A4 page inside a 15 mm inset. Tests inspect the resulting image order and margins with pypdf.

The documents table stores independent PDF bytes and an optional album link. Removing the album sets the link to NULL. Existing document pages may follow a source moved out of the album. New selections come from the source album, or all galleries if it was deleted. The document_pages table stores one-based page order. A permanently deleted image sets the matching references to NULL without removing the pages. This locks the document. An immediate transaction checks the complete existing sequence before replacing any pages, including when a stale tab submits a shorter list. PDF deletion cascades only to document_pages. Stored files increase database and backup size.

## Storage and trust

Offline setup takes a SQLite snapshot of the stopped legacy database into a private staging directory. It upgrades and verifies the copy before publishing the directory by rename. The original remains available for rollback. The registry in instance/accounts/users.sqlite reserves ID 1 for mdr. Each numeric account directory contains a complete studio.sqlite with independent IDs and links. Only the authenticated account ID selects the library, including for PDF routes. Storage figures use the allocated database file length including SQLite overhead.

Werkzeug generates salted scrypt hashes. A random signing key per launch protects HttpOnly, SameSite Strict sessions with an eight-hour lifetime. Restart requires login. Requests check the current account version, suspension, pending deletion and password state. Password changes, resets, logout and status changes invalidate previous sessions. X-Account rejects stale writes from other users’ tabs. The login scope separates drafts. Browser tabs share cookies, so use separate profiles for concurrent users.

One Waitress process holds a local file lock. Registry transactions serialize account changes and request admission. Admitted work can finish after revocation. Deletion refuses busy libraries and commits a pending deletion before removing files. Startup completes interrupted removals. Numeric IDs are never recycled.

Characters contain an integer ID, name and JPEG blob. Gallery rows contain an ID, original prompt, mode, name snapshot, UTC timestamp and PNG blob. No foreign keys link history to mutable references. Library initialization adds the quality column to older galleries with a High default. High maps to max at 1024 × 1024 and Low to low at 816 × 816 on both endpoints. Pillow scales the lettering layer to the returned image size. Bubble targets remain in 1024-square coordinates. Back up before schema changes.

Host restrictions, a required X-Studio header on writes, no cross-origin permissions, a same-origin content security policy and no-store responses limit browser exposure. The CLI leaves prompt logging disabled. Never log headers, image payloads, full request bodies or raw provider errors. API keys stay on the server. Local disk access and trusted local programs remain outside this boundary.

## Development

From the repository root activate the environment with `source .venv/bin/activate`. Run the same checks as CI.

```sh
ruff check .
ruff format --check .
node --check studio/static/studio.js
node --check studio/static/accounts.js
node --check studio/static/session.js
node --check studio/static/editor.js
node --check studio/static/galleries.js
node --check studio/static/pdfs.js
node --check studio/static/stories.js
node --test tests/studio.test.js tests/stories.test.js
python -m pytest -q
```

Tests use in-memory synthetic photos, temporary databases and mocked HTTP responses. They check matching, upload constraints, host and write guards, provider payloads, errors, persistence and downloads. Node tests exercise form submission with simulated browser controls, including older cached templates. Flask checks templates for changes on each render. The browser aborts its wait after 330 seconds without cancelling server work. For a manual smoke test use a disposable setup, log in without an API key, upload two permitted photos, check the preview and remove both. A live generation requires billing approval and a configured key. Verify the resulting PNG and gallery after restart.

Use Python 3.14 and Node.js for development. Update requirements.in and regenerate pins with `uv pip compile requirements.in -o requirements.txt`. Review dependency changes and run all checks in a fresh environment.

## Story Studio writing pilot

[Full specification](STORY_STUDIO.md), sections 14–16. The stories blueprint uses the same authenticated connection as PDFs. First access creates the stories table in that account's library, including for existing installations. Each random story ID identifies one JSON document containing the brief, ordered chapters with stable IDs, and discussion with proposal decisions. Archive, UTC dates and a revision counter live alongside it. There are no separate story assets in Phase 1. Deleting the row removes the whole story. Account storage and deletion already cover its database.

GET /stories renders library metadata. POST /stories creates a brief. GET /stories/ID reopens it. POST /stories/ID accepts a named action and the displayed revision. The server validates transitions, then writes only if the revision still matches. HTTP 409 means reopen after preserving unsaved text. There is no revision history. The provider runs outside a transaction. A late or failed response cannot overwrite a newer save, though charges may still apply.

studio/writing.py implements write(task, context) independently of Flask. It uses OPENAI_API_KEY and gpt-4.1-mini via Chat Completions with JSON output, store disabled, no retries and 10/120 second connect/read timeouts. The context includes the whole story, discussion, selection and message. Long projects may exceed model context or the existing request limit. The editor renders provider text as plain text. Only acceptance appends a proposed passage. Split offsets use browser UTF-16 units. Splitting keeps the original chapter ID and discussion on the first part. Merging redirects both discussions to the surviving chapter. Chapter deletion keeps history and withdraws pending proposals.

Brief discussions store each completed reply and AI response. For interpretation only, the provider proposal holds the complete candidate brief and an empty proposal indicates more questions. Confirmation and the opening request are separate writes.

The optional key command uses a hidden Terminal prompt and atomically replaces a private file outside the repository. Serve prefers the environment, then the owner-only key file, then the interactive prompt. Setup and rollback never require an API key.

Story cast entries store a stable character ID, name, description and ordered account portrait IDs in the story document. The first ID is the default. Character changes use the same revision counter as writing. Portrait preview shares the image generation lock, returns a PNG without database writes and requires explicit payment confirmation. Only the cast page allows blob images. Acceptance normalises the image and writes the portrait and mapping together. Story-specific matches and generation resolve names against the current account, story revision and selected mapped IDs. Unlinked photos are never substituted.

Each chapter can own an ordered board array. GET /stories/ID/storyboard?chapter=CHAPTER selects a chapter. POST actions propose and save use the account library and compare the story revision after provider work. Only the title, selected chapter segments and character names and descriptions go into the proposal. The model returns increasing end numbers. The server slices the original prose, rejects incomplete sequences and assigns no approvals. Saves preserve these slices and validate chosen portrait IDs. Changes to prose make the old board read-only. Storyboard data is excluded from writing requests.

Phase 4 keeps original PNGs in story_art in the owner's account database. A cascading foreign key links them to stories. Version IDs, quality, style, description and review states live in each board panel. A chapter or panel removal, merge or board replacement prunes orphaned versions in the same transaction. GET /stories/ID/art/VERSION verifies membership in this story before compositing the current caption and dialogue locally. The clean=1 option serves the original.

Storyboard generation requires a saved approval, explicit paid acknowledgement, a current revision and valid selections. It shares the image generation lock, checks lettering before the paid call and stores the result only on revision match. The browser controls the sequential queue. Stopping it does not cancel a submitted request. Estimates use 719 and 7,024 output tokens respectively at $30 per million tokens, excluding input charges.

The gallery and storyboard share a canvas editor and the lettering preview renderer. Storyboard previews use the selected clean original, the current text and saved version placements. POST preview and save validate the private story, version, revision, item count, wording and coordinates. Save persists placement per version by speaker and occurrence and updates changed wording on the panel. Changing wording clears panel approval and image acceptance. Position-only changes leave approvals intact. Preview never writes to the database.
