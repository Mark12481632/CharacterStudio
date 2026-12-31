"""A story is one atomic document in its owner's library."""

from uuid import uuid4

from . import writing


def field(data, key, *, optional=False):
    value = data.get(key, "")
    if not isinstance(value, str) or not (optional or value.strip()):
        raise ValueError(f"Enter a valid {key}.")
    try:
        value.encode()
    except UnicodeError:
        raise ValueError("Invalid text.") from None
    return value if optional else value.strip()


def chapter(title, prose=""):
    return dict(id=uuid4().hex, title=title, prose=prose, approved=False)


def create(data):
    return dict(
        title=field(data, "title"),
        premise=field(data, "premise"),
        genres=[
            g.strip()
            for g in field(data, "genres", optional=True).split(",")
            if g.strip()
        ],
        interpretation="",
        confirmed=False,
        chapters=[chapter("Chapter 1")],
        history=[],
    )


def stage(story):
    if not story["confirmed"]:
        return "Brief"
    if all(c["approved"] for c in story["chapters"]):
        return "Approved"
    return "Writing"


def discuss(story, data, task, current=None):
    message = field(data, "message", optional=True).strip()
    if task == "interpret":
        if story["confirmed"]:
            raise ValueError("The brief is already approved.")
    elif task == "chat" and not message:
        raise ValueError("Enter a message.")
    context = dict(
        story,
        chapters=[
            {k: v for k, v in ch.items() if k != "board"} for ch in story["chapters"]
        ],
    )
    discussion, proposal = writing.write(
        task, dict(story=context, selected=current, message=message)
    )
    turn = dict(message=message, discussion=discussion, task=task, chapter=current)
    if task == "interpret":
        story["interpretation"] = proposal
        turn["brief"] = proposal
    elif proposal:
        turn.update(proposal=proposal, decision="pending")
    story["history"].append(turn)


def change(story, data):
    action = data.get("action")
    if action == "rename":
        story["title"] = field(data, "title")
        return
    if action == "interpret":
        return discuss(story, data, action)
    if action == "confirm" and not story["confirmed"]:
        if not story["interpretation"]:
            if story["genres"] or story["history"]:
                raise ValueError("Discuss the brief with the AI before approving it.")
            story["interpretation"] = story["premise"]
        story["confirmed"] = True
        return
    if not story["confirmed"]:
        raise ValueError("Confirm the brief first.")
    chapters = story["chapters"]
    index = next(
        (i for i, c in enumerate(chapters) if c["id"] == data.get("chapter")), None
    )
    if index is None:
        raise ValueError("Choose a chapter.")
    current = chapters[index]
    if "prose" in data:
        current["prose"] = field(data, "prose", optional=True)
    edits = data.get("edits", {})
    if not isinstance(edits, dict):
        raise ValueError("Invalid proposal edits.")
    for number, turn in enumerate(story["history"]):
        if (
            str(number) in edits
            and turn.get("decision") == "pending"
            and turn["chapter"] == current["id"]
        ):
            turn["draft"] = field(edits, str(number), optional=True)
    if action == "save":
        return
    if action in ("opening", "chat", "summary", "division"):
        return discuss(story, data, action, current["id"])
    if action in ("accept", "reject"):
        number = data.get("turn")
        if type(number) is not int or not 0 <= number < len(story["history"]):
            raise ValueError("Unknown proposal.")
        turn = story["history"][number]
        if turn.get("decision") != "pending" or turn["chapter"] != current["id"]:
            raise ValueError("Choose a pending proposal for this chapter.")
        if action == "accept":
            passage = field(data, "passage")
            current["prose"] += ("\n\n" if current["prose"] else "") + passage
            turn.update(decision="accepted", accepted=passage)
        else:
            turn["decision"] = "rejected"
        return
    if action == "approve" and current["prose"].strip():
        current["approved"] = True
    elif action == "draft":
        current["approved"] = False
    elif action == "name":
        current["title"] = field(data, "title")
    elif action == "add":
        chapters.insert(index + 1, chapter(field(data, "title")))
    elif action == "split":
        # Browser selectionStart counts UTF-16 code units.
        offset = data.get("offset")
        encoded = current["prose"].encode("utf-16-le")
        if type(offset) is not int or not 0 < offset * 2 < len(encoded):
            raise ValueError("Place the cursor inside the prose.")
        try:
            before = encoded[: offset * 2].decode("utf-16-le")
            after = encoded[offset * 2 :].decode("utf-16-le")
        except UnicodeError:
            raise ValueError("Choose a different break.") from None
        current.update(prose=before, approved=False)
        chapters.insert(index + 1, chapter(field(data, "title"), after))
    elif action in ("up", "down"):
        target = index + (-1 if action == "up" else 1)
        if not 0 <= target < len(chapters):
            raise ValueError("Cannot move further.")
        chapters.insert(target, chapters.pop(index))
    elif action == "merge" and index + 1 < len(chapters):
        other = chapters.pop(index + 1)
        current.update(prose=current["prose"] + "\n\n" + other["prose"], approved=False)
        for turn in story["history"]:
            if turn["chapter"] == other["id"]:
                turn["chapter"] = current["id"]
    elif (
        action == "remove"
        and len(chapters) > 1
        and data.get("confirm") == current["id"]
    ):
        chapters.pop(index)
        for turn in story["history"]:
            if turn["chapter"] == current["id"]:
                turn["former"] = current["title"]
                if turn.get("decision") == "pending":
                    turn["decision"] = "withdrawn"
    else:
        raise ValueError("Check the chapter and action. Keep at least one chapter.")
