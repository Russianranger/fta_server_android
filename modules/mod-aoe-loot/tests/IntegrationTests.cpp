// Execute the production modules against observable inventory/loot/award boundaries.
// The full server build separately verifies these boundaries against the real core API.
#include "Fixture.h"
#include "../src/aoe_loot.cpp"
#include "../../mod-junk-to-gold/src/mod_junk_to_gold.cpp"

#include <cstdlib>
#include <iostream>

namespace
{
    uint32 Checks = 0;

    void Check(bool condition, char const* message)
    {
        ++Checks;
        if (!condition)
        {
            std::cerr << "FAIL: " << message << '\n';
            std::exit(1);
        }
    }

    struct Fixture
    {
        Player player;
        Player other;
        Map map;
        Creature main;
        Creature source;
        Group group;
        AoeLootPlayerScript aoe;
        JunkToGoldPlayerScript junk;

        Fixture()
        {
            ObjectManagerInstance.templates.clear();
            ObjectManagerInstance.templates[1] = ItemTemplate{};
            ObjectManagerInstance.templates[2] = ItemTemplate{};
            ObjectManagerInstance.templates[2].ItemId = 2;
            ObjectManagerInstance.templates[2].Quality = 1;
            ScriptManagerInstance = {};
            ChallengesInstance = {};
            CharacterDatabase = {};
            ConfigManagerInstance = {};
            auto aoeConfig = std::make_shared<AoeLoot::Settings>();
            aoeConfig->enabled = true;
            AoeLoot::Config.store(aoeConfig);
            auto junkConfig = std::make_shared<JunkToGold::Settings>();
            junkConfig->enabled = true;
            JunkToGold::Config.store(junkConfig);
            player.map = &map;
            other.map = &map;
            map.players = {{&player}, {&other}};
            other.guid = ObjectGuid{2};
            main.guid = ObjectGuid{1000};
            source.guid = ObjectGuid{1001};
            main.recipient = &player;
            source.recipient = &player;
            main.loot.sourceWorldObjectGUID = main.guid;
            source.loot.sourceWorldObjectGUID = source.guid;
            main.loot.loot_type = LOOT_CORPSE;
            main.loot.goldProcessedByScript = true;
            main.loot.gold = 10;
            source.loot.gold = 20;
            source.distance = 10.0f;
            player.lootGuid = main.guid;
            map.corpses[main.guid] = &main;
            map.corpses[source.guid] = &source;
            group.first.player = &player;
        }

        void Grouped(LootMethod method)
        {
            group.method = method;
            player.group = &group;
            main.group = &group;
            source.group = &group;
        }

        static void AddRegular(Loot& loot, uint32 entry = 1)
        {
            LootItem item;
            item.itemid = entry;
            item.itemIndex = uint32(loot.items.size());
            item.randomPropertyId = 73;
            item.randomSuffix = 19;
            item.allowedGUIDs.insert(ObjectGuid{1});
            loot.items.push_back(item);
            ++loot.unlootedCount;
        }

        void AddQuest(bool ffa = false)
        {
            LootItem item;
            item.itemid = 2;
            item.freeforall = ffa;
            item.needs_quest = true;
            source.loot.quest_items.push_back(item);
            source.loot.quest[player.guid] = std::make_unique<std::vector<QuestItem>>(1);
            ++source.loot.unlootedCount;
            player.quests.insert(2);
            if (ffa)
            {
                source.loot.quest[other.guid] = std::make_unique<std::vector<QuestItem>>(1);
                ++source.loot.unlootedCount;
            }
        }

        Item* AddInventory(uint32 count, uint64 guid = 3000, uint8 slot = 23)
        {
            auto item = std::make_unique<Item>();
            item->count = count;
            item->guid = ObjectGuid{guid};
            item->owner = player.guid;
            item->slot = slot;
            Item* result = item.get();
            player.inventory[item->guid] = std::move(item);
            return result;
        }

        void Open() { aoe.OnPlayerBeforeSendLoot(&player, main.guid, &main.loot); }
        void Queue(Item* item, uint32 count)
        {
            junk.OnPlayerLootItem(&player, item, count, source.guid);
        }
        void Flush() { junk.OnPlayerUpdate(&player, 50); }
    };

