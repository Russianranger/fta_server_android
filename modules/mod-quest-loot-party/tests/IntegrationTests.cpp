// Actual module callbacks and extracted core methods; surrounding APIs are fixtures.
#include <cstdlib>
#include <iostream>
#include "../src/qlp_main.cpp"
#include "../../mod-loot-beam/src/mod_loot_beam.cpp"
#include "CoreMethods.h"

namespace
{
    unsigned Checks = 0;

    void Check(bool result, char const* message)
    {
        if (!result)
        {
            std::cerr << "FAIL: " << message << '\n';
            std::exit(1);
        }
        ++Checks;
    }

    void Take(Player& player, Creature& corpse, uint8 slot = 0)
    {
        InventoryResult result;
        Check(player.StoreLootItem(slot, &corpse.loot, result) && result == EQUIP_ERR_OK, "loot succeeds");
    }

    void PartyCase(LootMethod method, bool reverse)
    {
        Group group;
        group.method = method;
        Player first{reverse ? 2u : 1u, &group}, second{reverse ? 1u : 2u, &group};
        Player noQuest{3, &group};
        noQuest.quest = false;
        Creature corpse;
        corpse.group = &group;
        corpse.recipient = &first;
        corpse.loot.quest_items.push_back(LootItem{});
        corpse.loot.FillQuestLoot(&first);
        corpse.loot.FillQuestLoot(&second);
        corpse.loot.FillQuestLoot(&noQuest);
        Check(corpse.loot.unlootedCount == 2, "one remaining copy per eligible player");
        Check(ViewerHint(&corpse, &first) == 2 && ViewerHint(&corpse, &second) == 2,
            "both eligible viewers see common-quality quest loot");
        Check(ViewerHint(&corpse, &noQuest) == 0, "no quest means no personal beam hint");

        Take(first, corpse);
        Check(first.inventory[1] == 1 && second.inventory[1] == 0, "no remote party item grant");
        Check(corpse.loot.unlootedCount == 1 && !corpse.loot.quest_items[0].is_looted,
            "first pickup preserves the second player's copy");
        Check(!first.isAllowedToLoot(&corpse) && second.isAllowedToLoot(&corpse),
            "native lootability diverges for the two players");
        Check(ViewerHint(&corpse, &first) == 0 && ViewerHint(&corpse, &second) == 2,
            "first beam clears while the second retains its colour");

        LootBeamUnitScript beam;
        ByteBuffer packet;
        BuildValuesCachePosPointers positions;
        positions.other[UNIT_FIELD_PADDING] = 100;
        beam.OnPatchValuesUpdate(&corpse, packet, positions, &first);
        Check(packet.patched[100] == 0, "cached packet patched to empty for the first viewer");
        beam.OnPatchValuesUpdate(&corpse, packet, positions, &second);
        Check(packet.patched[100] == 2, "same cached packet retains the other viewer's item");

        InventoryResult result;
        Check(!first.StoreLootItem(0, &corpse.loot, result) && corpse.loot.unlootedCount == 1,
            "repeated pickup cannot duplicate or decrement a second time");
        second.full = true;
        second.StoreLootItem(0, &corpse.loot, result);
        Check(result == EQUIP_ERR_INVENTORY_FULL && corpse.loot.unlootedCount == 1 &&
            ViewerHint(&corpse, &second) == 2, "full bag preserves copy and beam");
        second.full = false;
        Take(second, corpse);
        Check(second.inventory[1] == 1 && corpse.loot.isLooted(), "last eligible pickup empties corpse");
        Check(ViewerHint(&corpse, &first) == 0 && ViewerHint(&corpse, &second) == 0, "both hints clear");
    }

