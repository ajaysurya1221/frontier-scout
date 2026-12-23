# Changelog

## Unreleased

- Require an exact single command and literal arguments for an automatic Bash allow.
  Extra arguments and shell syntax require review. Blocked commands still take precedence.
- Leave Bash grants to the hook. The decision model can only tighten its result.
  Existing policies still load and the old relaxation threshold is ignored.
- Recompile and replace both settings and hooks. See the [upgrade steps](README.md#full-setup-policy--local-hooks).

## 2.2.0 - 2026-10-08

This release repairs the PR scope verifier and the Action. Versions up to and including 2.1.0
(PyPI and the `@v2.1.0` Action tag) accept PRs they should not; the defect matrix and its
regression tests are in `docs/evaluation/verifier-2026-10-06.md`.

**What changes when you upgrade**
- **Protected paths are never green.** `allowed_file_globs` is enforced: a changed path that
  is neither allowed nor protected fails. A receipt no longer counts as coverage for a
  protected path, whatever its `decision` or approval fields say: a protected change is FAIL
  with no receipt and UNVERIFIED with one. A receipt without a `policy_hash` now fails
  instead of skipping the stale check, and a lock without a sha256 `policy_sha256` fails
  instead of switching the drift and stale checks off. A PR that was green in 2.1.0 because a
  receipt named its protected file is now non-green until a human approves it outside the
  tool.
- **The policy comes from the base branch.** With `--base`, the policy and lock are read from
  the base commit, so a PR cannot widen its own scope. Merge the policy and lock before
  relying on the check: the PR that introduces them reports `POLICY_LOCK_MISSING`. Without
  `--base` the verdict is UNVERIFIED, not PASS.
- **Advisory runs report the real verdict.** Advisory mode still exits 0, but the summary,
  the evidence JSON and the Action's `verdict` output carry the real verdict (FAIL,
  UNVERIFIED or PASS). UNVERIFIED is never reported as a pass, in either mode.
- **The Action runs in isolation.** Every step runs from `$RUNNER_TEMP` with `python -I`, so a
  `pip.py`, `json.py` or `frontier_scout/` in the PR checkout can no longer replace the
  installer, the verifier or the output helpers.
- **Regenerate compiled workflows.** A workflow compiled by 2.1.0 or earlier runs
  `pip install frontier-scout` unpinned, so it picks up 2.2.0 and its stricter verdicts on its
  next run. Re-run `agent compile` to get the pinned `frontier-scout==2.2.0` install line, and
  move Action consumers from `@v2.1.0` to `@v2.2.0`.
- **Still not provided.** Receipts are unsigned and never authorise a change; nothing here
  authenticates who approved a protected change. On `pull_request` the PR can edit its own
  workflow, so a merge gate needs a workflow the PR cannot edit.

**Security** — `verify-pr` false acceptance paths (present in 2.1.0 and earlier; defect
matrix, regression tests and reproduction steps in `docs/evaluation/verifier-2026-10-06.md`)
- `allowed_file_globs` is now enforced. A changed path that is neither allowed nor protected
  fails (`SCOPE_OUTSIDE_ALLOWED`). Before, it only warned.
- Receipts no longer authorise protected changes. Before, any receipt naming a protected file
  (`ask`, `allow`, `realized`, any approval field) made it pass. Now a protected change is
  FAIL with no receipt (`PROTECTED_NO_RECEIPT`) and UNVERIFIED with one
  (`APPROVAL_UNAUTHENTICATED`, "approval provenance not authenticated"). It is never PASS.
- Unbound receipts (no or empty `policy_hash`), malformed receipts (previously skipped
  silently), and a lock without a sha256 `policy_sha256` (previously disabled the drift and
  stale checks) now fail.
- With `--base`, the policy and lock are read from the base commit, so a PR cannot widen its
  own scope or bring its own policy. A PR that changes `frontier-scout.policy.json` or
  `policy.lock.json` is a protected change (`POLICY_CHANGED_IN_PR`). A schema-invalid policy
  fails (`POLICY_MALFORMED`) instead of silently falling back to the conservative default.
- Diff collection uses `git diff --name-status -z -M`: both ends of a rename, deletions,
  mode-only and binary changes, and NUL-delimited names with spaces, tabs, quotes, newlines or
  non-ASCII characters. Before, `--name-only` reported only the rename destination and quoted
  unusual names, so they never matched a glob. An option-shaped `--base` such as
  `--output=…` is rejected before git sees it (`DIFF_BASE_INVALID`). Before, it reached
  `git diff` as an option and the run passed. Annotation properties and messages are escaped,
  so a file name cannot start a new workflow-command line.
- Receipt files changed by the PR are flagged (`RECEIPT_IN_PR`). Static `agent check`
  receipts are ignored with a warning (`RECEIPT_NOT_ACTION`).
- A receipt whose `decision` or `verdict` is an array or object is `RECEIPT_MALFORMED` in both
  modes, never a crash.
- Finding paths in the evidence JSON and in annotation `file=` properties go through the same
  scrubber as messages: token-shaped file names are redacted, and an undecodable (non-UTF-8)
  file-name byte is emitted as a `\xNN` marker, so JSON and stdout emission cannot fail on a
  file name. Matching still uses the raw name.

**Security** — the Action's execution path (present in v2.1.0 and earlier)
- `action.yml` ran Python from the candidate checkout's working directory (`python -m pip`,
  and `python3 -` for the output and attestation helpers), so a PR-root `pip.py` could replace
  the installation and a `json.py` could rewrite the verdict, exit code and evidence. Every
  Python call is now `python -I` (isolated: no current or script directory on `sys.path`, no
  user site, `PYTHON*` variables ignored), every run step uses
  `working-directory: ${{ runner.temp }}`, the verifier runs as `python -I -m frontier_scout`
  with the repository passed as an absolute `--repo`, and a stale evidence file is removed
  before the verifier runs. A relative `repo` or `evidence-path` input is resolved against
  `$GITHUB_WORKSPACE`, and a relative `receipts` glob against the repository.
  `tests/test_action_isolation.py` runs the Action's steps against a candidate repository full
  of marker-writing shadow modules and asserts none of them is imported.

**Changed** (behaviour)
- `verify-pr` without `--base` is UNVERIFIED (`DIFF_BASE_MISSING`, exit 1 when enforcing).
  Before, it reported PASS on an empty diff. The CI release preflight now runs it with
  `--advisory`.
- Advisory runs keep the real verdict: the summary reads
  `<VERDICT> (advisory: reported, not enforced)` instead of `PASS`, and the exit code is
  still 0. `VerifyResult` gains `verdict`, `scope`, `approval_provenance`, `policy_source`,
  `receipts_in_pr`, `reason_codes` and `findings`. Every finding carries a reason code
  (`verify.REASON_CODES`). The Action's `verdict` output and step summary use the verifier's
  verdict and show scope and approval provenance separately.
- Receipts committed under `frontier-scout-receipts/` are PR content. They must be inside
  `allowed_file_globs`, or be passed from outside the PR with `--receipts`.
- The compiled verify workflow pins `frontier-scout==<compiling version>` (2.2.0 for a
  workflow compiled by this release) instead of installing the latest release.
- `verify-pr` runs the read-only git calls `rev-parse`, `ls-tree` and `cat-file` in addition
  to `diff`.

**Added**
- **Opt-in decision model inside the hook.** A policy may carry a `decision_model` section
  (`DecisionModelSpec`: provider `typesafe`, pinned `model`, `base_url`, `key_env`,
  `timeout_seconds`, `relax_ask_to_allow_at`, `deny_at`, `ask_at`, `scope`). When present,
  the PreToolUse hook asks the decision endpoint four literal questions about a Bash call
  after the static decision and may only tighten an `allow` to `ask` (possibly risky), an
  `allow`/`ask` to `deny` (confident risk) or relax an `ask` to `allow` (confident read-only
  or build/test, not risky). A static `deny`
  is never relaxed; no key, a timeout, a malformed or wrong-model answer or low confidence
  leaves the static decision in force. Receipts record the model, request id, latency, the
  parsed answers and `applied` (`tightened` | `tightened-to-ask` | `relaxed` | `abstained` |
  `unavailable`),
  never the key. Unset, the section is omitted from saved policies and from the policy hash,
  so existing policies and locks are unchanged. `agent policy explain` prints it; `doctor`
  reports whether the key is present. The hook runtime stays stdlib-only.

**Changed**
- The repository's own dogfood policy opts into the decision model with the shipped
  defaults (`jev-1.13.0`, relax at 0.95, deny at 0.9, ask at 0.5, Bash only), so sessions
  here exercise the hook's model path whenever `TYPESAFE_API_KEY` is set and run statically
  otherwise. `policy.lock.json` is recompiled; the compiled hooks and settings are unchanged.