    void TestCommandLifetime()
    {
        Fixture f;
        ChatHandler handler(&f.player.session);
        auto verify = [&](CommandScript& script, char const* name, auto enabled)
        {
            auto commands = script.GetCommands();
            Check(commands.size() == 1 && std::string(commands.front().name) == name,
                "module exposes the expected command root");
            auto const* children = commands.front().children;
            Check(children && children->size() == 2, "command children survive GetCommands returning");
            Check(script.GetCommands().front().children == children, "command child storage has stable lifetime");
            Check(std::string((*children)[0].name) == "on" && std::string((*children)[1].name) == "off" &&
                (*children)[0].handler && (*children)[1].handler, "native command names and handlers stay valid");
            Check((*children)[1].handler(&handler) && !enabled(), "registered off command changes preference");
            Check((*children)[0].handler(&handler) && enabled(), "registered on command changes preference");
        };
        AoeLootCommandScript aoe;
        verify(aoe, "aoeloot", [&]
        {
            auto state = f.player.CustomData.Get<AoeLoot::Preference>(AoeLoot::PreferenceKey);
            return !state || state->enabled;
        });
        JunkToGoldCommandScript junk;
        verify(junk, "junktogold", [&]
        {
            auto state = f.player.CustomData.Get<JunkToGold::State>(JunkToGold::StateKey);
            return !state || state->enabled;
        });
    }

    void TestAoeRights()
    {
        {
            Fixture f;
            Fixture::AddRegular(f.source.loot);
            f.Open();
            Check(f.main.loot.gold == 30 && f.main.loot.items.size() == 1, "combine ordinary corpse loot");
            Check(f.main.loot.items[0].randomPropertyId == 73 && f.main.loot.items[0].randomSuffix == 19,
                "retain random item properties");
            Check(f.main.loot.items[0].allowedGUIDs.count(f.player.guid), "retain BOP trade looters");
            Check(!f.source.lootable && f.source.skinnable && f.source.removals == 1, "native empty-corpse cleanup");
            Check(f.player.wallet == 0, "AOE leaves gold payout to the core/NPCBot share handler");
            f.Open();
            Check(f.main.loot.gold == 30 && f.main.loot.items.size() == 1, "repeat open cannot duplicate loot");
        }
        for (uint32 scenario = 0; scenario < 10; ++scenario)
        {
            Fixture f;
            if (scenario == 0)
                f.main.distance = 6;
            if (scenario == 1)
                f.player.alive = false;
            if (scenario == 2)
                f.player.flags = PLAYER_FLAGS_NO_PLAY_TIME;
            if (scenario == 3)
                f.source.recipient = &f.other;
            if (scenario == 4)
                f.source.phase = false;
            if (scenario == 5)
                f.source.los = false;
            if (scenario == 6)
                f.source.bot = true;
            if (scenario == 7)
                f.source.pet = true;
            if (scenario == 8)
                f.source.loot.loot_type = LOOT_SKINNING;
            if (scenario == 9)
                ScriptManagerInstance.denied.insert(f.source.guid);
            f.Open();
            Check(f.source.loot.gold == 20 && f.main.loot.gold == 10, "reject inaccessible or inappropriate corpse");
        }
        for (uint32 scenario = 0; scenario < 3; ++scenario)
        {
            Fixture f;
            if (scenario == 0)
                f.other.lootGuid = f.main.guid;
            if (scenario == 1)
                f.other.lootGuid = f.source.guid;
            if (scenario == 2)
                f.player.CustomData.GetDefault<AoeLoot::Preference>(AoeLoot::PreferenceKey)->enabled = false;
            f.Open();
            Check(f.source.loot.gold == 20, "do not change an existing window or disabled preference");
        }
        {
            Fixture f;
            f.source.distance = 56;
            f.Open();
            Check(f.source.loot.gold == 20, "range uses the player's distance");
            f.source.distance = 54;
            f.Open();
            Check(f.source.loot.gold == 0, "55-yard range accepts nearby corpses");
        }
    }

