"""Author Wraith Walk and additive client/server DBC candidates from the installed data."""
from pathlib import Path
import json
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/dk-tier6"))
from prepare_delivery import CLIENTS, SERVERS, Effective, lease
from native_io import DBC, query, sha
import deploy_clients as publisher

ROOT = Path(r"G:\WoW Stuff\Tools-master\Wraith_Walk_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Wraith_Walk_20261009")
SPELL = 979600
ICON = 72806
TABLES = ("Spell", "SkillLineAbility", "SpellVisual", "SpellVisualKit")
MIGRATION = REPO / "data/sql/updates/pending_db_world/rev_20261009160000_dk_wraith_walk_zz_custom.sql"
DESCRIPTION = ("Sidestep into the Shadowlands, removing all root effects and increasing your movement speed "
               "by $s1% for $d. You can move while channeling. Casting a spell or making a melee attack "
               "cancels the effect.\n\n2 charges. Each charge recharges independently in 1 min.")


def save(path, value):
    publisher.install_bytes(path, (json.dumps(value, indent=2) + "\n").encode())


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def owned_rows(tables):
    spell = {name: "" if kind == "string" else 0.0 if kind == "float" else 0
             for name, kind, _ in tables["Spell"].fields}
    spell.update(ID=SPELL, Attributes=0x10, AttributesEx=0x20000004, AttributesExE=1,
        CastingTimeIndex=1, RecoveryTime=60000, InterruptFlags=8, AuraInterruptFlags=0x3004,
        ChannelInterruptFlags=0x3004, ProcChance=101, BaseLevel=1, SpellLevel=1, DurationIndex=35,
        PowerType=6, RangeIndex=1, EquippedItemClass=-1, SpellIconID=ICON, SpellClassSet=15,
        SchoolMask=32, StartRecoveryCategory=133, StartRecoveryTime=1500)
    for index, aura in enumerate((31, 106, 226)):
        spell.update({f"Effect[{index}]": 6, f"EffectAura[{index}]": aura,
            f"EffectDieSides[{index}]": 1, f"EffectBasePoints[{index}]": 69 if index == 0 else 0,
            f"ImplicitTargetA[{index}]": 1, f"EffectChainAmplitude[{index}]": 1.0})
    spell["EffectAuraPeriod[2]"] = 100
    spell["SpellVisualID[0]"] = SPELL
    spell["Name_Lang[0]"] = "Wraith Walk"
    spell["Description_Lang[0]"] = DESCRIPTION
    spell["AuraDescription_Lang[0]"] = "Movement speed increased by $s1%. Casting or melee attacking cancels this effect."
    for prefix in ("Name", "Description", "AuraDescription"):
        spell[prefix + "_Lang_Mask"] = 16712190

    # Native Ghostly supplies the tint, 50% model alpha and its looping ghost particles.
    state = dict(tables["SpellVisualKit"].rows[989], ID=SPELL, BaseEffect=717)
    assert state["CharProc[1]"] == 14 and state["CharParamZero[1]"] == 0.5
    # The native weapon-drawing pose is combined with Hover by WarcraftXL.
    # Unsupported older models receive a checked Hover/Stand fallback there.
    channel = dict(tables["SpellVisualKit"].rows[3450], ID=SPELL + 1, AnimID=1076)
    channel["CharProc[0]"] = -1
    channel["CharParamZero[0]"] = 0.0
    visual = dict(tables["SpellVisual"].rows[8739], ID=SPELL, StateKit=SPELL, ChannelKit=SPELL + 1)
    ability = dict(tables["SkillLineAbility"].rows[17559], ID=SPELL, Spell=SPELL, ClassMask=32,
                   RaceMask=0, AcquireMethod=0, MinSkillLineRank=0)
    return dict(Spell=[spell], SkillLineAbility=[ability], SpellVisual=[visual], SpellVisualKit=[state, channel])


def literal(value):
    if isinstance(value, (int, float)):
        return repr(value)
    return "'" + str(value).replace("\\", "\\\\").replace("'", "''").replace("\n", "\\n") + "'"


