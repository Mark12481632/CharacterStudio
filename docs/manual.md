# CharacterStudio user manual

## First launch

1. Open Terminal on your Mac. Type `cd `, drag the CharacterStudio folder from Finder into Terminal and press Return.
2. Follow the [quick start](../README.md). The first two commands install the environment and dependencies once. On subsequent launches use only `.venv/bin/python -m studio` from this folder.
3. To save your OpenAI key once, run `.venv/bin/python -m studio key` from the project directory and paste it at the hidden prompt. This writes a plaintext file at `~/.config/characterstudio/openai-key` with permission 600. Repeat to replace it. Restart with `.venv/bin/python -m studio`. The OPENAI_API_KEY environment variable takes priority, followed by the file, then the temporary Terminal prompt. Remove the file to return to manual entry. Never paste secrets into the editor, chat or source files.
4. Open [the local app](http://127.0.0.1:8765) in Safari. Keep Terminal running. Pressing Return without a key still lets you manage photos and browse saved images.

## Local accounts

Run setup once as described in the quick start. Sign in as **mdr** and replace the temporary password before opening any library. Keep the new password safe. The manager cannot be deleted, suspended or reset through the app. Running setup again cannot replace this account.

Choose **Create account** on the login page to register. Save the random temporary password before closing the dialog. Log in with it and choose a different password of 12–256 characters. Usernames ignore case. Each account has a private library of up to 100 portraits, plus its own images, galleries, lettering and PDFs. Anyone who can reach this local service can register and use the configured billing key. Use it only on a trusted Mac.

Open **Account** to change your password or log out. Logout ends all sessions for your account. Close tabs and downloaded documents before handing over your Mac. Separate macOS accounts and browser profiles help protect local copies.

From **Account → Manage accounts**, mdr can create users, suspend or reactivate access, or issue a replacement password. Deliver it privately. Resetting a password revokes existing sessions and requires another password change. Suspension survives a reset. The manager sees storage and dates, with no library browsing controls. Treat the manager as trusted because whoever holds a reset password can sign in as that user.

Users can delete their own accounts. The manager can manually delete another account after 90 days without login, counted from creation for first-time users. Expand the deletion control, type DELETE followed by a space and the exact username, then enter your own password. This permanently removes the active library. Wait for any running requests to finish first.

## Prepare your characters

Use a clear, evenly lit portrait of one person with permission to use their likeness. Pick a unique name like Mara Bell. Names accept 1–40 letters, numbers, underscores, spaces, straight apostrophes or hyphens, beginning with a letter, number or underscore. Avoid common words that could match accidentally.

Select a JPEG, PNG or WebP still and click **Add character**. The limit is 25 megapixels and slightly under 12 MiB per upload including form data. For iPhone HEIC photos, open the photo in Preview on the Mac and choose File → Export → JPEG. Large photos are scaled to fit 2048 × 2048. Transparent areas become white. Keep your originals.

Each of the 100 slots holds one uniquely named image. Scroll through the portrait list to find existing references. Click × and confirm to remove a reference. Add it again to change the name or portrait. Removal leaves past generations intact.

## Compose and generate

Click a character name to insert it or type it directly. Try “Mara Bell sits beside Jonas at a café window. Mara Bell wears a green jacket. Jonas looks towards the lake. Soft morning light, candid 50 mm photograph.”

Check the numbered attachment list. Image 1 corresponds to the first character mentioned in the scene or a speaker label, Image 2 to the next distinct character, and so on. This order is independent of upload order and camera position. Names inside marked captions, speech and thoughts do not count. Matching ignores case, uses whole names and prefers the longest match at each position. Repeated mentions attach once. Even negative mentions count. Remove the name entirely to exclude a photo. Use one tab so the library stays unchanged between preview and generation.

Choose **Low** for a quick, lower-cost 816 × 816 preview or **High** for maximum quality at 1024 × 1024. High is the initial default. The tab remembers your selection. On a preview, **Reuse prompt at High** restores the prompt and moderation setting for review. Check the current reference photos before clicking Generate. A new generation costs extra and may change the composition.

Choose **Default (auto)** for standard filtering or **Low (low)** for less restrictive filtering. Both filter content. Click **Generate image** once. OpenAI receives the scene, layout instructions and matching portraits. No matches means a text-only generation. The green banner shows elapsed time. Allow several minutes. After 5 minutes 30 seconds the browser stops waiting and restores the controls. The server may still finish. Check the gallery and usage before retrying. Identity, pose and exact placement can vary. Fewer characters and clear descriptions help.

## Captions, speech, thoughts and sound effects

Describe the scene, then put the following directions on separate lines in the same prompt.

```text
Petra and Mark sit in a café in Zürich.
Caption: "A rainy morning."
Petra says: "Would you like coffee?"
Mark thinks: "I would prefer tea…"
```

Use straight or curly double quotes. For multiword speakers use their exact saved names. Quoted lettering stays local. Names mentioned only in the lettering do not attach photos. Ordinary text outside these markers goes to OpenAI. Use the scene description for expressions, actions and mood.

The scene fills the frame behind the lettering. Only the overlays cover parts of the photograph. After generation CharacterStudio draws black text in yellow caption boxes starting at the top left. White speech bubbles have a pointed tail. White thought clouds have a trail of shrinking circles. The lettering wraps and shrinks to fit. Shorten long entries if the app asks before generation. Use characters available in Arial Bold on macOS.

### Floating sound effects

Add any of these lines to a scene. Each creates an independently draggable visual effect after generation.

```text
SFX: "BANG!"
SFX: "CLING-CLING!"
BELL: ""
BELL: "CLING-CLING!"
```

SFX draws floating bold lettering with a double outline and transparent background. BELL draws a bell with ringing lines, plus the optional words underneath. Keep the empty quotes for a bell alone. No audio plays. Use up to twelve effects per image. Each accepts up to 120 characters across five lines and must fit the canvas.

Open **Edit Text & Bubbles**, choose SFX or BELL from **Selected item**, drag it into place and adjust **Size**, **Rotation** and **Colour**. Clear a bell’s text to keep only the icon. Reduce the size if the effect extends beyond the canvas. Choose **Save Changes** to update the PNG.

## Edit lettering in the gallery

1. Choose **Edit Text & Bubbles** underneath the gallery image. The editor opens a larger view. The button appears when the clean original is available. Earlier caption-only images may lack one.
2. Drag the caption or bubble by its body. Its text moves with it. The pointer stays anchored, even when the bubble moves below the character. Move the body away from the green dot to reveal the pointer. If items overlap, choose one from **Selected item**.
3. Drag the green dot separately to point at a mouth or head. Initial placement is an estimate. Check each pointer before saving.
4. Double-click a bubble or caption and edit the **Text** field. The lettering wraps as you type. Shorten the text if it does not fit.
5. Choose **Save Changes** to replace the gallery PNG or **Cancel** to discard the edits. Green guides appear only in the editor. Download the PNG again for a revised copy.

Editing works locally without an API key or generation charges. You can reopen the editor after saving. The clean photograph and original generation prompt remain unchanged. Reusing the prompt uses its original wording. Edits appear in every gallery containing the image. Removing its final reference deletes the clean copy too.

## Costs and privacy

Each generation requests one image at the selected quality. Charges depend on actual tokens. For illustration, 5,000 output tokens, 2,000 image input tokens and 100 prompt tokens cost about $0.167 at $30, $8 and $5 per million respectively. This is an example, not a quote for maximum quality. More references and retries can increase cost. Check [pricing](https://developers.openai.com/api/docs/pricing) and [usage](https://platform.openai.com/usage).

The [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data) apply to submitted material. The local database is unencrypted. Protect your Mac account and backups. The current draft is held in browser session storage. Clear site data to remove drafts.

## Gallery and backups

New results appear first, with the original prompt, names, moderation and UTC time. Click an image to view full size or **Download PNG** to save a separate copy. Use Older and Newer to browse pages of twelve.

### Organise images

Open **Manage galleries** from the header. Give each new subgallery a unique name of 1–60 characters. Names ignore case and extra spaces. Click the gallery name to open it. Edit its name and choose **Rename** to change it. The main **Gallery** always exists and cannot be renamed. New generations go there.

Use the gallery selector to switch between named galleries and see counts. Select images individually or choose **Select page** for up to twelve at once. Choose a destination, then **Copy** or **Move**. This works between any two galleries, including back to Gallery. Selections apply only to the current page.

- **Copy** adds a reference. Every gallery shows the same image, prompt and edits. Existing destination entries are skipped.
- **Move** ensures the destination has the image, then removes the source entry. If it is already there, only the source entry changes.
- **Delete** on an image or **Delete selected** removes entries from the current gallery. The confirmation reports how many images will be permanently deleted. An image marked **Only here** loses its PNG, prompt, lettering and clean original when you confirm. Other references keep a shared image intact. Cancel to keep everything.
- **Delete** on the management page removes a subgallery. Exclusive images return to Gallery before removal. Shared images remain in their other galleries.

Organising images uses no API credit. Character reference photos, downloads and backups are unaffected.

### Create a PDF

1. Open a gallery and choose **Create PDF** beside the gallery selector. Any images already ticked on that page are preselected. The PDF editor includes every image in the gallery, even those on other pages.
2. Enter a name. Click thumbnails to append pages in order. A number marks each selected image. Click again to remove it.
3. Drag pages into position in **Page order** or use the up and down arrows. Use × to remove a page without deleting the photograph.
4. Choose **Generate PDF**. Each portrait A4 page contains one centred image with its saved lettering. Images retain their proportions and have at least 15 mm of white space on each side.
5. In **PDF library**, choose **View PDF** to open a new tab, **Download** for a local file or **Delete PDF** to remove the stored document. Deleting a PDF leaves gallery images intact.

**Edit & regenerate** lets you rename, insert, remove and reorder pages. Regeneration replaces the stored file with the latest versions of the selected images. Download the previous version first to keep it. Cancel leaves the PDF unchanged. No OpenAI requests are made.

Deleting a gallery preserves its PDFs. You can then select from all remaining galleries when editing them. Moving an image between galleries keeps its existing PDF links. Permanently deleting an image from its final gallery makes every PDF still referencing it read-only, even if you wanted to remove that page. The saved PDF still contains the deleted image. You can view, download or delete the PDF. Delete it separately if you no longer want that copy.

### Backups

Stop the server with Control-C. Copy the entire instance folder to private storage before setup and regularly thereafter. Restore the whole folder together while stopped. Allow space for a full additional database copy during setup. The original instance/studio.sqlite remains the pre-upgrade backup. Accounts use instance/accounts exclusively.

For rollback after upgrading a legacy library, stop the server, back up the current folder, run `.venv/bin/python -m studio rollback` and type ROLLBACK. The command archives accounts under instance/rolled-back. Start the previous release using the original library. It has no login and cannot see post-upgrade changes. To undo rollback, stop the previous release and move rolled-back back to accounts before starting this release. Changes made in the old library will remain separate.

Backups, rollback archives, Time Machine, browser data and downloads can retain deleted content. Restoring a backup can restore deleted accounts and old passwords. Protect these copies and expire them according to your retention needs.

## Investigate swapped identities

Compare the numbered reference preview with the selected portraits and scene instructions before generating. Even with the correct mapping, generated faces can vary. The shared Terminal no longer prints prompts or character names.

## Troubleshooting

- **After an update** — restart the server and refresh Safari with Command-R to load all changes.
- **Generation disabled** — restart the server and supply a key. Refresh Safari.
- **Rejected request** — read the message above Generate image. When available, it includes OpenAI’s message, error code, moderation stage and categories. Input refers to the prompt or references. Output refers to the generated result. OpenAI may give only a broad reason or no details. Authentication errors use a local message. The panel may include prompt text, so check before sharing screenshots.
- **Rate or credit warning** — check billing and wait before retrying.
- **Interrupted connection** — refresh the gallery and check usage before resubmitting. The original request may have been billed.
- **Address in use** — check whether an earlier Terminal window is already serving the app.

## Story Studio

Choose **Story Studio → New story**. Enter a title, optional comma-separated genres and your idea. The AI starts a discussion. Type in **Your reply** and press **Send**. Each completed exchange saves automatically. Unsent text is not saved. The AI asks for missing details or proposes a brief for review. Ask for changes or select **Save brief and start writing** to approve the displayed brief and request the opening. If the opening fails the brief remains saved. Requests send your brief, chapters and discussion to OpenAI and may incur charges.

Use the left conversation to discuss changes, request a summary or find a chapter break. Edit a proposed passage before **Accept and append**, or reject it. Only the selected chapter’s pending passages have controls. Discussion stays visible. Edit prose on the right. **Save** preserves prose and pending proposal edits without approving them. Successful chapter, chat and proposal actions also save current prose. Save before switching chapters or leaving. Reopen by selecting the story title in the library.

Use **Manage chapters** to rename, move, split at the cursor, merge with the next chapter or delete. Keep at least one chapter. Approve each completed chapter separately. Return it to draft manually when revising. Split and merged chapters start as drafts. Archive hides a story from Active. Select Archived to restore it. Confirmed story deletion permanently removes the brief, prose, chapters and discussion. No Trash or rollback is available.

### Map story characters to portraits

Open a saved story and choose **Characters**. Enter the name used in your story, search by image name, select one or more thumbnails and choose a default. **Save character** stores this mapping for this story. Select a name in the cast to edit it. Removing a character from the story leaves library portraits intact.

For a missing portrait, enter a physical description and expand **Need a new portrait?**. Give the image a unique name and approve the estimated cost. A single paid request sends the description to OpenAI. Review the preview and choose **Accept portrait and save character** or discard it. The accepted portrait uses one of the 100 account slots. Leaving the page loses an unaccepted preview. Discarding does not reverse charges.

Choose **Create a scene** on this page to use the mappings. Choose a different appearance for a particular scene using the selector beside the character. Mention the story name in the prompt. Check the reference preview before generating. If a portrait is missing, return to **Manage characters** and link or generate one. Starting a scene directly from CharacterStudio uses the usual library names.

### Storyboard a chapter

1. Save your prose. Choose **Storyboard** beside the story title or in the library, then choose your chapter. A confirmed brief and saved chapter text are required.
2. Select **Propose illustrations**. This sends the selected chapter and character descriptions to OpenAI for a paid text request. It saves a draft without generating images. A new proposal replaces the existing storyboard only after confirmation and a successful response.
3. Compare each passage with the image description. Check clothing, the order of actions and who is present. Edit names separated by commas, choose the appropriate portrait for this moment, then edit dialogue and captions. Unmapped names are flagged. Save before leaving to manage characters.
4. Tick **Approve this illustration** for each panel you accept. Editing a panel clears its approval. **Save storyboard** keeps the current edits and approvals, even if some panels are unfinished.

If the chapter text changes, its previous storyboard stays visible for comparison in read-only mode. A replacement starts unapproved. Deleting a chapter removes its storyboard. When merging chapters, the second chapter and its storyboard are removed.

### Illustrate and review a storyboard

Open **Story Studio → Storyboard**, select a chapter and keep the existing storyboard. **Replace storyboard** permanently removes prior panel edits and all their image versions when the new proposal succeeds.

1. Check the panel descriptions and mapped thumbnails. Characters without a reference rely on text and may vary between images. Enter one speaker per line, for example `Lee: Wait!`. Save approved panels using **Save storyboard**. You may leave other panels unfinished.
2. Choose style and quality. Start with **Generate image** on one approved panel to check the look. Confirm the estimated cost before sending a request. **Generate approved** queues only approved panels without images. The browser requests one at a time. Keep the tab open. **Stop after this image** prevents the next request. If generation fails, review the error and existing versions before retrying.
3. Click the picture to enlarge it. **Without text** shows clean art. Edit dialogue and captions and save to update lettering locally on all versions without a new image charge. Choose **Edit text & positions** on the selected image. Select a bubble or caption and type in **Text** to preview changes. Text wraps automatically. Drag each caption or bubble to move it. Drag the green dot separately to aim the speech tail or thought trail. Use **Selected item** to pick overlapping bubbles. **Save Changes** stores positions for this version only. Changed wording updates the storyboard and all versions of this panel. Review and approve the panel and image again after changing wording. Cancel leaves the saved layout unchanged. No image generation is needed.
4. Use **Regenerate** to create another paid version. **Compare** shows previous attempts. **Accept image** selects the version for that panel. A new attempt preserves the current selection. Rejecting an image keeps it available for later comparison. Editing panel content clears acceptance, so review and approve changes. **Review all images** shows the accepted or latest version for each illustrated panel. No PDF is created.
5. **＋ Before**, **＋ After** and **Duplicate** add unapproved shots of the same passage. Blank descriptions may be saved as drafts. Duplicating copies the instructions without any generated art. **Delete panel** removes all its images after confirmation and keeps the passage beside the remaining text. At least one panel must remain. These controls save immediately.

Estimates use the [OpenAI image calculator](https://developers.openai.com/api/docs/guides/image-generation#calculating-costs) for Sunburst 2.6. Low uses 816 × 816 and High uses 1024 × 1024 at maximum quality. Output estimates exclude input charges for descriptions and references. Actual costs can vary. Avoid editing the story elsewhere during generation. A concurrent save can prevent a paid result from being stored.

### Speech and thoughts

In Storyboard dialogue, enter one line per bubble. `Mark: ABC` or `Mark says: "ABC"` gives a speech bubble. `Mark thinks. "ABC"` and `Mark thinks: "ABC"` give a thought cloud with a dotted trail. The name, directive and surrounding quotation marks are omitted from the bubble. You can edit wording and placement together. Each image version remembers positions by speaker and order, so review placements after reordering dialogue.
