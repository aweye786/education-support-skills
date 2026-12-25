#!/usr/bin/env python3
"""Check that each worked example obeys the measurable rules of its skill.

Run from the repository root:

    python3 scripts/check_examples.py

Every failure is printed as ``file:line: [rule] message: 'offending text'`` and
the exit status is 1. Uses only the Python standard library.

Only the "## Response" section of an example is checked, because that is the
part a skill produces.

Definitions used by the checks:

word
    A run of characters between spaces (or dashes of the en and em kind) that
    contains at least one letter or digit. So "I'm", "side-on", "3-minute" and
    "5" are one word each, "1 to 5" is three, and arrows, blanks, tick boxes
    and ellipses are not words.
sentence
    Ends at ".", "?" or "!" (with any closing quotes, brackets or emphasis
    marks) followed by a space, or at the end of a block. An ellipsis, "e.g.",
    "i.e." and titles such as "Mr." do not end a sentence.
block
    A paragraph, list item, table cell, tick-box line, line of code or
    stand-alone bold label. Lines wrapped inside a paragraph or list item are
    joined. Headings are not sentences.
quoted
    Text between a pair of straight or curly double quotation marks. Single
    quotation marks do not count.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, NamedTuple

ROOT = Path(__file__).resolve().parent.parent

MAX_WORDS_PER_SPOKEN_LINE = 10
SPOKEN_LINES_PER_STAGE = (3, 4)
MAX_WORDS_PER_STEP = 5
STEPS_PER_STRIP = (3, 6)
ADULT_BULLETS = (2, 3)
MAX_WORDS_PER_SENTENCE = 14  # The skill says "under 15 words".
VERSION_MARKS = ("▲", "●", "■")  # Core, Supported, Highly supported.
SUPPORTED_MARKS = ("●", "■")
STRIP_COLUMNS = ("step", "what to do", "symbol", "finished when")

RULES = {
    "example/response-section": "The example has a '## Response' section.",
    "example/unbalanced-quote": "Double quotation marks are paired.",
    "de-escalation/stages": "The three stages exist, in order.",
    "de-escalation/closing-sections": "The three closing sections exist.",
    "de-escalation/lines-per-stage": "Each stage has three or four spoken lines.",
    "de-escalation/words-per-line": "Each spoken line has ten words or fewer.",
    "de-escalation/unquoted-text": "Words in a stage are quoted, or marked as directions.",
    "de-escalation/avoided-phrase": "No spoken line uses a phrase the skill says to avoid.",
    "visual-schedule/strip-table": "The session strip is a table with the four columns.",
    "visual-schedule/step-count": "The strip has three to six steps, numbered in order.",
    "visual-schedule/words-per-step": "Each step in the table has five words or fewer.",
    "visual-schedule/finished-when": "Each step says when it is finished.",
    "visual-schedule/symbol": "Each step has one '[symbol: ...]' placeholder.",
    "visual-schedule/print-steps": "The print version has the same steps, numbered, with tick boxes.",
    "visual-schedule/print-words": "Each step in the print version has five words or fewer.",
    "visual-schedule/change-card": "A change card comes first and has its three rows.",
    "visual-schedule/adult-notes": "The notes for the adult are two or three bullet points.",
    "worksheet/learning-objective": "The learning objective is stated.",
    "worksheet/versions": "There are three versions, marked in order.",
    "worksheet/title": "Every version has the same title.",
    "worksheet/label": "No version heading uses a label word.",
    "worksheet/question-numbers": "Every version has the same question numbers.",
    "worksheet/sentence-length": "Sentences in supported versions have under 15 words.",
    "worksheet/emphasis": "No version uses italics or underlining.",
    "worksheet/key-words": "Supported versions have a 'Key words' box before question 1.",
    "worksheet/worked-example": "Supported versions have a worked example before question 1.",
    "worksheet/adult-notes": "'Notes for the adult' exists and covers each version.",
    "incident/output-sections": "Questions, Record and Words changed exist; Questions precede the record.",
    "incident/questions-list": "The Questions section is a list.",
    "incident/headings": "The record has the seven headings, in order.",
    "incident/judgement-word": "No listed judgement word appears outside quotation marks.",
}


class SkillError(Exception):
    """A SKILL.md no longer contains a list that a check reads from it."""


class Line(NamedTuple):
    """One line of a file with its 1-based number."""

    number: int
    text: str


@dataclass(frozen=True)
class Failure:
    """One broken rule at one place."""

    path: str
    line: int
    rule: str
    message: str
    text: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: [{self.rule}] {self.message}: {self.text!r}"


@dataclass
class Heading:
    """A Markdown heading and the lines under it."""

    line: int
    level: int
    title: str
    body: list[Line] = field(default_factory=list)


@dataclass
class Block:
    """A unit of text. ``kind`` says what sort of Markdown it came from."""

    kind: str  # paragraph, item, cell, code, label or heading
    parts: list[Line]

    @property
    def text(self) -> str:
        """The block's lines joined with single spaces."""
        return " ".join(part.text for part in self.parts)

    @property
    def line(self) -> int:
        """The number of the first line."""
        return self.parts[0].number


