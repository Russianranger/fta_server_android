"""Run repository codestyle on changed lines and exercise the shipped Lua UI in Lua 5.1."""
import ast
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from maintenance import REPO, ROOT, MIGRATION, save


def lint():
    folder = ROOT / "Verification/Lint"
    lines = {}
    from deploy import BASE, MODULE_BASES
    bases = {REPO: BASE, **{REPO / "modules" / name: head for name, head in MODULE_BASES.items()}}
    for repo, base in bases.items():
        changed = subprocess.check_output(["git", "diff", "--name-only", base], cwd=repo, text=True).splitlines()
        for relative in changed:
            source = repo / relative
            if source.suffix not in (".cpp", ".h"):
                continue
            target = folder / "src" / source.relative_to(REPO)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            patch = subprocess.check_output(["git", "diff", base, "--unified=0", "--", relative], cwd=repo, text=True)
            added, number = set(), 0
            for line in patch.splitlines():
                if line.startswith("@@"):
                    number = int(re.search(r"\+(\d+)", line).group(1))
                elif line.startswith("+") and not line.startswith("+++"):
                    assert len(line[1:]) <= 120, (str(source), number, "over 120 columns")
                    added.add(number)
                    number += 1
            lines[str(target)] = added
    cpp = subprocess.run([sys.executable, "-X", "utf8", str(REPO / "apps/codestyle/codestyle-cpp.py")],
                         cwd=folder, capture_output=True, text=True)
    (folder / "cpp.log").write_text(cpp.stdout + cpp.stderr, encoding="utf-8")
    failures, baseline = [], 0
    for diagnostic in cpp.stdout.splitlines():
        match = re.search(r"(.+?) at line (\d+)$", diagnostic)
        if not match:
            continue
        for path, added in lines.items():
            if path in match[1]:
                if int(match[2]) in added:
                    failures.append(diagnostic)
                else:
                    baseline += 1
    assert not cpp.stderr and not failures, failures or cpp.stderr
    assert cpp.returncode == 0 or baseline, "Unclassified C++ lint failure"
    target = folder / MIGRATION.relative_to(REPO)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(MIGRATION, target)
    # Use official checks on this task's pending SQL without fetching or linting unrelated history.
    tree = ast.parse((REPO / "apps/codestyle/codestyle-sql.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "get_changed_files":
            node.body = [ast.Return(value=ast.List(elts=[], ctx=ast.Load()))]
    sql = subprocess.run([sys.executable, "-X", "utf8", "-c", ast.unparse(ast.fix_missing_locations(tree))],
                         cwd=folder, capture_output=True, text=True, encoding="utf-8")
    (folder / "sql.log").write_text(sql.stdout + sql.stderr, encoding="utf-8")
    assert sql.returncode == 0, "SQL lint failed; inspect saved log"
    save("Verification/lint.json", dict(passed=True, preexisting_cpp_diagnostics=baseline,
                                      scope="Changed C++ lines and the new SQL migration"))
    print(f"Codestyle passed for changed lines; {baseline} existing full-file diagnostics retained.", flush=True)


def lua():
    sys.path.insert(0, r"G:\Codex_Workspace\DeploymentArtifacts\NPCBotPaperdoll_Refresh_20261002-021038\python")
    from lupa.lua51 import LuaRuntime
    setup = Path(__file__).with_name("ui_fixture.lua").read_text(encoding="utf-8")
    runtime = LuaRuntime()
    runtime.execute(setup)
    source = (REPO / "src/server/scripts/Custom/leveling_oaths/lua_scripts/zone_selector_ui.lua").read_text()
    runtime.execute(source)
    runtime.execute('''
state.level=1
state.active=1
state.campaigns[1].selected=1
state.campaigns[1].eligible=1
state.campaigns[1].rewardCompleted=511
state.campaigns[1].rewardStackTier=2
state.campaigns[2].rewardCompleted=511
state.campaigns[2].rewardStackTier=2
state.campaigns[3].rewardCompleted=511
state.campaigns[3].rewardStackTier=2
state.fullStackTier=0
state.accountWideRewards=true
handlers.ChallengeSnapshot(nil,state,true)
local f=ZoneSelectorFrame
assert(#f.rows==9)
assert(f.rows[1].states[1].text:find('Eligible',1,true),'shared credit hid active eligibility')
assert(f.rows[2].states[1].text:find('Account earned',1,true),'shared completion missing')
assert(f.rows[2].toggle.enabled,'shared completion blocked personal enrollment')
assert(f.summary.text:find('Azeroth 4',1,true),'actual stack tier missing')
assert(f.summary.text:find('Full run 0',1,true),'synthetic mastery displayed')
assert(f.rewards.text:find('Account rewards:',1,true))
assert(state.campaigns[1].completed==0 and state.active==1,'personal state was modified')
state.campaigns[1].failed=2
handlers.ChallengeSnapshot(nil,state,false)
assert(f.rows[2].states[1].text:find('Failed',1,true),'personal failure hidden')
assert(not f.rows[2].toggle.enabled,'shared completion bypassed failure')
state.accountWideRewards=false
state.campaigns[1].rewardCompleted=0
state.campaigns[1].rewardStackTier=0
state.campaigns[2].rewardCompleted=0
state.campaigns[2].rewardStackTier=0
state.campaigns[3].rewardCompleted=0
state.campaigns[3].rewardStackTier=0
handlers.ChallengeSnapshot(nil,state,false)
assert(f.rewards.text:find('Permanent rewards:',1,true))
assert(f.summary.text:find('Azeroth 0',1,true),'stale shared stack remains')
assert(not f.rows[3].states[1].text:find('Account earned',1,true),'stale shared completion remains')
''')
    save("Verification/lua.json", dict(passed=True, runtime="Lua 5.1", frames_mocked=True,
         cases="account scope, exact earned tiers, personal eligibility, personal failures, config-off refresh"))
    print("Lua 5.1 UI checks passed; native WoW frame rendering remains unverified.", flush=True)


if __name__ == "__main__":
    lint()
    lua()
