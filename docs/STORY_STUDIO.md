# Story Studio — Functional specification

**Draft 1 for review · 30 December 2026 · CharacterStudio**

Story Studio is a new page within CharacterStudio. A signed-in user develops an idea into a written story, turns approved chapters into illustrated scenes and assembles accepted illustrations into a comic-book PDF. The author controls the narrative, approves each stage and decides when to spend money on generation.

This document records the agreed scope. Section 13 identifies deferred work. Section 14 records the review decisions. Section 15 proposes delivery steps. The acceptance checks in section 16 are scenarios for future testing.

## How the author moves through a story

| Stage | What the author reviews | What approval allows |
| --- | --- | --- |
| Story brief | Title, premise and interpretation of any genres | Start developing the narrative |
| Writing | Proposed prose, dialogue, character and world details | Incorporate accepted proposals into the story |
| Chapter | Narrative and continuity findings | Create a storyboard for that chapter |
| Storyboard | Ordered scenes, lettering, instructions and reference choices | Prepare approved scenes for illustration |
| Visual sample | Representative illustration in the selected style | Proceed to full production |
| Generation | Approved scenes, quality, quantity and estimated cost | Submit the selected requests |
| Illustration review | Individual results and alternatives | Use accepted images in the comic |
| Page preview | Layout, reading order, lettering and page sequence | Create the selected PDF |

The author can save and leave at any stage. Saving does not grant approval. Approving a suggestion does not authorise a paid image request. Chapters can progress independently, so the author can illustrate Chapter 1 while drafting Chapter 2.

## 1. Story Library

The library opens in grid view and offers a list view. Both display only the signed-in user's stories. Each entry shows a cover or placeholder, title, synopsis, genres, creation and modification dates, chapter count, illustration count and production status.

- Create, open, rename, archive and delete stories. Archived work remains accessible and can be restored to the active library.
- Search, filter and sort stories. Make the current production stage visible before opening a story.
- Offer optional AI cover generation. A story can remain without a cover.
- Require explicit confirmation before permanent deletion. List the story and all associated resources, including PDFs in the application library. Delete them together upon confirmation. There is no Trash folder.

Use CharacterStudio's local account boundaries for every story, conversation, reference, illustration and PDF. Enforce ownership for direct requests and downloads as well as the visible library. Include story resources in account storage reporting and permanent account deletion. Account Manager privileges do not grant access to story contents.

## 2. Story creation

The creation form requires a **title** and an **initial idea or synopsis**. The author may supply zero, one or several genres, including invented genres.

The AI briefly explains how it understands each supplied genre. If a term or combination is unclear, it identifies the uncertainty and asks the author what they mean before developing the plot. The author can correct the interpretation. An empty genre field requires no classification.

Stories are intended for adult audiences, including mature themes. The initial release omits the audience selector and multilingual controls. Provider restrictions still apply.

## 3. Interactive narrative development

The workspace displays the AI conversation on the left and editable prose on the right. Retain the conversation with the story across sessions. Distinguish discussion with the AI from dialogue spoken by characters. Rejected ideas remain part of the conversation and do not become story facts.

The AI proactively suggests plot developments, twists, dialogue and improvements grounded in the author's brief, established personalities and events. The author may accept, revise or reject a suggestion, or edit the narrative directly.

### Keeping prose and scenes synchronised

Let the author switch between prose and the linked storyboard. Maintain links between narrative passages and the scenes derived from them. A passage can produce several scenes. For a change in either direction, show the affected passages or scenes and propose corresponding edits. Apply those edits only after approval. An author can reject a proposed rewrite without losing the original edit.

A change to spoken words can alter the story. Moving a speech bubble without changing its words is a visual edit. Keep these operations distinct so a layout adjustment does not prompt an unnecessary narrative rewrite.

## 4. Character Bible

Each story has its own character list. Map each character name to one or more named images in the owner’s CharacterStudio portrait library (100 images per account). Show thumbnails in the selector. Save mappings per story and select the appropriate reference for each appearance in the timeline. Editing or deleting a story must preserve shared library portraits. Authors can supply an initial cast, request AI suggestions if they have none and add characters at any time.

| Profile area | Information |
| --- | --- |
| Identity and appearance | Name, age, height, weight, build, musculature and distinguishing features |
| Personality | Temperament, values, motivations, fears and likely reactions |
| Background | Personal history, initial knowledge and relationships |
| Visual reference | One or more mapped portraits, when available |
| Development | Events that change appearance, personality, motivation or relationships |

Minor characters require only the details relevant to their role. The AI can propose missing details for author review. Only confirmed details enter the profile.

**Reference images are optional at every stage.** When a character appears in an illustration and a reference exists, use it. If no suitable image exists, generate a reference from the approved character description after cost approval. Retain the approved result for consistent reuse. Check proposed actions and dialogue against who the character is at that point in the story. Flag unexplained departures and allow intentional development.