    void RaidMultiDropCase(LootMethod method, uint32 id)
    {
        Group group;
        group.method = method;
        std::vector<Player> players(40);
        for (unsigned i = 0; i < players.size(); ++i)
        {
            players[i].guid = i + 1;
            players[i].group = &group;
        }
        Creature corpse;
        corpse.group = &group;
        corpse.recipient = &players[0];
        LootItem item;
        item.itemid = id;
        item.needs_quest = false;
        // The separately verified AQ migration sets native ITEM_FLAG_MULTI_DROP.
        item.freeforall = true;
        if (id != 21024)
            item.conditions.push_back(1);
        objectManager.items[id] = {1};
        corpse.loot.items.push_back(item);
        for (Player& player : players)
            corpse.loot.FillFFALoot(&player);
        Check(corpse.loot.unlootedCount == 40, "native multi-drop creates 40 independent raid copies");
        if (!item.conditions.empty())
        {
            Player ineligible{41, &group};
            ineligible.conditionEligible = false;
            Check(!corpse.loot.FillFFALoot(&ineligible) && ViewerHint(&corpse, &ineligible) == 0,
                "AQ quest/Agent conditions exclude ineligible raid members");
        }
        for (unsigned i = 0; i < players.size(); ++i)
        {
            Player& player = players[39 - i];
            Check(ViewerHint(&corpse, &player) == 2, "remaining raid member retains a quest-material beam");
            Take(player, corpse);
            Check(player.inventory[id] == 1 && corpse.loot.unlootedCount == 39 - i,
                "raid pickup consumes only this member's copy");
            Check(ViewerHint(&corpse, &player) == 0, "raid member's beam clears after their own pickup");
            InventoryResult result;
            Check(!player.StoreLootItem(0, &corpse.loot, result), "raid member cannot loot twice");
        }
        Check(corpse.loot.isLooted(), "last of 40 pickups fully depletes the corpse");
    }
}

