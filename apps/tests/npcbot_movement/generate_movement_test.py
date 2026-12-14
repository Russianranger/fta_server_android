"""Extract production movement scheduling against deterministic minimal game objects."""
from pathlib import Path
import argparse

parser = argparse.ArgumentParser()
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
here = Path(__file__).resolve().parent
root = here.parents[2]
source = (root / 'src/server/game/AI/NpcBots/bot_ai.cpp').read_text(encoding='utf-8')
functions = []
for name in ('uint64 bot_ai::BeginMovementSequence(', 'void bot_ai::QueueSendPosition(',
             'void bot_ai::QueueMovementStep('):
    start = source.index(name)
    brace = source.index('{', start)
    depth, end = 1, brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    functions.append(source[start:end])
template = (here / 'movement_test.cpp.in').read_text(encoding='utf-8')
args.output.write_text(template.replace('// PRODUCTION_FUNCTIONS', '\n\n'.join(functions)),
                       encoding='utf-8', newline='\n')
print('Extracted production movement scheduling.')