    void TestGroupsAndLimits()
    {
        for (LootMethod method : {FREE_FOR_ALL, ROUND_ROBIN, MASTER_LOOT, GROUP_LOOT, NEED_BEFORE_GREED})
        {
            Fixture f;
            f.Grouped(method);
            Fixture::AddRegular(f.source.loot);
            f.source.loot.roundRobinPlayer = f.player.guid;
            f.main.loot.roundRobinPlayer = f.player.guid;
            f.Open();
            Check(f.main.loot.items.size() == 1, "NPCBot-containing groups collect the owner's ordinary loot");
        }
        for (LootMethod method : {ROUND_ROBIN, MASTER_LOOT, GROUP_LOOT, NEED_BEFORE_GREED})
        {
            Fixture f;
            f.Grouped(method);
            Fixture::AddRegular(f.source.loot);
            f.source.loot.roundRobinPlayer = f.other.guid;
            f.Open();
            Check(f.main.loot.items.empty() && !f.source.loot.items[0].is_looted,
                "preserve another player's round-robin turn");
        }
        for (LootMethod method : {MASTER_LOOT, GROUP_LOOT, NEED_BEFORE_GREED})
        {
            Fixture f;
            f.Grouped(method);
            Fixture::AddRegular(f.source.loot);
            f.source.loot.items[0].is_underthreshold = false;
            f.Open();
            Check(f.main.loot.items.empty() && f.source.loot.items[0].is_blocked,
                "start native rolls/master reservations without moving those rows");
            Check(f.group.rollStarts == 1, "start source roll only once");
            f.Open();
            Check(f.group.rollStarts == 1, "repeat open cannot restart roll");
        }
        for (uint32 scenario = 0; scenario < 6; ++scenario)
        {
            Fixture f;
            Fixture::AddRegular(f.source.loot);
            LootItem& item = f.source.loot.items[0];
            if (scenario == 0)
                item.freeforall = true;
            if (scenario == 1)
                item.conditions.push_back(1);
            if (scenario == 2)
                item.rollWinnerGUID = f.other.guid;
            if (scenario == 3)
                item.follow_loot_rules = true;
            if (scenario == 4)
                item.allowed = false;
            if (scenario == 5)
                sObjectMgr->templates[1].currency = true;
            f.Open();
            Check(f.main.loot.items.empty() && !f.source.loot.items[0].is_looted,
                "retain personal, conditional, won-roll and currency ownership");
        }
        {
            Fixture f;
            for (uint32 i = 0; i < 17; ++i)
                Fixture::AddRegular(f.main.loot);
            for (uint32 i = 0; i < 2; ++i)
                Fixture::AddRegular(f.source.loot);
            f.Open();
            Check(f.main.loot.items.size() == 18 && f.source.loot.unlootedCount == 1,
                "enforce native 18-row limit and retain overflow on source");
            Check(f.source.loot.items.size() == 2 && f.source.loot.items[0].is_looted &&
                f.source.loot.items[1].itemIndex == 1, "source indices never compact or shift");
        }
        {
            Fixture f;
            LootItem quest;
            quest.follow_loot_rules = true;
            f.main.loot.quest_items.push_back(quest);
            Fixture::AddRegular(f.source.loot);
            f.Open();
            Check(f.main.loot.items.empty(), "do not shift a main corpse quest-roll slot");
        }
        {
            Fixture f;
            f.main.loot.gold = std::numeric_limits<uint32>::max() - 10;
            f.Open();
            Check(f.source.loot.gold == 20, "gold pile overflow retains original source money");
        }
        {
            Fixture f;
            ScriptManagerInstance.goldMultiplier = 3;
            f.Open();
            Check(f.main.loot.gold == 70, "apply each source map multiplier once");
            f.Open();
            Check(f.main.loot.gold == 70, "merged gold is not multiplied again");
        }
        {
            Fixture f;
            f.main.loot.gold = 0;
            f.main.loot.goldProcessedByScript = false;
            Fixture::AddRegular(f.main.loot);
            ScriptManagerInstance.goldMultiplier = 3;
            f.Open();
            Check(f.main.loot.gold == 60 && f.main.loot.goldProcessedByScript,
                "empty primary pile adopts source's processed gold state");
        }
        {
            Fixture f;
            f.main.loot.gold = MAX_MONEY_AMOUNT - 10;
            f.Open();
            Check(f.source.loot.gold == 20, "merged gold cannot overflow signed native money payout");
        }
        {
            Fixture f;
            auto config = std::make_shared<AoeLoot::Settings>();
            config->enabled = true;
            config->maxCorpses = 1;
            AoeLoot::Config.store(config);
            Creature nearer;
            nearer.guid = ObjectGuid{1002};
            nearer.recipient = &f.player;
            nearer.distance = 7;
            nearer.loot.gold = 30;
            f.map.corpses[nearer.guid] = &nearer;
            f.Open();
            Check(nearer.loot.gold == 0 && f.source.loot.gold == 20, "bounded scan processes nearest corpse first");
        }
    }

