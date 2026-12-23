# AGENTS Guide

Frontier Scout: a **policy compiler + PR scope verifier** for AI coding agents (**Claude
Code first**). Compile a typed repo policy into the agent's native controls (settings +
hooks), the hook writes local action receipts, and a CI verifier checks a PR's diff against
the scope declared by the base commit's policy (receipts are unsigned observations, never
approval). Local, keyless and offline by default (a policy may opt into the
`decision_model`, which makes a network call from the hook); the only runtime dependency is
`pydantic`. A
**research preview** (technically coherent, **not** market-validated). Use this file as the
handoff playbook.

> **2.0.0 was a hard pivot** away from the adoption radar / sanctioned MCP packs / Mission
> Control TUI / `platform/` runtime / LLM providers / SQLite store. Those were removed.
> Ignore older references to them.

## Repo layout

```text
frontier_scout/                # installable CLI package
  cli.py                       # entry point: `agent <verb>` + `doctor` + --version; bare = help
  doctor.py                    # offline agent-readiness check (policy/lock/hooks/drift)
  mcp_audit.py                 # capability taxonomy (read/write/network/shell/credential/...)
  policy.py                    # shared PolicyFinding + Severity (finding shape)
  safety_summary.py            # RISKY_FLAGS (high-risk capability set)
  agent_firewall/              # the product
    models.py                  #   AgentPolicy, TaskDecision, Receipt
    policy.py                  #   load/generate/save policy (fail-closed defaults)
    scan.py                    #   repo risk surfaces (secret files by NAME only)
    decision.py                #   evaluate_task() — the static `agent check`
    lock.py                    #   policy_hash() + policy.lock.json
    hook_runtime.py            #   STDLIB-ONLY decide() + receipt writers (copied into target repos)
    compile.py                 #   compile_claude(): settings + hooks + lock + workflow
    verify.py                  #   verify_pr(): diff vs base-commit policy; reason codes; receipts never approve
  exporters/
    claude_config.py           #   managed allowedMcpServers/deniedMcpServers from policy names
    policy_snippets.py         #   advisory CLAUDE.md / AGENTS.md / PR-checklist snippets
outputs/_text.py               # scrub_secrets / sanitize_sensitive_text (redaction)
tests/                         # offline regression tests
examples/sample-repo/          # end-to-end demo fixture
docs/                          # docs/spike-claude-config.md pins native config shapes
```

## Local run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

