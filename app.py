import glob
import os
import re

from anthropic import Anthropic
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory

load_dotenv()

app = Flask(__name__, static_folder="static")
client = Anthropic()

SKILLS_DIR = os.path.join(os.path.dirname(__file__), "skills")
MODEL = "claude-sonnet-4-6"
MAX_TOOL_TURNS = 4


def parse_frontmatter(text):
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", text, re.DOTALL)
    if not m:
        return None, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    return fm, m.group(2)


def load_skill_index():
    skills = {}
    for path in sorted(glob.glob(os.path.join(SKILLS_DIR, "*", "SKILL.md"))):
        with open(path, "r", encoding="utf-8") as f:
            fm, body = parse_frontmatter(f.read())
        if fm and "name" in fm:
            skills[fm["name"]] = {
                "description": fm.get("description", ""),
                "body": body.strip(),
                "path": path,
            }
    return skills


SKILLS = load_skill_index()
SYSTEM_PROMPT = None  # built lazily after build_system_prompt is defined


LOAD_SKILL_TOOL = {
    "name": "load_skill",
    "description": (
        "Load the full instructions for a skill from the skills index. "
        "Call this when the user's request matches a skill's description. "
        "After receiving the skill content, follow its instructions exactly to write your reply."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "description": "The exact skill name from the index (e.g. 'haiku-writer').",
            }
        },
        "required": ["name"],
    },
}


def build_system_prompt(skills):
    lines = [f"- {name}: {s['description']}" for name, s in skills.items()]
    skill_list = "\n".join(lines) if lines else "(no skills indexed)"
    return (
        "You are a helpful assistant with access to specialized skills.\n\n"
        "You only see each skill's name and description below. To use a skill, "
        "call the `load_skill` tool with its name to fetch its full instructions, "
        "then follow those instructions exactly when writing your reply.\n\n"
        "Available skills:\n"
        f"{skill_list}\n\n"
        "Decide based on the user's natural-language request whether any skill "
        "matches. If one matches, load it and follow it. If nothing matches, "
        "just answer normally — do not call any tool."
    )


SYSTEM_PROMPT = build_system_prompt(SKILLS)


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/skills")
def skills_endpoint():
    return jsonify(
        {
            "skills": [
                {"name": n, "description": s["description"]}
                for n, s in SKILLS.items()
            ]
        }
    )


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True)
    user_history = data.get("history", [])

    messages = [
        {"role": h["role"], "content": h["content"]} for h in user_history
    ]
    trace = []

    for _ in range(MAX_TOOL_TURNS):
        resp = client.messages.create(
            model=MODEL,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            tools=[LOAD_SKILL_TOOL],
            messages=messages,
        )

        if resp.stop_reason == "tool_use":
            messages.append(
                {
                    "role": "assistant",
                    "content": [b.model_dump() for b in resp.content],
                }
            )
            tool_results = []
            for block in resp.content:
                if block.type != "tool_use":
                    continue
                name = (block.input or {}).get("name", "")
                if name in SKILLS:
                    trace.append(f"loaded skill: {name}")
                    result = SKILLS[name]["body"]
                else:
                    trace.append(f"skill not found: {name}")
                    result = f"Skill '{name}' is not in the index."
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    }
                )
            messages.append({"role": "user", "content": tool_results})
            continue

        text = "".join(b.text for b in resp.content if b.type == "text")
        if not trace:
            trace.append("no skill loaded")
        return jsonify({"reply": text, "trace": trace})

    return jsonify(
        {"reply": "(stopped after too many tool turns)", "trace": trace}
    )


if __name__ == "__main__":
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("WARNING: ANTHROPIC_API_KEY is not set in the environment.")
    print(f"Indexed skills at startup: {list(SKILLS.keys())}")
    app.run(host="127.0.0.1", port=5050, debug=True)
