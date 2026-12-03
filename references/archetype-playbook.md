# Archetype Optimization Playbook

Tailor every audit and rewrite to the target skill's shape, goal, and active risk traits. Never apply one template blindly.

## 1. Skill Profiling (Shape x Goal x Risk Traits)

### Step A: Identify Goal
- **Capability Uplift**: teaches a capability the base model lacks or executes inconsistently. Measure net gain over no-skill baseline.
- **Encoded Preference**: locks down fixed team steps, schemas, or style. Measure step and contract fidelity.

### Step B: Classify Archetype & Apply Exemptions

- **Workflow / Orchestration** (e.g., `omp-swarm`, CI/CD, release flows):
  - Focus: phase boundary errors, idempotent resume, state drift, destructive gates, script enforcement.
  - Exempt: do not strip necessary safety guards.
- **Methodology / Analysis** (e.g., `deep-research`, code review, audits):
  - Focus: mission, scope, source/quality rubrics, quick fallback, habit-fixing Gotchas, fixed Output.
  - Exempt: concurrent locks and rollback checks.
- **Reference / Guide** (e.g., SDK docs, API/style handbooks):
  - Focus: progressive disclosure index (under 500 lines recommended) + 1-hop `references/`, freshness dates, trim generic trivia.
  - Exempt: forced linear numbered `Process` steps.
- **Tool-Wrapper / Discovery Stub** (e.g., `orca-cli`, CLI/MCP wrappers):
  - Focus: sharp `description` routing + negative boundaries, CLI arg/exit contract, symptom->action error table.
  - Exempt: external guide or underlying tool gaps stay out of scope for stubs.
- **Interactive / Interview** (e.g., `/grill-me`, scoping assistants):
  - Focus: convergence/stop conditions, skip questions when user already supplied inputs, anti-loop guard.
  - Exempt: concurrency and batch scheduling.

### Step C: Activate Risk Traits (Axis 3 Triggers)
- `multi-step/stateful`: skill runs >2 phases, edits persistent files, or coordinates subagents.
- `write/shell`: skill runs shell commands, edits files, commits/pushes git, or calls mutating APIs.
- `external-untrusted-data`: skill fetches web pages, issues, PRs, logs, or third-party repos.

## 2. Three Edit Modes

- **Mode 1 — Targeted Polish**: skill already has a clear executable skeleton. Fix only dense lines, spec bugs, contradictions, and missing Axis 3 guards.
- **Mode 2 — Skeleton Restructuring**: skill is a narrative wall or lacks clear phases/output. Propose (requiring explicit user approval) restructuring into the **Target Executable Skeleton**:
  1. One-line mission
  2. `When to Use` (positive + negative scope)
  3. Numbered `Process` (with explicit quick degradation if valid)
  4. Flat `Rules` (short invariants with causal reason)
  5. Flat `Gotchas` (`**Trap.** Why. Exact action.`)
  6. Fixed `Output` contract
- **Mode 3 — Healthy-Skill No-Op Exit**: zero `blocker` and zero `concern` findings. Recommend **no edits** to protect clarity and context budget.

## 3. Degrees-of-Freedom Calibration

Match instruction rigidity to task fragility; this is local engineering advice informed by the bounded observations in `empirical-evidence.md`, not a causal law established by SkillTriage.

- **Low freedom** (deterministic scripts, strict schemas, hard gates): use ONLY for fragile or irreversible steps (locks, path whitelists, frontmatter validation, output schemas).
- **Medium freedom** (numbered phases + check rubrics): use where a preferred structure prevents drift while allowing judgment (e.g. research or review phases).
- **High freedom** (principles and goals): use for open-ended reasoning (search strategy, synthesis, root-cause exploration).
- **Over-procedure guard**: investigate redundant verification and rigid boilerplate when traces show unnecessary work or wrong task implementation. TIF also includes wrong content and omissions; do not attribute every TIF to templates.

