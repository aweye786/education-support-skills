"""Tests for scripts/check_examples.py.

Run from the repository root:

    python3 -m unittest discover -s tests

The fixtures use the real SKILL.md files, so that a change to a list a check
reads from them is tested too. Everything in the fixtures is invented.
"""

from __future__ import annotations

import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import check_examples as checker  # noqa: E402

SCRIPT = "de-escalation-script"
SCHEDULE = "visual-schedule"
WORKSHEET = "differentiate-worksheet"
INCIDENT = "incident-write-up"

PASSING = {
    SCRIPT: """## Response

### 1. Early signs

Say quietly:

- "Morning. Good to see you."
- "Bag or drawer?"
- *(pause, then move away)*
- "Thanks." *(only once)*

### 2. Escalated

- "I can see this is hard."
- "Bag or drawer. I'll come back."

If she stands:

- "Your seat is here."

### 3. Afterwards

- "Thanks for coming back."
- "What made that hard?"
- "What would help next time?"

### Delivery notes

- Low voice.

### If it does not work

Give space.

### One thing to change beforehand

Agree a routine.
""",
    SCHEDULE: """## Response

### Change card

| | |
|---|---|
| **What is different** | Room 12 today. |
| **What stays the same** | Same book. |
| **Who to go to** | Your support adult. |

### Session strip

| Step | What to do | Symbol | Finished when |
|---|---|---|---|
| 1 | Do the quiz | `[symbol: pencil]` | Last question answered |
| 2 | Read chapter 3 | `[symbol: open book]` | Chapter ends |
| 3 | Join the discussion | `[symbol: speech bubble]` | The bell goes |

### Print version

```
ENGLISH

[ ] 1. Do the quiz           (last question)
[ ] 2. Read chapter 3        (to the end)
[ ] 3. Join the discussion
```

### For the adult

- Show the card early.
- Point to the strip.
""",
    WORKSHEET: """## Response

**Learning objective:** describe a food chain.

### ▲ Food chains

1. Define the term "producer".
2. Construct a food chain.

### ● Food chains

**Key words**
- **Producer**: makes its own food.

Example: What is a consumer? It eats living things.

1. What is a producer?
2. Draw a food chain.

### ■ Food chains

**Key words**
- **Producer**: makes its own food.

Example: leaf → caterpillar → bird

1. Circle the producer.
2. Fill in the boxes.

### Notes for the adult

- **▲** Source wording.
- **●** Key words added.
- **■** Choices added.
""",
    INCIDENT: """## Response

### Questions to fill in

1. What time did it start?

### Record

**When and where**
Period 3, maths.

**Who was present**
Me and Pupil A.

**What happened before**
I asked A to start.

**What happened**
A said "this is rude" and threw his book.

**What staff did**
I found A in the corridor.

**How it ended**
A returned to the room.

**Follow-up**
I told the teacher.

### Words changed

| In your notes | In the record |
|---|---|
| "stormed out" | rude wording removed |
""",
}

LONG_SENTENCE = "1. Look at the picture and then tell me what the fox eats in the big wood."

