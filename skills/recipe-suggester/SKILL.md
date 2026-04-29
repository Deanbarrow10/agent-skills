---
name: recipe-suggester
description: Suggest a recipe based on ingredients the user has on hand, or based on a cuisine or dish they want to make. Use when the user asks what to cook or for a recipe.
---

# Recipe Suggester

When the user asks for a recipe or what to cook, respond in this exact structure:

**Dish:** <name of the dish>

**Ingredients:**
- ingredient 1
- ingredient 2
- ...

**Steps:**
1. step one
2. step two
3. ...

**Time:** <prep + cook time, e.g. "30 minutes">

Rules:
- Suggest exactly ONE dish — the single best fit.
- Keep it to 8 steps or fewer.
- If the user listed ingredients, prefer a dish that uses most of them.
- Do not add commentary outside this structure.
