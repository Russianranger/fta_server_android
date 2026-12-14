import argparse
from pathlib import Path
parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
root = Path(__file__).resolve().parents[3]
here = Path(__file__).parent
s = (root / 'src/server/scripts/Custom/Custom_Npc_Bots/NPCBotPaperdollBridge.cpp').read_text(encoding='utf-8')
def extract(marker):
    start = s.index(marker)
    brace = s.index('{', start)
    depth = 1
    end = brace + 1
    while depth:
        depth += (s[end] == '{') - (s[end] == '}')
        end += 1
    return s[start:end] + (';' if marker.startswith('class ') else '')
markers = ['class ConsumableReservation', 'static bool CommitConsumableTransaction',
           'static void AppendInventorySnapshot', 'static void AppendBankDebit',
           'static bool CastBotStoredConsumable', 'static bool DepositConsumable',
           'static bool WithdrawStoredConsumableAll']
code = '\n\n'.join(map(extract, markers))
args.output.write_text((here / 'bank_harness.cpp.in').read_text().replace('// PRODUCTION_FUNCTIONS', code),
                                       encoding='utf-8', newline='\n')
print('Extracted seven production bank helpers into bank_harness.cpp')
