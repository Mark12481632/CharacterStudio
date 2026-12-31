"""Optional story character details shared by portrait and scene prompts."""

import re

FIELDS = {
    "height": ("Height without shoes", "170 cm or 5′7″"),
    "weight": ("Weight (kg)", "70"),
    "age": ("Age (years)", "30"),
    "build": ("Build", "Slim, broad shoulders"),
    "musculature": ("Musculature", "Athletic"),
    "features": ("Distinguishing features", "Hair, eyes, scars"),
    "footwear": ("Usual footwear", "Flat shoes"),
}


def centimeters(value):
    value = value.lower().strip()
    if match := re.fullmatch(
        r"""(\d{1,2})\s*(?:ft|feet|['′’])\s*(?:(\d{1,2})\s*(?:in|inches|["″”])?)?""",
        value,
    ):
        feet, inches = map(int, match.groups("0"))
        if inches < 12 and feet + inches:
            return round((feet * 12 + inches) * 2.54, 2)
    elif match := re.fullmatch(r"(\d{1,3}(?:\.\d{1,2})?)\s*(?:cm)?", value):
        if float(match[1]) > 0:
            return float(match[1])
    raise ValueError(
        "Use centimetres or feet and inches for height, e.g. 170 cm or 5′7″."
    )


def parse(form, existing=None):
    result = {}
    for key, (label, _) in FIELDS.items():
        value = form.get(key, (existing or {}).get(key, "")).strip()
        if not value:
            continue
        if len(value) > 200:
            raise ValueError(f"Limit {label} to 200 characters.")
        if key == "height":
            centimeters(value)
        if key == "age" and not re.fullmatch(r"[0-9]{1,3}", value):
            raise ValueError("Enter age in whole years.")
        if key == "weight" and (
            not re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,2})?", value) or not float(value)
        ):
            raise ValueError("Enter weight as a positive number in kg.")
        result[key] = value
    return result


def describe(person):
    parts = [person.get("description", "")]
    for key, (label, _) in FIELDS.items():
        if value := person.get(key):
            if key == "height":
                value = f"{centimeters(value):g} cm"
            parts.append(f"{label}: {value}")
    return "; ".join(filter(None, parts))


def directions(names, people):
    mapped = {p["name"].casefold(): p for p in people}
    cast, heights = [], []
    for name in names:
        person = mapped.get(name.casefold(), {})
        cast.append(" — ".join(filter(None, (name, describe(person)))))
        if person.get("height"):
            heights.append((centimeters(person["height"]), name))
    if not cast:
        return ""
    lines = ["Characters present: " + "; ".join(cast)]
    if heights:
        lines.append(
            "Use the stated body measurements over apparent scale in reference photos. Respect perspective, posture and footwear in the scene. When possible show standing characters on the same ground plane at equal camera distance."
        )
        heights.sort()
        for (a, first), (b, second) in zip(heights, heights[1:]):
            relation = f"{b - a:g} cm shorter than" if b != a else "the same height as"
            lines.append(f"Without shoes, {first} is {relation} {second}.")
    return "\n" + "\n".join(lines)
