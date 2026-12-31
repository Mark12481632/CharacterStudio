"""Image processing and OpenAI transport. No web framework dependencies."""

import base64
import json
import logging
import re
from io import BytesIO

import requests
from PIL import Image, ImageOps

request_log = logging.getLogger("studio.references")

MODEL = "gpt-image-2.6-sunburst"


PRESETS = {"high": ("max", "1024x1024"), "low": ("low", "816x816")}


def normalize(stream):
    try:
        with Image.open(stream, formats=["JPEG", "PNG", "WEBP"]) as im:
            if im.width * im.height > 25000000 or getattr(im, "is_animated", False):
                raise ValueError
            im.thumbnail((2048, 2048))
            photo = ImageOps.exif_transpose(im).convert("RGBA")
            background = Image.new("RGB", photo.size, "white")
            background.paste(photo, mask=photo.getchannel("A"))
            output = BytesIO()
            background.save(output, "JPEG", quality=95, subsampling=0)
            return output.getvalue()
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(
            "Use a valid still JPEG, PNG or WebP up to 25 megapixels."
        ) from exc


def match(prompt, names):
    if not names:
        return []
    choices = "|".join(map(re.escape, sorted(names, key=len, reverse=True)))
    found = re.finditer(r"(?<!\w)(?:" + choices + r")(?!\w)", prompt, re.IGNORECASE)
    return list(
        dict.fromkeys(
            next(
                name
                for name in names
                if re.fullmatch(re.escape(name), m[0], re.IGNORECASE)
            )
            for m in found
        )
    )


def redact(value, key):
    return re.sub(
        r"(?i)(?:\bsk-|\bBearer\s+|data:image/)\S+",
        "[redacted]",
        value.replace(key, "[redacted]"),
    )


def construct_prompt(scene, indexed, style=None):
    instructions = [
        style
        or "Create a photorealistic photograph with natural skin texture, realistic optics and coherent lighting."
    ]
    if indexed:
        instructions.extend(
            [
                "Character identities in attachment order (image numbering starts at 1):",
                *(
                    f'Image {index} = "{name}". Use only image {index} for {name}’s identity.'
                    for index, name, _ in indexed
                ),
                "Preserve each person's facial features and proportions. Keep identities distinct. "
                "Never swap faces, roles or actions between characters or blend their features. "
                "Image numbers identify attachments, not left-to-right positions in the scene.",
            ]
        )
    return "\n".join([*instructions, "Scene: " + scene])


def render(key, prompt, mode, refs, *, quality="high", style=None):
    detail, size = PRESETS[quality]
    if not key:
        raise ValueError("Set OPENAI_API_KEY and restart CharacterStudio.")
    indexed = [(i, name, photo) for i, (name, photo) in enumerate(refs.items(), 1)]
    body = {
        "model": MODEL,
        "quality": detail,
        "size": size,
        "moderation": mode,
        "prompt": construct_prompt(prompt, indexed, style),
        "output_format": "png",
    }
    endpoint = "generations"
    if indexed:
        endpoint = "edits"
        body["images"] = [
            {"image_url": "data:image/jpeg;base64," + base64.b64encode(data).decode()}
            for _, _, data in indexed
        ]
        body["store"] = False
    if request_log.isEnabledFor(logging.DEBUG):
        request_log.debug(
            "%s",
            json.dumps(
                {
                    "references": [
                        {"image": i, "name": redact(name, key)}
                        for i, name, _ in indexed
                    ],
                    "prompt": redact(body["prompt"], key),
                },
                ensure_ascii=False,
            ),
        )
    try:
        response = requests.post(
            "https://api.openai.com/v1/images/" + endpoint,
            json=body,
            headers={"Authorization": "Bearer " + key},
            timeout=(10, 300),
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        raise ValueError(
            "Connection failed. Check API usage before retrying to avoid duplicate charges."
        ) from exc
    if response.status_code != 200:
        raise ValueError(rejection_message(response, key))
    try:
        data = base64.b64decode(response.json()["data"][0]["b64_json"], validate=True)
        with Image.open(BytesIO(data), formats=["PNG"]) as im:
            im.verify()
        return data
    except (
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        OSError,
        SyntaxError,
        Image.DecompressionBombError,
    ) as exc:
        raise ValueError(
            "Invalid image response. Check usage before retrying."
        ) from exc


def rejection_message(response, key):
    """Expose selected provider fields, never the raw response or auth errors."""
    status = response.status_code
    if status == 401:
        return "Check your OpenAI API key."
    fallback = {
        400: "Request rejected. Check the prompt, images and model settings.",
        403: "Check model access and organisation verification.",
        429: "Check API credit and rate limits.",
    }.get(status, "OpenAI request failed. Check usage before retrying.")
    try:
        payload = response.json()
    except ValueError:
        return fallback
    error = payload.get("error") if isinstance(payload, dict) else None
    if not isinstance(error, dict):
        return fallback

    def clean(value):
        if not isinstance(value, str):
            return ""
        return redact(value.strip(), key)

    message = clean(error.get("message"))
    code = clean(error.get("code")) or clean(error.get("type"))
    lines = [f"OpenAI (HTTP {status})", message]
    if code:
        lines.append(f"Code: {code}")
    details = error.get("moderation_details")
    if isinstance(details, dict):
        stage = clean(details.get("moderation_stage"))
        if stage:
            lines.append(f"Moderation stage: {stage}")
        categories = details.get("categories")
        if isinstance(categories, list):
            labels = ", ".join(filter(None, map(clean, categories)))
            if labels:
                lines.append(f"Categories: {labels}")
    if not message and len(lines) == 2:
        return fallback
    return "\n".join(filter(None, lines))
