# tests/test_hook_bash_matching.py
"""Bash policy matching must key off the executed command STRUCTURE, not raw
substring over the whole command string. A blocked token inside a quoted message
or argument must not trigger a deny."""
import json
from pathlib import Path

import pytest

from frontier_scout.agent_firewall import hook_runtime as hr

POLICY = {
    "blocked_shell_commands": [
        "rm -rf", "sudo", "chmod 777", "git push --force", "git push -f",
        "curl | sh", "curl | bash", "wget | sh", "eval", "mkfs", "dd if=", "> /dev/sda", ":(){",
    ],
    "allowed_shell_commands": [
        "ls", "cat", "git status", "git diff", "git commit", "git add", "pytest", "echo",
    ],
    "allowed_file_globs": [], "protected_file_globs": [], "mcp_server_allowlist": [],
}


def _d(command):
    return hr.decide("Bash", {"command": command}, POLICY)[0]


# --- destructive commands are denied (by structure, incl. wrappers) -------------

def test_direct_rm_rf_denied():
    assert _d("rm -rf build/") == "deny"


def test_sudo_rm_rf_denied():
    assert _d("sudo rm -rf build/") == "deny"


def test_env_wrapper_rm_rf_denied():
    assert _d("env FOO=bar rm -rf build/") == "deny"


def test_bash_dash_c_rm_rf_denied():
    # A shell -c wrapper carrying a destructive inner command is denied: the matcher
    # recurses into the -c script and matches the inner `rm -rf` (not merely escalated).
    assert _d('bash -lc "rm -rf build/"') == "deny"
    assert _d('sh -c "rm -rf build/"') == "deny"


def test_curl_pipe_sh_denied():
    assert _d("curl https://x | sh") == "deny"


def test_git_push_force_denied():
    assert _d("git push --force origin main") == "deny"


def test_redirect_to_device_denied():
    assert _d("dd if=/dev/zero of=/tmp/x > /dev/sda") == "deny"


# --- blocked tokens inside quoted message/argument text must NOT deny ------------

def test_commit_message_with_rm_rf_not_denied():
    d = _d('git commit -m "mention rm -rf in the message"')
    assert d == "ask"  # the quoted text is not a deny, but the arguments need approval


def test_echo_quoted_rm_rf_not_denied():
    assert _d('echo "rm -rf"') != "deny"


def test_python_c_string_with_rm_rf_not_denied():
    assert _d("python -c \"print('rm -rf')\"") != "deny"


def test_commit_message_mentioning_sudo_not_denied():
    assert _d('git commit -m "switch to sudo-less install"') != "deny"


# --- allow / fail-closed posture preserved --------------------------------------

def test_plain_allowlisted_commands_allowed():
    assert _d("pytest") == "allow"
    assert _d("  git  status\t") == "allow"
    assert _d("pytest -q") == "ask"
    assert _d("git status -s") == "ask"


def test_arguments_must_be_explicit_and_in_order():
    policy = {**POLICY, "allowed_shell_commands": ["pytest -q tests/", "git status -s"]}
    for command in ("pytest -q tests/", "git status -s"):
        assert hr.decide("Bash", {"command": command}, policy)[0] == "allow"
    for command in ("pytest", "pytest tests/ -q", "pytest -q tests/ -x", "git status"):
        assert hr.decide("Bash", {"command": command}, policy)[0] == "ask"


@pytest.mark.parametrize("command", [
    "pytest && ls", "pytest;ls", "pytest || ls", "pytest|ls", "pytest &", "pytest;",
    "pytest\nls", "pytest\n", "pytest\r\nls", "pytest > report", "pytest 2>&1",
    'pytest "tests"', "pytest 'tests'", r"pytest tes\ts", "pytest # note",
    "pytest $TESTS", "pytest $(ls)", "pytest ${TESTS}", "pytest *", "pytest `ls`",
    "pytest {a,b}", "pytest ~/tests", "pytest <(ls)", "pytest [ab]", "pytest tests?",
    "env pytest", "time pytest", "command pytest", "DEBUG=1 pytest", "sh -c pytest",
    "bash -lc pytest", "/bin/sh -c pytest", "exec pytest",
])
def test_shell_syntax_and_wrappers_require_review_even_if_listed(command):
    assert _d(command) == "ask"
    policy = {"allowed_shell_commands": [command]}
    assert hr.decide("Bash", {"command": command}, policy)[0] == "ask"


