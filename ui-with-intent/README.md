# UI with intent

**Start here.** A free Claude skill that reviews your wireframes and helps build pages that look made for their purpose, not from a template.

## What's in this folder

| File | What it is | Do you need to open it? |
|---|---|---|
| README.md | This page | Yes |
| SKILL.md | Instructions Claude follows | No |
| guide.md | Detailed checklists Claude reads when needed | Only if curious |
| tool.py | A helper script Claude runs for checks | No |
| LICENSE.txt | MIT licence | No |

## Install (2 minutes)

1. In Claude, open **Customize > Skills**.
2. Click **+**, then **Upload a skill**, and choose `ui-with-intent.zip`.
3. Make sure **Code execution** is turned on in your settings, so Claude can run the checks.

Using Claude Code instead? Copy the `ui-with-intent` folder into `~/.claude/skills/`.

## Use it

**Review a wireframe:** attach a screenshot, PDF or Figma export and write:
> Review this wireframe. It's a booking page for a pottery class.

You get a short list of problems, most important first, each with a fix, plus alternative layouts if you want them.

**Build a page:** write what you want:
> Build a landing page for my pottery studio's evening classes.

Claude asks a few quick questions, shows three design directions to choose from, then builds and checks the page.

## Good to know

- It doesn't comment on colours or style in wireframe reviews; wireframes leave those out on purpose.
- It never gives a "score". Checks say PASS or REVIEW.
- Everything runs on your side. Nothing is sent anywhere by this skill.

## Disclaimer

This skill is in **beta (testing)**. It's provided as-is under the MIT licence, without warranty. Its checks help you review work; they don't prove a page meets accessibility, legal or security requirements. You're responsible for reviewing what you publish and for having the rights to any fonts, images and text you use. Not affiliated with or endorsed by Anthropic.
