"""Author additive native DBC rows, narrow Wraith revisions and baseline SQL."""
from pathlib import Path
import copy
import json
import sys
from control_audit import shared, ROOT, DELIVERY, REPO

DBC, Effective, CLIENTS, SERVERS = shared.DBC, shared.Effective, shared.CLIENTS, shared.SERVERS
save, load, sha, lease, publisher = shared.save, shared.load, shared.sha, shared.lease, shared.publisher
GRASP, PULL, TENDRIL, HOOK, WRAITH = 979610, 979611, 979612, 979613, 979600
STUN = 979614
TABLES = ("Spell", "SkillLineAbility", "SpellVisual", "SpellVisualKit", "SpellChainEffects", "SoundEntries")
MIGRATION = REPO / "data/sql/updates/pending_db_world/rev_20261009180000_dk_control_zz_custom.sql"
SOUND_SOURCE = Path(r"F:\Downloads\Spell_DK_WrathWalk_Cast01.ogg")
SOUND_MEMBER = r"Sound\Spells\Custom\Spell_DK_WrathWalk_Cast01.ogg"
REVISIONS = {"Spell": {WRAITH}, "SpellVisual": {WRAITH}, "SpellVisualKit": {WRAITH+1}}


def blank(table):
    return {name: "" if kind == "string" else 0.0 if kind == "float" else 0 for name, kind, _ in table.fields}


def author(tables):
    base = blank(tables["Spell"])
    base.update(Attributes=0x10, CastingTimeIndex=1, ProcChance=101, BaseLevel=1, SpellLevel=1,
                PowerType=6, EquippedItemClass=-1, SpellClassSet=15, SchoolMask=32,
                StartRecoveryCategory=133, StartRecoveryTime=1500, PreventionType=1)
    base.update({"Effect[0]":3, "EffectDieSides[0]":1, "EffectChainAmplitude[0]":1.0})
    for field in ("Name", "Description"):
        base[field+"_Lang_Mask"] = 16712190
    grasp = dict(base, ID=GRASP, RangeIndex=4, RecoveryTime=45000, SpellIconID=4870)
    grasp.update({"ImplicitTargetA[0]":25, "Name_Lang[0]":"Gorefiend's Grasp",
        "Description_Lang[0]":"Shadowy tendrils coil around all enemies within 20 yards of a hostile or friendly "
        "target, pulling them to the target's location. Requires line of sight. Respects Death Grip's pull restrictions."})

    pull = copy.deepcopy(tables["Spell"].rows[49560])
    pull.update(ID=PULL, RuneCostID=0, RecoveryTime=0, CategoryRecoveryTime=0, DurationIndex=0,
                SpellClassSet=0, SpellIconID=1)
    for name, _, _ in tables["Spell"].fields:
        if (name.startswith(("Effect", "ImplicitTarget")) and name.endswith(("[1]", "[2]"))) or name.startswith("SpellClassMask"):
            pull[name] = 0
        if name.startswith(("Description_Lang[", "AuraDescription_Lang[", "NameSubtext_Lang[")):
            pull[name] = ""
    pull["EffectBasePoints[0]"] = 0
    pull["ImplicitTargetB[0]"] = 87  # Preserve the explicit anchor destination.
    pull["Name_Lang[0]"] = "Gorefiend's Grasp - Pull"

    tendril = dict(base, ID=TENDRIL, RangeIndex=13, Attributes=0x180, AttributesExC=0x70000,
                   SpellClassSet=0, StartRecoveryCategory=0, StartRecoveryTime=0, SpellIconID=1)
    tendril.update({"ImplicitTargetA[0]":25, "SpellVisualID[0]":TENDRIL,
                    "Name_Lang[0]":"Gorefiend's Grasp - Tendril"})
    hook = dict(base, ID=HOOK, RangeIndex=35, RecoveryTime=30000, SpellIconID=5827, Speed=30.0)
    hook.update({"Effect[0]":96, "ImplicitTargetA[0]":6, "SpellVisualID[0]":HOOK,
        "Name_Lang[0]":"Gravehook", "Description_Lang[0]":"Fire a spectral chain into an enemy up to 35 yards "
        "away, pulling yourself toward them and stunning them for 1 sec if they can be stunned. "
        "Requires line of sight and a clear path."})
    stun = dict(base, ID=STUN, RangeIndex=13, DurationIndex=36, Mechanic=12, SpellIconID=5827,
                Attributes=0x180, StartRecoveryCategory=0, StartRecoveryTime=0)
    stun.update({"Effect[0]":6, "EffectAura[0]":12, "EffectMechanic[0]":12,
                 "ImplicitTargetA[0]":6, "Name_Lang[0]":"Gravehook - Stun", "AuraDescription_Lang[0]":"Stunned."})
    wraith = dict(tables["Spell"].rows[WRAITH], RecoveryTime=45000)
    wraith["Description_Lang[0]"] = ("Sidestep into the Shadowlands, removing all root effects and increasing "
        "your movement speed by $s1% for $d. You can move while channeling. "
        "Casting a spell or starting a melee attack cancels the effect.")
    wraith["AuraDescription_Lang[0]"] = "Movement speed increased by $s1%. Casting or starting a melee attack cancels this effect."

    abilities = [dict(tables["SkillLineAbility"].rows[17559], ID=i, Spell=i, ClassMask=32,
                      RaceMask=0, AcquireMethod=0, MinSkillLineRank=0) for i in (GRASP, HOOK)]
    chain = dict(tables["SpellChainEffects"].rows[764], ID=HOOK, Alpha=170, Red=145, Green=195, Blue=255,
                 SegDelay=0, SegDuration=1200)
    hook_kit = dict(tables["SpellVisualKit"].rows[11137], ID=HOOK)
    hook_kit["CharParamZero[0]"] = float(HOOK)
    beam_kit = dict(tables["SpellVisualKit"].rows[10054], ID=TENDRIL, AnimID=-1)
    hook_visual = dict(tables["SpellVisual"].rows[12058], ID=HOOK, CastKit=HOOK)
    beam_visual = dict(tables["SpellVisual"].rows[10906], ID=TENDRIL, CastKit=TENDRIL, ImpactKit=0, StateKit=0)
    channel_kit = dict(tables["SpellVisualKit"].rows[WRAITH+1], AnimID=193)
    sound_kit = dict(channel_kit, ID=WRAITH+2, AnimID=-1, SoundID=WRAITH)
    wraith_visual = dict(tables["SpellVisual"].rows[WRAITH], CastKit=WRAITH+2)
    sound = blank(tables["SoundEntries"])
    sound.update(ID=WRAITH, SoundType=1, Name="Wraith Walk - Quiet Cast", DirectoryBase=r"Sound\Spells\Custom",
                 Volumefloat=0.25, MinDistance=5.0, DistanceCutoff=25.0)
    sound["File[0]"] = SOUND_SOURCE.name
    sound["Freq[0]"] = 1
    return dict(Spell=[grasp,pull,tendril,hook,stun,wraith], SkillLineAbility=abilities,
        SpellVisual=[hook_visual,beam_visual,wraith_visual],
        SpellVisualKit=[hook_kit,beam_kit,channel_kit,sound_kit], SpellChainEffects=[chain], SoundEntries=[sound])