    void TestQuestProvenance()
    {
        {
            Fixture f;
            f.AddQuest(true);
            f.Open();
            Check(f.player.questProvenance.size() == 1 && f.player.questProvenance[0] == f.source.guid,
                "quest awards pass actual source through native StoreLootItem");
            Check(f.source.loot.quest.at(f.player.guid)->at(0).is_looted &&
                !f.source.loot.quest.at(f.other.guid)->at(0).is_looted && !f.source.loot.quest_items[0].is_looted,
                "personal FFA quest loot remains for other player");
            Check(f.player.GetLootGUID() == f.main.guid, "restore the clicked loot GUID after quest collection");
        }
        {
            Fixture f;
            f.AddQuest();
            f.player.bagFull = true;
            f.Open();
            Check(f.player.questProvenance.empty() && !f.source.loot.quest_items[0].is_looted,
                "full bags preserve quest item on its corpse");
        }
        {
            Fixture f;
            f.AddQuest();
            f.source.loot.quest_items[0].follow_loot_rules = true;
            f.Open();
            Check(f.player.questProvenance.empty(), "quest roll items are not auto-awarded");
        }
        {
            Fixture f;
            Fixture::AddRegular(f.source.loot, 2);
            f.player.quests.insert(2);
            f.Open();
            Check(f.main.loot.items.empty(), "regular quest objective retains original corpse provenance");
        }
    }

    void TestJunkQuantities()
    {
        {
            Fixture f;
            Item* item = f.AddInventory(12);
            f.Queue(item, 2);
            Check(item->count == 12 && f.player.wallet == 0, "loot callback retains its Item pointer for other hooks");
            f.Flush();
            Check(item->count == 10 && f.player.wallet == 20, "sell only new quantity from an existing stack");
            f.Flush();
            Check(item->count == 10 && f.player.wallet == 20, "no repeated sale on next tick");
        }
        {
            Fixture f;
            Item* old = f.AddInventory(20);
            Item* added = f.AddInventory(4, 3001, 24);
            f.Queue(added, 5);
            f.Flush();
            Check(old->count == 19 && !f.player.GetItemByGuid(ObjectGuid{3001}) && f.player.wallet == 50,
                "split loot sells all five new units and retains nineteen old units");
        }
        {
            Fixture f;
            Item* item = f.AddInventory(13);
            f.Queue(item, 2);
            f.Queue(item, 1);
            f.Flush();
            Check(item->count == 10 && f.player.wallet == 30, "multiple loot callbacks reserve exact quantities");
        }
        {
            Fixture f;
            Item* old = f.AddInventory(20);
            Item* added = f.AddInventory(4, 3001, 24);
            f.Queue(added, 5);
            f.player.inventory.erase(ObjectGuid{3001});
            f.Flush();
            Check(old->count == 19 && f.player.wallet == 10, "missing queued GUID does not consume a substitute stack");
        }
        {
            Fixture f;
            Item* item = f.AddInventory(1);
            f.Queue(item, 1);
            f.junk.OnPlayerBeforeLogout(&f.player);
            Check(f.player.inventory.empty() && f.player.wallet == 10, "settle pending sale before logout save");
        }
    }