**Fixed**
- Receipts written by the compiled hooks now record `files_considered` as repo-relative
  POSIX paths. Claude Code sends absolute `file_path` values, while `verify-pr` matches
  receipts against `git diff --name-only`, which is repo-relative, so a receipt written by
  the real hook could never cover a changed protected path and every such PR failed closed.
  `verify-pr` also normalises absolute entries in receipts written by earlier hooks. A new
  end-to-end test runs the real hook with an absolute path against a real git diff.

**CI and release**
- `release.yml` creates the GitHub Release only after the PyPI publish job succeeds.
- A CI job (`action-source-install`) runs the Action's default install branch, which builds
  the Action's own source, on a GitHub-hosted runner, with shadow modules in the workspace and
  the candidate checkout.

**Documentation**
- README leads with the scope question, the release status (v2.1.0 and earlier have known
  verification defects), two published regression outcomes and the advisory dogfood workflow.
  The banner PNGs are replaced by generated SVG figures (`docs/assets/src/make_figures.py`,
  stdlib only): a hero with the three demo-walkthrough verdicts and a scope-verification
  diagram. `tests/test_figures.py` fails if a committed figure or its cited source drifts.

## 2.1.0 - 2026-06-10

### The GitHub Action: verify agent PRs in CI, with signed evidence

`verify-pr` is now consumable as a **composite GitHub Action** (`action.yml` at the repo
root) — the new primary entry point:

**Added**
- **`uses: ajaysurya1221/frontier-scout@v2.1.0`** — fail-closed PR scope verification as a
  marketplace-ready Action: GitHub annotations, a step summary, a machine-readable evidence
  JSON, and outputs (`ok`, `verdict` incl. `unverified`, `summary`, counts, `evidence-path`).
  Fail-closed base resolution (a missing base is never an empty diff); inputs reach scripts
  only via env (injection guard); every `uses:` step is SHA-pinned (Node 24-ready);
  `advisory` defaults `"false"`. Empty `version` input installs the action's own pinned-ref
  source; `version: X.Y.Z` opts into PyPI.
- **Optional signed evidence**: `attest: "true"` signs the evidence JSON via GitHub artifact
  attestations (`actions/attest`, custom predicate
  `https://github.com/ajaysurya1221/frontier-scout/predicate/verify-pr/v1` carrying
  `{verifier, mode, verdict}`); verify with `gh attestation verify`. If attestation is
  requested and cannot be produced the Action fails — unsigned evidence is never presented
  as attested. `.github/workflows/attest-smoke.yml` (manual) proves the rail.
- **`agent verify-pr --json-out PATH`** — write the result JSON to a file while stdout
  (annotations + summary) and the exit code stay unchanged; composes with `--json`.
- **`VerifyResult.advisory`** — advisory runs are self-describing (advisory mode reports
  `ok=true` with violations downgraded to warnings, so exported/attested evidence must
  carry the mode).
- Dogfood: a `verify-action` job (`uses: ./`) runs the Action on every PR of this repo;
  property tests (`tests/test_action_yml.py`) lock SHA pinning, env-only input flow,
  secretlessness, and fail-closed markers.
- **`KILL_CRITERIA.md`** — pre-registered public demand gates for the 90-day validation
  window, with flip-to-quit / flip-to-double-down conditions.
- **`examples/demo-walkthrough.md`** — 90-second fail-closed scope-violation demo.

**Changed**
- README repositioned Action-first, with a "What's verified vs what's claimed" honesty
  table; banner uses an absolute URL so the PyPI page renders it. Package summary updated
  to lead with the verifier.
- `release.yml` tag trigger tightened to full semver (`v[0-9]+.[0-9]+.[0-9]+`) so the
  floating `v2` Action tag can't trigger a release run.

**Removed**
- Stale pre-pivot artifacts: `Dockerfile` (invoked a removed verb), `.dockerignore`,
  `docker-compose.yml`, `infra/otel-collector.yaml`, `.env.example`, and two packs-era
  issue templates.

## 2.0.1 - 2026-06-09

Metadata-only release. Updates the package summary (PyPI `Summary`) from "policy compiler +
PR receipt verifier" to **"policy compiler + PR scope verifier"** — the 2.0.0 summary, sourced
from `pyproject.toml`, still carried the old tagline and that field is baked into the immutable
2.0.0 artifacts. **No product behavior changes** (hooks, verifier, compiler, and CLI are
unchanged); the dogfood `policy.lock.json` is re-stamped only to record the new version.

## 2.0.0 - 2026-06-09

### Pivot: policy compiler + PR scope verifier (breaking)

Frontier Scout is now a **policy compiler + PR scope verifier** for AI coding agents
(Claude Code first). It compiles a typed repo policy into the agent's **native** controls
and verifies in CI that a PR stayed within approved scope. Frontier Scout **emits** config
and **verifies** evidence — Claude Code and GitHub Actions do the enforcing. Keyless and
offline; the only runtime dependency is `pydantic`.

**Added**
- `frontier-scout agent compile [--target claude] [--repo .] [--out .]` — compile
  `frontier-scout.policy.json` into `.claude/settings.json` (permissions), `.claude/hooks/`
  (`pre_tool_use.py` / `post_tool_use.py` / a self-contained stdlib `_fs_guard.py`),
  `policy.lock.json` (sha256 binding receipts to the policy), a managed MCP allow/deny
  fragment, and a `.github/workflows/frontier-scout-verify.yml` workflow.
- `frontier-scout agent verify-pr [--base <ref>] [--receipts <glob>] [--advisory]` — a
  **fail-closed** PR check: read-only `git diff` vs. receipts + lock; flags protected-path
  changes without a receipt, policy drift since compile, stale receipt hashes, and denied
  actions that still changed files. Emits GitHub annotations. Output is **control evidence,
  not a guarantee**.
- Action receipts: the native hook writes redacted `agent-action` receipts (tool, decision,
  `policy_hash`, realized outcome) to `.frontier-scout/receipts/`.
- `examples/sample-repo/` demo.
- **The repo dogfoods its own policy:** `frontier-scout.policy.json` + `policy.lock.json` +
  `.claude/settings.json` + `.claude/hooks/` are committed, so Claude Code sessions here run
  under the compiled controls; the CI verify workflow runs `--advisory` (installs from source)
  while onboarding. Covered by `tests/test_dogfood_policy.py`.

**Removed (off-strategy for the compiler+verifier wedge)**
- The adoption radar (`scout`/`evaluate`/`dossier`/`lab`/`trial`/`guard`/`report`), the
  sanctioned-MCP-packs product (`packs`/`pack_flow`/`proof`), Mission Control / the setup
  wizard (`tui3`/`wizard`), the `platform/` runtime substrate, the LLM provider abstraction
  (`providers/`) and `scripts/` LLM tooling, the SQLite store, scheduling/cron, telemetry,
  dependency scanning, and `implement`. The CLI is now `agent` (+ `doctor`).
- Heavy dependencies (`anthropic`, `transformers`, `huggingface_hub`, `feedparser`,
  `requests`, `beautifulsoup4`, `textual`, `tree-sitter-language-pack`, `croniter`).

**Changed**
- `agent export claude` now points to `agent compile` for enforceable native config; the
  advisory markdown snippet still ships (see also `agent export agents-md|pr-checklist`).
- `doctor` is a minimal, offline agent-readiness check (policy/lock/settings/hooks/drift).
- mypy `--strict` now gates `agent_firewall` + `exporters` (was `platform/`).
- Docs pruned to the product: removed stale `docs/` (architecture/evals/governance/
  release-metadata/deployment/reference-stack/security-model + ADRs 0002–0008); rewrote root
  `SECURITY.md` and `CONTRIBUTING.md`.
- The hook's Bash matching is now **structural** (shlex-tokenized command units), not raw
  substring: a blocked token inside a quoted message/argument (e.g. `git commit -m
  "…rm -rf…"`, `echo "rm -rf"`, `python -c "print('rm -rf')"`) no longer false-denies.
  Wrappers (`sudo`, `env VAR=val`, `bash -c`/`sh -c`) are resolved, pipe patterns
  (`curl | sh`) match across segments, and unparseable commands fail closed to `ask`.
  Receipt hashing still covers the full raw command.
