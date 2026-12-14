// Compile and exercise the actual module callbacks; only the surrounding server APIs are fixtures.
#include <cstdio>
#include <cstdlib>
#include "../src/mod_loot_beam.cpp"

unsigned checks = 0;
void Check(bool result, char const* message)
{
    if (!result) { std::fprintf(stderr, "FAIL: %s\n", message); std::exit(1); }
    ++checks;
}

int main()
{
    LootBeamUnitScript script;
    LootBeamWorldScript world;
    world.OnAfterConfigLoad(false);
    Check(UnitUpdateFieldFlags[UNIT_FIELD_PADDING] == UF_FLAG_PUBLIC, "startup publishes creature slot");
    Creature corpse;
    Player a{1}, b{2};
    corpse.loot.items = {{2}, {3}};
    Check(ViewerHint(&corpse, &a) == 5, "epic present before opening loot");
    corpse.loot.items[1].is_looted = true;
    Check(ViewerHint(&corpse, &a) == 2, "quality decreases after partial looting");
    corpse.loot.items[0].is_looted = true;
    corpse.loot.gold = 1;
    Check(ViewerHint(&corpse, &a) == 9, "money-only colour");
    b.allowed = false;
    Check(ViewerHint(&corpse, &b) == 0, "native loot eligibility respected");
    b.allowed = true;
    corpse.loot.items = {{3}};
    corpse.loot.gold = 0;
    corpse.loot.items[0].rollWinnerGUID = 1;
    Check(ViewerHint(&corpse, &a) == 5 && ViewerHint(&corpse, &b) == 0, "roll winner ownership");
    corpse.loot.items[0].rollWinnerGUID = 0;
    Group group; group.method = ROUND_ROBIN;
    a.group = b.group = &group; corpse.loot.roundRobinPlayer = 1;
    Check(ViewerHint(&corpse, &a) == 5 && ViewerHint(&corpse, &b) == 0, "round robin normal item");
    group.method = FREE_FOR_ALL;
    corpse.loot.items[0].is_underthreshold = true;
    Check(ViewerHint(&corpse, &b) == 5, "FFA ignores round robin");
    group.method = GROUP_LOOT;
    corpse.loot.items[0].is_underthreshold = false;
    corpse.loot.items[0].is_blocked = true;
    Check(ViewerHint(&corpse, &b) == 5, "pending group roll stays visible");
    corpse.loot.items[0].is_blocked = false;
    corpse.loot.items[0].freeforall = true;
    QuestItemList personal{{0}};
    corpse.loot.ffa[1] = &personal;
    Check(ViewerHint(&corpse, &a) == 5 && ViewerHint(&corpse, &b) == 0, "personal FFA lists");
    personal[0].is_looted = true;
    Check(ViewerHint(&corpse, &a) == 0, "personal FFA already taken");
    personal[0].is_looted = false;
    corpse.loot.ffa.clear(); corpse.loot.items.clear(); corpse.loot.quest_items = {{3}};
    corpse.loot.quest[1] = &personal;
    Check(ViewerHint(&corpse, &a) == 5 && ViewerHint(&corpse, &b) == 0, "personal quest lists");
    corpse.loot.quest.clear(); corpse.loot.quest_items.clear(); corpse.loot.items = {{3}};
    corpse.loot.items[0].conditions = {1}; corpse.loot.conditional[1] = &personal;
    Check(ViewerHint(&corpse, &a) == 5 && ViewerHint(&corpse, &b) == 0, "conditional lists");
    corpse.loot.items[0].onlyViewer = 2;
    Check(ViewerHint(&corpse, &a) == 0, "changed item eligibility rechecked");
    corpse.loot.items = {{4}}; corpse.loot.conditional.clear();
    Check(ViewerHint(&corpse, &a) == 8, "invalid high quality clamped");
    corpse.loot.roundRobinPlayer = 0;
    script.OnUnitDeath(&corpse, nullptr);
    auto first = corpse.hint;
    Check(corpse.dynamicFlagRefreshes == 1, "initial hint also refreshes per-viewer lootability");
    script.OnUnitUpdate(&corpse, 50);
    Check(corpse.dynamicFlagRefreshes == 1, "no redundant eligibility refresh within one second");
    ++GameTime::seconds;
    script.OnUnitUpdate(&corpse, 50);
    Check(corpse.hint != first && corpse.dynamicFlagRefreshes == 2,
        "periodic refresh includes per-viewer lootability and colour");
    ByteBuffer buffer; BuildValuesCachePosPointers positions; positions.other[UNIT_FIELD_PADDING] = 123;
    a.allowed = true; b.allowed = false;
    script.OnPatchValuesUpdate(&corpse, buffer, positions, &a);
    Check(buffer.patched[123] == 8, "cached packet patched for owner");
    script.OnPatchValuesUpdate(&corpse, buffer, positions, &b);
    Check(buffer.patched[123] == 0, "same cached packet patched for nonowner");
    corpse.alive = true; script.OnUnitUpdate(&corpse, 50);
    Check(corpse.hint == 0, "respawn clears hint");
    corpse.alive = false; corpse.bot = true; script.OnUnitDeath(&corpse, nullptr);
    Check(corpse.hint == 0 && ViewerHint(&corpse, &a) == 0, "NPCBot corpse excluded");
    Unit player; script.OnUnitUpdate(&player, 50);
    Check(!script.ShouldTrackValuesUpdatePosByIndex(&player, 0, UNIT_FIELD_PADDING), "player padding untouched");
    corpse.bot = false; config.enabled = false;
    UnitUpdateFieldFlags[UNIT_FIELD_PADDING] = 99;
    world.OnAfterConfigLoad(true); script.OnUnitDeath(&corpse, nullptr);
    Check(corpse.hint == 0 && ViewerHint(&corpse, &a) == 0 && UnitUpdateFieldFlags[UNIT_FIELD_PADDING] == 99,
        "disabled/reload avoids live visibility-table mutation");
    std::printf("PASS: %u production module eligibility/cache/respawn/config policies\n", checks);
}