# ---------------------------------------------------------------------------
# Words, sentences and quotations
# ---------------------------------------------------------------------------


def words(text: str) -> list[str]:
    """Split text into words, as defined in the module docstring."""
    return [token for token in re.split(r"[\s—–]+", text) if any(c.isalnum() for c in token)]


def count_words(text: str) -> int:
    """Return the number of words in text."""
    return len(words(text))


_SENTENCE_END = re.compile(r"([.?!]+)[\"'”’)\]*_]*(?=\s|$)")
_ABBREVIATIONS = re.compile(r"(?:\be\.g|\bi\.e|\bMr|\bMrs|\bMs|\bDr)\.$")


def split_sentences(text: str) -> list[str]:
    """Split the text of one block into sentences that contain words."""
    sentences = []
    start = 0
    for match in _SENTENCE_END.finditer(text):
        if match.group(1).startswith(".."):  # an ellipsis is a blank to fill in
            continue
        if _ABBREVIATIONS.search(text[: match.end(1)]):
            continue
        sentences.append(text[start : match.end()].strip())
        start = match.end()
    sentences.append(text[start:].strip())
    return [sentence for sentence in sentences if words(sentence)]


_QUOTED = re.compile(r'"[^"“”]*"|“[^"“”]*”')


def quoted_spans(text: str) -> list[tuple[int, int]] | None:
    """Return the (start, end) of each quotation, or None if marks are unpaired.

    Refusing to guess matters: one stray mark would otherwise shift the pairing
    and hide the writer's own words inside a "quotation".
    """
    spans = [match.span() for match in _QUOTED.finditer(text)]
    remainder = _QUOTED.sub("", text)
    if any(mark in remainder for mark in '"“”'):
        return None
    return spans


def mask(text: str, spans: list[tuple[int, int]]) -> str:
    """Blank out the given spans without moving any other character."""
    characters = list(text)
    for start, end in spans:
        characters[start:end] = " " * (end - start)
    return "".join(characters)


def phrase_pattern(phrase: str, suffix: str = "") -> re.Pattern[str]:
    """Match a whole word or phrase, ignoring case, hyphenation and apostrophe style."""
    parts = [re.escape(part) for part in re.split(r"[\s-]+", phrase.replace("’", "'")) if part]
    body = r"[\s-]+".join(parts).replace("'", "['’]")
    return re.compile(rf"(?<![^\W_]){body}{suffix}(?![^\W_])", re.IGNORECASE)


def plain(text: str) -> str:
    """Remove emphasis and code markers from a short piece of text."""
    return re.sub(r"[*`]|(?<!\w)_|_(?!\w)", "", text).strip()


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------


def to_lines(text: str) -> list[Line]:
    """Number the lines of a file from 1."""
    return [Line(number, line) for number, line in enumerate(text.lstrip("\ufeff").splitlines(), 1)]