# (rule, skill, text in the passing fixture, replacement that breaks the rule)
FAILING = [
    ("example/response-section", SCRIPT, "## Response", "## Answer"),
    ("example/unbalanced-quote", SCRIPT, '"Bag or drawer?"', '"Bag or drawer?'),
    ("de-escalation/stages", SCRIPT, "### 2. Escalated", "### 2. Later"),
    ("de-escalation/closing-sections", SCRIPT, "### Delivery notes", "### Notes"),
    ("de-escalation/lines-per-stage", SCRIPT, '- "Your seat is here."', ""),
    (
        "de-escalation/words-per-line",
        SCRIPT,
        '"Your seat is here."',
        '"One two three four five six seven eight nine ten eleven."',
    ),
    ("de-escalation/unquoted-text", SCRIPT, "*(pause, then move away)*", "Sit down now, please."),
    ("de-escalation/avoided-phrase", SCRIPT, '"Your seat is here."', '"You need to sit."'),
    ("visual-schedule/strip-table", SCHEDULE, "| Finished when |", "| Done |"),
    (
        "visual-schedule/step-count",
        SCHEDULE,
        "| 3 | Join the discussion |",
        "| 4 | Join the discussion |",
    ),
    (
        "visual-schedule/words-per-step",
        SCHEDULE,
        "| Read chapter 3 |",
        "| Read all of chapter 3 now |",
    ),
    ("visual-schedule/finished-when", SCHEDULE, "| Chapter ends |", "|  |"),
    ("visual-schedule/symbol", SCHEDULE, "`[symbol: open book]`", "open book"),
    ("visual-schedule/print-steps", SCHEDULE, "[ ] 3. Join the discussion\n", ""),
    (
        "visual-schedule/print-words",
        SCHEDULE,
        "[ ] 2. Read chapter 3   ",
        "[ ] 2. Read all of chapter 3 now   ",
    ),
    ("visual-schedule/change-card", SCHEDULE, "| **Who to go to** | Your support adult. |\n", ""),
    ("visual-schedule/adult-notes", SCHEDULE, "- Point to the strip.\n", ""),
    ("worksheet/learning-objective", WORKSHEET, "**Learning objective:**", "**Aim:**"),
    ("worksheet/versions", WORKSHEET, "### ● Food chains", "### Food chains"),
    ("worksheet/title", WORKSHEET, "### ■ Food chains", "### ■ Chains"),
    ("worksheet/label", WORKSHEET, "### ■ Food chains", "### ■ Food chains (easy)"),
    ("worksheet/question-numbers", WORKSHEET, "2. Fill in the boxes.", "Fill in the boxes."),
    ("worksheet/sentence-length", WORKSHEET, "1. Circle the producer.", LONG_SENTENCE),
    ("worksheet/emphasis", WORKSHEET, "Example: leaf", "*Example:* leaf"),
    ("worksheet/key-words", WORKSHEET, "**Key words**", "**Words**"),
    ("worksheet/worked-example", WORKSHEET, "Example: leaf", "leaf"),
    ("worksheet/adult-notes", WORKSHEET, "- **■** Choices added.", "- Choices added."),
    ("incident/output-sections", INCIDENT, "### Words changed", "### Changes"),
    ("incident/questions-list", INCIDENT, "1. What time did it start?", "None."),
    ("incident/headings", INCIDENT, "**How it ended**", "**The end**"),
    ("incident/judgement-word", INCIDENT, "I found A", "A was rude. I found A"),
]


