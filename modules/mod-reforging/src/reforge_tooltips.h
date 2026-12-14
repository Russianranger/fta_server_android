#ifndef REFORGE_TOOLTIPS_H
#define REFORGE_TOOLTIPS_H

#include "Chat.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "ScriptMgr.h"
#include "StringFormat.h"
#include "WorldPacket.h"
#include "WorldSession.h"
#include "item_reforge.h"

#include <array>
#include <charconv>
#include <chrono>
#include <mutex>
#include <string_view>
#include <unordered_map>

// Included by the existing player script so static module builds need no new source registration.
namespace ReforgeTooltips
{
    template<class T>
    bool Parse(std::string_view text, T& value, int base = 10)
    {
        auto const result = std::from_chars(text.data(), text.data() + text.size(), value, base);
        return !text.empty() && result.ec == std::errc() && result.ptr == text.data() + text.size();
    }

    class PlayerHooks : public PlayerScript
    {
    public:
        PlayerHooks() : PlayerScript("reforge_tooltip_player",
            {PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT, PLAYERHOOK_ON_LOGOUT}) { }

        bool OnPlayerCanUseChat(Player* viewer, uint32 type, uint32 language, std::string& message,
            Player* receiver) override
        {
            constexpr std::string_view prefix = "WXLReforge\t";
            std::string_view payload(message);
            if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !viewer || receiver != viewer ||
                !payload.starts_with(prefix))
                return true;

            if (payload.size() > 120 || !viewer->IsInWorld())
                return false;
            payload.remove_prefix(prefix.size());
            std::array<std::string_view, 5> fields;
            for (size_t i = 0; i < fields.size(); ++i)
            {
                size_t const end = payload.find('|');
                if ((i + 1 < fields.size()) != (end != std::string_view::npos))
                    return false;
                fields[i] = payload.substr(0, end);
                if (end != std::string_view::npos)
                    payload.remove_prefix(end + 1);
            }

            uint32 request = 0, bag = 0, slot = 0, entry = 0;
            uint64 rawGuid = 0;
            if (!Parse(fields[0], request) || !Parse(fields[1], rawGuid, 16) ||
                !Parse(fields[2], bag) || !Parse(fields[3], slot) || !Parse(fields[4], entry) ||
                bag > 255 || slot > 255)
                return false;

            auto const now = std::chrono::steady_clock::now();
            {
                std::lock_guard<std::mutex> guard(_mutex);
                auto& last = _requests[viewer->GetGUID()];
                if (now - last < std::chrono::milliseconds(100))
                    return false;
                last = now;
            }

            Player* owner = ObjectAccessor::GetPlayer(*viewer, ObjectGuid(rawGuid));
            if (!owner)
                return false;
            // Match the core inspection restrictions; never expose another player's bags or bank.
            if (owner != viewer && (bag != INVENTORY_SLOT_BAG_0 || slot >= EQUIPMENT_SLOT_END ||
                !viewer->HaveAtClient(owner) || !viewer->IsWithinDistInMap(owner, INSPECT_DISTANCE, false) ||
                viewer->IsValidAttackTarget(owner)))
                return false;

            Item* item = owner->GetItemByPos(uint8(bag), uint8(slot));
            if (!item || item->GetEntry() != entry)
                return false;

            uint32 decrease = 0, increase = 0, amount = 0;
            int32 original = 0;
            if (auto const* data = sItemReforge->GetReforgingData(item))
            {
                decrease = data->stat_decrease;
                increase = data->stat_increase;
                amount = data->stat_value;
                auto const* proto = item->GetTemplate();
                for (uint32 i = 0; i < proto->StatsCount; ++i)
                    if (proto->ItemStat[i].ItemStatType == decrease)
                        original = proto->ItemStat[i].ItemStatValue;
            }

            // Tooltip reads must not invalidate the item cache. That can fire inventory
            // updates and close the inspection tooltip before its reforge reply arrives.
            WorldPacket packet;
            ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, viewer, viewer,
                Acore::StringFormat("WXLReforge\t{}|{:016X}|{}|{}|{}|{}|{}", request,
                    item->GetGUID().GetRawValue(), entry, decrease, increase, amount, original));
            viewer->SendDirectMessage(&packet);
            return false;
        }

        void OnPlayerLogout(Player* player) override
        {
            std::lock_guard<std::mutex> guard(_mutex);
            _requests.erase(player->GetGUID());
        }

    private:
        std::mutex _mutex;
        std::unordered_map<ObjectGuid, std::chrono::steady_clock::time_point> _requests;
    };
}

#endif
