"""Image processing and OpenAI transport. No web framework dependencies."""

import base64
import re
from io import BytesIO

import requests
from PIL import Image, ImageOps

MODEL = "gpt-image-2.6-sunburst"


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


def render(key, prompt, mode, refs):
    if not key:
        raise ValueError("Set OPENAI_API_KEY and restart CharacterStudio.")
    mapping = " ".join(f"Reference {i}: {name}." for i, name in enumerate(refs, 1))
    instruction = (
        "Create a photorealistic photograph with natural skin texture, realistic optics and coherent lighting. "
        "Preserve each referenced person's distinct facial features, proportions and identity. Avoid blending identities. "
    )
    body = {
        "model": MODEL,
        "quality": "max",
        "size": "1024x1024",
        "moderation": mode,
        "prompt": instruction + mapping + "\nScene: " + prompt,
        "output_format": "png",
    }
    endpoint = "generations"
    if refs:
        endpoint = "edits"
        body["images"] = [
            {"image_url": "data:image/jpeg;base64," + base64.b64encode(data).decode()}
            for data in refs.values()
        ]
        body["store"] = False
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
        raise ValueError(
            {
                400: "Request rejected. Check the prompt, images and model settings.",
                401: "Check your OpenAI API key.",
                403: "Check model access and organisation verification.",
                429: "Check API credit and rate limits.",
            }.get(
                response.status_code,
                "OpenAI request failed. Check usage before retrying.",
            )
        )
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