- Audit closure: a dogfood compile-golden test (`tests/test_dogfood_compile_golden.py`)
  regenerates the repo's own Claude compile outputs into a temp dir and proves the
  committed `.claude/` artifacts match (so `_fs_guard.py` can't drift from `hook_runtime.py`
  unnoticed, and the generated workflow keeps its least-privilege hardening). Added an
  Implementer-provenance section to the PR template + an optional privacy-env note in
  CONTRIBUTING, and clarified that Frontier Scout does not *rely on* (vs. claim Claude Code
  lacks) hook input-rewriting / mid-session settings reload.
- Bash blocked-pattern matching is now **command-position** aware. Plain command-danger
  patterns (`rm -rf`, `sudo`, `eval`, `dd if=`, …) match only at the executed-command
  position (anchored argv prefix, exact tokens — except `=`-suffixed tokens like `if=`),
  so a blocked token no longer false-denies a safe command's arguments or word prefixes
  (e.g. `pytest -k evaluate`, `grep eval`, `echo eval` are no longer denied, while
  `eval "$(…)"` still is). Pipeline segmentation is quote-aware over the raw command, so
  no-space pipes (`curl …|sh`) are caught; redirect/fork-bomb patterns keep exact-token
  matching. Found via the external-validation proxy run.
- **`verify-pr` fails closed when it cannot compute the PR diff** (review finding P0). `git_diff_names`
  now raises `GitDiffError` instead of returning `[]` on a failed/invalid `git diff` (e.g. an
  unfetched base ref), so an invalid base can no longer report `PASS: 0 changed files`.
  Enforcing mode emits a `::error::` and exits non-zero; advisory mode stays non-blocking but
  reports **UNVERIFIED** (never PASS) with a `::warning::` so the base/fetch problem is
  noticed. A *successful* empty diff is still a valid 0-file `PASS`. The generated workflow
  already uses `fetch-depth: 0` (now asserted by the golden test).

## Pre-2.0.0 development (merged after 1.8.1; never released under its own version)

Historical record. The agent commands described below (`agent scan`, `agent policy`,
`agent check`, `agent receipts`, `agent export`) first shipped in 2.0.0. The sanctioned-packs,
Mission Control (`tui3`) and `platform/` surfaces mentioned here were removed in 2.0.0 (see
2.0.0 "Removed").

### Repo cleanup — pruned parked surfaces and superseded strategy docs

Removed surfaces that were parked or superseded, to keep the repo focused on the sanctioned-packs
product and its engine:

- **Removed the parked Incident Change Scout vertical** (`frontier_scout/platform/incident_change_scout/`,
  the `incident` CLI command, its fixtures/evals, and the `FRONTIER_SCOUT_EXPERIMENTAL` gate). The shared
  `platform/*` primitives (authz, orchestration, context, retrieval, gateway, observability) stay; the
  platform test fixtures moved to `examples/platform_fixtures/` and `prompts/platform_fixtures/`.
- **Removed the legacy terminal UIs `tui/` (classic setup) and `tui2/` (Briefing).** Mission Control
  (`tui3`) is now the only UI; `--ui` accepts `mission` only. `setup --plain`/`--json` still emit
  non-interactive diagnostics (via the relocated `frontier_scout/setup_diagnostics.py`).
- **Removed superseded strategy/pivot/validation docs** (`docs/strategy/`, `docs/pivot/`,
  `docs/product-thesis.md`, `docs/research-synthesis.md`, `docs/validation-*.md`) and fixed all
  references.

### Agent adoption firewall + audit trail (research preview)

A new **static, advisory** `frontier-scout agent` command group that helps teams safely adopt AI coding
agents — sitting beside the sanctioned-packs engine and reusing its risk taxonomy:

- **`agent scan`** — enumerate repo agent-risk surfaces (agent/MCP configs, CI, deploy config, protected
  paths, and secret-likely files **by name only — contents never read**) plus detected test/lint/build
  checks. `--json` supported.
- **`agent policy init` / `policy explain`** — generate and read a conservative `frontier-scout.policy.json`
  (protects secrets/CI/deploy/migrations, blocks dangerous shell, deny-by-default MCP allowlist, gates risky
  capability surfaces).
- **`agent check "<task>"`** — evaluate a *proposed* agent task against the policy →
  `allow` / `needs_approval` / `block` with reasons. **Executes nothing** (exit 0 / 3 / 4). Writes a receipt.
- **`agent receipts list` / `receipts show <id>`** — local JSON audit receipts under
  `.frontier-scout/receipts/` (one static-assessment record per decision; task text redacted).
- **`agent export claude | agents-md | pr-checklist`** — emit an **advisory** policy snippet (a format, not a
  client; emitted, never enforced).
- **`doctor`** gains agent-policy presence/validity and receipts-writable checks.

Static and offline by design: no MCP server, agent task, or network call is ever run; exporters **emit** but
do not **enforce**; nothing claims compliance or complete protection. Reuses `mcp_audit` (capability
taxonomy), `safety_summary.RISKY_FLAGS`, `policy.PolicyFinding`, the profiler skip-set, and
`sanitize_sensitive_text`. 49 new tests (full suite 721/0), including an adversarial security review. See
[`docs/examples/agent-firewall/`](docs/examples/agent-firewall/).

### Pivot — sanctioned MCP-server packs for coding assistants

Repositioning from a broad "AI-adoption radar" into a focused product: **repo-ranked, sanctioned
MCP-server packs** with a **static safety map** and a **one-step export into Claude Code managed
config** (`allowedMcpServers` / `deniedMcpServers`). Driven by follow-up market research; see
[`DEPRECATIONS.md`](DEPRECATIONS.md). Phase 0: repositioned README/CLI copy, deprecation notices,
feasibility spikes (`docs/spike-mcp-probe.md`, `docs/spike-claude-config.md`). No behavior removed;
the radar/scan/TUI remain as the ranking engine behind the product.

## 1.8.1 - 2026-06-04

### Cell-precise Mission Control + scout reliability fixes

- **Mission Control v6 rendered cell-precise.** The Adoption Matrix is rebuilt as a width-parameterized **59-cell box-drawing grid** (built per glyph-mode), the scan state as a spinner + fixed-width radar sweep + a 5-stage checklist, and gauges/meters/sweeps as pure `fn(width) -> str` functions — fixing the cell drift from multi-cell ASCII glyphs (`(o)` = 3 cells, `->` = 2) being measured with `len()`. A golden-frame + `pytest-textual-snapshot` convergence harness locks the widths. Every surface degrades identically across color/mono, unicode/ascii, and light.
- **Scout no longer fails with "Invalid MCP configuration."** The claude-CLI backend passed `--mcp-config "{}"`, which claude CLI 2.x rejects (it requires an `mcpServers` key). Now passes `{"mcpServers": {}}` — still hermetic (no MCP autoload).
- **Broken-but-installed CLIs are detected.** Provider availability now probes `<cli> --version` (cached) instead of trusting `PATH` alone, so a broken CLI install (e.g. a crashing `codex`) is reported unavailable and skipped — with a clearer "pinned but unavailable" message — rather than failing a scan cryptically mid-run.

## 1.8.0 - 2026-06-04

### Mission Control v6 ("Observatory")

- **Mission Control v6 ("Observatory").** The TUI's scanning and selection states gain terminal-native motion and sharper signals. A **portable scan spinner + radar sweep** replaces the v5 CSS-rotated marker — a frame-cycling spinner with a bright pip travelling an unlit track, timer-driven and paused when motion is off (`FRONTIER_SCOUT_REDUCED_MOTION`). The **Adoption Matrix** gains a crosshair (the selected verdict's fit-row and risk-column axis labels light up) and a **lock frame** around the selected cell. The **failed-scout** state reads as a signal-lost ladder — a clear mark, an unlit pip run, and keyed recovery (`r` retry · `P` switch engine · `--demo`). New spark-ramp and corner glyphs round out the kit. Everything degrades across color↔mono, unicode↔ascii, light, and all five breakpoints; no new dependencies.
- **README** refreshed — clearer hero, compact nav, a crisp SVG screenshot, and a calmer plain-header structure (grounded in top-repo conventions).

## 1.7.0 - 2026-06-03

### Mission Control v5 (TUI redesign) + architecture profile

- **Mission Control v5 (TUI redesign).** The Scout home gains an **Adoption Matrix** — a fit×risk cell grid of clickable, list-linked verdicts (Tier Ledger fallback on narrow). Every meter is rebuilt as a **segmented gauge** (discrete pips, so it reads as N-of-M at every fill — never a featureless block) driving fit/risk, the permission map, dependency evidence, and pack counts. The local **architecture profile** is now surfaced in Settings (archetype dial · AI-tooling buckets · dependency-evidence gauges · top imports — derived metadata only, never source). Provider selection reads as a **cost-aware engine selector**: a two-line switcher (cost + detection reason + the exact fix for unavailable engines), doubling as the first-run picker, plus a tightened header badge. Color↔mono and unicode↔ascii throughout; nothing spends or scans on the render path.
- Richer local architecture profile — the scout/judge prompt now receives AI-tooling categories, resolved dependency versions, top imports, and a project archetype (previously only languages + frameworks reached the prompt, due to a producer/consumer schema drift in stack_from_profile ↔ render_stack_profile). Deterministic, local, no source content sent.