## 5. World building

Maintain a separate library within each story for locations, buildings, rooms, vehicles, significant objects and environmental conditions. Entries have a description and optional reference images.

The AI identifies recurring elements and offers to add them. The author reviews each suggestion. Reuse approved details in writing and illustration instructions. Track changes over time so a room damaged in a later chapter can still appear intact in a flashback.

## 6. Timeline and continuity

Track both **reading order** and **when events occur**. Support flashbacks and flash-forwards. Let the author inspect and edit the timeline and deliberately override warnings.

At each event, track relevant dates, times, locations, travel, appearance, clothing, injuries, possessions, knowledge, emotions, relationships and environmental conditions. A character may know something another character does not. Trust, affection, hostility and other attitudes may differ in each direction.

### When an earlier detail changes

1. Identify what changed in the dialogue, action, profile, scene or timeline.
2. Trace its consequences through the remaining story, including indirect effects on other characters. Check scenes outside the edited chapter and events presented out of chronological order.
3. Explain the consequences before revising anything else. Identify affected passages, relationships, scenes and illustrations. Flag impossible timing, physical inconsistencies and behaviour that no longer makes sense.
4. Show proposed corrections for review. Let the author accept, edit or reject them, or deliberately retain a discrepancy. Keep rejected findings visible until resolved or explicitly overridden. Respect chapter locks.
5. Apply approved corrections to the linked narrative and storyboard. Flag affected illustrations for review. Never regenerate them automatically.

**Example.** In Chapter 2, Mara tells Leo that Eva revealed his secret. In Chapter 4, Leo refuses to help Eva. In Chapter 5, a third character intervenes. If Mara stays silent in the revised Chapter 2, check whether Leo learned the truth elsewhere. If he did not, flag his refusal, the later intervention and any illustration showing the confrontation. Offer alternatives such as a later discovery or a different reason for refusing. The author decides which explanation fits.

## 7. Chapters

A story has one or more chapters. Authors can create, rename, reorder, split, merge and delete them. The AI can suggest chapter divisions and generate summaries. There is no target chapter-length setting.

Authors can lock completed chapters. If a later change affects locked material, show the issue and let the author decide whether to unlock it. Each approved chapter can be converted to scenes independently. Reordering, splitting and merging must preserve links to relevant story material and trigger continuity review.

## 8. Storyboarding

The AI proposes an illustration count and an ordered sequence of scenes for an approved chapter. The author may specify target page and illustration counts. Show any mismatch between targets and the proposed sequence so the author can adjust either.

Each scene records its number, source passage, time, location, cast, actions, expressions, camera angle, composition, dialogue, narration, sound effects and editable image instructions. Before generation show the exact passage covered, clothing, emotional state, sequence of actions, continuity with adjacent scenes, any restrictions and the selected reference thumbnails for approval.

Authors can insert, delete, merge, reorder and edit scenes. Each scene requires approval before image generation, including when selected for a batch. Review proposed scenes for potential provider restrictions early. Explain likely problems and offer compliant alternatives that preserve the intended narrative. The author chooses whether to revise, skip or defer the scene. Advance review cannot guarantee provider acceptance.

## 9. Artistic style and presentation

Offer photorealistic, graphic novel, manga and watercolour presets, an author-written style description and an optional style reference image. Support portrait, landscape and square illustrations.

Use the selected story style consistently. Allow explicit scene exceptions, such as a dream sequence. Generate a sample for approval before full production. Show the estimated cost before requesting the sample. If the author revises the style, let them request another sample.

## 10. Dialogue and lettering

The AI proposes dialogue, narration, thought bubbles, sound effects and placement that avoids obscuring significant visual details. Text-free illustrations are valid.

Reuse CharacterStudio's clean artwork and editable lettering where possible. Authors can change text, reposition and resize lettering without regenerating the underlying image. Changes to dialogue or narration must also pass through narrative continuity review. Preview the result at its intended panel size.

## 11. Image generation and review

Support individual generation, batches and regeneration of a single illustration. Let the author choose quality. Before submission, display the selected scenes, number of images and estimated generation cost. Clearly distinguish estimates from actual charges.

- Use the approved instructions and applicable character, world and style references. Do not silently omit an available character reference.
- Let the author stop a batch at any time. Stop submitting further requests and identify work already in progress that may still finish and incur charges.
- If a provider rejects a request, explain the issue, offer compliant alternatives and obtain approval before retrying. Keep successful results available.
- Retain previous illustrations for comparison when regenerating. Require explicit acceptance of the image used in each panel. Generating an alternative must not replace the chosen image automatically.
- Allow regeneration of one illustration without changing unrelated artwork. Flag dependent panels for review when necessary.

## 12. Comic layout and PDF production

Support multiple panels per page, predefined layouts, AI suggestions and manual panel rearrangement. Offer a cover, chapter title pages and page numbers. Allow a PDF for one chapter or the complete story.