def merge(label, name, raw, rows, source, target, kind):
    table = DBC(name, raw)
    baseline_path = ROOT / "Revision_Baseline.json"
    baselines = load(baseline_path) if baseline_path.exists() else {}
    for row in rows:
        identity = row["ID"]
        if identity in table.rows and table.rows[identity] != row:
            assert identity in REVISIONS.get(name, set()), (label, name, identity, "ID collision")
            assert table.rows[identity] == baselines[name][str(identity)], (label, name, identity, "revision drift")
        if table.rows.get(identity) != row:
            table.put(row)
    encoded = table.encode()
    check = DBC(name, encoded)
    owned = {r["ID"] for r in rows}
    assert all(check.records[i] == record for i,record in table.original_records.items() if i not in owned)
    assert bytes(check.strings).startswith(bytes(DBC(name, raw).strings))
    assert all(check.rows[r["ID"]] == r for r in rows)
    path = ROOT / "DBCs" / (name+"_"+sha(encoded)+".dbc")
    publisher.install_bytes(path, encoded)
    return dict(label=label, table=name, kind=kind, source=source, target=str(target),
        member="DBFilesClient\\"+name+".dbc", before_sha256=sha(raw), sha256=sha(encoded), path=str(path),
        owned_ids=list(owned), unrelated_records_exact=True)


