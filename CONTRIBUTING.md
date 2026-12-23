# Contributing

PRs are welcome. Keep them small, testable, and grounded in the local-first CLI architecture.

Frontier Scout is a **policy compiler + PR scope verifier** for AI coding agents (Claude
Code first): it compiles a typed repo policy into the agent's native controls (settings
`permissions` + hooks), the hook writes local action receipts, and a CI verifier checks a
PR's diff against the scope declared by the base commit's policy (receipts are unsigned
observations, never approval). Keyless and offline by default (a policy may opt into the
`decision_model`, which makes a network call from the hook); the only runtime dependency is
`pydantic`. A small-maintainer **research preview** (technically coherent, not
market-validated) — make no PMF / adoption claim.

Honesty invariants any change must respect:

- **Emit, don't enforce.** The compiler (`agent_firewall/compile.py`, `exporters/`) **emits**
  native config; Claude Code (hooks + permissions) and GitHub Actions enforce it. Never build
  a runtime, sandbox, MCP gateway, policy language, signed ledger, signed receipt protocol,
  signing daemon, receipt SDK, MCP receipt proxy, or dashboard.
- **Bash grants require an exact, simple command.** Test the deployed copy as well as
  the matcher. Keep native settings free of Bash grants and the optional model limited
  to tightening the static decision.
- **Static + read-only.** The scan reads file *names*, never contents; the only subprocesses
  are read-only git calls (`rev-parse`, `diff`, `ls-tree`, `cat-file`).
- **Fail-closed** and **redacted** (`scrub_secrets`). Output is **control evidence, not a
  guarantee**.
- **Claude Code first; Codex / Cursor / Copilot are roadmap**, not built.

Be direct, kind, and specific: criticize behavior and code, not people; assume good intent;
keep security details out of public issues.

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Implementation-session privacy (optional)

If you drive changes with an AI coding agent, you can disable non-essential traffic and
feedback uploads for the session via environment variables. These are **recommendations**,
not committed defaults — putting them in `.claude/settings.json` would force them on every
user and break the dogfood compile-golden test, so they live here:

```bash
export DISABLE_TELEMETRY=1
export DISABLE_ERROR_REPORTING=1
export DISABLE_FEEDBACK_COMMAND=1
export CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
```

Record the resulting state in the PR's **Implementer provenance** section.

## Before opening a PR

```bash
python -m compileall outputs tests frontier_scout
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
make lint    # ruff
make type    # mypy --strict over agent_firewall + exporters
make audit   # pip-audit + bandit
make demo    # offline compile + doctor in a temp dir
```

Also verify the top-level docs (`README.md`, `AGENTS.md`, `CLAUDE.md`, and `ROADMAP.md` /
`CHANGELOG.md` when relevant) still match any user-visible change.

## What lands fast

- **Compiler / verifier improvements** to `agent_firewall/` (`compile`, `verify`, `lock`,
  `hook_runtime`, `decision`, `scan`, `policy`, `models`) and `exporters/`, with tests, that
  keep the tool emit-only, static, and fail-closed.
- **New compile targets** (Codex, later Cursor/Copilot) that reuse the same typed policy —
  discuss first (see AGENTS.md § Ask before changing).
- **Stronger evidence** — optional export/integration with existing receipt/provenance
  systems, or scanner findings (CodeQL/Dependabot/Semgrep) as policy inputs.
- **Documentation fixes** that keep README, ROADMAP, SECURITY, AGENTS, and CLAUDE.md aligned.

## What gets pushback

- A new agent runtime, sandbox, general MCP gateway, custom policy language, custom telemetry
  format, signed ledger, or a signed-receipt protocol / signing daemon / receipt SDK / MCP
  receipt proxy / dashboard — compile to / verify the wheels that exist.
- Framing the compiled config or `verify-pr` as a guarantee of safety (it is control
  evidence; local hooks are paired with the CI verifier on purpose).
- A subprocess beyond the read-only `git` calls; reading secret *contents*; auto-installing
  anything; hosted SaaS / accounts / central telemetry / multi-tenant sync.
- Claiming an unbuilt surface (Codex/Cursor/Copilot) is shipped.

## Architecture sketch

```text
frontier-scout.policy.json (typed AgentPolicy)
   -> agent compile  -> .claude/settings.json (permissions) + .claude/hooks/ (decide + receipts)
                      + policy.lock.json (sha256) + managed MCP fragment + verify workflow
   -> (Claude Code runs; hook writes receipts to .frontier-scout/receipts/)
   -> agent verify-pr -> read-only git diff vs. the base commit's policy + lock (receipts reported,
                         never approval) -> PASS / FAIL / UNVERIFIED + reason-coded PR annotations
```

This repo **dogfoods** its own policy (`frontier-scout.policy.json` + `.claude/` are
committed), so sessions here run under the compiled controls.

## Security issues

Do not file a public issue for vulnerabilities. Use GitHub private vulnerability reporting
when enabled. If unavailable, open a minimal public issue asking for a private contact path
without disclosing details. See `SECURITY.md`.

## Versioning and release

Semantic versioning; releases are **tag-driven** (push a `vX.Y.Z` tag to publish). See
AGENTS.md § Release and CLAUDE.md § Release process for the authoritative checklist:

1. Bump `version` in `pyproject.toml` **and** `frontier_scout/__init__.py`; add a
   `CHANGELOG.md` `## X.Y.Z - <date>` entry. Re-stamp `policy.lock.json` with `write_lock()`
   only (a full `agent compile` would overwrite the hand-written dogfood verify workflow).
2. Open a PR. CI runs the full non-live suite + `detect-secrets --all-files` + CodeQL. Mark
   genuine secret-scan false positives with `# pragma: allowlist secret`.
3. Merge: `main` is protected (1 review + `enforce_admins` + conversation-resolution,
   squash-only). Use the relax→merge→restore dance on `required_approving_review_count`
   (1 → 0 → 1; always restore), squashing with `gh pr merge --squash --admin`.
4. Tag `vX.Y.Z` and push it. `release.yml` builds the wheel + sdist, publishes to PyPI
   (trusted publishing, gated by the `pypi` deployment environment — approve the pending
   deployment), and only after that job succeeds publishes the GitHub Release. The wheel
   must bundle `agent_firewall/hook_runtime.py` (release.yml guards this).
5. **Never reuse a burned version:** immutable releases reserve a deleted tag — bump instead.
