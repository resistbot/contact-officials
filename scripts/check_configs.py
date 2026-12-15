#!/usr/bin/env python3
"""Fast checks for the form configs in this repo. Needs only PyYAML.

Catches the mistakes that otherwise only show up as failed deliveries:

* YAML that doesn't parse, or repeats a key (YAML keeps the last one silently).
* Line endings, tabs and final newlines (see .editorconfig).
* Config shape: `contact_form` with a list of `steps` and a `success` block.
* Steps the form runner doesn't know, and step entries missing a key it
  requires (for example a `fill_in` without `selector` or `value`).
* `value: $SOMETHING` where $SOMETHING isn't a variable the runner fills in,
  e.g. a typo like $NAME_FRIST, which would be typed into the form as-is.
* congress/ file names that aren't bioguide IDs, or that disagree with the
  file's own `bioguide` field.

Usage: python3 scripts/check_configs.py [paths...]   (default: every config)
Exits 1 if anything is wrong, listing every problem found.
"""

import re
import sys
from pathlib import Path

import yaml

CONFIG_DIRS = ["congress", "states", "municipalities", "whitehouse", "us"]

# Keys the form runner reads with no default, per step type. Other keys
# (required, options, captcha_selector, ...) are optional.
REQUIRED_KEYS = {
    "find": ["selector"],
    "fill_in": ["selector", "value"],
    "select": ["name", "selector"],
    "check": ["selector"],
    "uncheck": ["name", "selector"],
    "choose": ["selector"],
    "click_on": ["selector"],
    "wait": ["value"],
    "javascript": ["value"],
    "recaptcha": ["value"],
    "alert": ["value"],
}
STEP_TYPES = set(REQUIRED_KEYS) | {"visit"}

# Variables the form runner fills in from the sender's details.
SENDER_VARIABLES = {
    "$NAME_FIRST", "$NAME_LAST", "$NAME_FULL", "$NAME_PREFIX",
    "$NAME_PREFIX_NO_PERIOD", "$EMAIL", "$SUBJECT", "$TOPIC", "$MESSAGE",
    "$ADDRESS_STREET", "$ADDRESS_STREET_2", "$ADDRESS_COUNTY",
    "$ADDRESS_CITY", "$ADDRESS_STATE_POSTAL_ABBREV", "$ADDRESS_STATE_FULL",
    "$ADDRESS_STREET_CITY_STATE", "$ADDRESS_ZIP5", "$ADDRESS_ZIP4",
    "$ADDRESS_ZIP_PLUS_4", "$ADDRESS_FULL", "$PHONE", "$PHONE_PARENTHESES",
    "$PHONE_DIGITS_ONLY", "$PHONE_AREA_CODE", "$PHONE3", "$PHONE4", "$PHONE7",
    # Filled with the solved captcha text (fill_in steps with captcha_selector).
    "$CAPTCHA_SOLUTION",
}
# Filled in from the official's own record before the form runs.
OFFICIAL_VARIABLES = {
    "$META_OFFICIAL_URL", "$META_OFFICIAL_DISTRICT",
    "$META_OFFICIAL_DISTRICT_ZFILL", "$META_OFFICIAL_FIRST_NAME",
    "$META_OFFICIAL_LAST_NAME", "$META_OFFICIAL_FULL_NAME",
    "$META_OFFICIAL_LAST_SEGMENT_OF_URL", "$META_OFFICIAL_STATE_LEGISLATOR_INDEX",
}
KNOWN_VARIABLES = SENDER_VARIABLES | OFFICIAL_VARIABLES
VARIABLE = re.compile(r"^\$[A-Z][A-Z0-9_]*$")
BIOGUIDE = re.compile(r"^[A-Z]\d{6}$")


class UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that rejects a mapping with the same key twice."""


def _construct_unique_mapping(loader, node, deep=False):
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                None, None, f"duplicate key {key!r}", key_node.start_mark
            )
        seen.add(key)
    return loader.construct_mapping(node, deep)


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping
)


def check_text(raw):
    problems = []
    if b"\r" in raw:
        problems.append("has CRLF line endings; use LF")
    if raw and not raw.endswith(b"\n"):
        problems.append("missing a newline at the end of the file")
    for number, line in enumerate(raw.split(b"\n"), start=1):
        if b"\t" in line:
            problems.append(f"line {number}: contains a tab; indent with spaces")
            break
    return problems


def check_steps(steps):
    problems = []
    for index, step in enumerate(steps, start=1):
        where = f"step {index}"
        if not isinstance(step, dict) or len(step) != 1:
            problems.append(f"{where}: should be a single `action: [...]` mapping")
            continue
        action, entries = next(iter(step.items()))
        if action not in STEP_TYPES:
            problems.append(f"{where}: unknown step type {action!r}")
            continue
        if action == "visit":
            if not isinstance(entries, str) or not entries.startswith(
                ("http://", "https://", "$META_")
            ):
                problems.append(f"{where}: visit should be an http(s) URL")
            continue
        if not isinstance(entries, list) or not entries:
            problems.append(f"{where} ({action}): should be a non-empty list")
            continue
        for number, entry in enumerate(entries, start=1):
            label = f"{where} ({action} #{number})"
            if not isinstance(entry, dict):
                problems.append(f"{label}: should be a mapping")
                continue
            missing = [key for key in REQUIRED_KEYS[action] if key not in entry]
            if missing:
                problems.append(f"{label}: missing {', '.join(missing)}")
            value = entry.get("value")
            if (
                isinstance(value, str)
                and VARIABLE.match(value)
                and value not in KNOWN_VARIABLES
            ):
                problems.append(f"{label}: unknown variable {value}")
    return problems


def check_config(path, config):
    if not isinstance(config, dict):
        return ["should be a mapping with a contact_form"]
    contact_form = config.get("contact_form")
    if not isinstance(contact_form, dict):
        return ["missing contact_form"]
    problems = []
    steps = contact_form.get("steps")
    if not isinstance(steps, list) or not steps:
        problems.append("contact_form.steps should be a non-empty list")
    else:
        problems.extend(check_steps(steps))
    if not isinstance(contact_form.get("success"), dict):
        problems.append("contact_form.success is missing")

    if path.parts[0] == "congress":
        if not BIOGUIDE.match(path.stem):
            problems.append("congress/ file names should be a bioguide ID, e.g. A000001")
        bioguide = config.get("bioguide")
        if bioguide is not None and str(bioguide).strip() != path.stem:
            problems.append(f"bioguide {bioguide!r} doesn't match the file name")
    return problems


def check_file(path):
    raw = path.read_bytes()
    problems = check_text(raw)
    try:
        config = yaml.load(raw, Loader=UniqueKeyLoader)
    except yaml.YAMLError as exc:
        return problems + [f"YAML error: {exc}".replace("\n", " ")]
    return problems + check_config(path, config)


def config_paths(args):
    if args:
        return [Path(arg) for arg in args if arg.endswith((".yaml", ".yml"))]
    return sorted(
        path
        for directory in CONFIG_DIRS
        for pattern in ("*.yaml", "*.yml")
        for path in Path(directory).rglob(pattern)
    )


def main(args):
    paths = config_paths(args)
    failed = 0
    for path in paths:
        problems = check_file(path)
        if problems:
            failed += 1
            for problem in problems:
                print(f"{path}: {problem}")
    print(f"Checked {len(paths)} config(s); {failed} with problems.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
