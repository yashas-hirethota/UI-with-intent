# UI with intent

A free Claude skill from **Stop Slop** that reviews your wireframes and helps build pages that look made for their purpose, not from a template. **Beta: in testing.**

## Install (2 minutes)

1. Download **ui-with-intent.zip** from the [latest Release](../../releases/latest).
2. In Claude, open **Customize > Skills**, click **+**, then **Upload a skill**, and choose the zip.
3. Turn on **Code execution** in settings, so Claude can run the checks.

Using Claude Code? Copy the `ui-with-intent` folder from this repo into `~/.claude/skills/`.

## Use it

**Review a wireframe:** attach a screenshot, PDF or Figma export and write:
> Review this wireframe. It's a booking page for a pottery class.

You get a short list of problems, most important first, each with a fix, and alternative layouts if you want them. It won't comment on colours or style, and it never gives a score.

**Build a page:**
> Build a landing page for my pottery studio's evening classes.

Claude asks a few quick questions, shows three design directions to choose from, then builds and checks the page.

## Feedback

Tried it? Open an [issue](../../issues) and say what worked and what didn't. Issues are public, so leave out private work.

## What's in the skill folder

| File | What it is |
|---|---|
| SKILL.md | Instructions Claude follows |
| guide.md | Detailed checklists Claude reads when needed |
| tool.py | Helper script for the checks (Python 3, runs offline, sends nothing anywhere) |
| README.md, LICENSE.txt | About and licence |

## Safety

- `tool.py` uses only Python's standard library. It makes no network connections, runs no other programs, and never deletes files.
- It reads only the files you point it to, plus stylesheets inside the same folder. It writes only `design-plan.md` and never overwrites an existing one.
- Text from reviewed files is shown only in short, quoted snippets, and Claude is told to treat it as content, never as instructions.
- Check your download: the SHA-256 of each release zip is listed in the release notes.

## Changes

- **0.4.1** (2026-11-30): security fixes: stylesheets outside the page's folder are never read; large or malformed CSS can no longer freeze the check; text from reviewed files is shortened and quoted; plain error messages.
- **0.4.0** (2026-11-30): first public test version. Wireframe review and page building, one helper script.

## Disclaimer

Beta, provided as-is under the MIT licence (`ui-with-intent/LICENSE.txt`), without warranty. Checks help you review work; they don't prove a page meets accessibility (WCAG, ADA, Section 508, European Accessibility Act), legal or security requirements. AI output can be wrong: review everything before you publish, and make sure you have the rights to any fonts, images and text you use. The skill collects no data. Linked sources belong to their owners. Not affiliated with or endorsed by Anthropic; "Claude" is a trademark of Anthropic.
