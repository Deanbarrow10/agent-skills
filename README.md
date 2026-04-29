# agent-skills

A tiny, interactive demo of how **agent skills** work — modeled after how Claude Code loads skills, but driven by **natural language** instead of slash commands.

You ask a question in plain English. The agent decides on its own whether one of your local skills matches. If it does, the agent loads that skill's full instructions and follows them. If nothing matches, it just answers normally.

There is no `/explain`, no `/recipe`, no slash anything. The matching is part of the model's reasoning.

---

## What's a "skill"?

A skill is a folder under `skills/` containing a single `SKILL.md` file with YAML frontmatter:

```markdown
---
name: haiku-writer
description: Write a haiku (5-7-5 syllables) about a topic the user provides. Use when the user asks for a haiku.
---

# Haiku Writer

(...full instructions the model should follow when this skill is loaded...)
```

Two fields matter:

| field | what it does |
|---|---|
| `name` | the unique handle the agent uses to load this skill |
| `description` | the **only** thing the model sees up front — write it as a trigger sentence so the model knows when to pick this skill |

Everything below the `---` is the **body**: the actual instructions, only loaded when the agent decides this skill is relevant.

---

## How it works (progressive disclosure)

This is the core idea behind skills in Claude Code, replicated here:

```
            ┌──────────────────────────────────────────┐
  startup → │ scan skills/*/SKILL.md                   │
            │ parse name + description (frontmatter)   │  ← cheap, ~one line per skill
            │ build skill INDEX (in memory)            │
            └──────────────────────────────────────────┘
                              │
                              ▼
            ┌──────────────────────────────────────────┐
  request → │ system prompt = "you have these skills:" │
            │   - haiku-writer: ...                    │  ← model sees only the index
            │   - code-explainer: ...                  │
            │   - recipe-suggester: ...                │
            │ + tool: load_skill(name)                 │
            └──────────────────────────────────────────┘
                              │
                              ▼
                   model decides: match?
                  ┌───────────┴───────────┐
                 yes                      no
                  │                       │
                  ▼                       ▼
       calls load_skill(name)       answers normally
                  │
                  ▼
       server reads SKILL.md body
       returns it as tool_result
                  │
                  ▼
       model writes reply
       following the skill's format
```

The agent **never sees the body of a skill until it asks for it**. That keeps the system prompt small (one line per skill) and lets you scale to many skills without bloating context.

### Index timing

The skill index is built **once at startup** in `app.py` and stored in the `SKILLS` global. Every chat request reuses the same index — no re-scanning the filesystem on each message.

> **Trade-off:** if you add or edit a skill while the server is running, you need to restart the server (`Ctrl-C` and `python3 app.py` again) for it to be picked up.

If you want hot-reloading later, move `SKILLS = load_skill_index()` back inside the request handler. Simple change.

---

## Project layout

```
agent-skills/
├── app.py                # Flask backend: index + chat endpoint
├── requirements.txt
├── static/
│   └── index.html        # the chat UI
├── skills/
│   ├── haiku-writer/SKILL.md
│   ├── code-explainer/SKILL.md
│   └── recipe-suggester/SKILL.md
├── .gitignore
└── README.md
```

---

## Setup

```bash
# 1. install dependencies
pip install -r requirements.txt

# 2. create your .env from the template and paste your Anthropic key into it
cp .env.example .env
# then open .env in your editor and replace `sk-ant-...` with your real key
# (get one at https://console.anthropic.com/settings/keys)

# 3. run the server
python3 app.py
```

Then open **http://127.0.0.1:5050** in your browser.

> The app uses `python-dotenv` to load `ANTHROPIC_API_KEY` from `.env` on startup. The `.env` file is in `.gitignore`, so your key never ends up on GitHub. If you'd rather use a shell `export ANTHROPIC_API_KEY=...`, that works too — `load_dotenv()` won't override values already set in the environment.

The page shows the indexed skills at the top so you can see what the agent has access to. Type a question and hit Send.

---

## Try it

| You type | What the agent does |
|---|---|
| `write me a haiku about thunderstorms` | matches `haiku-writer` → loads it → returns a 5-7-5 in the ASCII frame |
| `what does this do? def f(n): return n if n<2 else f(n-1)+f(n-2)` | matches `code-explainer` → loads it → Summary / Line by line / Key concept |
| `what should I cook with chicken and lemons?` | matches `recipe-suggester` → loads it → structured recipe |
| `what's the capital of Japan?` | nothing matches → no skill loaded → normal answer |

Under each reply the UI shows a small trace like `→ loaded skill: haiku-writer` so you can see the matching happen (or `no skill loaded` when it didn't).

---

## Add your own skill

1. Make a folder: `skills/my-skill/`
2. Add `SKILL.md`:
   ```markdown
   ---
   name: my-skill
   description: One sentence describing exactly when the agent should use this. Phrase as a trigger.
   ---

   # My Skill

   Instructions the model should follow when this skill is loaded.
   ```
3. Restart the server.
4. Ask a question that should match. Watch for `→ loaded skill: my-skill` in the trace.

**Tip:** the `description` is the model's only signal. Treat it like a trigger sentence — `"Use when the user asks for X"` works better than `"This skill does X"`.

---

## Push to GitHub

This folder lives inside your home directory's git repo, so you'll create a new, separate repo just for `agent-skills`. The inner `.git` takes precedence — your home repo won't be affected.

From inside the project folder:

```bash
cd ~/Projects/agent-skills

# 1. initialize a brand-new repo here
git init -b main

# 2. stage and commit everything (the .gitignore excludes __pycache__, .env, etc.)
git add .
git commit -m "initial commit: skills-based chatbot"

# 3. create the GitHub repo and push (requires `gh` logged in)
gh repo create agent-skills --public --source=. --remote=origin --push
```

If you don't use `gh`, do it manually:

```bash
# create an empty repo named "agent-skills" on github.com first, then:
git remote add origin git@github.com:<your-username>/agent-skills.git
git push -u origin main
```

That's it — your repo will be at `https://github.com/<your-username>/agent-skills`.

---

## Files at a glance

- **`app.py`** — Flask app. `load_skill_index()` parses frontmatter from every `skills/*/SKILL.md` once at startup. `/chat` runs a tool-use loop with Claude using that index in the system prompt.
- **`static/index.html`** — single-page chat UI. Maintains conversation history client-side, posts it to `/chat` on each turn, renders the trace under each reply.
- **`skills/*/SKILL.md`** — the skills themselves. Add, edit, or remove freely.
