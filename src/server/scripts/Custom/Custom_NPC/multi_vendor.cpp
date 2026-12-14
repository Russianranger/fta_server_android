/*
 * Configurable multi-vendor gossip for custom creature entries.
 *
 * Each configured shell creature presents the inventories of its own configured
 * donor creature entries. AzerothCore's native alternate-vendor path keeps all
 * ordinary item, cost, inventory, and slot validation in the core.
 */

#include "AllCreatureScript.h"
#include "Chat.h"
#include "Config.h"
#include "Creature.h"
#include "CreatureData.h"
#include "Log.h"
#include "ObjectMgr.h"
#include "ObjectGuid.h"
#include "Player.h"
#include "PlayerScript.h"
#include "ScriptedGossip.h"
#include "StringConvert.h"
#include "StringFormat.h"
#include "Tokenize.h"
#include "WorldScript.h"
#include "WorldSession.h"

#include <algorithm>
#include <cctype>
#include <memory>
#include <mutex>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace MultiVendor
{
constexpr uint32 DEFAULT_PAGE_SIZE = 14;
constexpr uint32 MAX_PAGE_SIZE = 30;
constexpr std::size_t MAX_SHELL_ENTRIES = 256;
constexpr std::size_t MAX_DONOR_ENTRIES_PER_SHELL = 10000;

constexpr uint32 GOSSIP_SENDER_VENDOR = GOSSIP_SENDER_MAIN + 100;
constexpr uint32 GOSSIP_SENDER_PAGE = GOSSIP_SENDER_MAIN + 101;

struct VendorRoute
{
    std::vector<uint32> Vendors;
    std::unordered_set<uint32> VendorSet;
};

struct Settings
{
    bool Enabled = true;
    bool ShowEntryIds = false;
    uint32 PageSize = DEFAULT_PAGE_SIZE;
    std::unordered_map<uint32, VendorRoute> Routes;
};

struct ActiveSelection
{
    ObjectGuid ShellGuid;
    uint32 ShellEntry = 0;
    uint32 VendorEntry = 0;
};

std::mutex SettingsLock;
std::shared_ptr<Settings const> CurrentSettings = std::make_shared<Settings>();

std::mutex SelectionLock;
std::unordered_map<ObjectGuid, ActiveSelection> ActiveSelections;

std::string_view Trim(std::string_view value)
{
    while (!value.empty() && std::isspace(static_cast<unsigned char>(value.front())))
        value.remove_prefix(1);

    while (!value.empty() && std::isspace(static_cast<unsigned char>(value.back())))
        value.remove_suffix(1);

    return value;
}

bool ParseEntry(std::string_view value, uint32& entry)
{
    value = Trim(value);
    if (value.empty())
        return false;

    auto parsed = Acore::StringTo<uint32>(value);
    if (!parsed || *parsed == 0)
        return false;

    entry = *parsed;
    return true;
}

bool ParseEntryList(std::string const& key, std::string const& value, std::size_t maximumEntries,
    std::vector<uint32>& entries)
{
    entries.clear();
    std::unordered_set<uint32> seen;

    if (Trim(value).empty())
    {
        LOG_ERROR("server.loading", "MultiVendor: '{}' cannot be empty.", key);
        return false;
    }

    for (std::string_view rawToken : Acore::Tokenize(value, ',', true))
    {
        std::string_view token = Trim(rawToken);
        if (token.empty())
        {
            LOG_ERROR("server.loading", "MultiVendor: '{}' contains an empty list element.", key);
            return false;
        }

        std::size_t const separator = token.find('-');
        uint32 first = 0;
        uint32 last = 0;

        if (separator == std::string_view::npos)
        {
            if (!ParseEntry(token, first))
            {
                LOG_ERROR("server.loading", "MultiVendor: '{}' contains invalid creature entry '{}'.", key,
                    token);
                return false;
            }

            last = first;
        }
        else
        {
            if (token.find('-', separator + 1) != std::string_view::npos ||
                !ParseEntry(token.substr(0, separator), first) ||
                !ParseEntry(token.substr(separator + 1), last) || first > last)
            {
                LOG_ERROR("server.loading", "MultiVendor: '{}' contains invalid inclusive range '{}'.", key,
                    token);
                return false;
            }
        }

        uint64 const rangeSize = uint64(last) - uint64(first) + 1;
        if (rangeSize > maximumEntries)
        {
            LOG_ERROR("server.loading", "MultiVendor: range '{}' in '{}' exceeds the {}-entry safety limit.",
                token, key, maximumEntries);
            return false;
        }

        for (uint64 candidate = first; candidate <= last; ++candidate)
        {
            uint32 const entry = uint32(candidate);
            if (!seen.insert(entry).second)
                continue;

            if (entries.size() >= maximumEntries)
            {
                LOG_ERROR("server.loading", "MultiVendor: '{}' exceeds the {}-entry safety limit.", key,
                    maximumEntries);
                return false;
            }

            entries.push_back(entry);
        }
    }

    return !entries.empty();
}

std::shared_ptr<Settings const> GetSettings()
{
    std::lock_guard<std::mutex> lock(SettingsLock);
    return CurrentSettings;
}

void PublishSettings(std::shared_ptr<Settings const> settings)
{
    std::lock_guard<std::mutex> lock(SettingsLock);
    CurrentSettings = std::move(settings);
}

bool IsVendorAllowed(Settings const& settings, uint32 shellEntry, uint32 vendorEntry)
{
    if (!settings.Enabled)
        return false;

    auto const routeItr = settings.Routes.find(shellEntry);
    return routeItr != settings.Routes.end() && routeItr->second.VendorSet.contains(vendorEntry);
}

void ClearActiveSelection(Player* player)
{
    if (!player)
        return;

    std::lock_guard<std::mutex> lock(SelectionLock);
    auto const selectionItr = ActiveSelections.find(player->GetGUID());
    if (selectionItr == ActiveSelections.end())
        return;

    if (player->GetSession()->GetCurrentVendor() == selectionItr->second.VendorEntry)
        player->GetSession()->SetCurrentVendor(0);

    ActiveSelections.erase(selectionItr);
}

void SetActiveSelection(Player* player, Creature const* shell, uint32 vendorEntry)
{
    std::lock_guard<std::mutex> lock(SelectionLock);
    ActiveSelections[player->GetGUID()] =
        { shell->GetGUID(), shell->GetEntry(), vendorEntry };
}

bool GetActiveSelection(Player const* player, ActiveSelection& selection)
{
    std::lock_guard<std::mutex> lock(SelectionLock);
    auto const selectionItr = ActiveSelections.find(player->GetGUID());
    if (selectionItr == ActiveSelections.end())
        return false;

    selection = selectionItr->second;
    return true;
}

std::string GetVendorName(Player const* player, CreatureTemplate const* creatureTemplate, bool showEntryId)
{
    std::string name = creatureTemplate->Name;
    LocaleConstant const locale = player->GetSession()->GetSessionDbLocaleIndex();
    if (CreatureLocale const* creatureLocale = sObjectMgr->GetCreatureLocale(creatureTemplate->Entry))
        ObjectMgr::GetLocaleString(creatureLocale->Name, locale, name);

    if (name.empty())
        name = Acore::StringFormat("Vendor {}", creatureTemplate->Entry);

    if (showEntryId)
        name = Acore::StringFormat("{} [{}]", name, creatureTemplate->Entry);

    return name;
}

std::vector<uint32> GetAvailableVendors(VendorRoute const& route)
{
    std::vector<uint32> available;
    available.reserve(route.Vendors.size());

    for (uint32 vendorEntry : route.Vendors)
    {
        if (!sObjectMgr->GetCreatureTemplate(vendorEntry))
            continue;

        VendorItemData const* vendorItems = sObjectMgr->GetNpcVendorItemList(vendorEntry);
        if (!vendorItems || vendorItems->Empty())
            continue;

        available.push_back(vendorEntry);
    }

    return available;
}

bool ShowVendorPage(Player* player, Creature* shell, uint32 requestedPage)
{
    std::shared_ptr<Settings const> settings = GetSettings();
    if (!settings->Enabled)
        return false;

    auto const routeItr = settings->Routes.find(shell->GetEntry());
    if (routeItr == settings->Routes.end())
        return false;

    ClearActiveSelection(player);
    ClearGossipMenuFor(player);

    if (!shell->HasNpcFlag(UNIT_NPC_FLAG_GOSSIP) || !shell->HasNpcFlag(UNIT_NPC_FLAG_VENDOR))
    {
        CloseGossipMenuFor(player);
        ChatHandler(player->GetSession()).SendNotification(
            "This multivendor requires both the GOSSIP and VENDOR npcflags.");
        return true;
    }

    std::vector<uint32> const available = GetAvailableVendors(routeItr->second);
    if (available.empty())
    {
        CloseGossipMenuFor(player);
        ChatHandler(player->GetSession()).SendNotification("No configured vendor inventories are available.");
        return true;
    }

    std::size_t const pageSize = settings->PageSize;
    std::size_t const pageCount = (available.size() + pageSize - 1) / pageSize;
    std::size_t const page = requestedPage < pageCount ? requestedPage : 0;
    std::size_t const firstIndex = page * pageSize;
    std::size_t const lastIndex = std::min(firstIndex + pageSize, available.size());

    for (std::size_t index = firstIndex; index < lastIndex; ++index)
    {
        uint32 const vendorEntry = available[index];
        CreatureTemplate const* creatureTemplate = sObjectMgr->GetCreatureTemplate(vendorEntry);
        if (!creatureTemplate)
            continue;

        AddGossipItemFor(player, GOSSIP_ICON_VENDOR,
            GetVendorName(player, creatureTemplate, settings->ShowEntryIds), GOSSIP_SENDER_VENDOR, vendorEntry);
    }

    if (page > 0)
    {
        AddGossipItemFor(player, GOSSIP_ICON_CHAT,
            Acore::StringFormat("< Previous Page ({}/{})", page, pageCount), GOSSIP_SENDER_PAGE,
            uint32(page - 1));
    }

    if (page + 1 < pageCount)
    {
        AddGossipItemFor(player, GOSSIP_ICON_CHAT,
            Acore::StringFormat("Next Page ({}/{}) >", page + 2, pageCount), GOSSIP_SENDER_PAGE,
            uint32(page + 1));
    }

    SendGossipMenuFor(player, player->GetGossipTextId(shell), shell->GetGUID());
    return true;
}

bool OpenVendor(Player* player, Creature* shell, uint32 vendorEntry)
{
    std::shared_ptr<Settings const> settings = GetSettings();
    if (!IsVendorAllowed(*settings, shell->GetEntry(), vendorEntry) ||
        !shell->HasNpcFlag(UNIT_NPC_FLAG_VENDOR))
    {
        ChatHandler(player->GetSession()).SendNotification("That vendor is no longer available.");
        return ShowVendorPage(player, shell, 0);
    }

    CreatureTemplate const* creatureTemplate = sObjectMgr->GetCreatureTemplate(vendorEntry);
    VendorItemData const* vendorItems = sObjectMgr->GetNpcVendorItemList(vendorEntry);
    if (!creatureTemplate || !vendorItems || vendorItems->Empty())
    {
        ChatHandler(player->GetSession()).SendNotification("That vendor has no available inventory.");
        return ShowVendorPage(player, shell, 0);
    }

    CloseGossipMenuFor(player);
    SetActiveSelection(player, shell, vendorEntry);
    player->GetSession()->SendListInventory(shell->GetGUID(), vendorEntry);
    return true;
}

void ValidateRuntimeConfiguration()
{
    std::shared_ptr<Settings const> settings = GetSettings();
    if (!settings->Enabled)
        return;

    for (auto const& [shellEntry, route] : settings->Routes)
    {
        CreatureTemplate const* shellTemplate = sObjectMgr->GetCreatureTemplate(shellEntry);
        if (!shellTemplate)
        {
            LOG_ERROR("server.loading", "MultiVendor: shell creature {} does not exist in creature_template.",
                shellEntry);
            continue;
        }

        uint32 const requiredFlags = UNIT_NPC_FLAG_GOSSIP | UNIT_NPC_FLAG_VENDOR;
        if ((shellTemplate->npcflag & requiredFlags) != requiredFlags)
        {
            LOG_ERROR("server.loading",
                "MultiVendor: shell creature {} has npcflag {}, but requires GOSSIP|VENDOR (129).", shellEntry,
                shellTemplate->npcflag);
        }

        if (shellTemplate->ScriptID != 0 || !shellTemplate->AIName.empty())
        {
            LOG_WARN("server.loading",
                "MultiVendor: shell creature {} also has ScriptID {} or AIName '{}'; use a dedicated shell to "
                "avoid competing gossip callbacks.",
                shellEntry, shellTemplate->ScriptID, shellTemplate->AIName);
        }

        std::size_t missingTemplates = 0;
        std::size_t emptyInventories = 0;
        std::size_t availableInventories = 0;

        for (uint32 vendorEntry : route.Vendors)
        {
            if (!sObjectMgr->GetCreatureTemplate(vendorEntry))
            {
                ++missingTemplates;
                continue;
            }

            VendorItemData const* vendorItems = sObjectMgr->GetNpcVendorItemList(vendorEntry);
            if (!vendorItems || vendorItems->Empty())
            {
                ++emptyInventories;
                continue;
            }

            ++availableInventories;
        }

        LOG_INFO("server.loading",
            "MultiVendor: shell {} has {} configured donor(s): {} available, {} missing template(s), {} empty "
            "inventory list(s).",
            shellEntry, route.Vendors.size(), availableInventories, missingTemplates, emptyInventories);
    }
}

void LoadConfig(bool reload)
{
    auto settings = std::make_shared<Settings>();
    settings->Enabled = sConfigMgr->GetOption<bool>("MultiVendor.Enable", true);
    settings->ShowEntryIds = sConfigMgr->GetOption<bool>("MultiVendor.ShowEntryIds", false);

    uint32 const configuredPageSize =
        sConfigMgr->GetOption<uint32>("MultiVendor.PageSize", DEFAULT_PAGE_SIZE);
    settings->PageSize = std::clamp(configuredPageSize, uint32(1), MAX_PAGE_SIZE);
    if (settings->PageSize != configuredPageSize)
    {
        LOG_WARN("server.loading", "MultiVendor: MultiVendor.PageSize {} was clamped to the valid range 1-{}.",
            configuredPageSize, MAX_PAGE_SIZE);
    }

    std::string const shellConfig =
        sConfigMgr->GetOption<std::string>("MultiVendor.NPCs", "500500");
    std::vector<uint32> shellEntries;
    if (ParseEntryList("MultiVendor.NPCs", shellConfig, MAX_SHELL_ENTRIES, shellEntries))
    {
        for (uint32 shellEntry : shellEntries)
        {
            std::string const key = Acore::StringFormat("MultiVendor.{}.Vendors", shellEntry);
            std::string const defaultVendors = shellEntry == 500500 ? "500000-500145" : "";
            std::string const vendorConfig =
                sConfigMgr->GetOption<std::string>(key, defaultVendors, !defaultVendors.empty());

            std::vector<uint32> vendors;
            if (!ParseEntryList(key, vendorConfig, MAX_DONOR_ENTRIES_PER_SHELL, vendors))
                continue;

            if (std::erase(vendors, shellEntry) != 0)
            {
                LOG_ERROR("server.loading", "MultiVendor: shell {} cannot use itself as a donor; it was omitted.",
                    shellEntry);
            }

            if (vendors.empty())
            {
                LOG_ERROR("server.loading", "MultiVendor: shell {} has no valid donor entries and was omitted.",
                    shellEntry);
                continue;
            }

            VendorRoute route;
            route.Vendors = std::move(vendors);
            route.VendorSet.insert(route.Vendors.begin(), route.Vendors.end());
            settings->Routes.emplace(shellEntry, std::move(route));
        }
    }

    std::size_t donorCount = 0;
    for (auto const& [shellEntry, route] : settings->Routes)
    {
        (void)shellEntry;
        donorCount += route.Vendors.size();
    }

    PublishSettings(settings);
    LOG_INFO("server.loading", "MultiVendor: enabled={}, shells={}, donor routes={}, page size={}, entry IDs={}",
        settings->Enabled, settings->Routes.size(), donorCount, settings->PageSize, settings->ShowEntryIds);

    if (reload)
        ValidateRuntimeConfiguration();
}
}