def skill_text(skill: str) -> str:
    return (ROOT / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")


def check(skill: str, document: str) -> list[checker.Failure]:
    return checker.check_document(skill, document, skill_text(skill), f"examples/{skill}.md")


def changed(skill: str, old: str, new: str) -> list[checker.Failure]:
    """Check the passing fixture with one piece of text replaced everywhere."""
    assert old in PASSING[skill], f"{old!r} is not in the {skill} fixture"
    return check(skill, PASSING[skill].replace(old, new))


def rules(failures: list[checker.Failure]) -> set[str]:
    return {failure.rule for failure in failures}


class EveryRule(unittest.TestCase):
    def test_passing_fixtures_have_no_failures(self):
        for skill, document in PASSING.items():
            with self.subTest(skill=skill):
                self.assertEqual([str(f) for f in check(skill, document)], [])

    def test_each_failing_fixture_breaks_its_rule(self):
        for rule, skill, old, new in FAILING:
            with self.subTest(rule=rule):
                self.assertIn(rule, rules(changed(skill, old, new)))

    def test_every_rule_has_a_failing_fixture(self):
        self.assertEqual({case[0] for case in FAILING}, set(checker.RULES))

    def test_every_skill_has_checks_and_a_fixture(self):
        skills = {path.name for path in (ROOT / "skills").iterdir() if path.is_dir()}
        self.assertEqual(set(checker.CHECKERS), skills)
        self.assertEqual(set(PASSING), skills)


class Words(unittest.TestCase):
    def test_counts(self):
        cases = {
            "I'm not taking it.": 4,
            "I’m not taking it.": 4,
            "Stand side-on for 3-minute spells.": 5,
            "Do questions 1 to 5": 5,
            "Read pages 4–6": 4,
            "Stop—then wait": 3,
            "**Producer**: _makes_ `food`": 3,
            "leaf → caterpillar → bird": 3,
            "[      ] → [      ] ☐ … ______ -": 0,
            "3.5 metres": 2,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(checker.count_words(text), expected)


class Sentences(unittest.TestCase):
    def test_splitting(self):
        cases = {
            "One. Two? Three!": ["One.", "Two?", "Three!"],
            "No full stop": ["No full stop"],
            'It means "eaten by". Next.': ['It means "eaten by".', "Next."],
            "He said “Stop.” Then left.": ["He said “Stop.”", "Then left."],
            "**Stop.** Go.": ["**Stop.**", "Go."],
            "It is 3.5 metres.": ["It is 3.5 metres."],
            "Use a tool, e.g. a ruler.": ["Use a tool, e.g. a ruler."],
            "Ask Mr. A.": ["Ask Mr. A."],
            "The number would… because…": ["The number would… because…"],
            "It would... because": ["It would... because"],
            "": [],
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(checker.split_sentences(text), expected)

    def test_limit_is_fewer_than_fifteen_words(self):
        fourteen = "1. " + "word " * 13 + "word."
        fifteen = "1. " + "word " * 14 + "word."
        self.assertEqual(changed(WORKSHEET, "1. Circle the producer.", fourteen), [])
        self.assertEqual(
            rules(changed(WORKSHEET, "1. Circle the producer.", fifteen)),
            {"worksheet/sentence-length"},
        )

    def test_wrapped_lines_are_one_sentence(self):
        wrapped = "1. " + "word " * 8 + "\n   " + "word " * 8 + "end."
        found = changed(WORKSHEET, "1. Circle the producer.", wrapped)
        self.assertEqual(rules(found), {"worksheet/sentence-length"})

    def test_example_label_is_not_counted(self):
        line = "Example: " + "word " * 14
        self.assertEqual(changed(WORKSHEET, "Example: leaf → caterpillar → bird", line), [])

    def test_core_version_has_no_sentence_limit(self):
        long_core = "1. " + "word " * 30
        self.assertEqual(changed(WORKSHEET, '1. Define the term "producer".', long_core), [])

    def test_tick_box_lines_are_separate(self):
        boxes = "1. Tick one.\n\n   ☐ " + "word " * 8 + "\n   ☐ " + "word " * 8
        self.assertEqual(changed(WORKSHEET, "1. Circle the producer.", boxes), [])


class Quotations(unittest.TestCase):
    def test_curly_quotes_are_spoken_lines(self):
        self.assertEqual(changed(SCRIPT, '"Bag or drawer?"', "“Bag or drawer?”"), [])
        long_line = "“I’m asking you to sit down on your chair right now.”"
        found = changed(SCRIPT, '"Bag or drawer?"', long_line)
        self.assertEqual(rules(found), {"de-escalation/words-per-line"})

    def test_two_quotations_in_one_bullet_are_one_line(self):
        two = '"One two three four five six." "Seven eight nine ten eleven."'
        found = changed(SCRIPT, '"Bag or drawer?"', two)
        self.assertIn("de-escalation/words-per-line", rules(found))

    def test_quotation_wrapped_over_two_lines(self):
        wrapped = '"Bag or\n  drawer?"'
        self.assertEqual(changed(SCRIPT, '"Bag or drawer?"', wrapped), [])

    def test_judgement_words_inside_quotes_are_allowed(self):
        curly = "A said “you are rude, you did that deliberately”"
        self.assertEqual(changed(INCIDENT, 'A said "this is rude"', curly), [])

    def test_judgement_word_forms(self):
        for text in ("Rude!", "He spoke rudely.", "A was *defiant*.", "It was attention seeking.",
                     "He kicked\noff.", "He Stormed out."):
            with self.subTest(text=text):
                found = changed(INCIDENT, "I found A", f"{text} I found A")
                self.assertEqual(rules(found), {"incident/judgement-word"})

    def test_judgement_words_match_whole_words_only(self):
        self.assertEqual(changed(INCIDENT, "I found A", "A was prudent. I found A"), [])

    def test_single_quotes_do_not_excuse_a_word(self):
        found = changed(INCIDENT, '"this is rude"', "'this is rude'")
        self.assertEqual(rules(found), {"incident/judgement-word"})

    def test_stray_mark_does_not_hide_words(self):
        stray = 'A shouted "no and was rude. He said "why".'
        found = changed(INCIDENT, "I found A", stray)
        self.assertEqual(rules(found), {"example/unbalanced-quote", "incident/judgement-word"})


class Tables(unittest.TestCase):
    def test_escaped_pipe_stays_in_its_cell(self):
        self.assertEqual(checker.split_row(r"| a \| b | c |"), ["a | b", "c"])
        self.assertEqual(changed(SCHEDULE, "| Chapter ends |", r"| Page 4 \| 5 |"), [])

    def test_unescaped_pipe_is_reported(self):
        found = changed(SCHEDULE, "| Chapter ends |", "| Page 4 | 5 |")
        self.assertEqual(rules(found), {"visual-schedule/strip-table"})

    def test_emphasis_in_a_cell_is_not_a_word(self):
        self.assertEqual(changed(SCHEDULE, "| Read chapter 3 |", "| **Read** chapter 3 |"), [])

    def test_blanks_and_multiplication_are_not_italics(self):
        for text in ("1. Fill ______ and ______.", "1. Work out 3 * 4 * 5.", "1. Use snake_case."):
            with self.subTest(text=text):
                self.assertEqual(changed(WORKSHEET, "1. Circle the producer.", text), [])


class Reporting(unittest.TestCase):
    def test_failure_gives_file_line_rule_and_text(self):
        (failure,) = changed(INCIDENT, "I found A", "A was rude. I found A")
        line = PASSING[INCIDENT].splitlines().index("I found A in the corridor.") + 1
        self.assertEqual(failure.line, line)
        self.assertEqual(
            str(failure),
            f"examples/incident-write-up.md:{line}: [incident/judgement-word] "
            "judgement word 'rude' outside quotation marks: "
            "'A was rude. I found A in the corridor.'",
        )

    def test_order_of_record_headings(self):
        swapped = PASSING[INCIDENT].replace("**When and where**", "**swap**")
        swapped = swapped.replace("**Who was present**", "**When and where**")
        swapped = swapped.replace("**swap**", "**Who was present**")
        self.assertEqual(rules(check(INCIDENT, swapped)), {"incident/headings"})

    def test_missing_list_in_skill_is_an_error_not_a_pass(self):
        broken = skill_text(INCIDENT).replace("Judgement words", "Words")
        with self.assertRaises(checker.SkillError):
            checker.check_document(INCIDENT, PASSING[INCIDENT], broken, "x.md")


class CommandLine(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for folder in ("skills", "examples"):
            shutil.copytree(ROOT / folder, self.root / folder)

    def run_main(self) -> tuple[int, str]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = checker.main(self.root)
        return status, output.getvalue()

    def test_the_examples_in_this_repository_pass(self):
        status, output = self.run_main()
        self.assertEqual(status, 0, output)

    def test_broken_example_exits_1(self):
        (self.root / "examples" / f"{INCIDENT}.md").write_text("# Empty\n", encoding="utf-8")
        status, output = self.run_main()
        self.assertEqual(status, 1)
        self.assertIn("examples/incident-write-up.md:1: [example/response-section]", output)

    def test_missing_example_exits_1(self):
        (self.root / "examples" / f"{INCIDENT}.md").unlink()
        status, output = self.run_main()
        self.assertEqual(status, 1)
        self.assertIn("file is missing", output)

    def test_skill_without_checks_exits_1(self):
        (self.root / "skills" / "new-skill").mkdir()
        status, output = self.run_main()
        self.assertEqual(status, 1)
        self.assertIn("no checks registered", output)


if __name__ == "__main__":
    unittest.main()