def sql(rows, fields):
    columns = [r["Field"] for r in shared.query("SHOW COLUMNS FROM spell_dbc")]
    assert len(columns) == len(fields) == 234
    ids = ",".join(str(r["ID"]) for r in rows["Spell"])
    text = "-- Baseline DK control abilities, plus the reviewed Wraith Walk revision.\nSTART TRANSACTION;\n"
    text += f"DELETE FROM `spell_dbc` WHERE `ID` IN ({ids});\n"
    text += "INSERT INTO `spell_dbc` ("+", ".join("`"+x+"`" for x in columns)+") VALUES\n"
    text += ",\n".join("("+", ".join(shared.literal(row[f[0]]) for f in fields)+")" for row in rows["Spell"])+";\n"
    text += f"DELETE FROM `spell_script_names` WHERE `spell_id` IN ({GRASP},{PULL},{HOOK});\n"
    text += "INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES\n"
    text += f"({GRASP}, 'spell_dk_gorefiends_grasp_custom'),\n({PULL}, 'spell_dk_death_grip'),\n({HOOK}, 'spell_dk_gravehook');\n"
    text += f"DELETE FROM `playercreateinfo_spell_custom` WHERE `Spell` IN ({GRASP},{HOOK}) AND `classmask` = 32;\n"
    text += "INSERT INTO `playercreateinfo_spell_custom` (`racemask`, `classmask`, `Spell`, `Note`) VALUES\n"
    text += f"(0, 32, {GRASP}, 'Death Knight baseline Gorefiends Grasp - every race'),\n"
    text += f"(0, 32, {HOOK}, 'Death Knight baseline Gravehook - every race');\n"
    text += f"-- Use the ordinary single-use 45 second cooldown; no independent charge pool.\nDELETE FROM `spell_charge_cooldowns` WHERE `spell` = {WRAITH};\nCOMMIT;\n"
    publisher.install_bytes(MIGRATION, text.encode())


def main():
    assert not (ROOT / "Plan.json").exists(), "Do not replace reviewed evidence"
    assert not shared.query(f"SELECT ID FROM spell_dbc WHERE ID BETWEEN {GRASP} AND {STUN}")
    assert not shared.query(f"SELECT spell_id FROM spell_script_names WHERE ABS(spell_id) BETWEEN {GRASP} AND {STUN}")
    rows, changes, protected = None, [], []
    with lease("client-archive-write"), lease("server-dbc-write"):
        for label, client in CLIENTS.items():
            with Effective(client) as effective:
                tables = {name: DBC(name, effective.read("DBFilesClient\\"+name+".dbc")[0]) for name in TABLES}
                if rows is None:
                    rows = author(tables)
                    save(ROOT / "Revision_Baseline.json", {name:{i:tables[name].rows[i] for i in ids}
                        for name,ids in REVISIONS.items()})
                    sql(rows, tables["Spell"].fields)
                for name in TABLES:
                    raw, source = effective.read("DBFilesClient\\"+name+".dbc")
                    changes.append(merge(label,name,raw,rows[name],source,client/"Data/Patch-I.mpq","client"))
                for member in (r"DBFilesClient\CreatureDisplayInfo.dbc", r"DBFilesClient\ItemDisplayInfo.dbc",
                    r"DBFilesClient\SpellIcon.dbc",r"Interface\Icons\ability_deathknight_aoedeathgrip.blp",
                    r"Interface\Icons\ability_rogue_grapplinghook.blp"):
                    raw, source = effective.read(member)
                    assert raw, (label,member)
                    protected.append(dict(label=label,member=member,source=source,sha256=sha(raw)))
        for label, server in SERVERS.items():
            for name in TABLES:
                path = server/"Data/dbc"/(name+".dbc")
                source = path
                if not source.exists():
                    assert label == "repack_updates" and name in ("SpellChainEffects", "SoundEntries")
                    source = SERVERS["dinklepack"]/"Data/dbc"/(name+".dbc")
                change = merge(label,name,source.read_bytes(),rows[name],str(source),path,"server")
                change["target_existed"] = path.exists()
                changes.append(change)
    sound = SOUND_SOURCE.read_bytes()
    assert sound[:4] == b"OggS" and b"vorbis" in sound
    path = ROOT / "Assets" / SOUND_MEMBER
    publisher.install_bytes(path, sound)
    save(ROOT / "Owned_Rows.json", rows)
    save(ROOT / "Plan.json", dict(tables=changes,protected=protected,sql=str(MIGRATION),
        sql_sha256=sha(MIGRATION.read_bytes()), assets=[dict(member=SOUND_MEMBER,path=str(path),sha256=sha(sound))],
        baseline_all_dk_races=True, spectral_kit_979600_unchanged=True, gameplay_verified=False))
    print("Prepared",len(changes),"DBC merges; all existing rows preserved except three owned Wraith revisions")


if __name__ == "__main__":
    main()
