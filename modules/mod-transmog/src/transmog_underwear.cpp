// Independent base-underwear choices; no equipment, stats or shared CharSections edits.
#include "Transmogrification.h"
#include "Chat.h"
#include "DatabaseEnv.h"
#include "Map.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "PlayerSettings.h"
#include "ScriptMgr.h"
#include "StringFormat.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <array>
#include <charconv>
#include <chrono>
#include <mutex>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

namespace
{
constexpr char const* PREFIX = "WXLUndies";
constexpr char const* SETTINGS = "wxl-underwear";
constexpr uint32 TOP = 0;
constexpr uint32 BOTTOM = 1;
constexpr uint32 MAX_PEERS = 128;
constexpr std::array<std::pair<uint32, uint32>, 6> ITEM_RANGES =
{{
    {335000, 335145},
    {335200, 335279},
    {365200, 365229},
    {365240, 365271},
    {365280, 365287},
    {365300, 365342}
}};
std::mutex g_requestMutex;
std::unordered_map<ObjectGuid, std::chrono::steady_clock::time_point> g_subscribers;

bool IsAllowed(uint32 entry, uint32 slot)
{
    if (!entry)
        return true;
    bool inRange = false;
    for (auto const& [first, last] : ITEM_RANGES)
        if (entry >= first && entry <= last)
        {
            inRange = true;
            break;
        }
    ItemTemplate const* item = sObjectMgr->GetItemTemplate(entry);
    return inRange && (entry % 2) == slot && (entry < 365300 || slot == TOP) && item &&
        (item->InventoryType == (slot == TOP ? INVTYPE_CHEST : INVTYPE_LEGS) ||
            (slot == TOP && entry >= 365300 && entry <= 365342 && item->InventoryType == INVTYPE_BODY)) &&
        item->DisplayInfoID == entry + 100000;
}

bool Owns(Player* player, uint32 entry)
{
    if (!entry || player->HasItemCount(entry, 1, true))
        return true;
    auto const& collection = sTransmogrification->collectionCache;
    auto const found = collection.find(player->GetSession()->GetAccountId());
    return found != collection.end() && found->second.contains(entry);
}

void Send(Player* player, std::string const& payload)
{
    WorldPacket packet;
    ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, player, player,
        std::string(PREFIX) + "\t" + payload);
    player->GetSession()->SendPacket(&packet);
}

bool Subscribed(ObjectGuid guid)
{
    std::lock_guard<std::mutex> guard(g_requestMutex);
    return g_subscribers.contains(guid);
}

uint32 Choice(Player* player, uint32 slot)
{
    uint32 const entry = player->GetPlayerSetting(SETTINGS, slot).value;
    return IsAllowed(entry, slot) && Owns(player, entry) ? entry : 0;
}

void SendState(Player* viewer, Player* owner, bool clear = false)
{
    bool const hidden = clear || viewer->GetPlayerSetting("mod-transmog", SETTING_HIDE_TRANSMOG).value;
    uint64 const guid = owner->GetGUID().GetRawValue();
    Send(viewer, Acore::StringFormat("STATE|{}|{}|{}|{}", uint32(guid), uint32(guid >> 32),
        hidden ? 0 : Choice(owner, TOP), hidden ? 0 : Choice(owner, BOTTOM)));
}

void Broadcast(Player* owner, bool clear = false)
{
    if (!owner->IsInWorld() || !owner->GetMap())
        return;
    for (MapReference const& reference : owner->GetMap()->GetPlayers())
        if (Player* viewer = reference.GetSource())
            if (viewer != owner && viewer->IsInWorld() && viewer->HaveAtClient(owner) &&
                Subscribed(viewer->GetGUID()))
                SendState(viewer, owner, clear);
}

void Snapshot(Player* viewer)
{
    Send(viewer, "BEGIN");
    SendState(viewer, viewer);
    uint32 count = 0;
    if (viewer->IsInWorld() && viewer->GetMap())
        for (MapReference const& reference : viewer->GetMap()->GetPlayers())
        {
            Player* owner = reference.GetSource();
            if (!owner || owner == viewer || !owner->IsInWorld() || !viewer->HaveAtClient(owner))
                continue;
            if (!Choice(owner, TOP) && !Choice(owner, BOTTOM))
                continue;
            if (++count > MAX_PEERS)
                break;
            SendState(viewer, owner);
        }
    Send(viewer, "END");
}