def sql(spell, fields):
    columns = [row["Field"] for row in query("SHOW COLUMNS FROM spell_dbc")]
    assert len(columns) == len(fields) == 234
    values = [spell[field[0]] for field in fields]
    text = "-- Baseline Wraith Walk for every Death Knight race; existing characters learn it on login.\n"
    text += "-- Two independent 60-second charge recoveries. Cancellation is casting/melee only.\n"
    text += "START TRANSACTION;\n"
    text += f"DELETE FROM `spell_dbc` WHERE `ID` = {SPELL};\n"
    text += "INSERT INTO `spell_dbc` (" + ", ".join("`" + c + "`" for c in columns) + ") VALUES\n"
    text += "(" + ", ".join(map(literal, values)) + ");\n"
    text += f"DELETE FROM `spell_script_names` WHERE `spell_id` = {SPELL};\n"
    text += "INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES\n"
    text += f"({SPELL}, 'spell_dk_wraith_walk');\n"
    text += f"DELETE FROM `spell_charge_cooldowns` WHERE `spell` = {SPELL};\n"
    text += "INSERT INTO `spell_charge_cooldowns` (`spell`, `maxCharges`, `recoveryTimeMs`, `comment`) VALUES\n"
    text += f"({SPELL}, 2, 60000, 'Wraith Walk - two independent 60 second charges');\n"
    text += f"DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` = {SPELL} AND `classmask` = 32;\n"
    text += "INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES\n"
    text += f"(0, 32, {SPELL}, 'Death Knight baseline Wraith Walk - every race');\nCOMMIT;\n"
    publisher.install_bytes(MIGRATION, text.encode())


def merge(label, name, raw, rows, source, target, kind):
    table = DBC(name, raw)
    original_strings = bytes(table.strings)
    for row in rows:
        assert row["ID"] not in table.rows or table.rows[row["ID"]] == row, (name, "ID collision")
        if row["ID"] not in table.rows:
            table.put(row)
    table.verify_preserved()
    output = table.encode()
    check = DBC(name, output)
    assert all(check.rows[row["ID"]] == row for row in rows)
    assert bytes(check.strings).startswith(original_strings)
    assert all(check.records[i] == record for i, record in table.original_records.items())
    path = ROOT / "DBCs" / (name + "_" + sha(output) + ".dbc")
    publisher.install_bytes(path, output)
    return dict(label=label, table=name, kind=kind, source=source, target=str(target),
        member="DBFilesClient\\" + name + ".dbc", before_sha256=sha(raw), sha256=sha(output), path=str(path),
        owned_ids=[row["ID"] for row in rows], unrelated_records_exact=True)


def main():
    assert not (ROOT / "Plan.json").exists(), "Keep the reviewed plan; do not overwrite it with a new baseline"
    assert not query(f"SELECT ID FROM spell_dbc WHERE ID BETWEEN {SPELL} AND {SPELL + 1}")
    assert not query(f"SELECT ID FROM spellvisual_dbc WHERE ID = {SPELL}")
    rows, changes, protected = None, [], []
    with lease("client-archive-write"), lease("server-dbc-write"):
        for label, client in CLIENTS.items():
            with Effective(client) as effective:
                tables = {name: DBC(name, effective.read("DBFilesClient\\" + name + ".dbc")[0])
                          for name in TABLES}
                if rows is None:
                    rows = owned_rows(tables)
                    sql(rows["Spell"][0], tables["Spell"].fields)
                for name in TABLES:
                    raw, source = effective.read("DBFilesClient\\" + name + ".dbc")
                    assert Path(source).name.lower() == "patch-i.mpq"
                    changes.append(merge(label, name, raw, rows[name], source, client / "Data/Patch-I.mpq", "client"))
                for member in (r"DBFilesClient\CreatureDisplayInfo.dbc", r"DBFilesClient\ItemDisplayInfo.dbc",
                               r"DBFilesClient\SpellIcon.dbc", r"Interface\Icons\icon_leoric_wraithwalk.blp"):
                    raw, source = effective.read(member)
                    assert raw
                    protected.append(dict(label=label, member=member, source=source, sha256=sha(raw)))
                durations = DBC("SpellDuration", effective.read(r"DBFilesClient\SpellDuration.dbc")[0])
                assert durations.rows[35]["Duration"] == durations.rows[35]["MaxDuration"] == 4000
                icons = DBC("SpellIcon", effective.read(r"DBFilesClient\SpellIcon.dbc")[0])
                assert icons.rows[ICON]["TextureFilename"].lower() == r"interface\icons\icon_leoric_wraithwalk"
        for label, server in SERVERS.items():
            for name in TABLES:
                path = server / "Data/dbc" / (name + ".dbc")
                changes.append(merge(label, name, path.read_bytes(), rows[name], str(path), path, "server"))
    save(ROOT / "Owned_Rows.json", rows)
    save(ROOT / "Plan.json", dict(tables=changes, protected=protected, sql=str(MIGRATION),
        sql_sha256=sha(MIGRATION.read_bytes()), spell_id=SPELL, baseline_all_dk_races=True,
        source_build_required=True, client_runtime_tested=False))
    print(json.dumps(dict(prepared=True, spell=SPELL, dbc_files=len(changes), owned_rows=5)))


if __name__ == "__main__":
    assert __debug__
    main()