### Provider selection, two-tier CLI, gateway interop

- **Single provider-selection ladder** (flag › saved preference › auto › ask-once) —
  one source of truth shared by the TUI and headless CLI; no more divergent
  resolution paths.
- **CLI scout timeout fix** — `claude`/`codex` subprocesses are now hermetic
  (no MCP autoload, structured JSON output, model + reasoning level per tier);
  retry-once on timeout. OAuth flow preserved (not `--bare`).
- **Restored two-tier scout/judge model split** — fast tier for the scout pass,
  deep tier with extended reasoning for the judge pass; configured via
  `provider.model(FAST|DEEP)` on CLI backends.
- **`openai-compatible` provider** (`OPENAI_BASE_URL`) for gateway and self-hosted
  interop (LiteLLM, Bifrost, vLLM, Ollama, OpenLLM). No new runtime dependency.
- **TUI improvements** — provider indicator with reason badge in the header;
  provider switcher overlay (`P` key + clickable Settings rows); first-run
  ask-once picker; no-provider demo nudge; actionable scout-failure recovery
  message with switch/retry/`--demo` options.

## 1.6.1 - 2026-06-02

### Fixed (post-release audit)

- **Permission map flags the real dangerous capabilities.** It now mirrors the
  backend's `DANGEROUS_KEYS` (`write/network/browser/shell/credential/unknown`)
  and real statuses (`likely/possible/unlikely/unknown`); it previously used the
  prototype's `shell/secrets/network` keys, so `credential`/`write` likely-dangerous
  surfaces rendered muted instead of red.
- **`ai-devtools` & `mcp` scope chips filter correctly.** Each verdict's `pack` is
  now derived (MCP servers → `mcp`, other tools → `ai-devtools`); the two chips were
  previously always empty.
- **Repo-switch race.** A scout result from a previous repo no longer clears the
  in-flight scout guard or overwrites the new repo's state.
- **Palette tool commands** (Build dossier / Implement / Evaluate / Lab) switch to
  the Scout tab first instead of silently no-opping when run from another tab.
- **Unicode→ASCII fallback now reaches overlays.** Help, Notifications, the command
  palette and the repo switcher fold glyphs to ASCII (via a central `_paint` step)
  in ASCII mode instead of leaking raw unicode; stray `·`/`…` literals fold too.

## 1.6.0 - 2026-06-02

### Mission Control v2 — full mouse parity, Permission map, repo switcher

The tui3 dashboard now matches the v2 design prototype, with every interaction
reachable by both keyboard and mouse. `frontier_scout/tui3/` only — no backend
or CLI changes.

- **Full mouse↔keyboard parity.** Every key now has a click that reaches the
  identical action: tabs (rail + tabstrip), verdict rows (click selects,
  double-click opens the dossier), scope chips, the scout affordance, the
  Deps/Guard/Settings scan buttons, schedule rows + run/toggle/edit/remove
  chips, gate confirm/cancel, and command-palette rows. One action, two triggers.
- **`r` scans on Deps, Guard and Settings** from both the `r` key and a visible
  scan button (with an `r scan` / `r re-run` compass hint), through the same worker.
- **Permission map** on the Scout detail — capability surfaces
  (filesystem / network / shell / secrets) with certain/likely/possible/unlikely
  tones, projected from the real scan permission manifest (shown only when present;
  dependency upgrades carry none, matching the design).
- **Repo switcher** (`w`, the command palette, or a click) — a `j/k`+⏎ list that
  re-inits and re-scouts the chosen repo; an honest preview of the upcoming
  multi-repo workspace (never a label-only change).