int main()
{
    PlayerLootParty party;
    QuestLootPartyWorldScript world;
    LootBeamWorldScript beamWorld;
    world.OnAfterConfigLoad(false);
    beamWorld.OnAfterConfigLoad(false);
    scriptManager.fill = [&](Player* player, LootItem& item) { party.OnPlayerBeforeFillQuestLootItem(player, item); };

    for (LootMethod method : {FREE_FOR_ALL, ROUND_ROBIN, MASTER_LOOT, GROUP_LOOT, NEED_BEFORE_GREED})
        for (bool reverse : {false, true})
            PartyCase(method, reverse);

    for (bool enabled : {false, true})
    {
        configuration.values["QuestParty.Enable"] = enabled;
        world.OnAfterConfigLoad(true);
        for (LootMethod method : {FREE_FOR_ALL, ROUND_ROBIN, MASTER_LOOT, GROUP_LOOT, NEED_BEFORE_GREED})
            for (uint32 id : {20384u, 21024u, 21103u})
                RaidMultiDropCase(method, id);
    }

    Group group;
    Player a{1, &group}, b{2, &group};
    Creature corpse;
    corpse.group = &group;
    corpse.recipient = &a;
    corpse.loot.quest_items.push_back(LootItem{});
    configuration.values["QuestParty.Enable"] = false;
    world.OnAfterConfigLoad(true);
    corpse.loot.FillQuestLoot(&a);
    configuration.values["QuestParty.Enable"] = true;
    world.OnAfterConfigLoad(true);
    corpse.loot.FillQuestLoot(&b);
    Check(!corpse.loot.quest_items[0].freeforall && corpse.loot.unlootedCount == 1,
        "enabling after a shared copy was counted preserves shared counter");
    Take(a, corpse);
    Check(corpse.loot.isLooted() && ViewerHint(&corpse, &b) == 0,
        "old shared corpse remains single-pickup after enable");

    Creature personal;
    personal.group = &group;
    personal.recipient = &a;
    personal.loot.quest_items.push_back(LootItem{});
    personal.loot.FillQuestLoot(&a);
    configuration.values["QuestParty.Enable"] = false;
    world.OnAfterConfigLoad(true);
    personal.loot.FillQuestLoot(&b);
    Check(personal.loot.quest_items[0].freeforall && personal.loot.unlootedCount == 2,
        "disabling cannot remove an already-personal copy");
    Take(a, personal);
    Take(b, personal);
    Check(personal.loot.isLooted(), "existing personal copies deplete correctly after disable");
    configuration.values["QuestParty.Enable"] = true;
    world.OnAfterConfigLoad(true);

    for (uint32 id : {1u, 2u, 3u, 4u, 999u})
    {
        LootItem item;
        item.itemid = id;
        party.OnPlayerBeforeFillQuestLootItem(&a, item);
        Check(item.freeforall == (id == 1), "only existing common-quality templates are changed");
    }

    Creature mixed;
    mixed.group = &group;
    mixed.recipient = &a;
    mixed.loot.quest_items.push_back(LootItem{});
    LootItem epic;
    epic.itemid = 3;
    epic.needs_quest = false;
    epic.is_underthreshold = false;
    mixed.loot.items.push_back(epic);
    mixed.loot.unlootedCount = 1;
    mixed.loot.FillQuestLoot(&a);
    mixed.loot.FillQuestLoot(&b);
    Check(!mixed.loot.items[0].freeforall && ViewerHint(&mixed, &b) == 5, "normal equipment is not copied");
    mixed.loot.items[0].is_looted = true;
    --mixed.loot.unlootedCount;
    Check(ViewerHint(&mixed, &b) == 2, "beam drops to remaining quest-item quality");
    Take(a, mixed, 1);
    b.quest = false;
    Check(ViewerHint(&mixed, &b) == 0, "abandoned quest hides the remaining personal hint");
    b.quest = true;
    b.needed = b.inventory[1];
    Check(ViewerHint(&mixed, &b) == 0, "quest fulfilled elsewhere hides the remaining hint");
    b.needed = 10;
    Group unrelated;
    b.group = &unrelated;
    Check(ViewerHint(&mixed, &b) == 0, "leaving the owning group removes loot access");
    b.group = &group;
    Check(ViewerHint(&mixed, &b) == 2, "eligible group member still has the unlooted copy");
    mixed.loot.quest_items[0].conditionAllowed = false;
    Check(ViewerHint(&mixed, &b) == 0, "changed conditions are rechecked for beam colour");
    mixed.loot.quest_items[0].conditionAllowed = true;

    Creature solo;
    Player soloPlayer{10};
    solo.recipient = &soloPlayer;
    solo.loot.quest_items.push_back(LootItem{});
    solo.loot.FillQuestLoot(&soloPlayer);
    Take(soloPlayer, solo);
    Check(solo.loot.isLooted() && soloPlayer.inventory[1] == 1, "solo loot still consumes exactly one copy");

    LootBeamUnitScript beam;
    beam.OnUnitUpdate(&mixed, 50);
    Check(mixed.refreshes == 1, "initial beam refresh dirties native lootability");
    beam.OnUnitUpdate(&mixed, 50);
    Check(mixed.refreshes == 1, "same-second update does not flood dynamic flags");
    ++GameTime::seconds;
    beam.OnUnitUpdate(&mixed, 50);
    Check(mixed.refreshes == 2, "open loot windows receive periodic lootability updates");
    configuration.values["LootBeam.Enable"] = false;
    beamWorld.OnAfterConfigLoad(true);
    Check(ViewerHint(&mixed, &b) == 0, "server beam disable hides hints without changing loot");
    Take(b, mixed, 1);
    Check(mixed.loot.isLooted(), "quest looting still works with beams disabled");

    Player login{20};
    party.OnPlayerLogin(&login);
    Check(login.session.messages == 1, "configured announcement uses module strings");
    objectManager.strings = false;
    party.OnPlayerLogin(&login);
    Check(login.session.messages == 1, "missing announcement SQL is safe");
    objectManager.strings = true;
    configuration.values["QuestParty.Message"] = false;
    world.OnAfterConfigLoad(true);
    party.OnPlayerLogin(&login);
    Check(login.session.messages == 1, "announcement can be disabled independently");
    Check(scriptManager.lootHooks >= 25, "normal core pickup hooks still run");
    std::cout << "PASS: " << Checks << " quest-party/core/beam checks\n";
}
