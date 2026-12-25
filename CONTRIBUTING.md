# Contributing

Thank you for helping. Contributions from people who work in schools are
especially welcome, including corrections to anything that does not match good
practice.

## Ways to help

- **Report a problem.** Open an issue saying which skill, what you asked, and
  what was wrong with the result. Remove all pupil details first.
- **Improve a skill.** Edit its `SKILL.md` and update its example if the
  behaviour changes.
- **Propose a new skill.** Open an issue first, describing the job it does and
  who does that job in a school.

## Rules for every contribution

1. **No real people.** Every example must be invented. Do not include real pupil,
   staff or school names, even changed ones based on a real event.
2. **One job per skill.** A skill should do one thing a member of staff would ask
   for in one sentence.
3. **Say when to use it.** The `description` must include "Use when ...".
4. **Include the limits.** If a skill touches safeguarding, safety or policy, it
   must say what it does not cover and who to go to instead.
5. **Plain English.** Write for a tired member of staff at the end of the day.

## Structure of a skill

```
skills/your-skill-name/SKILL.md
examples/your-skill-name.md
```

`SKILL.md` starts with frontmatter:

```yaml
---
name: your-skill-name
description: What it does. Use when ...
---
```

The body must contain an `## Output` section and a `## Check before you finish`
section.

## Before you open a pull request

```bash
python3 scripts/validate.py
```

All skills must show `ok`.