Preview every page in reading order, including lettering and any front matter. Identify missing or unaccepted images before export. Use accepted illustrations only. After explicit approval, create the PDF and reuse CharacterStudio's private PDF library and download controls.

The current PDF workflow places one image on each A4 page. Multi-panel composition is new work. The existing lettering editor also needs verification with portrait, landscape and panel-sized images.

## 13. Storage, AI providers and deferred work

**Save and Reopen** restores the saved story, conversation, chapters, profiles, world details, timeline, scenes, selected artwork, approvals and layout. Retaining chat and alternative illustrations is part of the initial scope. Full story version history and rollback are deferred.

Store each user's material locally within CharacterStudio. OpenAI is the initial writing and illustration provider. Make clear that AI requests send relevant content and references to the provider and may incur charges. Keep the API key on the server. Allow for a local writing model later.

Defer automatic saving, named versions, approval snapshots, exact workspace restoration and automatic rules for invalidating approvals. Still flag continuity issues and affected artwork. Also defer uploaded covers, remembered library preferences, Trash, story package export and import, favourites, collections, series, multilingual controls and character-specific lettering styles. PDF download remains included.

## 14. Review decisions

| Topic | Initial release |
| --- | --- |
| Story duplication | Deferred. |
| Story deletion | Permanently remove the story and all associated resources in CharacterStudio, including generated PDFs. Copies downloaded outside the application remain outside its control. |
| Unusable references | Defer the dedicated pause and replacement workflow. Continue using available references. |
| Rejected continuity corrections | Keep warnings visible until resolved or explicitly overridden. |
| AI writing costs | Defer the requirement to trigger each writing suggestion or continuity check manually. Keep cost estimates and authorisation before image generation. |

## 15. Recommended implementation sequence

Build inside CharacterStudio. Review each increment before starting the next. The first increment should demonstrate the writing experience before investing in comic production.

1. **Writing pilot.** Private library, creation form, genre clarification, AI conversation, editable prose, proposal approval, chapters, Save and Reopen.
2. **Story continuity.** Character and world libraries, timeline, dynamic relationships, chapter locks and consequences of revisions.
3. **Storyboard.** Linked passages and scenes, bidirectional review, targets, editable instructions and restriction warnings.
4. **Illustration.** Style samples, references, cost review, individual and batch generation, image selection and lettering.
5. **Publication.** Panel layouts, complete preview, chapter and story PDFs, storage and downloads.

## 16. Acceptance checks

| Scenario | Expected result |
| --- | --- |
| Two accounts open the same story address | Only the owner can read or change it. Account deletion removes the owner's story resources. |
| An author confirms permanent story deletion | The story and its associated resources, including all PDFs in the application for that story, disappear. Other stories remain intact. |
| An author supplies an unfamiliar genre | The AI asks for its meaning and waits for confirmation before developing the plot. |
| The author rejects a suggested motive, saves and reopens | The discussion remains visible. The motive is absent from the approved profile. |
| A character has no image, then gains one | Generate a reference when none exists. Use the appropriate mapped image for each later scene. |
| A betrayal is removed from an early chapter | The AI explains direct and indirect relationship effects, flags dependent artwork and leaves locked chapters unchanged. |
| A flashback precedes an injury in story time | The earlier appearance and knowledge are used even if the flashback is read later. |
| An author edits a scene's speech bubble | A wording change prompts review of the linked prose. Moving the bubble leaves the narrative untouched. |
| An approved batch is stopped or a request is rejected | Completed work remains available. No unapproved replacement is submitted. |
| One image is regenerated | The previous result remains available. Other panels retain their selected artwork. |
| An author previews a chapter and then the full comic | Each PDF matches its approved preview, including panel order, lettering and selected optional pages. |

## Sources

- Author decisions in the Create Stories planning conversation, including the later decisions on optional character images and deferred versioning.
- CharacterStudio [README](https://github.com/Mark12481632/CharacterStudio/blob/00be0bda10c200423686a5cfddd485634e713b0f/README.md), [user manual](https://github.com/Mark12481632/CharacterStudio/blob/00be0bda10c200423686a5cfddd485634e713b0f/docs/manual.md) and [architecture](https://github.com/Mark12481632/CharacterStudio/blob/00be0bda10c200423686a5cfddd485634e713b0f/docs/design.md) for existing functionality and integration constraints.

### Physical details

Open Characters and select a name. Enter optional barefoot height (centimetres or feet and inches), weight in kilograms, age, build, musculature, distinguishing features and usual footwear. Save each character. Copy measurements from story conversations into these fields to use them in illustrations. Portraits, storyboard suggestions and new story images use the saved details. Scenes compare known heights before accounting for shoes and perspective. Image models can approximate the differences. Existing images stay unchanged.

If generation fails, the storyboard scrolls to the affected preview and shows the error above its generation button. A successful retry clears that message. Reloading the page also clears it.
