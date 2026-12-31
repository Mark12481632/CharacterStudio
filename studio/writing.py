"""Writing provider. Return discussion and an optional separate prose proposal."""

import json
import os

import requests

TASKS = {
    "interpret": (
        "Discuss the author's story idea conversationally. Use their latest reply and "
        "previous answers. Explain any genres briefly in context. In discussion, ask "
        "only essential unanswered questions, numbered, and keep proposal empty if "
        "clarification is needed. Otherwise put the complete agreed story brief "
        "(premise, genre, tone and author decisions, without questions) in proposal. "
        "In discussion say it is ready to save if it matches their intent. Respect a "
        "request to finish with available details. Never claim it is already approved. "
        "Do not invent plot or write chapter prose."
    ),
    "opening": "Proactively suggest a compelling opening. Explain briefly in discussion and put ready-to-append opening prose in proposal.",
    "chat": "Answer the author. Proactively suggest a development, twist, dialogue or improvement. Put a short, ready-to-append passage for the selected chapter in proposal when appropriate.",
    "summary": "Summarise only the selected chapter's existing prose in discussion. Leave proposal empty.",
    "division": "Suggest a chapter break in discussion, quoting the exact words at the break and explaining why. Leave proposal empty.",
}


def write(task, context):
    instructions = (
        "You are a fiction editor for adult readers. Return a JSON object with "
        "string fields discussion and proposal. Keep editorial discussion separate "
        "from fictional dialogue. Only confirmed brief and current prose establish "
        "facts. Never assume rejected or pending suggestions happened. " + TASKS[task]
    )
    result = request_json(instructions, context)
    try:
        discussion, proposal = result["discussion"], result["proposal"]
        if (
            not isinstance(discussion, str)
            or not discussion.strip()
            or not isinstance(proposal, str)
        ):
            raise ValueError
        return discussion.strip(), proposal.strip() if task in (
            "interpret",
            "chat",
            "opening",
        ) else ""
    except ValueError, KeyError:
        raise ValueError(
            "No usable writing response. The story is unchanged."
        ) from None


def request_json(instructions, context):
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        raise ValueError("AI writing is unavailable. You can still save locally.")
    try:
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": "gpt-4.1-mini",
                "store": False,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": instructions},
                    {
                        "role": "user",
                        "content": json.dumps(context, ensure_ascii=False),
                    },
                ],
            },
            timeout=(10, 120),
            allow_redirects=False,
        )
        if response.status_code != 200:
            raise ValueError
        content = response.json()["choices"][0]["message"]["content"]
        result = json.loads(content)
        if (
            not isinstance(result, dict)
            or key in content
            or key in json.dumps(result, ensure_ascii=False)
        ):
            raise ValueError
        return result
    except requests.RequestException, ValueError, TypeError, KeyError, IndexError:
        raise ValueError(
            "No usable writing response. Check provider access or shorten the story and try again."
        ) from None
