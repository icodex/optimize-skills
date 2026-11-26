# Audit Checklist

Three-axis rubric for `optimize-skills`. Every item maps an observable symptom to a transformation. Quote `file:line` for every finding.

## Axis 1 — Spec, Triggering & Progressive Disclosure

1. **Frontmatter validity** (`standards-spec.md`)
   - Symptom: missing `---`, invalid `name`, `description` >1024 chars, `compatibility` >500 chars, or `allowed_tools` underscore key.
   - Fix: align to `agentskills.io` schema and match `name` to directory.
2. **Trigger & negative routing contract**
   - Symptom: `description` lacks What, When (explicit + implicit intents), or Don't-use-when boundaries.
   - Fix: rewrite in third person with explicit negative routing.
3. **3-tier progressive disclosure**
   - Symptom: `SKILL.md` is 301–500 lines (`concern`) or >500 lines (`blocker`), or embeds bulky tables/examples inline.
   - Fix: extract heavy details into 1-hop `./references/` and keep core skeleton in top ~100 lines.
4. **Portability & link integrity**
   - Symptom: dead `./` links, 2+ hop reference chains, absolute machine paths, or unguarded host-specific tools/URIs.
   - Fix: use `./` relative paths, 1-hop references, and capability phrasing with fallbacks.

## Axis 2 — Executable Structure, Freedom & Leanness

1. **Compound rule**
   - Symptom: one sentence or bullet packing >=2 policies.
   - Fix: split into `condition -> action` bullets, one policy each (Example 1).
2. **Exception wall**
   - Symptom: troubleshooting prose woven inside process steps.
   - Fix: extract a symptom->action routing table plus flat `Gotchas`. Keep step preconditions inline.
3. **Judgment gate without rubric**
   - Symptom: subjective review check lacking pass/fail criteria.
   - Fix: replace with an enumerable pass/fail checklist.
4. **Deliverable without contract**
   - Symptom: vague output instruction lacking structure.
   - Fix: define numbered fixed fields with explicit `none` for optional sections.
5. **Missing degradation branch**
   - Symptom: heavy multi-step workflow lacks a fast path where skipping preserves all safety gates.
   - Fix: add explicit quick-path scope (skip this item for safety-critical or small skills).
6. **Unscoped confirmation & precedence**
   - Symptom: bare "ask first" stalls routine flows, or immutable rules conflict with user overrides.
   - Fix: scope confirmation to risky paths, exempt routine paths, and separate hard guardrails from overrides.
7. **4-way contradiction & SSOT drift**
   - Symptom: mismatches across `allowed-tools` vs actions, duplicated numbers,
     frontmatter vs body/references, or confirm vs autonomous rules.
   - Fix: define thresholds once (SSOT) and resolve conflicts by scoping.
8. **Vague predicate without criteria**
   - Symptom: unmeasurable terms (EN: `reasonable`, `appropriate`, `as needed`,
     `no obvious`, `solid`, `concise`, `clean`; CN: `无明显`, `合理`, `必要时`, `简明`, `适当`, `尽量`).
   - Fix: define a measurable threshold or concrete verb.
9. **Density spike & missing Why**
   - Symptom: line >= `max(140, 2.5 * median)` or bare `ALWAYS/NEVER` rules lacking reason.
   - Fix: split spiked lines only, and add short causal `Why` clauses to rules and Gotchas.
10. **Freedom calibration, pruning & scriptability**
    - Symptom: double verification loops, generic model trivia, rigid reasoning templates, or deterministic checks in prose.
    - Fix: mark bloat as `Pruning candidates` and deterministic checks as `Script-promotion candidates`.

## Axis 3 — Functional Coverage & Safety (Trait-Driven)

Consult `archetype-playbook.md` to activate only applicable traits (score inactive traits as `N/A`):

- **Universal (all non-stub skills)**:
  1. Bad, missing, or out-of-scope input handling.
  2. Unambiguous verification / "done" criteria.
  3. Clean escalation or safe stop when blocked.
- **Multi-step / Stateful trait**:
  4. Partial failure recovery and idempotent resume/retry.
  5. Concurrent conflict or pre-existing state drift handling.
- **Write / Shell / External-Data trait (Safety & Permissions)**:
  6. Destructive-action gating and `allowed-tools` alignment.
  7. Untrusted external content treated as data (anti-indirect-prompt-injection) and secret non-leakage.

## Explicit Scoring, Severity & Research Rubrics

### Coverage Scale (Axis 3)
- `covered`: explicit trigger condition plus concrete executable action.
- `weak`: mentions intent, but misses trigger condition or exact recovery action.
- `missing`: realistic active failure mode has zero directive coverage.
- `N/A (reason)`: trait is inactive for this archetype.

### Severity Scale (Findings)
- `blocker`: breaks execution, causes data/state hazard, introduces spec/internal contradiction, or misses core job.
- `concern`: weakens reliability, omits active failure guard, causes trigger drift, or bloats context budget.
- `nit`: clarity, portability, or formatting polish with low execution risk.

### External Research Trigger
- Run research ONLY when a `blocker` or `concern` involves unfamiliar domain failure modes.
- Batch open questions to at most 1 scoped search/research call per domain.
- If offline or research fails, keep auditing and tag the gap `[unverified — external research unavailable]`.

## Worked Examples

### Example 1 — Compound Rule Split

BEFORE, one sentence, 5 policies:

```markdown
5. **模型沿用默认**：默认不指定 `model` / `model_role`，让 `omp` 沿用本机默认模型配置；`model_role` 只用于用户显式要求或审计/verifier 任务；`--retry --model` 只在用户要求或 `omp` 因 quota/capacity 失败时使用，且必须在回复里说明换成了哪个模型。不做自动模型升舱。
```

AFTER, 5 bullets, each condition -> action:

- 默认不指定 `model` / `model_role`，沿用本机默认模型配置。
- 仅当用户显式要求，或任务为审计/verifier 时，才设 `model_role`。
- 仅当用户要求，或 `omp` 因 quota/capacity 失败时，才用 `--retry --model`。
- 一旦换模型，必须在回复里说明换成了哪个模型。
- 任何时候不做自动模型升舱。

### Example 2 — Exception Wall Extraction

BEFORE: a 242-char paragraph weaving regression routing, gate timeouts,
no-rollback rules, state persistence, and cleanup flags into one block.

AFTER — Routing table (3 rows):

| Symptom | Action |
| :--- | :--- |
| 1 suspect task isolated | Re-run that task via `--retry` |
| 0 or multiple suspects | Run control-plane root-cause diagnosis |
| Gate timed out | Re-verify with raised timeout limit |

AFTER — Flat Gotchas (5 items):

- **`all_completed` != `trunk_verified`.** Task completion does not prove trunk integration; run the trunk gate before closing.
- **No auto-rollback or blind retry.** Fix the isolated root cause before re-running.
- **Judgment records persist.** Previous pass/fail state stays recorded until re-verification passes.
- **Cleanup stays opt-in.** Discard mid-abort sandboxes only via an explicit cleanup flag.
- **Timeout != failure.** A gate timeout leaves verdict unknown; raise the limit and re-verify.
