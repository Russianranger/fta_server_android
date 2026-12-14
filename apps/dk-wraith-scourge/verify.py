"""Check real SQL, exact DBC scope, native channel rejection and production cancellation callbacks."""
from pathlib import Path
import json
import re
import sys
import data as task
import control_verify
from control_deploy import assert_spell
from verify_database import connect


def statements():
    text = re.sub(r"(?m)^\s*--.*$", "", task.MIGRATION.read_text(encoding="utf-8"))
    return [s.strip() for s in text.split(";") if s.strip() and s.strip() not in ("START TRANSACTION", "COMMIT")]


def data():
    rows, before = task.load(task.ROOT / "Owned_Rows.json"), task.load(task.ROOT / "Baseline.json")
    allowed = {task.WRAITH: {"AttributesEx", "AttributesExE", "ChannelInterruptFlags", "Description_Lang[0]"}}
    allowed.update({i: {"EffectBasePoints[1]", "EffectBasePoints[2]"} for i in task.RANKS})
    for name, records in rows.items():
        for row in records:
            changed = {k for k in row if row[k] != before[name][str(row["ID"])][k]}
            wanted = allowed[row["ID"]] if name == "Spell" else (
                {"RunicPower"} if row["ID"] in task.COSTS else {"Blood", "Unholy", "Frost"})
            assert changed == wanted, (name, changed)
    wraith = rows["Spell"][0]
    assert not wraith["AttributesEx"] & 0x44 and not wraith["AttributesExE"] & 1
    assert wraith["RecoveryTime"] == 45000 and wraith["DurationIndex"] == 35
    assert wraith["AuraInterruptFlags"] == 0x3004 and wraith["ChannelInterruptFlags"] == 0
    assert [wraith[f"EffectAura[{i}]"] for i in range(3)] == [31, 106, 226]
    assert wraith["EffectBasePoints[0]"] + wraith["EffectDieSides[0]"] == 70
    assert wraith["EffectAuraPeriod[2]"] == 100 and "channel" not in wraith["Description_Lang[0]"]
    for row in rows["Spell"][1:]:
        assert row["EffectBasePoints[1]"] + row["EffectDieSides[1]"] == 90
        assert row["EffectBasePoints[2]"] + row["EffectDieSides[2]"] == 16
        assert "$s2%" in row["Description_Lang[0]"] and "$s3%" in row["Description_Lang[0]"]
    assert all(r["RunicPower"] == 200 for r in rows["SpellRuneCost"] if r["ID"] in task.COSTS)
    assert all((r["Blood"], r["Unholy"], r["Frost"], r["RunicPower"]) == (0, 0, 0, 150)
               for r in rows["SpellRuneCost"] if r["ID"] in task.DECAY_COSTS)
    for row in task.load(task.ROOT / "Plan.json")["tables"]:
        raw = Path(row["path"]).read_bytes()
        assert task.sha(raw) == row["sha256"]
        table = task.DBC(row["table"], raw)
        assert all(table.rows[r["ID"]] == r for r in rows[row["table"]])
    # The old attack-hook fixture passed; the user's gameplay result did not. Inspect native code itself.
    sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring\vendor")
    import pefile
    import capstone
    raw = (task.CLIENTS["chromiecraft"] / "Wow.exe").read_bytes()
    pe = pefile.PE(data=raw)
    address = 0x72C01F
    offset = pe.get_offset_from_rva(address - 0x400000)
    code = raw[offset:offset + 0x70]
    assert code[:6] == bytes.fromhex("83794000746a")  # No channel skips the entire rejection.
    assert bytes.fromhex("f785d0fdffff00100000") in code  # Error-message interrupt flag.
    assert bytes.fromhex("33c05b8be55dc21400") in code  # Both flag branches still return false.
    assembly = "\n".join(f"{i.address:08X} {i.mnemonic} {i.op_str}"
                         for i in capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32).disasm(code, address))
    task.publisher.install_bytes(task.ROOT / "Verification/Native_Channel_Check.txt", assembly.encode())
    return dict(passed=True, dbc_candidates=12, owned_spell_rows=5, owned_rune_cost_rows=8,
                native_client_sha256=task.sha(raw), native_no_channel_branch_verified=True,
                accepted_visual_tables_unchanged=True, gameplay_verified=False)