class multi_vendor_world_script final : public WorldScript
{
public:
    multi_vendor_world_script()
        : WorldScript("multi_vendor_world_script", { WORLDHOOK_ON_AFTER_CONFIG_LOAD, WORLDHOOK_ON_STARTUP })
    {
    }

    void OnAfterConfigLoad(bool reload) override
    {
        MultiVendor::LoadConfig(reload);
    }

    void OnStartup() override
    {
        MultiVendor::ValidateRuntimeConfiguration();
    }
};

class multi_vendor_all_creature_script final : public AllCreatureScript
{
public:
    multi_vendor_all_creature_script() : AllCreatureScript("multi_vendor_all_creature_script") { }

    bool CanCreatureGossipHello(Player* player, Creature* creature) override
    {
        return MultiVendor::ShowVendorPage(player, creature, 0);
    }

    bool CanCreatureGossipSelect(Player* player, Creature* creature, uint32 sender, uint32 action) override
    {
        std::shared_ptr<MultiVendor::Settings const> settings = MultiVendor::GetSettings();
        if (!settings->Enabled || !settings->Routes.contains(creature->GetEntry()))
            return false;

        if (sender == MultiVendor::GOSSIP_SENDER_PAGE)
            return MultiVendor::ShowVendorPage(player, creature, action);

        if (sender == MultiVendor::GOSSIP_SENDER_VENDOR)
            return MultiVendor::OpenVendor(player, creature, action);

        ClearGossipMenuFor(player);
        CloseGossipMenuFor(player);
        return true;
    }
};

