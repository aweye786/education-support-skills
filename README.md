# Education Support Skills

[![Validate skills](https://github.com/aweye786/education-support-skills/actions/workflows/validate.yml/badge.svg)](https://github.com/aweye786/education-support-skills/actions/workflows/validate.yml)

Agent skills for the people who do the in-the-room work in schools: teaching
assistants, learning support staff and anyone working in alternative provision.

Each skill is a short instruction file that teaches an AI coding or chat agent
(Claude Code, Codex, Cursor and others that read `SKILL.md` files) how to do one
classroom support job properly.

## The skills

| Skill | What it does | Example |
|---|---|---|
| [`differentiate-worksheet`](skills/differentiate-worksheet/SKILL.md) | Rewrites a worksheet at three reading levels without lowering the thinking | [example](examples/differentiate-worksheet.md) |
| [`visual-schedule`](skills/visual-schedule/SKILL.md) | Turns a lesson plan into a Now and Next board, task strip or day schedule | [example](examples/visual-schedule.md) |
| [`incident-write-up`](skills/incident-write-up/SKILL.md) | Turns rough notes into a factual, neutral incident record | [example](examples/incident-write-up.md) |
| [`de-escalation-script`](skills/de-escalation-script/SKILL.md) | Writes short, calm lines to say when a pupil is escalating, and a plan for afterwards | [example](examples/de-escalation-script.md) |

## Why these exist

General-purpose AI tools give generic answers to school questions. Ask for a
simplified worksheet and the difficult idea gets removed along with the difficult
words. Ask for help with an incident report and the result is full of words like
"defiant" that describe a child's character instead of what happened.

These skills encode the rules that experienced support staff already follow:

- Lower the reading demand, never the thinking demand.
- Describe actions, not character.
- Say less, and say it calmly.
- Never record more about a child than the job needs.

## Checking the output

Guidance written in prose can be ignored. The wording rules in `incident-write-up`
are also available as automated checks in
[record-lint](https://github.com/aweye786/record-lint), a linter that flags
judgement words and guessed motives in a record and leaves quoted speech alone.

## Install

Copy the folders you want from `skills/` into your agent's skills directory.

**Claude Code**

```bash
git clone https://github.com/aweye786/education-support-skills.git
mkdir -p ~/.claude/skills
cp -r education-support-skills/skills/* ~/.claude/skills/
```

For one project only, copy them into `.claude/skills/` inside that project.

**Other agents**

Any agent that supports the `SKILL.md` format can use these folders unchanged.
Check your agent's documentation for where skills are stored. In a tool without
skill support, paste the contents of a `SKILL.md` file at the start of your
conversation.

## Use

Ask in plain words. The agent picks the skill from your request.

> Simplify this worksheet on fractions for a Year 8 pupil who reads at about a
> Year 3 level.

> Here are my notes from an incident at lunch. Help me write it up properly.

## Pupil privacy

These skills are written to work without personal data.

- Do not paste pupil names, dates of birth, diagnoses or home details into an AI
  tool. Use initials or "Pupil A".
- Check your school's data protection and acceptable-use policies before using
  any AI tool with information about pupils.
- Every example in this repository is invented. No real pupil, member of staff
  or school is described.

## What these skills are not

- They are not a replacement for your school's policies, a pupil's support plan
  or professional training.
- They do not handle safeguarding. If you are worried about a child, follow your
  school's safeguarding procedure and speak to your designated safeguarding lead.
- They do not advise on physical intervention.

The terminology is from schools in England, but the practice applies widely.

## Repository layout

```
skills/      one folder per skill, each with a SKILL.md
examples/    an invented request and response for each skill
scripts/     validate.py, which checks every skill's structure
```

## Development

```bash
python3 scripts/validate.py
```

The validator checks that every skill has valid frontmatter, a name that matches
its folder, a description that says when to use it, the required sections, and a
matching example. It runs on every push and pull request.

## Contributing

Contributions from people who work in schools are especially welcome. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

[MIT](LICENSE)
