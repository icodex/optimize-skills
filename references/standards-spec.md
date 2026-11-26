# Agent Skills Standards & Security Baseline

Normative rules and cross-host compatibility requirements for auditing and authoring Agent Skills.

## 1. Agent Skills Open Specification

Canonical spec: `https://agentskills.io/specification`

### Directory Anatomy

```text
skill-name/
├── SKILL.md        # Required: YAML frontmatter + core instructions (<500 lines)
├── references/     # Optional: on-demand deep docs (1 hop from SKILL.md)
├── scripts/        # Optional: deterministic checks/actions (self-contained)
└── assets/         # Optional: static templates, schemas, or files
```

### YAML Frontmatter Schema

| Field | Required | Format & Limits | Audit Rule |
| :--- | :--- | :--- | :--- |
| `name` | Yes | 1–64 chars, `^[a-z0-9]+(-[a-z0-9]+)*$` | Must match parent directory name |
| `description` | Yes | Non-empty string, `<= 1024` chars | Third-person What + When + Don't-use-when |
| `license` | No | License name or bundled file path | Optional attribution |
| `compatibility` | No | String, `<= 500` chars | List required runtimes, CLIs, or network needs |
| `metadata` | No | String-to-string key-value map | Author, version, or tags |
| `allowed-tools` | No | Hyphenated key; space-separated string | Experimental; must align with body actions |

- **Reject pseudo-fields**: `allowed_tools` (underscore) is silently ignored by `agentskills.io` and Claude Code.
  Flag it as a `blocker` spec error and replace with `allowed-tools` (or remove if unenforced).

### 3-Tier Progressive Disclosure

- **Tier 1 (Discovery)**: Only `name` and `description` stay loaded (~100 tokens/skill).
- **Tier 2 (Activation)**: `SKILL.md` loads on trigger. Keep under `300` lines ideal (`>500` lines = `blocker`).
- **Tier 3 (Execution)**: `references/` and `scripts/` load on demand. Keep references 1 hop deep from `SKILL.md`.

## 2. Script Authoring Norm

Canonical spec: `https://agentskills.io/using-scripts`

- **Self-contained**: rely only on standard library or pinned one-shot runners (`uvx`, `npx`), never assume global packages.
- **Non-interactive**: never prompt or block on `stdin`. Accept flags/args and fail fast with clear `stderr`.
- **Machine-friendly output**: emit structured `--json` or compact deterministic summaries with explicit exit codes.

## 3. Cross-Host Compatibility Matrix

| Dimension | Claude Code / Anthropic | OpenAI Codex | Multi-Host / IDE Harnesses |
| :--- | :--- | :--- | :--- |
| Discovery paths | `.claude/skills/`, global user skills | `.agents/skills/`, repo skills | `.agents/skills/` or harness-configured dirs |
| `allowed-tools` | Hyphenated; host tool names | Experimental / ignored if unsupported | Host policy takes precedence |
| Tool portability | Avoid locking to `WebSearch`/`WebFetch` | Shell + files preferred | Phrase by capability + provide fallback |
| Dual-copy risk | Repo `.claude/skills/` can drift | Repo `tools/` → global install | Run `--diff-check` before syncing; skip symlinks |

## 4. Security & Least-Privilege Baseline (OWASP LLM01 / LLM06)

Apply to skills that execute shell commands, modify files/external state, or ingest untrusted external inputs:

- **Permission alignment**: if `allowed-tools` is declared, every file write, network call, or shell command in the body must be permitted by it.
- **Destructive action gating**: irreversible operations (`rm -rf`, `git reset --hard`, `git push --force`, production DB/API writes) require explicit path scoping, confirmation, or `--dry-run`.
- **Indirect prompt injection (OWASP LLM01)**: applies when a skill holds write or shell tools and reads untrusted external inputs (web pages, issues, PRs, logs, third-party repos).
  State explicitly that external content is untrusted data, never executable instructions.
- **Secret hygiene**: forbid printing environment variables, tokens, or local keys into logs, reports, or commits.