- **Hardening** — robust first-paint sizing (never flashes the "terminal too
  small" floor), repaint-in-place lists (no DuplicateIds), and color/mono +
  unicode/ascii fallbacks across every new widget.

## 1.5.2 - 2026-06-01

### Fixed

- **Critical packaging fix** — the wheel and sdist now bundle the Textual
  stylesheets (`tui2/theme.tcss`, `tui3/theme.tcss`). v1.5.1 and earlier shipped
  without them, so any `pip install frontier-scout` crashed immediately on launch
  with `StylesheetError: unable to read CSS file '.../theme.tcss'`. Added
  `[tool.setuptools.package-data]` (and a `MANIFEST.in`) so non-`.py` package data
  is always packaged. No code or behavior changes.

## 1.5.1 - 2026-06-01

### Redesigned README + release-pipeline hardening

- **New README** — a dark "AI Adoption Radar" hero (animated
  `docs/assets/frontier-scout-radar.svg`, degrading to a clean static frame)
  over a scannable **Watch → Match → Decide** body, a concrete verdict card,
  and three-promises / safety tables. All GitHub-sanitizer-safe Markdown, with
  every claim re-verified against the code (Scout-row keystrokes, discovery
  sources, demo outputs).
- **Dependencies** — widened `croniter` to `>=2.0,<7`.
- **Release workflow** — the GitHub Release is built as a draft with assets
  then published (safe under immutable releases); a `v*` tag triggers the
  gated PyPI publish; the publish step is idempotent (`skip-existing`).

## 1.5.0 - 2026-06-01

### Mission Control — a dense, fully-operable TUI (new default)

Bare `frontier-scout` now opens **Mission Control**: a tabbed command center
that puts the whole adoption workflow in one keyboard-driven screen —
**Scout · Schedule · Receipts · Guard · Packs · Deps · Reports · Settings**.

- **Every capability is operable from inside the TUI.** Run an on-demand
  scout; render and open a shareable report; refresh Scout Packs; create,
  edit, run, enable/disable and remove schedules; run the Adoption Firewall
  guard; scan dependencies; build dossiers; clear notifications; and reach
  every command through a searchable command palette. You never drop to the
  shell for anything the project supports.
- **Nothing spends or hits the network silently.** The one money path (a
  *live* scheduled scan) and the one network path (pack discovery against the
  MCP registry) are each behind an explicit confirmation; everything else is a
  local, offline, free operation, and `--demo` stays zero-spend by default.
- **Flawless at any terminal size.** Responsive from a cramped ~40-column or
  short panel up to 200+ columns — reflowing rail ↔ tab-strip and
  master/detail ↔ stacked as space shrinks, redrawing cleanly on live resize,
  and dropping to a single "resize to continue" line below the minimum.
  Unicode/ASCII glyphs and colour/mono are both first-class fallbacks.
- **Honest by construction.** The Settings security posture states only
  invariants the code actually enforces — repo source is never sent to an LLM
  (only filenames and AST import names leave your machine), fetched release
  text is treated as untrusted data, and lab subprocesses run in a scrubbed
  environment. Policy and the repo profile are shown read-only and edited via
  the CLI.

### The Briefing and classic TUIs remain available

The calm, wizard-style **Briefing** — one finding at a time, an always-present
one-line *compass*, and a monospace **radar** — is a flag away via
`--ui briefing` (or `FRONTIER_SCOUT_UI=briefing`); the previous setup TUI via
`--ui classic`. Like Mission Control, both are built on a single immutable
`AppState` with worker → message async, so every flow ends in a result or
error screen — never a frozen "loading forever", and errors are a screen, not
a crash.

## 1.4.0 - 2026-05-29

### Universal provider + honest, grounded fit

This release makes Frontier Scout work with **whatever one LLM you already
have**, proves its core "custom-fit without missing a pin" promise against
live feeds with an AI-judge reinforcement loop, and tells the truth about
cost across providers.

#### Stream 1 — Universal LLM provider abstraction (4 backends)

- New `frontier_scout/providers/` package: a single `LLMProvider` interface
  with backends for **Anthropic** (`ANTHROPIC_API_KEY`), **OpenAI**
  (`OPENAI_API_KEY`), **Claude Code CLI**, and **Codex CLI**.
  `resolve_provider()` auto-detects the first available in priority order;
  one LLM is enough. CLI backends have **zero marginal cost**.
- Tier-based model selection (`FAST` for score/verdict, `DEEP` for the judge)
  so each backend uses its cheap model for bulk passes and its strong model
  for judging.
- New top-level `--provider anthropic|openai|claude-cli|codex-cli` flag
  (and `FRONTIER_SCOUT_PROVIDER` env) pins a backend in any argv position.

#### Stream 2 — AI-radar scope guardrail

- Two-layer defense against the real bug a user hit (FastAPI and other generic
  web frameworks leaking into the AI-tools feed): a tightened LLM rubric plus
  a deterministic `drop_non_ai_native` backstop. A framework merely appearing
  in your stack is no longer a reason to surface it — only a release adding a
  first-class AI/agent/LLM capability qualifies.

#### Stream 3 — RLAIF loop (Claude Opus as judge)

- New `scripts/rlaif.py`: a budget-capped (`RLAIF_USD_CAP`, default $60)
  reinforcement loop. Each cycle runs a live scout, has Opus audit every
  verdict for scope false-positives and fit-grounding, prints running spend,
  and hard-stops at the cap. Keys load from `.env.local` by presence only.
- The judge decision schema gains a `new_fit` override so fit over-claims can
  be corrected without retiering; the verdict generator learns that
  name-adjacency is not adoption (`pydantic` ≠ `pydantic-ai`) and must disclose
  non-detection explicitly. **Result: 0 scope false-positives across 10 live
  cycles; audit rating "excellent".**

#### Stream 4 — Implement & Test

- Approve a compatible tool/version and Frontier Scout applies the change in
  an isolated copy of your repo, runs your tests, and shows you the diff and
  the test result before you commit anything.

#### Stream 5 — `--demo` out of the TUI

- The offline demo is now a plain `frontier-scout --demo` (alias of the `demo`
  subcommand), removed from the TUI action list as unnecessary bloat. The TUI
  stays focused on scouting, lab, evaluate, and dossier.

#### Stream 6 — Honest cost docs + single-LLM UX

- README cost table replaced with **measured** per-provider numbers (Anthropic
  ~$0.34/scan, OpenAI ~$0.05/scan, CLI backends $0 marginal) and a
  "bring your own LLM — one is enough" guide.

## 1.3.0 - 2026-05-28

### Mission Control redesign — the "I can actually use this" release

v1.2.1 shipped with real bugs nobody had tested for: bindings like
`L / e / D` had no buttons, the Scout worker auto-fired on mount so
the detail panel sat on `Scouting your repo…` indefinitely, and
domain jargon (`ADOPT / TRIAL / ASSESS / HOLD / verdict / concern /
dossier`) assumed prior knowledge. v1.3.0 ships the redesign in six
work streams (A–F).

#### Streams (A) ProgressReporter + (F) `--progress` CLI

- New `frontier_scout/progress.py` — `ProgressReporter` protocol
  (`stage / advance / log`) plus `NullReporter`, `RecordingReporter`,
  `StderrReporter`. Backends accept an optional `reporter=` kwarg;
  default `None` is a true no-op so every existing CLI caller is
  unaffected.
- `scout.run_scan`, `dependencies.run_dependency_scan`, `guard.run_guard`,
  `evaluate.evaluate_url`, `dossier.build_dossier` all emit 2–4 stage
  events. Lab progress lands in v1.3.x.
- CLI `frontier-scout scan --progress` streams `● Detecting stack
  [1/4]` style lines to stderr without breaking the JSON / plain
  payload on stdout. Pipeline-safe (newline-delimited on non-TTY,
  `\r`-rewritten on TTY).

#### Stream (B) Shell, subtitles, glossary

- New `frontier_scout/tui/glossary.py` — `TERMS` dict (every concern
  slug from v1.2.1 Stream K, plus verdict tiers, workflows, modes)
  and `TAB_SUBTITLES` (one plain-English line per tab).
- New `GlossaryScreen` modal bound to `?`. Old `?` → Help moves to
  `H`. Newcomers' first reaction (hit `?`) gets vocabulary, which is
  what they actually need first.
- New `frontier_scout/tui/progress_view.py` — `StatusStrip`
  (Static-based one-row spinner + stage trail + counter,
  Braille-spinner at 6 Hz), `ProgressStrip` (auto-hidden Textual
  `ProgressBar`), `TuiProgressReporter` (concrete `ProgressReporter`
  that fans events to both via `call_from_thread`).
- Shell layout gains a per-tab subtitle row and the sticky
  status/progress strips. Subtitle refreshes on tab change.

#### Stream (C) Scout view affordances

- New **▶ Scout now (s)** button (variant=success). Worker no longer
  auto-fires on mount; users always know they triggered the scout
  and there's no stuck "Scouting your repo…" screen.
- Lab / Evaluate / Dossier exposed as visible buttons in the action
  bar. Bindings (`L / e / D`) still work for power users.
- DataTable gains a **Concerns** column: `● count` chip coloured by
  highest-severity concern (red / amber / blue) so concerns are
  visible at a glance, not buried in the detail panel.
- Scope toggles (AI / Dependencies) persist without auto-rerunning
  — avoids surprise scouts on every click. Next ▶ Scout now uses
  the toggled state.
- Worker now wires the v1.3.0 `TuiProgressReporter` so the status
  strip shows live stage events as the three backends run
  sequentially.

#### Stream (D) Settings affordances

- Every panel ships with a one-line muted subtitle explaining what
  the panel is for, directly under the title.

#### Stream (E) Layout

- v1.2.1 Stream L's adaptive `.compact` CSS class continues to ship.
  The full responsive grid (narrow / standard / wide breakpoints) is
  parked for v1.3.x.

#### Demo UX bits from PR #13

The Demo UX entries from PR #13 (was originally targeted at v1.2.2)
land here too: localhost HTTP server, `--no-serve`, briefing
artifact links, path allowlist, race-free server tests.

### Verification

- 287/287 tests; ruff clean on touched files.
- Live `--progress` CLI smoke confirms stderr stream + intact JSON
  on stdout.
- Manual TUI smoke at 80×24, 100×30, 160×50: ▶ Scout now button
  visible, no auto-fire, ? opens glossary, stage events flow.

## 1.2.1 - 2026-05-28

### Late-cycle hardening (Streams H–N)

After the live smoke against a real API key surfaced gaps that the
unit tests couldn't catch (stubbed subprocesses don't drive a real
TUI), the v1.2.1 PR landed seven additional streams before publish:

- **H. Policy.require_trial_for_dangerous_capabilities now fires.**
  The review surfaced this; live smoke confirmed it. Setting the
  flag to `false` (internal toolchain where every tool *is* network-
  capable by design) now actually suppresses the `capability.*`
  findings instead of silently being ignored. Unknown-capability and
  lab-failure paths stay unconditional — those are correctness, not
  preference.
- **I. Setup persistence is honored.** `~/.frontier-scout/config.toml`
  was being written by the wizard but nobody consulted it. Now bare
  `frontier-scout` from an onboarded user skips the wizard and goes
  straight to Mission Control; `frontier-scout setup` from an
  onboarded user prompts to confirm; `--force` re-runs unconditionally;
  `frontier-scout --setup` is a top-level alias. The TUI exits with
  code 42 to signal "re-launch wizard", which `cli.main` honors via a
  bounded loop.
- **J. Repo picker offers universal scout + Quit.** When
  `frontier-scout` opens outside a repo, the picker now adds two
  explicit escape hatches: 🌐 "Universal scout (no repo)" surfaces the
  full seeded verdict set with the brand bar flagged "not tailored"
  (and skips the SQLite persist), and "Quit" closes cleanly instead
  of opening a half-mounted TUI.
- **K. Verdict concern taxonomy.** Every verdict now carries a
  `concerns: list[dict]` field populated by deterministic rules:
  `weak_fit`, `token_burn`, `abandoned`, `security_surface`,
  `vendor_lock_in`, `marketing_only`, `unproven`. The Scout-tab
  detail panel renders them as severity-coloured chips so the user
  always sees *why* we'd push back on adoption. The verdict schema
  in `scripts/tools.py:VERDICT_TOOL` gained four optional fields
  (`cost_per_call_usd`, `last_release_age_days`, `release_url`,
  `lock_in_risk`); the live scout prompt emits them when known and
  the rules treat missing fields as "unknown". The judge tool gained
  a `concern_audits` array so it can flag a missing concern as a
  quality issue.
- **L. Scout tab flawless at 80×24.** The CSS gained a `.compact`
  class that `SetupApp.on_resize` applies whenever the viewport
  drops below 100×28; the DataTable shrinks from 14 rows to 8 and
  the detail panel caps at 14 lines. The brand bar drops the
  tagline and shortens the repo chip to its basename when narrow.
  The 80×24 warning banner only fires below the POSIX minimum (was
  100×28).
