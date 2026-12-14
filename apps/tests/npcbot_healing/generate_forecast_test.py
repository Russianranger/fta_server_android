import argparse
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
here = Path(__file__).resolve().parent
root = here.parents[2]
source = (root / 'src/server/game/AI/NpcBots/botmgr.cpp').read_text(encoding='utf-8')

def extract(marker):
    start = source.index(marker)
    pos = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[pos] == '{') - (source[pos] == '}')
        pos += 1
    return source[start:pos]

code = '\n\n'.join(extract(marker) for marker in (
    'uint32 BotMgr::GetDPSTaken(', 'uint32 PeriodicHealingAmount(', 'bool PendingHealTargets(',
    'int32 BotMgr::GetHPSTaken(', 'uint32 BotMgr::GetIncomingHealing('))
args.output.write_text((here / 'forecast_test.cpp.in').read_text(encoding='utf-8').replace(
    '// PRODUCTION_FUNCTIONS', code), encoding='utf-8', newline='\n')
print('Extracted production forecast and cross-owner damage lookup.')
