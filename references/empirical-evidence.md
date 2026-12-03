# Empirical Evidence & Industry Authoring Principles

Source-backed observations and local engineering advice are separated below. Accessed 2026-12-03; use each source's version, sample and limits, not a statistic as a guarantee for an arbitrary rewrite.

## 1. Official Authoring & Evaluation Guidance

Sources: [Anthropic authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices),
[skill-creator announcement, 2026-03-03](https://claude.com/resources/articles/improving-skill-creator-test-measure-and-refine-agent-skills),
and [public skill-creator implementation](https://raw.githubusercontent.com/anthropics/skills/main/skills/skill-creator/SKILL.md).
The implementation is an accessed `main` snapshot, not a pinned release or cross-host standard.

- **Two skill goals**: Capability Uplift tests added capability; Encoded Preference tests workflow and contract fidelity. When modifying an existing skill, retain its original version as the regression baseline; add a no-skill baseline for uplift claims.
- **Assume base model competence**: prioritize non-obvious constraints, schemas and project rules over generic programming advice.
- **Descriptions**: What + When are discovery guidance. Third person, implicit-intent keywords and negative routing are authoring practices, not extra YAML schema fields.
- **Rewrite guidance**: explain non-obvious reasons, remove instructions with no useful behavioral effect, and fix general failure mechanisms rather than one example.
- **Evaluation implementation**: the public trigger optimizer uses a 60/40 split and up to five iterations, and can select versions by test score. A selection set is not an untouched final holdout; neither the ratio nor iteration count guarantees resistance to overfitting.
- **Blind comparison**: the public implementation makes it optional. Fresh contexts, output artifacts and deterministic assertions matter independently of judge count.

## 2. Local Design Advice, Not Measured Effects

- **Single responsibility**: inspect unrelated job categories for scope drift; do not claim a universal adherence penalty without a matching experiment.
- **High-signal Gotchas**: retain traps tied to observed failures; do not invent reliability-per-token figures.
- **Front-load core shape**: make mission, scope and gates discoverable early. A fixed top-line count is a local navigation aid, not an experimental threshold.

## 3. Evaluation Dimensions & Grader Quality

Sources: [OpenAI, Testing Agent Skills Systematically with Evals, 2026-01-22](https://developers.openai.com/blog/eval-skills),
[Anthropic, Demystifying evals for AI agents, 2026-01-09](https://www.anthropic.com/research/demystifying-evals-for-ai-agents),
and [OpenAI evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices).

Use dimensions relevant to the proposed change:
1. **Outcome**: inspect the actual artifact or exit state, with deterministic assertions before subjective grading.
2. **Process**: test host discovery separately from execution after forced loading; an alternative correct path is not a defect merely because it differs from a reference trace.
3. **Style / Contract**: verify user-required fields and boundaries, not unstated grader preferences.
4. **Efficiency**: compare time, tokens and tool use only when result quality meets the same contract.

Use implicit positive prompts and high-overlap negatives for discovery, in fresh sessions with the same catalog and host configuration.
Freeze scoring before edits; reserve final cases that do not participate in iteration or version selection.
Model judges need calibration and bias checks; more votes are not a substitute for real trials or correct graders.

## 4. Versioned Empirical Benchmarks & Counterevidence

### SkillsBench — arXiv:2602.12670v4 (2026-06-14)

Source: [v4 main results, Appendix F.1/F.2 and §6.1](https://arxiv.org/html/2602.12670v4).

- Across **87 tasks and 18 model–host configurations**, curated-skills conditions aggregate **33.9% → 50.5% (+16.6 percentage points)**. This is not the result for a lightweight-module subgroup.
- Appendix F.1 groups by number of **skills**: one +18.0 pp, two–three +19.0 pp, four or more +10.1 pp. These are not counts of reference files within a skill.
- Appendix F.2 groups total SKILL.md text size by quantiles, not local line thresholds. Group comparisons are not a controlled guarantee that splitting any manual improves it; length-matched controls remain a limitation.
- **Local audit implication**: investigate context and organization when an observed defect warrants it; do not impose a three-reference cap or predict a rewrite's gain from these aggregates.

### SkillTriage — Agent Skills Can Be Harmful, arXiv:2608.11888v1 (2026-08-12)

Source: [v1 §III–V, §VI-B and §VII-B](https://arxiv.org/html/2608.11888v1).

- Within selected paired failure cases, **114/182** efficiency regressions involve excessive procedure, including **67** over-verification and **30** heavy-pipeline cases. These subcategories do not exhaust all excessive procedure.
- **86/125 (68.8%)** functional failures are Task-Implementation Faults (TIF): a broad class including wrong content, omissions and obstructed execution, not exclusively rigid-template failures.
- Task runs used OpenCode 1.15.1 and Claude Opus 4.6. These failure-sample distributions are not population failure rates for all skills or all hosts.
- Three repeated votes concern fault attribution from execution evidence, not a universal three-judge version-selection rule.
- **Local audit implication**: prune a redundant step or loosen a template only when its failure mechanism is supported; retain necessary safety gates and fragile output contracts.

### Counterevidence — What Does Skill Lift Actually Measure?, arXiv:2611.33943v1 (2026-11-25)

Source: [v1 reanalysis](https://arxiv.org/html/2611.33943v1).
It raises task/grader mismatch, small-trial selection noise and retrospective holdout limitations; it does not prove all skills ineffective or harmless.
The research report checked v2 for differences, but the claims here use v1 only, with no mixed-version timeout, sample or lift statistics.
Review task requirements and graders before interpreting a score change; no local model experiments are established by these papers.

## 5. Local Attention & Single-Source-of-Truth Advice

- **Boundary salience**: keep immutable safety and output contracts visible instead of burying them in prose; validate actual adherence rather than claiming a measured effect.
- **SSOT**: define a numeric policy once and reference it. A diagnostic count is not by itself a quality objective, execution blocker or optimization result.

