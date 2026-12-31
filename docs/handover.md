# Handover

Phase 0A supports multiple local users on one trusted Mac. Start with the [manual](manual.md) and [design](design.md). CI needs no secrets. Live model access, output quality, real token costs and browser interaction require separate verification. Check available disk space before large batches. No queue or cloud sync is provided.

Leave live migration to the operator. Follow the [setup](../README.md) and [rollback](manual.md#backups) instructions. Never supply credentials in command arguments. Keep all resource routes behind the global account guard and use the authenticated connection factory. Run account, migration and deletion tests only against disposable directories. The protected manager has no content override. Use a single server process. Review this phase before further development.

When changing the model, verify both endpoints, request fields, costs and error handling. Update the mock contract, documentation and manual acceptance checks together.

The local lettering feature requires restarting the Python process to initialise the originals table. Check body and anchor drags, text reflow, cancellation and saved positions at both image sizes when modifying the editor. Coordinate tests assume uncropped square images.

Back up the stopped database before upgrading. During setup, gallery membership migration runs on the staged copy. Test moves and last-reference deletion only in temporary databases. The server must restart for gallery management routes to become available.

PDF support requires the updated requirements.txt and a server restart. Test deletion and locked PDFs on synthetic images only. Keep the nullable source references when migrating the database.

Restart the server and refresh the tab for SFX and BELL. The frontend checks localSfx support before submitting these prompts. Effect styles require no schema migration.

## Story Studio Phase 1 review

Stop at the [writing pilot](STORY_STUDIO.md#15-recommended-implementation-sequence). Chapter locks, continuity, character and world records, storyboards, covers, illustration and publication remain deferred. The operator starts the updated server after backup. No extra dependencies or separate migration command are needed.

Manual acceptance in a disposable setup with studio.writing.write mocked:

1. Sign in, open Story Studio and create stories with no genres and with two genres including an invented term. Check AI questions, replies, automatic discussion saving, reopening and explicit brief approval. Verify no plot before confirmation.
2. Confirm, edit and accept one proposal, reject another, type prose, save and reopen. Check both decisions and only accepted prose. Simulate a provider failure and verify unsaved text remains available.
3. Request a summary and suggested break. Split, rename, reorder, merge, add and delete chapters. Approve, reopen and return to draft. Try saving from a stale second tab.
4. Check grid/list, search, stage filtering, sorting, rename, archive and restore. Try the story URL as another account including the manager. Cancel deletion, then confirm and verify the other story remains.

Live OpenAI behaviour, billing and real browser layout require separate review.

Story character mapping is available independently of the remaining Phase 2 work. No schema migration is required. Check a story with two linked portraits, change the selection in Create a scene, and verify the standard scene editor still uses library names. Use mocked image calls for preview, discard and acceptance. Never run a paid generation for smoke testing.

The first storyboard release covers proposals, editable panel content, portrait selection, individual approval and saving partial boards. Restart after saving work. No new dependencies or schema migration. Verify with a synthetic two-chapter story and mocked writing provider. Check source coverage, two appearances, switching chapters, saving a partial board, reopening and stale prose. Proposing a storyboard does not request any images or PDFs.

Phase 4 adds image generation and review to the storyboard. Back up the stopped instance directory before deployment. Story art storage is created automatically when the library opens. Test generation with mocked HTTP responses, never with a real billing key. Verify approval gates, selected references, cost cancellation, stop after current, partial failure, selection of an earlier version, local text changes and removal. Storyboard PDF export remains separate work.

Storyboard bubble placement requires the updated server and a fresh page after active generation has finished. No migration or regeneration is required. Test speech, thoughts, caption dragging, separate pointer dragging, save, cancellation, reopening and isolation between versions. The dashboard editor remains available for gallery images.

Test direct storyboard edits with speech, thought and caption text. Confirm that preview and cancellation leave saved text untouched, and saving refreshes the panel fields, approval status and image without regeneration.
