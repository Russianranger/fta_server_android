/*
 * Copyright (C) 2016+ AzerothCore <www.azerothcore.org>, released under GNU AGPL v3.
 * Adapted from pangolp/mod-quest-loot-party, c3955915c76d5a22a9d25a44482345d368a8de82. See LICENSE.
 */

#include "Chat.h"
#include "Config.h"
#include "ItemTemplate.h"
#include "Log.h"
#include "LootMgr.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "ScriptMgr.h"

#include <atomic>

namespace QuestLootParty
{
    std::atomic<bool> Enabled{true};
    std::atomic<bool> Message{true};

    enum ModuleStrings : uint32
    {
        STRING_ANNOUNCE = 1
    };
}

class PlayerLootParty : public PlayerScript
{
public:
    PlayerLootParty() : PlayerScript("PlayerLootParty",
        {PLAYERHOOK_ON_LOGIN, PLAYERHOOK_ON_BEFORE_FILL_QUEST_LOOT_ITEM}) { }

    void OnPlayerLogin(Player* player) override
    {
        if (!QuestLootParty::Enabled.load(std::memory_order_relaxed) ||
            !QuestLootParty::Message.load(std::memory_order_relaxed))
            return;

        // A missing optional announcement migration must not break login.
        if (!sObjectMgr->GetModuleString("mod-quest-loot-party", QuestLootParty::STRING_ANNOUNCE))
            return;

        if (WorldSession* session = player->GetSession())
            ChatHandler(session).PSendModuleSysMessage("mod-quest-loot-party", QuestLootParty::STRING_ANNOUNCE);
    }

    void OnPlayerBeforeFillQuestLootItem(Player* /*player*/, LootItem& item) override
    {
        if (!QuestLootParty::Enabled.load(std::memory_order_relaxed) || item.is_looted || item.is_counted)
            return;

        // Preserve upstream scope: only common-quality quest drops become personal copies.
        // The core still checks quests, conditions, distance and inventory when building/looting each list.
        // Never convert an already-counted shared item after a config reload: its remaining count is shared.
        if (ItemTemplate const* itemTemplate = sObjectMgr->GetItemTemplate(item.itemid))
            if (itemTemplate->Quality == ITEM_QUALITY_NORMAL)
                item.freeforall = true;
    }
};

class QuestLootPartyWorldScript : public WorldScript
{
public:
    QuestLootPartyWorldScript() : WorldScript("QuestLootPartyWorldScript", {WORLDHOOK_ON_AFTER_CONFIG_LOAD}) { }

    void OnAfterConfigLoad(bool /*reload*/) override
    {
        bool const enabled = sConfigMgr->GetOption<bool>("QuestParty.Enable", true);
        QuestLootParty::Message.store(sConfigMgr->GetOption<bool>("QuestParty.Message", true),
            std::memory_order_relaxed);
        QuestLootParty::Enabled.store(enabled, std::memory_order_relaxed);
        LOG_INFO("module", "mod-quest-loot-party: personal common-quality quest drops {}",
            enabled ? "enabled" : "disabled");
    }
};

void AddLootPartyScripts()
{
    new PlayerLootParty();
    new QuestLootPartyWorldScript();
}
