"""Extract production spawn policy/dispatch and removal logic, plus real core gate statements."""
from pathlib import Path
import argparse
import re

parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
here = Path(__file__).resolve().parent
root = here.parents[2]

def read(path):
    return (root / path).read_text(encoding='utf-8')

def function(source, signature):
    start = source.index(signature)
    brace = source.index('{', start)
    depth, end = 1, brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]

creature = read('src/server/game/Entities/Creature/Creature.cpp')
ambient = read('src/server/scripts/Custom/Custom_NPC/fake_player_ambience.cpp')
manager = read('src/server/game/Scripting/ScriptDefines/CreatureScript.cpp')
base = read('src/server/game/Scripting/ScriptDefines/CreatureScript.h')
dress = read('modules/mod-dress-npc/src/DressNPCMgr.cpp')
create = function(creature, 'bool Creature::Create(')
respawn = function(creature, 'void Creature::Respawn(')
create_gate = re.search(r'if \(!sScriptMgr->CanCreatureSpawn\(this\)\)\s+return false;', create)[0]
respawn_gate = function(respawn, 'if (!sScriptMgr->CanCreatureSpawn(this))')
assert create.index('CreateFromProto(') < create.index(create_gate) < create.index('UpdateMovementFlags();')
assert respawn.index(respawn_gate) < respawn.index('if (force)')
assert 'GetOption<bool>("DressNPC.Enable"' not in dress
assert '_enabled' not in dress

replacements = {
    'DEFAULT_POLICY': function(base, '[[nodiscard]] virtual bool CanSpawn('),
    'AMBIENT_POLICY': function(ambient, 'bool CanSpawn('),
    'AMBIENT_UPDATE': function(ambient, 'void OnUpdate(Creature* creature,'),
    'DISPATCH': function(manager, 'bool ScriptMgr::CanCreatureSpawn('),
    'SCRIPT_ID': function(creature, 'uint32 Creature::GetScriptId() const'),
    'CREATE_GATE': create_gate,
    'RESPAWN_GATE': respawn_gate,
    'DRESS_CONFIG': function(dress, 'void DressNPCMgr::LoadConfig()'),
}
result = (here / 'spawn_test.cpp.in').read_text(encoding='utf-8')
for name, code in replacements.items():
    result = result.replace('// PRODUCTION_' + name, code)
args.output.write_text(result, encoding='utf-8', newline='\n')
print('Extracted production policies, core gates and dress configuration.')