void Wardrobe(Player* player)
{
    Send(player, "LIST_BEGIN");
    std::string batch = "ITEMS";
    for (auto const& [first, last] : ITEM_RANGES)
        for (uint32 entry = first; entry <= last; ++entry)
            if (IsAllowed(entry, entry % 2) && Owns(player, entry))
            {
                batch += "|" + std::to_string(entry);
                if (batch.size() > 180)
                {
                    Send(player, batch);
                    batch = "ITEMS";
                }
            }
    if (batch.size() > 5)
        Send(player, batch);
    Send(player, "LIST_END");
    Send(player, Acore::StringFormat("OWN|{}|{}", Choice(player, TOP), Choice(player, BOTTOM)));
}

bool Parse(std::string_view value, uint32& number)
{
    auto const result = std::from_chars(value.data(), value.data() + value.size(), number);
    return !value.empty() && result.ec == std::errc() && result.ptr == value.data() + value.size();
}

void Handle(Player* player, std::string_view payload)
{
    if (payload == "HELLO")
    {
        Wardrobe(player);
        Snapshot(player);
    }
    else if (payload == "SYNC")
        Snapshot(player);
    else if (payload.starts_with("SET|"))
    {
        payload.remove_prefix(4);
        size_t const divider = payload.find('|');
        uint32 top = 0;
        uint32 bottom = 0;
        if (divider == std::string_view::npos || !Parse(payload.substr(0, divider), top) ||
            !Parse(payload.substr(divider + 1), bottom) || !IsAllowed(top, TOP) ||
            !IsAllowed(bottom, BOTTOM) || !Owns(player, top) || !Owns(player, bottom))
        {
            Send(player, "ERROR|Choose a piece from your collection.");
            return;
        }
        player->UpdatePlayerSetting(SETTINGS, TOP, top);
        player->UpdatePlayerSetting(SETTINGS, BOTTOM, bottom);
        PlayerSettingVector const settings = {PlayerSetting(top), PlayerSetting(bottom)};
        // CHAR_REP_CHAR_SETTINGS is prepared only on asynchronous connections, like the core settings saves.
        CharacterDatabase.Execute(PlayerSettingsStore::PrepareReplaceStatement(
            player->GetGUID().GetCounter(), SETTINGS, settings));
        Send(player, Acore::StringFormat("OWN|{}|{}", top, bottom));
        SendState(player, player);
        Broadcast(player);
    }
}
}

class transmog_underwear_player_script : public PlayerScript
{
public:
    transmog_underwear_player_script() : PlayerScript("transmog_underwear_player_script",
        {PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT, PLAYERHOOK_ON_LOGOUT, PLAYERHOOK_ON_BEFORE_TELEPORT}) { }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& message,
        Player* receiver) override
    {
        if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !player || receiver != player)
            return true;
        std::string_view const raw(message);
        constexpr std::string_view prefix = "WXLUndies\t";
        if (!raw.starts_with(prefix))
            return true;
        if (raw.size() > 230)
            return false;
        auto const now = std::chrono::steady_clock::now();
        {
            std::lock_guard<std::mutex> guard(g_requestMutex);
            auto& last = g_subscribers[player->GetGUID()];
            if (now - last < std::chrono::milliseconds(250))
                return false;
            last = now;
        }
        Handle(player, raw.substr(prefix.size()));
        return false;
    }

    void OnPlayerLogout(Player* player) override
    {
        Broadcast(player, true);
        std::lock_guard<std::mutex> guard(g_requestMutex);
        g_subscribers.erase(player->GetGUID());
    }

    bool OnPlayerBeforeTeleport(Player* player, uint32 map, float, float, float, float, uint32, Unit*) override
    {
        if (player->GetMapId() != map)
            Broadcast(player, true);
        return true;
    }
};

void AddSC_transmog_underwear()
{
    new transmog_underwear_player_script();
}
