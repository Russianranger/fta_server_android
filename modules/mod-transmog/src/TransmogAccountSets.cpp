#include "TransmogAccountSets.h"

#include "Chat.h"
#include "DatabaseEnv.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Player.h"
#include "StringFormat.h"
#include "Transmogrification.h"
#include "Util.h"
#include "WorldPacket.h"
#include "WorldSession.h"
#include "WorldScript.h"

#include <charconv>
#include <list>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <unordered_set>
#include <utility>
#include <vector>

namespace
{
constexpr uint32 MAX_SET_ID = MAX_TRANSMOG_SETS;
constexpr uint32 MAX_REQUEST_ID = 9999999;
constexpr size_t MAX_PAYLOAD = 230;
constexpr size_t MAX_NAME_BYTES = 32;
constexpr size_t APPEARANCE_COUNT = 14;
constexpr size_t VALUE_COUNT = APPEARANCE_COUNT + 2;
constexpr char const* PREFIX = "DinkleTmog";

std::mutex requestMutex;
std::unordered_set<uint32> busyAccounts;
std::mutex transactionMutex;
std::list<TransactionCallback> transactions;

bool SetsEnabled()
{
#ifdef PRESETS
    return sTransmogrification->IsEnabled() &&
        sTransmogrification->GetEnableSets();
#else
    return false;
#endif
}

uint32 SetLimit()
{
#ifdef PRESETS
    return sTransmogrification->GetMaxSets();
#else
    return 0;
#endif
}

// Writes retain the account lock until completion, even after disconnect.
struct AccountRequest
{
    explicit AccountRequest(uint32 id) : accountId(id) { }

    ~AccountRequest()
    {
        std::lock_guard<std::mutex> lock(requestMutex);
        busyAccounts.erase(accountId);
    }

    uint32 accountId;
};

struct SavedSet
{
    std::string name;
    std::string data;
};

std::vector<std::string_view> Split(std::string_view text, char delimiter)
{
    std::vector<std::string_view> fields;
    while (true)
    {
        size_t end = text.find(delimiter);
        fields.push_back(text.substr(0, end));
        if (end == std::string_view::npos)
            return fields;
        text.remove_prefix(end + 1);
    }
}

bool ReadUInt(std::string_view text, uint32& value)
{
    if (text.empty())
        return false;
    auto result = std::from_chars(
        text.data(), text.data() + text.size(), value);
    return result.ec == std::errc() && result.ptr == text.data() + text.size();
}

bool ValidName(std::string const& name)
{
    if (name.empty() || name.size() > MAX_NAME_BYTES ||
        name.front() == ' ' || name.back() == ' ')
        return false;

    for (unsigned char c : name)
        if (c < 32 || c == 127 || c == '|')
            return false;

    std::wstring unicode;
    return Utf8toWStr(name, unicode);
}

bool ValidData(std::string_view data)
{
    if (data.size() > 175)
        return false;
    auto values = Split(data, ',');
    if (values.size() != VALUE_COUNT)
        return false;

    for (size_t index = 0; index < values.size(); ++index)
    {
        if (index < APPEARANCE_COUNT && values[index] == "-1")
            continue; // Restore the equipped item's original appearance.

        uint32 value = 0;
        if (!ReadUInt(values[index], value))
            return false;
        if (!value)
            continue; // Hidden appearance, or no weapon-glow override.

        if (index < APPEARANCE_COUNT)
        {
            ItemTemplate const* item = sObjectMgr->GetItemTemplate(value);
            if (!item || (item->Class != ITEM_CLASS_ARMOR &&
                item->Class != ITEM_CLASS_WEAPON))
                return false;
        }
        else if (value > 65535)
            return false;
    }
    return true;
}

void Send(Player* player, std::string const& payload)
{
    if (payload.size() > MAX_PAYLOAD)
        return;
    WorldPacket packet;
    ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON,
        player, player, std::string(PREFIX) + "\t" + payload);
    player->GetSession()->SendPacket(&packet);
}

void Error(Player* player, uint32 requestId, char const* code)
{
    Send(player, Acore::StringFormat("SETS_ERROR|{}|{}", requestId, code));
}