class multi_vendor_player_script final : public PlayerScript
{
public:
    multi_vendor_player_script()
        : PlayerScript("multi_vendor_player_script",
            { PLAYERHOOK_ON_LOGIN, PLAYERHOOK_ON_LOGOUT, PLAYERHOOK_ON_MAP_CHANGED,
                PLAYERHOOK_ON_BEFORE_TELEPORT, PLAYERHOOK_ON_BEFORE_BUY_ITEM_FROM_VENDOR,
                PLAYERHOOK_ON_SEND_LIST_INVENTORY })
    {
    }

    void OnPlayerLogin(Player* player) override
    {
        MultiVendor::ClearActiveSelection(player);
    }

    void OnPlayerLogout(Player* player) override
    {
        MultiVendor::ClearActiveSelection(player);
    }

    void OnPlayerMapChanged(Player* player) override
    {
        MultiVendor::ClearActiveSelection(player);
    }

    bool OnPlayerBeforeTeleport(Player* player, uint32 /*mapId*/, float /*x*/, float /*y*/, float /*z*/,
        float /*orientation*/, uint32 /*options*/, Unit* /*target*/) override
    {
        MultiVendor::ClearActiveSelection(player);
        return true;
    }

    void OnPlayerSendListInventory(Player* player, ObjectGuid vendorGuid, uint32& vendorEntry) override
    {
        MultiVendor::ActiveSelection selection;
        if (!MultiVendor::GetActiveSelection(player, selection))
            return;

        if (selection.ShellGuid != vendorGuid || selection.VendorEntry != vendorEntry)
            MultiVendor::ClearActiveSelection(player);
    }

    void OnPlayerBeforeBuyItemFromVendor(Player* player, ObjectGuid vendorGuid, uint32 /*vendorSlot*/,
        uint32& item, uint8 /*count*/, uint8 /*bag*/, uint8 /*slot*/) override
    {
        if (item == 0)
            return;

        MultiVendor::ActiveSelection selection;
        if (!MultiVendor::GetActiveSelection(player, selection))
            return;

        std::shared_ptr<MultiVendor::Settings const> settings = MultiVendor::GetSettings();
        bool const validSelection = selection.ShellGuid == vendorGuid &&
            selection.VendorEntry == player->GetSession()->GetCurrentVendor() &&
            MultiVendor::IsVendorAllowed(*settings, selection.ShellEntry, selection.VendorEntry);

        if (validSelection)
            return;

        player->SendBuyError(BUY_ERR_CANT_FIND_ITEM, nullptr, item, 0);
        item = 0;
        MultiVendor::ClearActiveSelection(player);
    }
};

void AddSC_multi_vendor()
{
    new multi_vendor_world_script();
    new multi_vendor_all_creature_script();
    new multi_vendor_player_script();
}
