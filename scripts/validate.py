#!/usr/bin/env python3
"""Check that every skill in skills/ is well formed.

Run from the repository root:

    python3 scripts/validate.py

Exits with status 1 and a list of problems if any check fails.
Uses only the Python standard library.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
EXAMPLES_DIR = ROOT / "examples"

NAME_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MAX_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024
MAX_BODY_LINES = 500
REQUIRED_HEADINGS = ("## Output", "## Check before you finish")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Split a SKILL.md file into its frontmatter fields and its body.

    Supports the simple `key: value` form these skills use. Raises ValueError
    if the frontmatter block is missing or malformed.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("file must start with a '---' frontmatter line")
    try:
        end = next(i for i, line in enumerate(lines[1:], start=1) if line.strip() == "---")
    except StopIteration:
        raise ValueError("frontmatter is not closed with '---'") from None

    fields: dict[str, str] = {}
    for line in lines[1:end]:
        if not line.strip():
            continue
        key, separator, value = line.partition(":")
        if not separator:
            raise ValueError(f"frontmatter line is not 'key: value': {line!r}")
        fields[key.strip()] = value.strip()
    return fields, "\n".join(lines[end + 1 :])


def check_skill(skill_dir: Path) -> list[str]:
    """Return a list of problems found in one skill folder."""
    problems: list[str] = []
    skill_file = skill_dir / "SKILL.md"
    if not skill_file.is_file():
        return ["missing SKILL.md"]

    try:
        fields, body = parse_frontmatter(skill_file.read_text(encoding="utf-8"))
    except ValueError as error:
        return [str(error)]

    name = fields.get("name", "")
    description = fields.get("description", "")

    if not name:
        problems.append("frontmatter has no 'name'")
    elif name != skill_dir.name:
        problems.append(f"name {name!r} does not match folder {skill_dir.name!r}")
    elif not NAME_PATTERN.match(name) or len(name) > MAX_NAME_LENGTH:
        problems.append("name must be lower-case words joined by hyphens, 64 characters at most")

    if not description:
        problems.append("frontmatter has no 'description'")
    else:
        if len(description) > MAX_DESCRIPTION_LENGTH:
            problems.append(f"description is longer than {MAX_DESCRIPTION_LENGTH} characters")
        if "Use when" not in description:
            problems.append("description must say when to use the skill ('Use when ...')")
        if "<" in description or ">" in description:
            problems.append("description must not contain angle brackets")

    for heading in REQUIRED_HEADINGS:
        if heading not in body:
            problems.append(f"body is missing the section {heading!r}")

    if len(body.splitlines()) > MAX_BODY_LINES:
        problems.append(f"body is longer than {MAX_BODY_LINES} lines")

    if not (EXAMPLES_DIR / f"{skill_dir.name}.md").is_file():
        problems.append(f"no example at examples/{skill_dir.name}.md")

    return problems


def main() -> int:
    skill_dirs = sorted(path for path in SKILLS_DIR.iterdir() if path.is_dir())
    if not skill_dirs:
        print("No skills found in skills/")
        return 1

    failed = False
    for skill_dir in skill_dirs:
        problems = check_skill(skill_dir)
        if problems:
            failed = True
            print(f"FAIL  {skill_dir.name}")
            for problem in problems:
                print(f"      - {problem}")
        else:
            print(f"ok    {skill_dir.name}")

    print(f"\n{len(skill_dirs)} skill(s) checked.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