void ExecuteRequest(WorldSession* session, ObjectGuid guid,
    std::shared_ptr<AccountRequest> const& guard, uint32 requestId,
    std::string const& command, uint32 setId, std::string const& name,
    std::string const& data, PreparedQueryResult result)
{
    Player* player = session->GetPlayer();
    if (!player || player->GetGUID() != guid)
        return;

    // The configuration may have changed while the read was pending.
    if (!SetsEnabled())
    {
        Error(player, requestId, "DISABLED");
        return;
    }

    std::map<uint32, SavedSet> sets;
    if (result)
    {
        do
        {
            Field* fields = result->Fetch();
            uint32 id = fields[0].Get<uint8>();
            if (id && id <= MAX_SET_ID)
                sets.emplace(id, SavedSet{fields[1].Get<std::string>(),
                    fields[2].Get<std::string>()});
        } while (result->NextRow());
    }

    if (command == "SetsList")
    {
        Send(player, Acore::StringFormat(
            "SETS_BEGIN|{}|{}", requestId, SetLimit()));
        for (auto const& [id, saved] : sets)
            if (ValidName(saved.name))
                Send(player, Acore::StringFormat(
                    "SETS_ROW|{}|{}|{}", requestId, id, saved.name));
        Send(player, Acore::StringFormat("SETS_END|{}", requestId));
        return;
    }

    auto existing = sets.find(setId);
    if (setId && existing == sets.end())
    {
        Error(player, requestId, "NOT_FOUND");
        return;
    }

    if (command == "SetsLoad")
    {
        if (!ValidData(existing->second.data))
            Error(player, requestId, "INVALID_DATA");
        else
            Send(player, Acore::StringFormat(
                "SETS_DATA|{}|{}", requestId, existing->second.data));
        return;
    }

    CharacterDatabasePreparedStatement* statement = nullptr;
    if (command == "SetsSave")
    {
        bool create = setId == 0;
        if (create)
        {
            // Lowering the limit must not hide or strand existing sets.
            if (sets.size() >= SetLimit())
            {
                Error(player, requestId, "LIMIT");
                return;
            }
            setId = 1;
            while (setId <= MAX_SET_ID && sets.count(setId))
                ++setId;
            if (setId > MAX_SET_ID)
            {
                Error(player, requestId, "LIMIT");
                return;
            }
        }
        statement = CharacterDatabase.GetPreparedStatement(create ?
            CHAR_INS_ACCOUNT_TRANSMOG_SET : CHAR_UPD_ACCOUNT_TRANSMOG_SET);
        statement->SetData(0, name);
        statement->SetData(1, data);
        statement->SetData(2, guard->accountId);
        statement->SetData(3, uint8(setId));
    }
    else if (command == "SetsRename")
    {
        statement = CharacterDatabase.GetPreparedStatement(
            CHAR_RENAME_ACCOUNT_TRANSMOG_SET);
        statement->SetData(0, name);
        statement->SetData(1, guard->accountId);
        statement->SetData(2, uint8(setId));
    }
    else
    {
        statement = CharacterDatabase.GetPreparedStatement(
            CHAR_DEL_ACCOUNT_TRANSMOG_SET);
        statement->SetData(0, guard->accountId);
        statement->SetData(1, uint8(setId));
    }

    auto transaction = CharacterDatabase.BeginTransaction();
    transaction->Append(statement);
    auto callback = CharacterDatabase.AsyncCommitTransaction(transaction);
    callback.AfterComplete(
        [session, guid, guard, requestId, command, setId](bool success)
        {
            Player* current = ObjectAccessor::FindConnectedPlayer(guid);
            if (!current || current->GetSession() != session)
                return;
            if (!success)
                Error(current, requestId, "WRITE_FAILED");
            else
                Send(current, Acore::StringFormat(
                    "SETS_OK|{}|{}|{}", requestId, command, setId));
        });
    std::lock_guard<std::mutex> lock(transactionMutex);
    transactions.push_back(std::move(callback));
}

class TransmogAccountSetsWorldScript : public WorldScript
{
public:
    TransmogAccountSetsWorldScript() : WorldScript(
        "TransmogAccountSetsWorldScript", {WORLDHOOK_ON_UPDATE}) { }

    void OnUpdate(uint32 /*diff*/) override
    {
        std::list<TransactionCallback> pending;
        {
            std::lock_guard<std::mutex> lock(transactionMutex);
            pending.splice(pending.end(), transactions);
        }
        for (auto it = pending.begin(); it != pending.end();)
        {
            if (it->InvokeIfReady())
                it = pending.erase(it);
            else
                ++it;
        }
        std::lock_guard<std::mutex> lock(transactionMutex);
        transactions.splice(transactions.end(), pending);
    }
};
}

void AddSC_transmog_account_sets()
{
    new TransmogAccountSetsWorldScript();
}

bool HandleTransmogAccountSets(Player* player, std::string_view payload)
{
    if (payload.substr(0, 4) != "Sets")
        return false;
    if (!player || !player->GetSession() || payload.size() > MAX_PAYLOAD)
        return true;

    auto fields = Split(payload, '|');
    uint32 requestId = 0;
    if (fields.size() < 2 || !ReadUInt(fields[1], requestId) ||
        !requestId || requestId > MAX_REQUEST_ID)
        return true;

    std::string command(fields[0]);
    size_t count = command == "SetsList" ? 2 :
        command == "SetsSave" ? 5 : command == "SetsRename" ? 4 :
        (command == "SetsLoad" || command == "SetsDelete") ? 3 : 0;
    uint32 setId = 0;
    if (fields.size() != count || (count > 2 &&
        (!ReadUInt(fields[2], setId) || setId > MAX_SET_ID ||
        (!setId && command != "SetsSave"))))
    {
        Error(player, requestId, "INVALID_REQUEST");
        return true;
    }

    if (!SetsEnabled())
    {
        Error(player, requestId, "DISABLED");
        return true;
    }

    std::string name = count >= 4 ? std::string(fields[3]) : "";
    std::string data = count == 5 ? std::string(fields[4]) : "";
    if ((count >= 4 && !ValidName(name)) || (count == 5 && !ValidData(data)))
    {
        Error(player, requestId, "INVALID_REQUEST");
        return true;
    }

    WorldSession* session = player->GetSession();
    uint32 accountId = session->GetAccountId();
    std::shared_ptr<AccountRequest> guard;
    {
        std::lock_guard<std::mutex> lock(requestMutex);
        if (busyAccounts.insert(accountId).second)
            guard = std::make_shared<AccountRequest>(accountId);
    }
    if (!guard)
    {
        Error(player, requestId, "BUSY");
        return true;
    }

    auto statement = CharacterDatabase.GetPreparedStatement(
        CHAR_SEL_ACCOUNT_TRANSMOG_SETS);
    statement->SetData(0, accountId);
    ObjectGuid guid = player->GetGUID();
    session->GetQueryProcessor().AddCallback(
        CharacterDatabase.AsyncQuery(statement).WithPreparedCallback(
        [session, guid, guard, requestId, command, setId, name, data]
        (PreparedQueryResult result)
        {
            ExecuteRequest(session, guid, guard, requestId,
                command, setId, name, data, result);
        }));
    return true;
}