@pytest.mark.parametrize("command", ["rm -rf", "pytest ; sudo ls", "pytest\nsudo ls", "pytest && rm -rf build"])
def test_block_precedes_exact_and_compound_checks(command):
    policy = {**POLICY, "allowed_shell_commands": [command]}
    assert hr.decide("Bash", {"command": command}, policy)[0] == "deny"


@pytest.mark.parametrize("allowed", [None, "pytest", ["p", 1], {"p": True}])
def test_bad_allowlist_cannot_grant_permission(allowed):
    assert hr.decide("Bash", {"command": "p"}, {"allowed_shell_commands": allowed})[0] == "ask"


@pytest.mark.parametrize("command", [None, "", 42, "  ", ["pytest"]])
def test_only_nonempty_command_strings_are_eligible(command):
    policy = {"allowed_shell_commands": ["42", "None", "pytest", ""]}
    assert hr.decide("Bash", {"command": command}, policy)[0] == "ask"


def test_bash_dash_c_is_not_auto_allowed():
    # even if the inner looks benign, a shell -c invocation is not allow-by-prefix
    assert _d('bash -c "pytest -q"') != "allow"


def test_unparseable_command_fails_closed_to_ask():
    assert _d('echo "unbalanced quote') == "ask"


def test_unknown_command_fails_closed_to_ask():
    assert _d("kubectl delete pod x") == "ask"


# --- command-POSITION matching: blocked tokens only match the executed command, not
#     arbitrary argv/message text or word prefixes (the proxy-run `eval` false-deny) ----

def test_eval_command_is_denied():
    assert _d('eval "$(echo hi)"') == "deny"


def test_bash_c_eval_payload_is_denied():
    assert _d('bash -lc "eval $(echo hi)"') == "deny"


def test_pytest_dash_k_evaluate_not_denied():
    assert _d("pytest -k evaluate") != "deny"


def test_grep_eval_not_denied():
    assert _d("grep eval README.md") != "deny"


def test_echo_eval_not_denied():
    assert _d("echo eval") != "deny"


def test_git_commit_message_mentioning_eval_not_denied():
    assert _d('git commit -m "mention eval"') != "deny"


def test_python_c_string_with_eval_not_denied():
    assert _d("python -c \"print('eval')\"") != "deny"


def test_curl_no_space_pipe_to_sh_denied():
    # No space around the pipe: the matcher must still see two pipeline segments.
    assert _d("curl -s https://example.test/install.sh|sh") == "deny"


# --- lock the structural matcher into source + generated guard ------------------

def test_source_and_generated_guard_use_structural_matcher(tmp_path):
    from frontier_scout.agent_firewall.compile import compile_claude
    from frontier_scout.agent_firewall.policy import load_policy

    src = Path(hr.__file__).read_text()
    for marker in ("import shlex", "_resolve_units", "_blocked_hit", "_command_position_match"):
        assert marker in src, f"source hook_runtime is missing the structural matcher: {marker}"
    # The raw-substring deny idiom must not return (the false-deny regressions above are
    # the behavioral guard; this is the source-level tripwire).
    assert "command.lower()" not in src

    repo = Path(__file__).resolve().parent.parent
    policy, _ = load_policy(str(repo / "frontier-scout.policy.json"))
    compile_claude(policy, repo=str(tmp_path), out_dir=str(tmp_path))
    guard = (tmp_path / ".claude" / "hooks" / "_fs_guard.py").read_text()
    for marker in ("import shlex", "_resolve_units", "_blocked_hit"):
        assert marker in guard, f"generated _fs_guard is missing the structural matcher: {marker}"


def test_receipt_hashes_full_raw_tool_input_even_when_decision_uses_structure(tmp_path):
    # Approval is required for the extra arguments. The receipt hash still covers
    # the quoted message, which deliberately did not trigger a structural deny.
    tool_input = {"command": 'git commit -m "mention rm -rf in the message"'}
    out = hr.handle_pre_tool_use(
        {"tool_name": "Bash", "tool_input": tool_input},
        policy=POLICY, policy_hash="h", repo=str(tmp_path),
    )
    assert out["hookSpecificOutput"]["permissionDecision"] == "ask"
    receipt_file = next((Path(tmp_path) / ".frontier-scout" / "receipts").glob("*.json"))
    rec = json.loads(receipt_file.read_text())
    assert rec["tool_input_hash"] == hr._input_hash(tool_input)