## 4. Controlled Pruning (`Pruning candidates`)

Break the additive-only ratchet. Explicitly propose removing any clause matching these 4 categories (never delete silently):
1. Generic knowledge or tool syntax the base model already knows.
2. Redundant verification steps adding steps/tokens with no new failure catch.
3. Duplicated thresholds, schemas, or file lists violating Single Source of Truth (SSOT).
4. Over-prescriptive boilerplate constraining reasoning on open-ended tasks.

## 5. High-Signal Authoring Patterns

- **Explain the why**: write rules and Gotchas as `**Bold trap.** Causal reason. Concrete action.` so models generalize cleanly.
- **Script-promotion candidates**: flag deterministic prose rules (counting, schema validation, path/lock/whitelist checks, diffing) for extraction into `./scripts/`.
- **Script implementation gate**: propose script extraction in Step 4; implement new scripts only when explicitly approved.

## 6. Lightweight Verification & 4-Dim Smoke Eval

Design **3–5 verification prompts** tailored to the target skill before applying edits:
1. **Direct trigger**: canonical user request that should activate and complete the workflow.
2. **Implicit-intent trigger**: natural phrasing without exact skill keywords.
3. **Near-miss non-trigger**: overlapping vocabulary that should route elsewhere or be rejected.
4. **Edge / failure prompt**: tests the highest-risk Axis 3 boundary or quick-degradation path.

Keep three questions separate: **discovery** (did the host's catalog pick this skill from its description?), **execution** (did the loaded skill's process produce the right artifact and avoid prohibited effects?), and **task outcome** (did the real goal succeed?). Explicit invocation tests execution, not discovery; a forced-load run cannot establish trigger accuracy.

Score runs across the 4 OpenAI Codex evaluation dimensions, using only those relevant to the change:
- **Outcome**: expected artifact, fix, or rejection produced.
- **Process**: triggered cleanly, followed expected steps, invoked expected `./scripts/`.
- **Contract**: output fields, format, and scope constraints satisfied.
- **Efficiency**: completed without redundant retries, loops, or wasted tool calls.

Execution modes:
- **With isolated subagent support**: run blind A/B smoke passes from neutral `candidate-a` / `candidate-b` paths in fresh independent contexts with identical model, host catalog, tools, and data; inspect both responses and delivered files for prohibited effects.
- **Without subagent runner**: execute a structured step-by-step path walkthrough and mark results `[static walkthrough — no subagent runner]`; state it was not measured and never report it as pass or as a success rate.

3–5 prompts are smoke coverage, not a success rate. Scale additional trials to the change risk: structure/link fixes need static checks, trigger changes need real-catalog discovery tests, and contract or risk-rule changes need paired isolated runs. When claiming uplift beyond the original skill, add a real no-skill baseline; otherwise compare against the original skill only.

## 7. Regression Patch & Blind Verdict Protocol

- **Deliverable-aware judging**: if the run writes files, score the files plus the response; a chat summary alone can hide a missing contract.
- **Deterministic pairing**: for every observed defect, add a concrete assertion before rerunning; blind score deltas do not prove a fix by themselves.
- **Neutral paths**: when path names reveal `v1` / `v2`, relabel them as `candidate-a` / `candidate-b` before execution.
- **Optional judges**: calibrated blind judges can inform version selection, but a majority vote is not proof and is not mandatory. Prefer deterministic per-defect assertions; if judges disagree with the artifacts, report the artifacts and limits rather than claiming a winner.
- **Holdout discipline**: when selecting a version, reserve final cases not used for iteration or selection; do not present a set that guided choices as an untouched final test.
- **Targeted patch release**: when a defect survives testing, patch only affected behavior, label it as a targeted patch, and rerun affected cases.
- **Correct landing layer**: for reference-only overlays, patch and re-audit the overlay package, not merely the base skill.
- **Static patch guard**: when splitting fenced prompts, use bare newlines, preserve fence parity, and leave table rows unchanged.
