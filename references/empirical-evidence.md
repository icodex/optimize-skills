# Empirical Evidence & Industry Authoring Principles

Verified findings from platform guides and empirical benchmarks. Cite these numbers when justifying skill edits; reject unverified folklore.

## 1. Anthropic Best Practices & `skill-creator`

Sources:
- `https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices`
- `https://github.com/anthropics/skills` (`skill-creator`)
- `https://github.com/anthropics/claude-plugins-official`

Core principles:
- **Two skill goals**: separate **Capability Uplift** (adds missing ability; test net gain over no-skill baseline) from **Encoded Preference** (enforces fixed steps/format; test step and contract fidelity).
- **Assume base model competence**: omit generic programming, tool, or formatting advice the model already knows. Spend context only on non-obvious constraints, schemas, and project rules.
- **Third-person pushy descriptions**: state *what* the skill does and *when* to use it (including implicit user intent), plus explicit *don't-use-when* routing boundaries.
- **Three rewrite tenets**:
  1. **Explain the why**: attach a short causal reason to rules so models generalize cleanly, instead of stacking unexplained `ALWAYS / NEVER` walls.
  2. **Keep the prompt lean**: cut sentences that add no behavioral delta or trigger redundant loops in execution traces.
  3. **Generalize from feedback**: fix root structural causes rather than patching for one test prompt.
- **Trigger & A/B evaluation loop**: `skill-creator` splits trigger prompts `60%` train / `40%` holdout (`--holdout 0.4`, up to 5 iterations) to prevent overfitting, and runs clean-context A/B grading via Grader, Blind Comparator, and Analyzer agents.

## 2. Claude Code Team Practices

- **Single responsibility**: skills mixing multiple distinct job categories suffer lower instruction adherence than single-purpose skills.
- **High-signal `Gotchas`**: dedicated flat Gotchas targeting real model failure habits deliver higher reliability per token than abstract advice.
- **Front-load core shape**: place the one-line mission and workflow skeleton within the top ~100 lines of `SKILL.md`.

## 3. OpenAI Codex *Shell + Skills* & Agent Evals

Source: OpenAI Codex / Agent Evals guidance (`https://developers.openai.com` / `https://openai.com`)

Four evaluation dimensions for skill verification:
1. **Outcome**: did the run produce the correct artifact or exit state? (Prefer deterministic assertions first, LLM rubric second.)
2. **Process**: did the agent trigger the skill cleanly and invoke expected `./scripts/` or steps?
3. **Style / Contract**: did output match required fields, ordering, and boundaries?
4. **Efficiency (anti-thrashing)**: did it finish without redundant shell retries, loops, or token bloat?

Selection accuracy requires testing both **positive triggers** (direct and implicit phrasing) and **near-miss negative triggers** (high keyword overlap, wrong intent).

## 4. Empirical Benchmarks (`SkillsBench` & `SkillTriage`)

### SkillsBench (`arXiv:2602.12670`, 87 tasks)
- Curated lean skills (**≤2–3 modules**) lift average pass rate by **+16.6 pp** (`33.9% -> 50.5%`).
- Monolithic manuals underperform, and model self-generated ad-hoc skills average ~0 or negative gain.
- **Audit action**: keep skills modular and compact; split bulky references into `./references/`.

### SkillTriage (`arXiv:2608.11888`)
- **114 / 182** efficiency regressions come from **excessive procedure** (**67** over-verification + **30** heavy pipelines).
- **86 / 125 (68.8%)** functional failures come from **Task-Implementation Fault (TIF)** caused by overly rigid templates.
- **Audit action**: propose pruning redundant verification steps and loosen rigid templates on open-ended tasks.

## 5. Attention & Single Source of Truth (SSOT)

- **Boundary salience**: place immutable guardrails and output contracts at clear section boundaries rather than burying them inside long paragraphs.
- **SSOT over duplicated thresholds**: never repeat the same number, threshold, or schema in multiple sections. Define it once and reference it; otherwise edits create silent drift (such as `2 years` in one section vs `18 months` in another).