cd your-repo
frontier-scout agent policy init                      # -> conservative frontier-scout.policy.json
frontier-scout agent compile --target claude --repo . --out .
frontier-scout doctor                                 # policy/lock/hooks/workflow present?
# (run Claude Code; hooks write receipts to .frontier-scout/receipts/)
frontier-scout agent verify-pr --repo . --base origin/main --receipts "frontier-scout-receipts/*.json"
```

Everything is keyless and offline by default (the opt-in `decision_model` is the one network
call). The only subprocesses are read-only git calls
(`rev-parse` / `diff` / `ls-tree` / `cat-file` in verify-pr; `rev-parse` for receipt metadata).

## This repo dogfoods its own policy

Frontier Scout governs **itself**: `frontier-scout.policy.json` + `policy.lock.json` +
`.claude/settings.json` + `.claude/hooks/` are committed, so Claude Code sessions in this
repo are gated by the compiled policy (allow/deny/ask) and write receipts to the gitignored
`.frontier-scout/receipts/`. The policy allows the normal dev surface (edits under
`frontier_scout/**`/`tests/**`/`docs/**`, `pytest`/`ruff`/`mypy`/`make`/`git`/`gh`, the
`gitnexus` MCP). Bash grants come only from exact, simple commands in the hook.
Additional arguments and shell syntax require approval unless blocked. The optional
decision model may only tighten decisions. The policy also approval-gates CI config,
secrets, and the guardrails themselves (policy/lock/hooks). To change it: edit `frontier-scout.policy.json`, re-run
`frontier-scout agent compile --repo . --out .`, and commit. The CI verify workflow
(`.github/workflows/frontier-scout-verify.yml`) runs in **`--advisory`** mode (warns, never
blocks). It installs this repository's own source from the pull request, so it cannot serve as
trusted enforcement; keep it advisory. A hard gate needs a workflow the pull request cannot
edit (for example a required workflow in an organization ruleset pinned to a trusted ref) that
installs a released, repaired verifier, as the README describes.

## Test commands

- Full suite: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
  (use the interpreter of your virtualenv; bare `python` may not be on PATH).
- Lint: `make lint` (ruff over `frontier_scout` + `tests`).
- Types: `make type` (mypy `--strict` over `agent_firewall` + `exporters`).
- Coverage: `make coverage`. Audit: `make audit`. Demo: `make demo`.
- Syntax sweep: `python -m compileall outputs tests frontier_scout`.

## Conventions (load-bearing invariants)

- **Emit, don't enforce.** Frontier Scout writes native config; Claude Code (hooks +
  permissions) and GitHub Actions enforce. Never build a runtime, sandbox, MCP gateway,
  policy language, telemetry format, or signed ledger — compile to / verify existing wheels.
- **Don't own the receipt layer.** Never build a signed receipt protocol, signing daemon,
  MCP receipt proxy, receipt SDK, dashboard, or ledger. Local receipts are control evidence
  for PR scope verification, not a portable receipt standard (the external Agent Receipts
  project already owns that space — integrate, don't reinvent).
- **Static + read-only.** The scan reads file *names*, never secret *contents*.
- **Fail-closed.** Missing/malformed policy denies by default; dangerous capabilities
  escalate to approval. `verify-pr` reads the policy + lock from the base commit, fails
  out-of-scope paths and protected paths with no receipt, and never reports PASS for what it
  cannot establish. Receipts are unsigned and never authorise a protected change
  (`APPROVAL_UNAUTHENTICATED` = UNVERIFIED). Every finding has a reason code
  (`verify.REASON_CODES`, documented in `docs/evaluation/verifier-2026-10-06.md`).
- **Control evidence, not a guarantee.** Local hooks aren't a complete boundary — they are
  paired with the CI diff verifier. No overclaiming in copy or output.
- **No reliance on optional runtime conveniences.** Frontier Scout does not depend on hook
  input-rewriting or mid-session settings reload — even where current Claude Code supports
  `updatedInput` in hook decisions and live reload of most permissions/hooks settings.
  Correctness comes from deterministic compile output + receipts + CI verification. Don't
  document Claude Code as lacking those capabilities; only state that we don't rely on them.
- **`hook_runtime.py` stays stdlib-only.** It is copied verbatim into a user repo's
  `.claude/hooks/_fs_guard.py`; importing `frontier_scout` there would break it. A golden
  test asserts the byte-identical copy and runs the generated hook as a subprocess.
- **Redact everything emitted/persisted** via `outputs/_text.scrub_secrets`.
- **Claude Code first.** Codex/Cursor/Copilot are roadmap, not built.
- **No auto-install; local state stays local.**

## Working principles

Adapted from the [Karpathy coding guidelines](https://github.com/multica-ai/andrej-karpathy-skills) (MIT).

- **Think before coding.** Surface assumptions; push back when a request is ambiguous or wrong.
- **Simplicity first.** Minimum that satisfies the task. YAGNI.
- **Surgical changes.** Touch only what's required; match surrounding style.
- **Goal-driven execution.** Define verifiable success criteria, loop until the Definition of done passes.

## Definition of done

1. `python -m compileall outputs tests frontier_scout` passes.
2. `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q` passes.
3. `make lint` and `make type` pass.
4. `make demo` compiles + doctors the sample policy cleanly.
5. README, ROADMAP, SECURITY, CONTRIBUTING, **CLAUDE.md, AGENTS.md** match any user-visible change.
6. No secrets or noisy runtime ledgers in the git diff.

## Release

1. Bump `version` in `pyproject.toml` + `frontier_scout/__init__.py`; add a `CHANGELOG.md`
   `## X.Y.Z - <date>` entry. Re-stamp `policy.lock.json` with `write_lock()` only (a full
   `agent compile` would overwrite the hand-written dogfood verify workflow);
   `tests/test_dogfood_compile_golden.py` checks its `frontier_scout_version`.
2. PR → CI (full suite + `detect-secrets --all-files` + CodeQL).
3. `main` is protected (1 review + `enforce_admins` + conversation-resolution, **squash-only**);
   merge via relax→merge→restore on `required_approving_review_count` (1→0→1; always restore),
   squashing with `gh pr merge --squash --admin`.
4. Tag `vX.Y.Z` → `release.yml` publishes to PyPI (trusted publishing, gated by the `pypi`
   deployment environment — approve the run), then, only after that job succeeds, the GitHub
   Release (draft→publish). The trigger only matches full semver tags
   (`v[0-9]+.[0-9]+.[0-9]+`).
5. The built wheel must bundle `agent_firewall/hook_runtime.py` (release.yml guards this).
6. Never reuse a burned version: immutable releases reserve a deleted tag — bump to next patch.
7. After the release is green, move the floating Action major tag:
   `git tag -f v2 vX.Y.Z && git push -f origin v2` (matches no release trigger; carries no
   Release object, so immutable-tag reservation does not apply).
8. One-time per major: publish the Action to the GitHub Marketplace by editing the published
   release and ticking "Publish this Action to the GitHub Marketplace" (`action.yml` at repo
   root + public repo are the prerequisites).

## Ask before changing

Discuss first before adding: a new compile target / export client (Codex / Cursor / Copilot —
currently roadmap), a new policy dimension, a hosted service or sync feature, any subprocess
beyond the read-only `git` calls, or an auto-install path.

<!-- gitnexus:start -->
# GitNexus — Code Intelligence

> **Optional tooling:** GitNexus is the maintainer's local code-intelligence setup; its MCP
> server and the `.claude/skills/gitnexus/*/SKILL.md` files referenced below are **not
> bundled in this repo**, so skip these steps when it is not installed.

This project is indexed by GitNexus as **frontier-scout**. Use the GitNexus MCP tools to
understand code, assess impact, and navigate safely.

## Always Do

- **MUST run impact analysis before editing any symbol.** Run `gitnexus_impact({target: "symbolName", direction: "upstream"})` and report the blast radius.
- **MUST run `gitnexus_detect_changes()` before committing** to verify scope.
- **MUST warn the user** on HIGH or CRITICAL risk before proceeding.
- Explore with `gitnexus_query({query: "concept"})`; get symbol context with `gitnexus_context({name: "symbolName"})`.

## Never Do

- NEVER edit a function/class/method without first running `gitnexus_impact` on it.
- NEVER ignore HIGH or CRITICAL risk warnings.
- NEVER rename with find-and-replace — use `gitnexus_rename`.
- NEVER commit without running `gitnexus_detect_changes()`.

## Resources

| Resource | Use for |
|----------|---------|
| `gitnexus://repo/frontier-scout/context` | Codebase overview, check index freshness |
| `gitnexus://repo/frontier-scout/clusters` | All functional areas |
| `gitnexus://repo/frontier-scout/processes` | All execution flows |
| `gitnexus://repo/frontier-scout/process/{name}` | Step-by-step execution trace |

## CLI

| Task | Read this skill file |
|------|---------------------|
| Understand architecture / "How does X work?" | `.claude/skills/gitnexus/gitnexus-exploring/SKILL.md` |
| Blast radius / "What breaks if I change X?" | `.claude/skills/gitnexus/gitnexus-impact-analysis/SKILL.md` |
| Trace bugs / "Why is X failing?" | `.claude/skills/gitnexus/gitnexus-debugging/SKILL.md` |
| Rename / extract / split / refactor | `.claude/skills/gitnexus/gitnexus-refactoring/SKILL.md` |
| Tools, resources, schema reference | `.claude/skills/gitnexus/gitnexus-guide/SKILL.md` |
| Index, status, clean, wiki CLI commands | `.claude/skills/gitnexus/gitnexus-cli/SKILL.md` |

<!-- gitnexus:end -->
