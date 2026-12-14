"""Extract current production method bodies without rewriting their behaviour."""
import argparse
import hashlib
import json
import re
from pathlib import Path

METHODS = {
    "src/server/game/Loot/LootMgr.cpp": [
        "QuestItemList* Loot::FillQuestLoot(",
        "QuestItemList* Loot::FillFFALoot(",
        "LootItem* Loot::LootItemInSlot(",
        "bool Loot::hasItemForAll(",
        "bool Loot::hasItemFor(",
        "bool Loot::hasOverThresholdItem(",
    ],
    "src/server/game/Entities/Player/PlayerStorage.cpp": ["bool Player::isAllowedToLoot("],
    "src/server/game/Entities/Player/Player.cpp": ["LootItem* Player::StoreLootItem("],
}


def extract(source, signature):
    start = source.index(signature)
    # Blank literals/comments but retain positions while matching braces.
    pattern = r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
    masked = re.sub(pattern, lambda match: " " * len(match[0]), source, flags=re.S)
    brace = masked.index("{", start)
    depth = 0
    for index in range(brace, len(masked)):
        if masked[index] == "{":
            depth += 1
        elif masked[index] == "}":
            depth -= 1
            if depth == 0:
                return source[start:index + 1]
    raise ValueError(f"Unterminated method: {signature}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    bodies, receipt = [], []
    for relative, methods in METHODS.items():
        source = (args.repo / relative).read_text(encoding="utf-8")
        for signature in methods:
            body = extract(source, signature)
            bodies.append(body)
            receipt.append({"file": relative, "signature": signature,
                            "sha256": hashlib.sha256(body.encode()).hexdigest()})
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "CoreMethods.h").write_text("\n\n".join(bodies) + "\n", encoding="utf-8")
    (args.output / "core_methods.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"Extracted {len(bodies)} unchanged production methods")


if __name__ == "__main__":
    main()