def headings(lines: list[Line]) -> list[Heading]:
    """Find every heading outside code fences, each with the lines it covers."""
    found: list[tuple[int, Heading]] = []
    in_fence = False
    for index, line in enumerate(lines):
        if line.text.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        match = None if in_fence else re.match(r"(#{1,6})\s+(.*)", line.text)
        if match:
            found.append((index, Heading(line.number, len(match[1]), match[2].strip())))
    for position, (index, heading) in enumerate(found):
        end = next(
            (i for i, other in found[position + 1 :] if other.level <= heading.level), len(lines)
        )
        heading.body = lines[index + 1 : end]
    return [heading for _, heading in found]


def find_heading(lines: list[Line], title: str) -> Heading | None:
    """Return the first heading whose title starts with ``title``, ignoring case."""
    wanted = title.lower()
    return next((h for h in headings(lines) if h.title.lower().startswith(wanted)), None)


def split_row(row: str) -> list[str]:
    """Split a table row into cells. A pipe written as ``\\|`` stays in its cell."""
    inner = re.sub(r"^\||(?<!\\)\|$", "", row.strip())
    return [cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", inner)]


def is_separator_row(cells: list[str]) -> bool:
    """True for the ``|---|---|`` row under a table header."""
    return all(re.fullmatch(r":?-+:?", cell) for cell in cells)


def table_rows(lines: list[Line]) -> list[tuple[int, list[str]]]:
    """Return (line number, cells) for each row of the tables in ``lines``."""
    rows = []
    for line in lines:
        if line.text.lstrip().startswith("|"):
            cells = split_row(line.text)
            if not is_separator_row(cells):
                rows.append((line.number, cells))
    return rows


def blocks(lines: list[Line]) -> list[Block]:
    """Group lines into blocks, as defined in the module docstring."""
    result: list[Block] = []
    current: Block | None = None
    in_fence = False
    for number, raw in lines:
        text = re.sub(r"^\s*>\s?", "", raw).strip()
        if text.startswith("```"):
            in_fence, current = not in_fence, None
            continue
        if in_fence:
            if text:
                result.append(Block("code", [Line(number, text)]))
            continue
        if not text or re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", text):
            current = None
            continue
        heading = re.match(r"#{1,6}\s+(.*)", text)
        label = re.fullmatch(r"\*\*[^*]+\*\*:?", text)
        item = re.match(r"(?:[-*+]|\d+[.)])\s+(.*)", text)
        if heading or label:
            kind = "heading" if heading else "label"
            result.append(Block(kind, [Line(number, heading[1] if heading else text)]))
            current = None
        elif text.startswith("|"):
            cells = split_row(text)
            if not is_separator_row(cells):
                result += [Block("cell", [Line(number, cell)]) for cell in cells if cell]
            current = None
        elif item:
            current = Block("item", [Line(number, item[1])])
            result.append(current)
        elif current and not re.match(r"☐|\[ \]", text):
            current.parts.append(Line(number, text))
        else:
            current = Block("paragraph", [Line(number, text)])
            result.append(current)
    return result


# ---------------------------------------------------------------------------
# Lists read from SKILL.md, so that each has one source of truth
# ---------------------------------------------------------------------------


def quoted_list(skill_text: str, opening: str) -> list[str]:
    """Return the quoted terms in the SKILL.md block that starts with ``opening``."""
    for block in blocks(to_lines(skill_text)):
        if block.text.startswith(opening):
            terms = [m[1:-1].strip(" .,?!") for m in _QUOTED.findall(block.text)]
            if terms:
                return terms
    raise SkillError(f"SKILL.md has no quoted list in a block starting {opening!r}")


def bold_list(skill_text: str, section: str, marker: str, expected: int) -> list[str]:
    """Return the bold names of the list items under one SKILL.md heading.

    ``marker`` is a regular expression for the list marker.
    """
    heading = find_heading(to_lines(skill_text), section)
    body = heading.body if heading else []
    names = [m[1] for line in body if (m := re.match(rf"{marker} \*\*(.+?)\*\*", line.text))]
    if len(names) != expected:
        raise SkillError(f"SKILL.md section {section!r} should list {expected} bold items")
    return names


# ---------------------------------------------------------------------------
# The checks
# ---------------------------------------------------------------------------


class Report:
    """Collects the failures found in one example."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.failures: list[Failure] = []

    def add(self, line: int, rule: str, message: str, text: str) -> None:
        """Record a failure. ``rule`` must be one of RULES."""
        assert rule in RULES, rule
        self.failures.append(Failure(self.path, line, rule, message, text))


def check_de_escalation(response: Heading, skill_text: str, report: Report) -> None:
    """Check the three stages, the closing sections and every spoken line."""
    stages = bold_list(skill_text, "Output", r"\d\.", 3)
    closing = bold_list(skill_text, "Output", r"-", 3)
    avoided = quoted_list(skill_text, "Avoid:")

    for title in closing:
        if not find_heading(response.body, title):
            report.add(response.line, "de-escalation/closing-sections", "section is missing", title)

    previous_line = 0
    for number, name in enumerate(stages, 1):
        stage = find_heading(response.body, f"{number}. {name}")
        if not stage:
            report.add(response.line, "de-escalation/stages", "stage is missing", name)
            continue
        if stage.line < previous_line:
            report.add(stage.line, "de-escalation/stages", "stage is out of order", stage.title)
        previous_line = stage.line
        _check_stage(stage, avoided, report)


def _check_stage(stage: Heading, avoided: list[str], report: Report) -> None:
    """Check the blocks of one stage of a de-escalation script."""
    spoken_lines = 0
    for block in blocks(stage.body):
        if block.kind == "heading":
            continue
        text = block.text
        spans = quoted_spans(text)
        if spans is None:
            report.add(block.line, "example/unbalanced-quote", "unpaired quotation mark", text)
            continue
        # Brackets outside quotations are stage directions, and so is any
        # quotation inside them.
        directions = [m.span() for m in re.finditer(r"\([^()]*\)", mask(text, spans))]
        spoken = [
            span for span in spans if not any(a <= span[0] and span[1] <= b for a, b in directions)
        ]
        outside = mask(text, spans + directions)
        if spoken:
            lead_in = plain(outside[: spoken[0][0]])
            rest = outside[spoken[0][0] :]
        else:
            lead_in, rest = plain(outside), ""
        # A lead-in such as "If she stands to leave:" is allowed outside a
        # list item without quotes; anything else unquoted could be a line
        # that escapes the word limit.
        bad_lead_in = words(lead_in) and not (
            lead_in.endswith(":") and (spoken or block.kind != "item")
        )
        if bad_lead_in or words(rest):
            report.add(
                block.line,
                "de-escalation/unquoted-text",
                "put spoken words in double quotes and directions in brackets",
                text,
            )
        if not spoken:
            continue
        spoken_lines += 1
        said = " ".join(text[start + 1 : end - 1] for start, end in spoken)
        if count_words(said) > MAX_WORDS_PER_SPOKEN_LINE:
            report.add(
                block.line,
                "de-escalation/words-per-line",
                f"spoken line has {count_words(said)} words, limit {MAX_WORDS_PER_SPOKEN_LINE}",
                said,
            )
        for phrase in avoided:
            if phrase_pattern(phrase).search(said):
                report.add(
                    block.line, "de-escalation/avoided-phrase", f"avoid {phrase!r}", said
                )
    low, high = SPOKEN_LINES_PER_STAGE
    if not low <= spoken_lines <= high:
        report.add(
            stage.line,
            "de-escalation/lines-per-stage",
            f"stage has {spoken_lines} spoken lines, expected {low} to {high}",
            stage.title,
        )


def check_visual_schedule(response: Heading, skill_text: str, report: Report) -> None:
    """Check the session strip, print version, change card and adult notes."""
    strip = find_heading(response.body, "Session strip")
    steps = _check_strip(strip, response, report)
    _check_print_version(response, steps, report)

    card = find_heading(response.body, "Change card")
    if card:
        if strip and card.line > strip.line:
            report.add(card.line, "visual-schedule/change-card", "must come first", card.title)
        rows = [cells for _, cells in table_rows(card.body) if len(cells) > 1]
        for wanted in ("what is different", "what stays the same", "who"):
            if not any(
                plain(cells[0]).lower().startswith(wanted) and words(cells[1]) for cells in rows
            ):
                report.add(card.line, "visual-schedule/change-card", "row is missing", wanted)

    notes = find_heading(response.body, "For the adult")
    note_blocks = [b for b in blocks(notes.body) if b.kind != "heading"] if notes else []
    bullets = [b for b in note_blocks if b.kind == "item"]
    low, high = ADULT_BULLETS
    if not low <= len(bullets) <= high or len(bullets) != len(note_blocks):
        report.add(
            notes.line if notes else response.line,
            "visual-schedule/adult-notes",
            f"expected {low} to {high} bullet points and nothing else, "
            f"found {len(bullets)} bullets in {len(note_blocks)} blocks",
            "For the adult",
        )


def _check_strip(strip: Heading | None, response: Heading, report: Report) -> int | None:
    """Check the session strip table. Return its number of steps, or None."""
    rows = table_rows(strip.body) if strip else []
    if not rows or tuple(plain(c).lower() for c in rows[0][1]) != STRIP_COLUMNS:
        report.add(
            strip.line if strip else response.line,
            "visual-schedule/strip-table",
            "need a 'Session strip' table with columns Step, What to do, Symbol, Finished when",
            "Session strip",
        )
        return None
    steps = rows[1:]
    low, high = STEPS_PER_STRIP
    if not low <= len(steps) <= high:
        report.add(
            strip.line,
            "visual-schedule/step-count",
            f"strip has {len(steps)} steps, expected {low} to {high}",
            "Session strip",
        )
    for position, (line, cells) in enumerate(steps, 1):
        row = " | ".join(cells)
        if len(cells) != len(STRIP_COLUMNS):
            report.add(line, "visual-schedule/strip-table", "row does not have four cells", row)
            continue
        step, action, symbol, finished = cells
        if step != str(position):
            report.add(line, "visual-schedule/step-count", f"expected step {position}", row)
        if not 0 < count_words(plain(action)) <= MAX_WORDS_PER_STEP:
            report.add(
                line,
                "visual-schedule/words-per-step",
                f"step has {count_words(plain(action))} words, limit {MAX_WORDS_PER_STEP}",
                action,
            )
        if not words(finished) or plain(finished).lower() in ("n/a", "tbc"):
            report.add(line, "visual-schedule/finished-when", "no end point", row)
        if not re.fullmatch(r"\[symbol:\s*[^\]\s][^\]]*\]", symbol.strip("`")):
            report.add(line, "visual-schedule/symbol", "need one '[symbol: ...]'", symbol)
    return len(steps)


def _check_print_version(response: Heading, table_steps: int | None, report: Report) -> None:
    """Check the plain-text version of the schedule."""
    section = find_heading(response.body, "Print version")
    if not section:
        report.add(
            response.line, "visual-schedule/print-steps", "section is missing", "Print version"
        )
        return
    found = 0
    for block in blocks(section.body):
        if block.kind != "code":
            continue
        step = re.match(r"(?:\[ \]|☐)\s*(\d+)\.\s+(.*)", block.text)
        if not step:
            if re.match(r"(\[.?\]|☐|\d+[.)])", block.text):
                report.add(
                    block.line,
                    "visual-schedule/print-steps",
                    "write each step as '[ ] 1. ...'",
                    block.text,
                )
            continue
        found += 1
        if int(step[1]) != found:
            report.add(
                block.line, "visual-schedule/print-steps", f"expected step {found}", block.text
            )
        action = re.sub(r"\s*\([^()]*\)\s*$", "", step[2])
        if count_words(action) > MAX_WORDS_PER_STEP:
            report.add(
                block.line,
                "visual-schedule/print-words",
                f"step has {count_words(action)} words, limit {MAX_WORDS_PER_STEP}",
                action,
            )
    if table_steps is not None and found != table_steps:
        report.add(
            section.line,
            "visual-schedule/print-steps",
            f"print version has {found} steps, table has {table_steps}",
            section.title,
        )


def check_worksheet(response: Heading, skill_text: str, report: Report) -> None:
    """Check the three versions of a worksheet and the notes for the adult."""
    label_words = quoted_list(skill_text, "Do not label versions")

    if not any(
        re.match(r"\**Learning objective\**:\**\s*\w", block.text) for block in blocks(response.body)
    ):
        report.add(
            response.line, "worksheet/learning-objective", "not stated", "Learning objective"
        )

    versions = [h for h in headings(response.body) if h.title.startswith(VERSION_MARKS)]
    marks = tuple(v.title[0] for v in versions)
    if marks != VERSION_MARKS:
        report.add(
            versions[0].line if versions else response.line,
            "worksheet/versions",
            f"expected versions {' '.join(VERSION_MARKS)} in order",
            " ".join(marks),
        )

    expected_numbers: list[int] | None = None
    for version in versions:
        mark, title = version.title[0], version.title[1:].strip()
        if title != versions[0].title[1:].strip():
            report.add(version.line, "worksheet/title", "title differs from first version", title)
        for label in label_words:
            if phrase_pattern(label).search(title):
                report.add(version.line, "worksheet/label", f"label word {label!r}", version.title)

        questions = [
            (line.number, int(m[1]))
            for line in version.body
            if (m := re.match(r"(\d+)[.)]\s", line.text))
        ]
        numbers = [number for _, number in questions]
        if expected_numbers is None:
            expected_numbers = numbers
        if not numbers or numbers != expected_numbers or len(set(numbers)) != len(numbers):
            report.add(
                version.line,
                "worksheet/question-numbers",
                f"version has questions {numbers}, first version has {expected_numbers}",
                version.title,
            )

        content = blocks(version.body)
        for block in content:
            _check_emphasis(block, report)
        if mark in SUPPORTED_MARKS:
            first_question = questions[0][0] if questions else version.line
            _check_supported(version, content, first_question, report)

    notes = find_heading(response.body, "Notes for the adult")
    if not notes:
        report.add(
            response.line, "worksheet/adult-notes", "section is missing", "Notes for the adult"
        )
        return
    text = " ".join(line.text for line in notes.body)
    for mark in VERSION_MARKS:
        if mark not in text:
            report.add(notes.line, "worksheet/adult-notes", "version is not mentioned", mark)


def _check_emphasis(block: Block, report: Report) -> None:
    """Report italics or underlining in one block of a printed version."""
    text = re.sub(r"`[^`]*`|_{3,}", " ", block.text).replace("**", "").replace("__", "")
    italic_star = r"(?<![\w*])\*(?=[^\s*])[^*]*(?<=[^\s*])\*(?![\w*])"
    italic_underscore = r"(?<!\w)_(?=[^\s_])[^_]*(?<=[^\s_])_(?!\w)"
    if re.search(f"{italic_star}|{italic_underscore}|<(u|i|em|ins)>", text):
        report.add(block.line, "worksheet/emphasis", "no italics or underlining", block.text)


def _check_supported(
    version: Heading, content: list[Block], first_question: int, report: Report
) -> None:
    """Check the extra rules for the supported and highly supported versions."""
    before = [block for block in content if block.line < first_question]
    if not any(plain(block.text).lower().rstrip(":") == "key words" for block in before):
        report.add(
            version.line, "worksheet/key-words", "no box before question 1", version.title
        )
    if not any(plain(block.text).startswith("Example:") for block in before):
        report.add(
            version.line, "worksheet/worked-example", "none before question 1", version.title
        )
    for block in content:
        if block.kind == "heading":
            continue
        # "Example:" is a label on a worked example, not part of its sentence.
        text = re.sub(r"^[*_]*Example:[*_]*", "", block.text)
        for sentence in split_sentences(text):
            if count_words(sentence) > MAX_WORDS_PER_SENTENCE:
                report.add(
                    block.line,
                    "worksheet/sentence-length",
                    f"sentence has {count_words(sentence)} words, limit {MAX_WORDS_PER_SENTENCE}",
                    sentence,
                )


def check_incident(response: Heading, skill_text: str, report: Report) -> None:
    """Check the order of the output, the record's headings and its wording."""
    expected = bold_list(skill_text, "What a good record contains", r"\d\.", 7)
    judgement = quoted_list(skill_text, "Judgement words")

    sections = {
        name: find_heading(response.body, name)
        for name in ("Questions", "Record", "Words changed")
    }
    for name, section in sections.items():
        if not section:
            report.add(response.line, "incident/output-sections", "section is missing", name)

    questions, record = sections["Questions"], sections["Record"]
    if questions:
        if not any(block.kind == "item" for block in blocks(questions.body)):
            report.add(questions.line, "incident/questions-list", "no list", questions.title)
        if record and questions.line > record.line:
            report.add(
                questions.line,
                "incident/output-sections",
                "Questions must come before the record",
                questions.title,
            )
    if not record:
        return

    content = blocks(record.body)
    found = []
    for block in content:
        if block.kind in ("label", "heading"):
            name = plain(block.text).rstrip(":")
            if name in expected:
                found.append((block.line, name))
    for name in expected:
        if name not in [n for _, n in found]:
            report.add(record.line, "incident/headings", "heading is missing", name)
    present = [name for name in expected if name in [n for _, n in found]]
    for position, (line, name) in enumerate(found):
        if position >= len(present) or name != present[position]:
            report.add(line, "incident/headings", "heading is out of order or repeated", name)
            break

    for block in content:
        _check_wording(block, judgement, report)


def _check_wording(block: Block, judgement: list[str], report: Report) -> None:
    """Report judgement words that are not inside quotation marks."""
    spans = quoted_spans(block.text)
    if spans is None:
        report.add(block.line, "example/unbalanced-quote", "unpaired quotation mark", block.text)
        spans = []
    unquoted = mask(block.text, spans)
    for term in judgement:
        # "(?:ly)?" also catches "rudely", "aggressively" and "defiantly".
        for match in phrase_pattern(term, suffix="(?:ly)?").finditer(unquoted):
            offset = 0
            for part in block.parts:  # find the line the match starts on
                offset += len(part.text) + 1
                if match.start() < offset:
                    break
            report.add(
                part.number,
                "incident/judgement-word",
                f"judgement word {match[0]!r} outside quotation marks",
                part.text,
            )


Checker = Callable[[Heading, str, Report], None]

CHECKERS: dict[str, Checker] = {
    "de-escalation-script": check_de_escalation,
    "differentiate-worksheet": check_worksheet,
    "incident-write-up": check_incident,
    "visual-schedule": check_visual_schedule,
}


def check_document(skill: str, example_text: str, skill_text: str, path: str) -> list[Failure]:
    """Check the text of one example against the rules of the named skill."""
    report = Report(path)
    response = find_heading(to_lines(example_text), "Response")
    if not response:
        report.add(1, "example/response-section", "section is missing", "## Response")
    else:
        CHECKERS[skill](response, skill_text, report)
    return sorted(report.failures, key=lambda failure: failure.line)


def main(root: Path = ROOT) -> int:
    """Check every skill's example. Return the exit status."""
    skills = sorted(path.name for path in (root / "skills").iterdir() if path.is_dir())
    if not skills:
        print("No skills found in skills/")
        return 1

    failed = False
    for skill in skills:
        skill_path = f"skills/{skill}/SKILL.md"
        example_path = f"examples/{skill}.md"
        problems: list[str] = []
        if skill not in CHECKERS:
            problems = [f"{skill_path}: no checks registered in scripts/check_examples.py"]
        else:
            try:
                failures = check_document(
                    skill,
                    (root / example_path).read_text(encoding="utf-8"),
                    (root / skill_path).read_text(encoding="utf-8"),
                    example_path,
                )
                problems = [str(failure) for failure in failures]
            except SkillError as error:
                problems = [f"{skill_path}: {error}"]
            except FileNotFoundError as error:
                problems = [f"{error.filename}: file is missing"]
        failed = failed or bool(problems)
        print(f"{'FAIL' if problems else 'ok':<6}{skill}")
        for problem in problems:
            print(f"      {problem}")

    print(f"\n{len(skills)} example(s) checked.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")  # consoles that lack ▲ ● ■
    sys.exit(main())