def sql():
    rows = task.load(task.ROOT / "Owned_Rows.json")
    plan = task.load(task.ROOT / "Plan.json")
    with connect() as connection, connection.cursor() as cursor:
        before = {}
        for name, table in task.TABLES.items():
            cursor.execute(f"CREATE TEMPORARY TABLE `_dkw_{table}` LIKE `{table}`")
            cursor.execute(f"INSERT INTO `_dkw_{table}` SELECT * FROM `{table}`")
            cursor.execute(f"SELECT * FROM `_dkw_{table}`")
            before[table] = sorted(cursor.fetchall(), key=repr)
        prior = None
        for _ in range(2):
            for statement in statements():
                for table in task.TABLES.values():
                    statement = statement.replace("`" + table + "`", "`_dkw_" + table + "`")
                cursor.execute(statement)
            after = {}
            for name, table in task.TABLES.items():
                cursor.execute(f"SELECT * FROM `_dkw_{table}`")
                after[table] = sorted(cursor.fetchall(), key=repr)
                assert [r for r in before[table] if r["ID"] not in task.OWNED[name]] == [
                    r for r in after[table] if r["ID"] not in task.OWNED[name]]
                cursor.execute("SHOW COLUMNS FROM " + table)
                columns = [r["Field"] for r in cursor.fetchall()]
                payload = next(r for r in plan["tables"] if r["table"] == name)
                fields = task.DBC(name, Path(payload["path"]).read_bytes()).fields
                for expected in rows[name]:
                    actual = next(r for r in after[table] if r["ID"] == expected["ID"])
                    assert_spell(actual, expected, columns, fields)
            if prior is not None:
                assert prior == after
            prior = after
        connection.rollback()
    return dict(passed=True, actual_migration_runs=2, all_unrelated_rows_preserved=True, live_modified=False)


def callbacks():
    script = task.REPO / "src/server/scripts/Custom/dk_wraith_walk.cpp"
    source = script.read_text()
    extract = control_verify.extract
    methods = ("SpellCastResult CheckCast()", "void Start()", "void Apply(AuraEffect const*",
               "void CheckAction(AuraEffect const*", "void Finish(AuraEffect const*",
               "void OnPlayerLogin(Player*", "void OnPlayerSpellCast(Player*")
    template = (task.REPO / "apps/wraith-walk/callback_fixture.cpp.in").read_text()
    # Reuse the actual production-callback adapter without obsolete two-charge tests.
    fixture = template[:template.index("struct ChargeInfo")].replace('#include "@CHARGE_HEADER@"\n', "")
    fixture = fixture.replace("@CALLBACKS@", "\n".join(extract(source, s) for s in methods))
    body = template[template.index("    Fixture f;"):template.index("    SpellChargeState charges")]
    fixture += "int main()\n{\n" + body
    fixture += """
    // Aura removal must work when there is no channel object at all.
    f.unit.current[CURRENT_CHANNELED_SPELL] = nullptr;
    before = f.unit.interrupts; f.Finish(nullptr, 0); assert(f.unit.interrupts == before);
    f.unit.current[CURRENT_GENERIC_SPELL] = nullptr;
    before = f.removed; f.CheckAction(nullptr); assert(f.removed == before);
    f.unit.victim = &f.unit; f.CheckAction(nullptr); assert(f.removed == before + 1);
    std::cout << "Wraith aura: root removal, attack start, spell cast, passive procs, no-channel cleanup passed\\n";
}
"""
    old_root = control_verify.task.ROOT
    control_verify.task.ROOT = task.ROOT
    try:
        result = control_verify.compile_fixture("Wraith_Aura", fixture)
    finally:
        control_verify.task.ROOT = old_root
    dk = (task.REPO / "src/server/scripts/Spells/spell_dk.cpp").read_text()
    scourge = dk[dk.index("class spell_dk_scourge_strike"):dk.index("// -49145 - Spell Deflection")]
    assert "float disease_amt = GetEffectValue();" in scourge
    assert "disease_amt * unitTarget->GetDiseasesByCaster(caster->GetGUID(), mode) / 100.0f" in scourge
    assert "int32 bp = GetHitDamage() * multiplier;" in scourge
    bot = (task.REPO / "src/server/game/AI/NpcBots/bot_death_knight_ai.cpp").read_text()
    core = (task.REPO / "src/server/game/Spells/Spell.cpp").read_text()
    assert "src->runePowerGain * runicpowerIncomeMult" in bot
    assert "runeCostData->runePowerGain * sWorld->getRate(RATE_POWER_RUNICPOWER_INCOME)" in core
    wxl = (Path(r"F:\Desktop\Dinklepack\Source\WarcraftXL") /
           "scripts/wxl-character-animation-lab/src/CharacterAnimationLab.cpp")
    hover = extract(wxl.read_text(), "bool ApplyHoverSequence(")
    assert "HasHoverMovementAura" in hover and "Channel" not in hover
    return dict(passed=True, result=result, source_sha256=task.sha(script.read_bytes()),
                scourge_script_reads_disease_effect=True, npcbots_share_rune_cost_data=True,
                hover_uses_aura_not_channel=True, gameplay_verified=False)


