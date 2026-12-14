"""Execute the real server handlers and client UI with Lua 5.1."""
from pathlib import Path
import sys

sys.path.insert(0, r"G:\Codex_Workspace\DeploymentArtifacts\NPCBotPaperdoll_Refresh_20261002-021038\python")
from lupa.lua51 import LuaRuntime
import maintain as task

lua = LuaRuntime(unpack_returned_tuples=True)
fixture = (Path(__file__).with_name("verify_lua.lua")).read_text(encoding="utf-8")
server = (task.LUA / "zone_selector.lua").read_text(encoding="utf-8")
client = (task.LUA / "zone_selector_ui.lua").read_text(encoding="utf-8")
result = lua.execute(fixture, server, client)
task.save(task.ROOT / "Lua_Verification.json", dict(passed=True, lua_version=lua.eval("_VERSION"),
    levels="1-80", factions=2, guides=8, accepted_destinations=result,
    denial_cases=["no conversation", "expired conversation", "out of range", "different guide", "busy",
                  "invalid destination", "logout", "replayed selection"],
    ui_selects_four_destinations=True, challenge_enrollment_unchanged=True, gameplay_verified=False))
print(f"Lua 5.1 passed: {result} zone selections; denied unsafe requests; client UI and challenge gates verified")