    void TestJunkSafetyAndEconomy()
    {
        for (uint32 scenario = 0; scenario < 12; ++scenario)
        {
            Fixture f;
            Item* item = f.AddInventory(12);
            ItemTemplate& proto = sObjectMgr->templates[1];
            if (scenario == 0)
                proto.SellPrice = 0;
            if (scenario == 1)
                proto.Quality = 1;
            if (scenario == 2)
                proto.Class = ITEM_CLASS_QUEST;
            if (scenario == 3)
                proto.Class = ITEM_CLASS_CONTAINER;
            if (scenario == 4)
                proto.Bonding = BIND_QUEST_ITEM;
            if (scenario == 5)
                proto.flags = ITEM_FLAG_HAS_LOOT;
            if (scenario == 6)
                f.player.quests.insert(1);
            if (scenario == 7)
                item->refundable = true;
            if (scenario == 8)
                item->bop = true;
            if (scenario == 9)
                item->inTrade = true;
            if (scenario == 10)
                item->wrapped = true;
            if (scenario == 11)
                item->slot = 16;
            f.Queue(item, 2);
            f.Flush();
            Check(item->count == 12 && f.player.wallet == 0, "retain protected grey item or equipped item");
        }
        {
            Fixture f;
            Item* item = f.AddInventory(12);
            f.player.wallet = MAX_MONEY_AMOUNT - 5;
            f.Queue(item, 2);
            f.Flush();
            Check(item->count == 12 && f.player.wallet == MAX_MONEY_AMOUNT - 5,
                "wallet cap retains item instead of deleting unpaid loot");
        }
        {
            Fixture f;
            Item* item = f.AddInventory(12);
            f.player.trialCap = 10;
            f.Queue(item, 2);
            f.Flush();
            Check(item->count == 12 && f.player.wallet == 0, "native trial money cap retains loot");
        }
        {
            Fixture f;
            Item* item = f.AddInventory(12);
            sObjectMgr->templates[1].SellPrice = std::numeric_limits<uint32>::max();
            f.Queue(item, 2);
            f.Flush();
            Check(item->count == 12 && f.player.wallet == 0, "64-bit sale multiplication rejects signed overflow");
        }
        {
            Fixture f;
            Item* item = f.AddInventory(12);
            f.player.challenge = true;
            ChallengesInstance.multiplier = 2;
            f.Queue(item, 2);
            f.Flush();
            Check(item->count == 10 && f.player.wallet == 10 && f.player.economic.reserve == 30,
                "economic challenge award retains bonus and Privation reserve");
            Check(f.player.inventorySaves == 1 && CharacterDatabase.commits == 1,
                "economic reserve and inventory save together");
            Check(f.player.vendorAchievement == 20 && ChallengesInstance.preparations == 1,
                "vendor achievement uses base sale; prepare the award once");
        }
        {
            Fixture f;
            Item* item = f.AddInventory(12);
            ScriptManagerInstance.moneyAdjustment = -100;
            f.Queue(item, 2);
            f.Flush();
            Check(item->count == 12 && f.player.wallet == 0, "money hook veto cannot consume loot or debit player");
        }
        {
            Fixture f;
            Item* item = f.AddInventory(12);
            f.Queue(item, 2);
            item->slot = 40;
            f.Flush();
            Check(item->count == 12 && f.player.wallet == 0, "banking before settlement preserves the item");
        }
        {
            Fixture f;
            Item* item = f.AddInventory(12);
            ChatHandler handler(&f.player.session);
            JunkToGoldCommandScript::Disable(&handler);
            f.Queue(item, 2);
            f.Flush();
            Check(item->count == 12, "player can retain grey gear with toggle off");
            JunkToGoldCommandScript::Enable(&handler);
            f.Queue(item, 2);
            f.Flush();
            Check(item->count == 10, "toggle on restores automatic sale");
        }
    }
}

int main()
{
    TestCommandLifetime();
    TestAoeRights();
    TestGroupsAndLimits();
    TestQuestProvenance();
    TestJunkQuantities();
    TestJunkSafetyAndEconomy();
    std::cout << Checks << " production-module integration checks passed\n";
}