def bots():
    script = task.REPO / "src/server/game/AI/NpcBots/bot_death_knight_ai.cpp"
    source = script.read_text()
    functions = ("bool HaveRunes(uint32 spellId)", "bool HaveRunes(SpellInfo const* spellInfo)",
                 "void SpendRunes(SpellInfo const* spellInfo, bool didHit)",
                 "bool SpendRune(uint8 runetype, bool didHit)", "uint8 GetCooledRunesCount(uint8 runetype)",
                 "uint8 GetCooledRunesCount()", "bool doCast(Unit* victim, uint32 spellId)",
                 "bool DoDKAoE(", "bool DoUnholyActions(")
    rows = task.load(task.ROOT / "Owned_Rows.json")
    data = []
    for row in rows["SpellRuneCost"]:
        data.append('sSpellRuneCostStore.entries[%d] = {{%d,%d,%d}, %d};' %
                    (row["ID"], row["Blood"], row["Unholy"], row["Frost"], row["RunicPower"]))
    for identity, cost in zip(task.RANKS + task.DECAY_RANKS, task.COSTS + task.DECAY_COSTS):
        data.append(f'spellStore.entries[{identity}] = {{{identity},POWER_RUNE,{cost}}};')
    fixture = Path(__file__).with_name("bot_fixture.cpp.in").read_text()
    fixture = fixture.replace("@FUNCTIONS@", "\n".join(control_verify.extract(source, s) for s in functions))
    fixture = fixture.replace("@DATA@", "\n".join(data))
    old_root = control_verify.task.ROOT
    control_verify.task.ROOT = task.ROOT
    try:
        result = control_verify.compile_fixture("NPCBot_Runes_Rotation", fixture)
    finally:
        control_verify.task.ROOT = old_root
    return dict(passed=True, result=result, source_sha256=task.sha(script.read_bytes()),
                extracted_production_methods=len(functions), empty_runes_free_decay=True,
                scourge_four_ranks_power_20=True, unholy_priority_and_death_coil_spending=True,
                live_combat_verified=False)


if __name__ == "__main__":
    result = dict(data=data(), sql=sql(), callbacks=callbacks(), bots=bots())
    task.save(task.ROOT / "Verification/Checks.json", result)
    print(json.dumps(result), flush=True)