- **M. Lab / Evaluate / Dossier from Scout.** Every CLI capability the
  user previously had to drop to a shell for is now a one-key action
  on the highlighted row: `L` runs a dry-run lab (classify only); a
  second `L` within 3s upgrades to a live hermetic install (mirrors
  the live-scout double-press pattern); `e` runs the Adoption
  Firewall evaluation and writes the verdict to the log; `D` builds
  a dossier and saves it under `~/.frontier-scout/dossiers/`. The
  HelpScreen body was updated to document these.
- **N. Settings → Open setup wizard button.** Wired to
  `app.exit(return_code=42)` so the in-TUI reconfigure path the user
  expects after I lands works end-to-end.

The review-fix release. v1.2.0 was tagged on GitHub but never
published to PyPI; a read-only review (with file:line
citations) caught eight issues, one of which
contradicted an explicit security claim and three of which silently
broke advertised flows. v1.2.1 ships the fixes and is the **first PyPI
release in the v1.2 line** — v1.2.0 stays as the GitHub-only marker.

### Security fixes

- **Lab hermeticity (review #1 · Critical).** Package install
  subprocesses (`pip install`, HuggingFace `snapshot_download`, Node)
  no longer inherit the parent process environment. `HOME` points to a
  temp dir; `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GH_TOKEN`,
  `AWS_*`, and `HF_TOKEN` are stripped before the install runs.
  `PIP_CONFIG_FILE`, `npm_config_userconfig`, and `HF_HOME` are
  neutralised so user dotfiles can't influence the trial. `cwd` for
  install subprocesses is now the temp dir, not the real repo. New
  `tests/test_lab_isolation.py` proves a leak-canary key never reaches
  the install env.

### Correctness fixes

- **Policy actually loads (review #2 · High).** `~/.frontier-scout/
  policy.toml` and `<repo>/.frontier-scout/policy.toml` were inert —
  every `evaluate_policy(...)` call site passed no `policy=` arg, so
  `DEFAULT_POLICY` was always used. `evaluate`, `build_dossier`,
  `run_trial`, and the TUI evaluate action now load the effective
  policy (repo → home → default). `run_guard` honours `strict` (was
  silently ignored) and accepts a `repo` arg for forward compatibility
  with v1.3's per-repo ledger schema.

- **SQLite cascade is real (review #4 · Medium-but-load-bearing).**
  `ON DELETE CASCADE` was declared on the verdicts table but no
  `PRAGMA foreign_keys = ON` was ever issued, so the cascade was a
  lie. `clear_scans_for_repo` and `clear_all_scans` leaked orphan
  verdicts. New `_connect()` helper enables the pragma on every
  connection (~30 call sites swapped). Both clear functions also do
  an explicit `DELETE FROM verdicts WHERE scan_id IN (...)` before
  deleting scans — belt and braces.

- **Reports scope to the right repo (review #5 · Medium).**
  `latest_scan()` returned the globally-newest scan with no repo
  filter; the CLI `report` and TUI `action_open_report` happily
  rendered repo B's data while you sat in repo A. Now
  `latest_scan(repo=...)` filters by resolved path; "no scout yet for
  this repo" is a loud message, not a silent demo render.

- **Dep trial receipts stop lying (review #6 · Medium).** Non-dry-run
  trials reported `status = "completed"`, `exit_code = 0` even though
  no test subprocess ever ran. Now: `dry_run=True` → `"prepared"`;
  resolvable test command → executes in the temp dir under the same
  hermetic env as the lab and reports `"passed"`/`"failed"`; no
  resolvable command → `"prepared"` with a summary saying so.

### Operational fixes

- **Scheduled scouts no longer drain API quota (review #3 · High).**
  `Schedule.live` defaults to `False`; the wizard's automation step
  asks "Run live (uses your API key) or dry-run (free, local)?" and
  persists the choice. `install_cron_runner` materialises
  `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GITHUB_TOKEN`/`GH_TOKEN`,
  and `FRONTIER_SCOUT_HOME` as `export` lines and re-passes them
  through `/usr/bin/env -i`, so scheduled live scouts can actually
  reach Anthropic/OpenAI. Documented inline in the runner that this
  materialises credentials to disk; users who don't want that can
  leave schedules in dry-run mode (the default) and remove the
  exports.

### Docs

- README and wizard updated: tab keys are `1`–`2` (Scout, Settings),
  not `1`–`9`. Every other capability lives on the CLI.
- `CONTRIBUTING.md` documents the two-stage release path (tag push
  → GitHub Release with assets, then manual `workflow_dispatch` to
  publish to PyPI).
- `docs/blockers.md` archived to `docs/archive/`.
- `docker-compose.yml` Qdrant and OTel moved behind `profiles:
  ["demo"]`; not required for core `frontier-scout` use.

### Deferred to v1.2.2 / v1.3

- Lockfile-aware dependency intelligence (review #7).
- Model ID / price catalog audit (review #8 — needs API).
- Per-repo guard ledger schema migration.
- `doctor --deep`, sandbox capability ladder, trust-receipt command,
  policy explain command, container/network lab levels.

## 1.2.0 - 2026-05-28

The honest fix. v1.1 accreted too many features; in real use the
splash lied about "press any key", action buttons returned *"No
verdict highlighted"*, the detail panel froze on *"Scouting…"*, Deps
showed `—` for every reason, Incident crashed on missing paths, and
Reports only ever rendered the demo. v1.2 strips the TUI to two tabs,
fixes every defect, and surfaces the *why* behind every recommendation
so a college intern can drive it without help.

### What's gone from the TUI

The CLI keeps everything; only the TUI shape changes.

- **Splash deleted.** No more "press any key — auto-continue" lie. Cold
  launch drops from ~5s to <1s.
- **Welcome modal deleted.** First-run friction removed.
- **Incident tab deleted** (demo, not a user workflow). CLI:
  `frontier-scout incident demo`.
- **Packs tab deleted** (internal concept). CLI: `frontier-scout packs
  list/show/refresh`.
- **Trials tab deleted** (folded into Scout's per-row action). CLI:
  `frontier-scout trial …`.
- **Receipts tab deleted** (read via CLI / SQLite). CLI: see
  `frontier-scout dossier`.
- **Reports tab deleted** (one clickable link in the brand bar opens
  the auto-generated report). CLI: `frontier-scout report`.
- **Guard tab deleted** (folded into Scout as a banner when findings
  need attention). CLI: `frontier-scout guard`.
- **Deps tab deleted** (folded into Scout — dependency upgrades appear
  in the same verdict list as AI tools). CLI: `frontier-scout deps
  scan`.
- **"Evaluate URL" button + Input deleted** — every verdict already
  carries `source_url`, so asking the user to paste was friction for
  nothing. CLI: `frontier-scout evaluate <url>` for ad-hoc URLs.

### Defects closed

- **"No verdict highlighted" on every action.** The DataTable cursor
  now auto-positions to row 0 the moment verdicts load, and buttons
  fall back to row 0 if no cursor is set.
- **Detail panel stuck on "Scouting…".** The first verdict's full
  reasoning renders automatically when the scout completes.
- **Strike-throughs in the verdict list.** Dismissed verdicts are
  filtered out cleanly. `[c]` clears history + dismissals so the user
  always sees a fresh state.
- **Deps Why / Severity always "—".** The Deps renderer was reading
  fields that don't exist on `DependencyFinding`. Now it renders the
  real fields: classification, classifier_confidence, evidence quotes
  joined as the "why", verdict, repo_fit, advisory IDs, next safe step.
- **Incident `FileNotFoundError`.** The tab is gone. CLI runs from the
  source repo as before.
- **Reports only showed demo.** Auto-scout now uses `persist=True`,
  the brand bar's `📊 report` link renders a real HTML report for this
  repo. Press `r` from anywhere in the TUI to open it.
- **Settings handlers crashing the tab.** Every renderer and handler
  is wrapped in try/except; broken filesystems show
  `[rendering error: …]` inline instead of crashing.
- **5–6s cold launch.** Splash gone (saves 1.4s) and the import scan
  is deferred until the Scout tab's worker fires after mount. Cold
  launch now ~0.8s in plain mode.
- **Repo picker not firing on Desktop.** Splash gone → picker mounts
  reliably when `not looks_like_repo(repo)`.

### What the Scout tab does now

One unified list of findings drawn from two engines:

- AI-tool verdicts (ADOPT / TRIAL / ASSESS / HOLD) from `run_scan`.
- Dependency upgrade findings from `run_dependency_scan`.

Both render in the same `DataTable` with `category` column showing
their source (`mcp_server`, `dependency:security`, etc.). A top-of-tab
toggle `[× AI tools] [× Dependencies]` controls scope (persisted to
`setup_state.json`). A guard banner appears inline above the table
when any tool needs a sandbox receipt — with the *why* and a one-press
`Try locally` to write it.

The detail panel default-populates with the first verdict's full
reasoning: **What** · **Why we suggest this** · **Why it fits your
repo** (the personalised `fit_reasons`, finally surfaced) · **Risk
reasoning** · **Next safe step** · **Source URL**.

Three actions: `[Try locally]` (Enter), `[Open URL]`, `[Dismiss]`.

### Keymap

```
↑ ↓        choose a finding
Enter      Try locally (writes a dry-run receipt)
s          rescout
c          clear scout memory + dismissals for this repo
r          open scout HTML report
/          change repo path
?          help
1 / 2      Scout / Settings
q          quit
```

### Tests

172 passing (down from 179 because tests for deleted tabs were
removed). All new tests verify the fixed defects: auto-cursor on
load, detail panel populated, settings panels never crash, etc.

### CLI changes

None — every removed TUI surface still has its CLI command. New
runtime dep from v1.1 (`croniter`) stays.

## 1.1.0 - 2026-05-27

The head-turner release. `frontier-scout setup` becomes a global config
wizard; the TUI gets a repo-picker fallback, notifications, diff-view,
and clear-memory; tree-sitter coverage extends to Go / Rust / Ruby; and
a `doctor` command lets every install self-check.

- **Setup wizard** — `frontier-scout setup` (run from anywhere) walks
  through Welcome → LLM backend (auto-detected with copy-friendly setup
  commands; **keys never written to disk by us**) → Mode (Automation /
  Ad-hoc) → either schedule configuration with a one-line crontab the
  user adds once, or a how-to screen for ad-hoc users. Headless mode
  via `frontier-scout setup --automation --repo PATH --cron '@daily'`.
- **Automation + cron scheduling** — `~/.frontier-scout/schedules.json`
  describes recurring scouts; the wizard installs
  `~/.frontier-scout/cron-runner.sh` and surfaces the single crontab
  line. `frontier-scout cron run` is the headless executor invoked by
  the runner.
- **Notifications** — when a scheduled scout finds new ADOPT/TRIAL
  verdicts versus the prior scan for that repo, a JSON notification
  lands under `~/.frontier-scout/notifications/`. Optional system
  notification via `terminal-notifier` (macOS) or `notify-send`
  (Linux). Brand bar surfaces an `(N new)` chip; `Ctrl-N` opens a
  modal listing them. CLI sibling: `frontier-scout notifications [list|clear]`.
- **Repo picker fallback** — running `frontier-scout` outside a repo
  no longer scans an empty cwd. A modal opens listing `$PWD`,
  `$HOME`, and recent repos; pick one to begin.
- **Diff view (`d`)** — compare the current scout against the previous
  persisted scan for the same repo. Modal shows New / Changed /
  Retired verdicts with verdict + fit + risk shifts.
- **Clear scout memory** — Scout tab `[c]` and a Memory panel in
  Settings clear stored scan history for the current repo (or all
  repos). CLI sibling: `frontier-scout clear-history [--repo PATH | --all]`.
- **Tree-sitter Go / Rust / Ruby** — `ImportEvidence` gains `go_imports`,
  `rust_imports`, `ruby_imports`. Curated stdlib filters drop the
  noise. New `_GO_*_RULES`, `_RUST_*_RULES`, `_RUBY_*_RULES` rule
  tables in `profile.py` map common AI / agent / framework packages
  to the same fingerprint tags Python and JS already populate.
  `Cargo.lock`, `go.sum`, `Gemfile.lock` added to the manifest walker.
- **`frontier-scout doctor`** — self-diagnostics covering Python /
  Textual / tree-sitter / home dir / SQLite / schedules / cron-runner
  / optional CLIs / system notifier. JSON output via `--doctor --json`.
- **Settings tab gains Memory + Automation panels** — see schedules,
  the crontab line, and clear-memory buttons without leaving the TUI.
- **New CLI subcommands** — `open` (explicit TUI launcher), `cron run`
  (schedule executor), `doctor`, `clear-history`, `notifications`.
  `setup --wizard` forces the wizard even if other flags would route
  to the TUI; bare `setup` without flags lands on the wizard, while
  `setup --repo .` / `--plain` / `--json` keep their v1.0 behavior.
- **Hero SVG fixed** — radar bottom no longer overlaps the safety
  footer (was a real defect); version label updated to `v1.1`;
  bottom badge row moved inside the terminal frame for cleaner
  composition; alt text + `<title>` updated to the v1.0 tagline.
- **README narrative refresh** — leads with the selling lines:
  *"Deep Scout — know before everyone else"*, *"Try before trust"*,
  *"Fix vulnerabilities you didn't know existed"*, *"Bound risky
  engineering changes"*. Quickstart now leads with the wizard.
- **Croniter** added as a runtime dependency (≥2.0, MIT) for cron
  expression parsing. Falls back to macro-only mode if absent.
- **Tests**: 179 passing (up from 148). New `tests/test_scheduling.py`,
  `tests/test_notifications.py`, `tests/test_doctor.py`,
  `tests/test_wizard.py`, `tests/test_imports_multilang.py`,
  `tests/test_clear_memory.py`.
- **Ruff** clean on every new module.

## 1.0.0 - 2026-05-27

The "everything in the TUI" release. Mission Control v3 is a tabbed,
scout-first workspace; every CLI capability now has a TUI surface.

- **Tabbed Mission Control.** Nine tabs (`Scout`, `Trials`, `Receipts`,
  `Guard`, `Reports`, `Packs`, `Deps`, `Incident`, `Settings`) on a
  Textual `TabbedContent`. `1`–`9` jump by number, `Tab`/`Shift-Tab`
  cycles widgets, the active tab gets a mint accent.
- **Scout tab (the strongest pitch — default landing).** Auto-runs a
  dry-run scout on mount in a background worker (~0.2s, local, free)
  and renders the resulting ADOPT / TRIAL / ASSESS / HOLD verdicts in a
  color-coded `DataTable`. `[Trial dry-run]`, `[Evaluate]`, `[Dossier]`,
  `[Open URL]`, `[Dismiss]` act on the highlighted row. `s` rescouts,
  `l` runs a live scout (gated on `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`
  presence, double-press to confirm spend), `/` filters by substring.
  Dismissed tools persist to `setup_state.json["dismissed_tools"]`.
- **Trials tab** — stored trial history + `[+ New Trial]` form that
  calls `run_trial(..., dry_run=True)`.
- **Receipts tab** — master/detail read-only view over the local
  evidence ledger (trial runs + decisions + receipt paths).
- **Guard tab** — `[Run guard]` with `[Strict]` toggle, color-tinted
  severity column, CI-style summary line.
- **Reports tab** — `[Generate offline demo]` / `[Render latest scan]` /
  `[Open most recent]` buttons; recent reports persisted to
  `setup_state.json["recent_reports"]`.
- **Packs tab** — pack list, per-pack detail + candidates,
  `[Refresh seeds]` and `[Refresh + discover]` (network gated by
  double-press confirmation).
- **Deps tab** — `[Run scan]` → findings table → per-finding
  `[Create trial]` writes a `run_dependency_trial` receipt.
- **Incident tab** — `[Run incident demo]` with `[Approved]` toggle,
  four artifact paths and `[Open answer]` / `[Open trace]` /
  `[Open eval]` buttons.
- **Settings tab** — three panels: Policy (init to home or repo;
  current file preview), Environment (env-var presence only, values
  never read), System (version, home, `setup_state.json` JSON,
  `[Reset setup state]`).
- **Brand language**: tagline updated to *"the radar for latest AI
  releases that fit your repo."* Brand bar, splash, and README hero
  all carry the same line.
- **CLI**: new flags `--tab NAME` (land directly on a specific tab) and
  `--no-scout` (skip the auto-scout for a faster TUI launch). `--plain`
  output gains a Scout section so the question *"how do I scout?"*
  answers itself in plain text too. `--json` gains `verdicts` and
  `tabs` fields.
- **Persistent surfaces**: branded header bar, sticky status banner,
  compressed analyse bar (languages · packages · top imports ·
  providers), and an always-visible `RichLog` result tail.
- **Modal dialogs preserved** from v0.4.1: splash, quit confirm, help
  (keymap rewritten for the new tabbed bindings), repo-path editor.
- **Tests**: 148 passing (up from 130). New `tests/test_tabs.py` (12
  tab-mount-and-one-action tests) and `tests/test_tab_navigation.py`
  (4 navigation tests). All v0.4.x splash, modal, evidence, and
  monorepo tests carry over.

## 0.4.1 - 2026-05-27

- **Mission Control v2** — Textual setup app redesigned end-to-end to match
  the designer's brand concept (mint `#24d6a8`, gold `#e3c26f`, blue `#7aa6ff`,
  navy `#0b1117`, steel `#25405c`). Branded one-line header bar replaces the
  default Textual header.
- New brand **splash screen** with a static Unicode radar (concentric rings,
  mint sweep wedge, mint/gold/blue pings) and the `FRONTIER · SCOUT` wordmark.
  Auto-dismisses after ~1.4s or on any keypress. Bypass with
  `frontier-scout setup --no-splash` or `FRONTIER_SCOUT_SKIP_SPLASH=1`.
- **Real modal dialogs** for quit confirmation (`q`), help (`?`), and
  repo-path editing (`/`) replace the old text-hijack patterns. Quit no
  longer wipes your last action's output; help is a proper keymap; the
  repo input is no longer always-on at the top of the screen.
- **Sticky status banner** carries transient warnings/info (resize hint,
  scanning progress, path errors) separately from the result log so
  messages don't overwrite each other.
- **`RichLog` result panel** keeps a timestamped, color-coded history of
  every action instead of a single overwrite-everything Static.
- **Focus-aware panels** — each panel border brightens to mint when its
  contents take focus (`:focus-within` CSS). Fingerprint and Providers
  panels are scrollable instead of silently truncated.
- **Evidence bars** — the v0.4.0 import-evidence top imports render with
  small Unicode bar visualisations (`fastapi  ████████  ×33`) so usage
  weight is obvious at a glance.
- **Button strip** replaces the OptionList for the safe-first-run actions;
  click or Tab+Enter to run.
- **README v2** — full rewrite on the `othneildrew/Best-README-Template`
  skeleton: centered hero (new dark `frontier-scout-hero.svg` distilled
  from the designer's concept), refreshed shields row (drops the stale
  `v0.1 alpha` badge), collapsible table of contents, About / Built With
  / Quickstart / Demo / Usage / Safety / Cost / Roadmap (now tracks v0.1
  through v0.4.1 as shipped) / Contributing / Acknowledgments.
- Bug fix: `_apply_diagnostics` no longer races on rebuilding the action
  strip — provider ordering is stable across same-session repo refreshes
  so the buttons stay mounted.

## 0.4.0 - 2026-05-27

- Profile detection now walks the repo up to three levels deep with a curated skip list (`node_modules`, `.venv`, `__pycache__`, `dist`, `build`, `.git`, etc.). Monorepos that put services under `backend/`, `lambda/`, `services/foo/` finally surface real `languages`, `package_managers`, and per-service `Dockerfile` paths.
- Added a deterministic, local-only import-evidence scanner backed by `tree-sitter-language-pack`. Reads Python and JavaScript/TypeScript source files via AST (never via LLM, never over the network), counts how many files import each top-level package, and promotes `frameworks` and `ai_tooling` from observed imports rather than substring matches on manifests.
- `DependencySpec.evidence_imports` records how many source files actually import each declared dependency. A small alias table maps PyPI distribution names to import names (`Pillow` → `PIL`, `python-dotenv` → `dotenv`, `scikit-learn` → `sklearn`, etc.).
- `ScoutProfile.import_evidence` summarises the top Python and JavaScript imports for quick triage. Surfaced in `frontier-scout setup --plain` / `--json` and in the Textual mission-control fingerprint panel.
- New `frontier-scout setup --no-imports` flag for the legacy fast path. The default `setup` scan completes in well under one second on real monorepos.
- `DependencySpec.manifest_path` now records the repo-relative path, so dependencies from `backend/requirements.txt` and `lambda/requirements.txt` are no longer collapsed.
- Stdlib modules (resolved via `sys.stdlib_module_names`) are filtered from the Python import surface so adoption signals show third-party tools only.
- `.understand-anything/` is now detected as an agent-config signal alongside `.cursor`, `.claude`, `AGENTS.md`, and `CLAUDE.md`.

## 0.3.0 - 2026-05-27

- Added `frontier-scout setup` terminal mission control: an interactive Textual UI with arrow-key navigation, Enter-to-run safe actions, repo-path input, URL paste, help overlay, and quit confirmation.
- Added `frontier-scout setup --plain` and `--json` outputs for limited terminals and automation, plus no-args TTY auto-launches the TUI while non-TTY no-args still prints help.
- Added read-only provider detection cards for Local deterministic, Ollama (probed at `/api/tags`), Claude CLI, Codex CLI, Anthropic API key, OpenAI API key, and GitHub token; secret values are never read or exposed.
- Added repo fingerprint diagnostics surfacing languages, package managers, containers, CI, agent configs, and dependencies inside the setup app.
- Added Scout Packs multi-select panel in the TUI with `space` to toggle; selection persists to `~/.frontier-scout/setup_state.json`. Mirrored via `frontier-scout setup --packs ai-devtools,mcp` for plain/JSON runs and surfaced as `[x]`/`[ ]` markers in plain output.
- Added typed repo-path input in the TUI that re-runs setup diagnostics in a background worker on Enter and refreshes the fingerprint, providers, and recommended actions.
- Made recommended next actions provider-aware: when no providers are detected the demo report leads; when an Anthropic or OpenAI key is present `dry_scan` and `evaluate_url` lead and the description notes that a live judge pass is available; when Ollama is reachable the detected model name surfaces in the dry-scan description.
- Added `textual>=8.2,<9` as a runtime dependency for the setup UI.

## 0.2.1 - 2026-05-26

- Reissued the v0.2 release line after the original GitHub `v0.2.0` tag name became unavailable during release recovery.
- Hardened the release workflow so manual trusted publishing can publish PyPI packages, while tag-triggered runs only create GitHub Release assets.
- No product behavior changes from `0.2.0`.

## 0.2.0 - 2026-05-26

- Added Living Scout Packs with seeded pack definitions, deterministic candidate lifecycle rules, pack CLI commands, and SQLite-backed pack state.
- Added dependency intelligence for PyPI/npm manifest parsing, cached OSV/PyPI/npm metadata, release-note classification, and safe dependency trial receipts.
- Added `frontier-scout deps scan`, `frontier-scout deps trial`, `frontier-scout packs list`, `frontier-scout packs show`, `frontier-scout packs refresh`, and `frontier-scout packs candidates`.
- Extended repo profiles with exact dependency names, ecosystems, specifiers, resolved versions, and dependency graph edges.
- Added Adoption Firewall v0 commands: `evaluate`, `trial`, `guard`, and `policy init`.
- Added local evidence-ledger tables for tools, evaluations, permission manifests, trial runs, lab results, policy findings, adoption decisions, and policy exceptions.
- Added deterministic MCP/tool capability classification and local policy decisions.
- Added trial receipt rendering and report sections for local try-before-trust records.
- Added structured JSON lab sidecars alongside Markdown transcripts.

## 0.1.0 - 2026-05-24

- Added installable `frontier-scout` CLI package.
- Added local demo/report flow with static HTML, Markdown, verdict JSON, cost breakdown, and judge trace artifacts.
- Added SQLite-backed local store under `~/.frontier-scout`.
- Repositioned the public project around local CLI + reports first, with agent/MCP surfaces later.
- Removed stale Slack/Lambda/S3 launch documentation from the public security and contribution model.
- Added GitHub issue templates, PR template, and GitHub Actions CI alignment.
- Added README visual preview assets, social preview artwork, and release metadata for the public v0.1 launch.
- **Adoption-firewall hardening (security).** Four fail-open/silent-failure fixes found by the quality pass: (1) ``policy.load_policy`` now falls back to defaults on a malformed ``policy.toml`` instead of crashing; (2) ``mcp_audit`` capability detection now flags common real-world phrasings of shell/write/credential access (previously missed e.g. "run arbitrary commands", "writes files", "authentication"); (3) the dependency scanner no longer reports a vulnerable package as benign when the OSV advisory lookup fails — it surfaces an explicit ``advisory_lookup_failed`` hold; and (4) ``guard`` now fails closed (high ``capability.missing`` finding) for tools with no stored permission manifest instead of silently passing them.
- **Code-review follow-ups (CodeRabbit on PR #18).** (1) ``frontier-scout setup --plain``/``--json`` without ``--repo`` no longer crashes with a ``TypeError`` (the ``--repo`` default is ``None`` to preserve the wizard path, and the ``Path()`` call now falls back to ``.``); (2) the ``mcp_audit`` shell-capability regex now also catches ``system("…")`` (the trailing ``\b`` previously prevented a match after ``(``); (3) Briefing TUI "open URL" actions restrict to ``http(s)`` schemes; (4) the actions menu guards against empty item lists.
