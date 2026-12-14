#include "WarcraftXLGameObjectEditor.h"

#include "CellImpl.h"
#include "Chat.h"
#include "Config.h"
#include "DatabaseEnv.h"
#include "GameObject.h"
#include "GameObjectModel.h"
#include "GameTime.h"
#include "GridNotifiers.h"
#include "GridNotifiersImpl.h"
#include "Log.h"
#include "Map.h"
#include "MapMgr.h"
#include "ObjectAccessor.h"
#include "ObjectMgr.h"
#include "Opcodes.h"
#include "Player.h"
#include "PoolMgr.h"
#include "RBAC.h"
#include "ServerScript.h"
#include "ScriptMgr.h"
#include "SpawnData.h"
#include "StringFormat.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <G3D/Matrix3.h>
#include <G3D/Quat.h>
#include <G3D/Vector3.h>

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <deque>
#include <limits>
#include <mutex>
#include <string>
#include <string_view>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

namespace WarcraftXLGameObjectEditor
{
namespace
{
constexpr char const* ADDON_PREFIX = "WXLGO1";
constexpr uint32 ADDON_MAX_PAYLOAD = 230;
constexpr size_t MAX_NEARBY_RESULTS = 50;
constexpr uint32 NEARBY_REQUEST_THROTTLE_MS = 500;
constexpr float PI = 3.14159265358979323846f;
constexpr float MIN_TEMPLATE_SIZE = 0.01f;
constexpr float MAX_TEMPLATE_SIZE = 100.0f;

enum class EditMode : uint8
{
    Armed,
    Selected
};

enum class AuditAction : uint8
{
    Apply = 1,
    Undo = 2,
    SizeRollback = 3
};

struct EditorConfig
{
    bool Enabled = true;
    float MaxSelectionDistance = 40.0f;
    float MaxEditDistance = 100.0f;
    uint32 RequestThrottleMs = 40;
    uint32 SessionTimeoutSeconds = 300;
    uint32 MaxUndoDepth = 20;
    bool AllowInstanceMaps = false;
    bool AllowPooledSpawns = false;
    bool AllowEventSpawns = false;
    bool AllowManualSpawnGroups = false;
    bool AllowScriptedSpawns = false;
    bool AuditHistory = true;
    bool Debug = false;
};

struct Transform
{
    float x = 0.0f;
    float y = 0.0f;
    float z = 0.0f;
    float orientation = 0.0f;
    G3D::Quat rotation{ 0.0f, 0.0f, 0.0f, 1.0f };
};

struct UndoRecord
{
    Transform before;
    Transform after;
};

struct EditorSession
{
    EditMode mode = EditMode::Armed;
    ObjectGuid::LowType spawnId = 0;
    uint32 entry = 0;
    uint16 mapId = 0;
    ObjectGuid runtimeGuid;
    Transform baseline;
    Transform current;
    std::deque<UndoRecord> undo;
    std::deque<float> sizeUndo;
    uint32 sizeRevision = 0;
    uint32 selectionNonce = 0;
    uint32 lastClientSequence = 0;
    uint32 lastActivityMs = 0;
    uint32 lastMutationMs = 0;
    uint32 selectionPacketSuppressionStartedMs = 0;
};

struct NearbySnapshot
{
    uint32 requestId = 0;
    std::vector<uint32> spawnIds;
};

struct NearbyGameObject
{
    uint32 spawnId = 0;
    uint32 entry = 0;
    float distance = 0.0f;
    std::string name;
};

EditorConfig sConfig;

struct TemplateSizeUpdate
{
    float size = 1.0f;
    uint32 revision = 0;
};

std::vector<std::string_view> Split(std::string_view text, char delimiter)
{
    std::vector<std::string_view> fields;
    size_t begin = 0;
    while (begin <= text.size())
    {
        size_t end = text.find(delimiter, begin);
        if (end == std::string_view::npos)
            end = text.size();

        fields.emplace_back(text.substr(begin, end - begin));
        if (end == text.size())
            break;

        begin = end + 1;
    }
    return fields;
}

bool ParseFloat(std::string_view text, float& value)
{
    if (text.empty() || text.size() > 48)
        return false;

    std::string copy(text);
    char* end = nullptr;
    value = std::strtof(copy.c_str(), &end);
    return end && end != copy.c_str() && *end == '\0' && std::isfinite(value);
}

bool ParseUInt32(std::string_view text, uint32& value)
{
    if (text.empty() || text.size() > 10)
        return false;

    std::string copy(text);
    char* end = nullptr;
    unsigned long long const parsed = std::strtoull(copy.c_str(), &end, 10);
    if (!end || end == copy.c_str() || *end != '\0' || parsed > std::numeric_limits<uint32>::max())
        return false;

    value = uint32(parsed);
    return true;
}

std::string SanitizeAddonText(std::string text, size_t maxLength = 64)
{
    for (char& c : text)
    {
        unsigned char const uc = static_cast<unsigned char>(c);
        if (c == '|' || c == '\t' || c == '\r' || c == '\n' || uc < 32)
            c = ' ';
    }

    if (text.size() > maxLength)
        text.resize(maxLength);
    return text;
}

void SendAddonMessage(Player* player, std::string payload)
{
    if (!player || !player->GetSession())
        return;

    if (payload.size() > ADDON_MAX_PAYLOAD)
        payload.resize(ADDON_MAX_PAYLOAD);

    std::string const message = std::string(ADDON_PREFIX) + "\t" + payload;
    WorldPacket packet;
    ChatHandler::BuildChatPacket(packet, CHAT_MSG_WHISPER, LANG_ADDON, player, player, message);
    player->GetSession()->SendPacket(&packet);
}

void SendError(Player* player, std::string_view code, std::string message,
    uint32 selectionNonce = 0, uint32 clientSequence = 0, uint32 spawnId = 0)
{
    SendAddonMessage(player, Acore::StringFormat("ERROR|{}|{}|{}|{}|{}", code,
        SanitizeAddonText(std::move(message), 120), selectionNonce, clientSequence, spawnId));
}

bool IsAuthorized(Player* player)
{
    WorldSession* session = player ? player->GetSession() : nullptr;
    return session && player->IsGameMaster() && session->IsGMAccount() &&
        session->HasPermission(rbac::RBAC_PERM_COMMAND_GOBJECT_MOVE) &&
        session->HasPermission(rbac::RBAC_PERM_COMMAND_GOBJECT_TURN);
}

float RadiansToDegrees(float radians)
{
    return radians * (180.0f / PI);
}

float DegreesToRadians(float degrees)
{
    return degrees * (PI / 180.0f);
}

float NormalizeSignedRadians(float radians)
{
    if (!std::isfinite(radians))
        return 0.0f;

    radians = std::fmod(radians, 2.0f * PI);
    if (radians > PI)
        radians -= 2.0f * PI;
    else if (radians < -PI)
        radians += 2.0f * PI;
    return radians;
}

void GetEuler(Transform const& transform, float& yaw, float& pitch, float& roll)
{
    G3D::Matrix3(transform.rotation).toEulerAnglesZYX(yaw, pitch, roll);
}

Transform TransformFromGameObject(GameObject const* gameObject)
{
    Transform transform;
    if (!gameObject)
        return transform;

    transform.x = gameObject->GetPositionX();
    transform.y = gameObject->GetPositionY();
    transform.z = gameObject->GetPositionZ();
    transform.orientation = gameObject->GetOrientation();
    transform.rotation = gameObject->GetWorldRotation();
    return transform;
}

Transform TransformFromData(GameObjectData const& data)
{
    Transform transform;
    transform.x = data.posX;
    transform.y = data.posY;
    transform.z = data.posZ;
    transform.orientation = data.orientation;
    transform.rotation = data.rotation;
    return transform;
}

bool SameTransform(Transform const& left, Transform const& right)
{
    constexpr float POSITION_EPSILON = 0.0001f;
    constexpr float ROTATION_EPSILON = 0.00001f;

    if (std::fabs(left.x - right.x) > POSITION_EPSILON ||
        std::fabs(left.y - right.y) > POSITION_EPSILON ||
        std::fabs(left.z - right.z) > POSITION_EPSILON)
        return false;

    float const dot = std::fabs(left.rotation.x * right.rotation.x +
        left.rotation.y * right.rotation.y + left.rotation.z * right.rotation.z +
        left.rotation.w * right.rotation.w);
    return std::fabs(1.0f - dot) <= ROTATION_EPSILON;
}

bool IsDirty(EditorSession const& session)
{
    return !SameTransform(session.baseline, session.current);
}

class EditorManager
{
public:
    static EditorManager& Instance()
    {
        static EditorManager instance;
        return instance;
    }

    void LoadConfig()
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        sConfig.Enabled = sConfigMgr->GetOption<bool>("WarcraftXL.GameObjectEditor.Enable", true);
        sConfig.MaxSelectionDistance = std::clamp(
            sConfigMgr->GetOption<float>("WarcraftXL.GameObjectEditor.MaxSelectionDistance", 40.0f), 2.0f, 200.0f);
        sConfig.MaxEditDistance = std::clamp(
            sConfigMgr->GetOption<float>("WarcraftXL.GameObjectEditor.MaxEditDistance", 100.0f), 1.0f, 1000.0f);
        sConfig.RequestThrottleMs = std::min<uint32>(
            sConfigMgr->GetOption<uint32>("WarcraftXL.GameObjectEditor.RequestThrottleMs", 40), 5000);
        sConfig.SessionTimeoutSeconds = std::min<uint32>(
            sConfigMgr->GetOption<uint32>("WarcraftXL.GameObjectEditor.SessionTimeoutSeconds", 300), 86400);
        sConfig.MaxUndoDepth = std::min<uint32>(
            sConfigMgr->GetOption<uint32>("WarcraftXL.GameObjectEditor.MaxUndoDepth", 20), 100);
        sConfig.AllowInstanceMaps = sConfigMgr->GetOption<bool>("WarcraftXL.GameObjectEditor.AllowInstanceMaps", false);
        sConfig.AllowPooledSpawns = sConfigMgr->GetOption<bool>("WarcraftXL.GameObjectEditor.AllowPooledSpawns", false);
        sConfig.AllowEventSpawns = sConfigMgr->GetOption<bool>("WarcraftXL.GameObjectEditor.AllowEventSpawns", false);
        sConfig.AllowManualSpawnGroups = sConfigMgr->GetOption<bool>("WarcraftXL.GameObjectEditor.AllowManualSpawnGroups", false);
        sConfig.AllowScriptedSpawns = sConfigMgr->GetOption<bool>("WarcraftXL.GameObjectEditor.AllowScriptedSpawns", false);
        sConfig.AuditHistory = sConfigMgr->GetOption<bool>("WarcraftXL.GameObjectEditor.AuditHistory", true);
        sConfig.Debug = sConfigMgr->GetOption<bool>("WarcraftXL.GameObjectEditor.Debug", false);

        LOG_INFO("module", "WarcraftXL GameObject Editor: enabled={} selectionDistance={} maxEditDistance={} scriptedSpawns={}",
            sConfig.Enabled, sConfig.MaxSelectionDistance, sConfig.MaxEditDistance,
            sConfig.AllowScriptedSpawns);
    }

    void LoadEventSpawns()
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        _eventSpawns.clear();
        if (QueryResult result = WorldDatabase.Query("SELECT `guid` FROM `game_event_gameobject`"))
        {
            do
            {
                _eventSpawns.insert(result->Fetch()[0].Get<uint32>());
            } while (result->NextRow());
        }
    }

    void SendCapabilities(Player* player) const
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        bool const available = sConfig.Enabled && IsAuthorized(player);
        if (!available)
        {
            SendAddonMessage(player, "CAP|0|0|0|0");
            return;
        }

        SendAddonMessage(player, Acore::StringFormat("CAP|1|{:.2f}|1|0|4",
            sConfig.MaxSelectionDistance));
    }

    void HandleRequest(Player* player, std::string_view payload)
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        if (!player || !player->GetSession())
            return;

        std::vector<std::string_view> const fields = Split(payload, '|');
        if (fields.empty() || fields[0].empty())
            return;

        std::string_view const command = fields[0];
        if (command == "HELLO")
        {
            SendCapabilities(player);
            return;
        }

        if (!sConfig.Enabled || !IsAuthorized(player))
        {
            CleanupSession(player, true, false);
            ClearNearbyState(player);
            SendCapabilities(player);
            return;
        }

        if (sConfig.Debug)
            LOG_INFO("module", "WXLGO request player={} command={}", player->GetName(), command);

        if (command == "ARM")
            Arm(player);
        else if (command == "DISARM")
            Disarm(player);
        else if (command == "NEARBY")
            HandleNearbyRequest(player, fields);
        else if (command == "SELECT_NEARBY")
            HandleNearbySelection(player, fields);
        else if (command == "PREVIEW2")
            HandleNativePreview(player, fields);
        else if (command == "SPACE")
            HandleSpace(player, fields);
        else if (command == "MOVE_TO_PLAYER")
            MoveToPlayer(player, fields);
        else if (command == "APPLY")
            Apply(player, fields);
        else if (command == "CANCEL")
            Cancel(player, fields, true);
        else if (command == "UNDO")
            Undo(player, fields);
        else if (command == "SET_SIZE" || command == "UNDO_SIZE")
            ChangeTemplateSize(player, fields, command == "UNDO_SIZE");
        else if (command == "DESELECT")
            Deselect(player, fields);
        else
            SendError(player, "BAD_COMMAND", "Unknown editor command.");
    }

    void RefreshTemplateSizes(Map* map)
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        if (!map || !_sizeGeneration)
            return;

        uint64 const key = uint64(map->GetId()) << 32 | map->GetInstanceId();
        if (_mapSizeGenerations[key] == _sizeGeneration)
            return;

        // Execute on each map's own update thread, including loaded copies in other instances.
        for (auto const& [spawnId, gameObject] : map->GetGameObjectBySpawnIdStore())
        {
            if (!gameObject->IsInWorld())
                continue;

            auto const itr = _templateSizes.find(gameObject->GetEntry());
            if (itr == _templateSizes.end() || gameObject->GetObjectScale() == itr->second.size)
                continue;

            bool const collisionEnabled = gameObject->m_model && gameObject->m_model->isEnabled();
            gameObject->SetObjectScale(itr->second.size);
            // The public display setter rebuilds the collision model even when the display is unchanged.
            // Position-only updates retain the old scale in its bounds and inverse ray transform.
            gameObject->SetDisplayId(gameObject->GetDisplayId());
            gameObject->EnableCollision(collisionEnabled);
        }
        _mapSizeGenerations[key] = _sizeGeneration;
    }

    void ForgetMap(Map* map)
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        if (map)
            _mapSizeGenerations.erase(uint64(map->GetId()) << 32 | map->GetInstanceId());
    }

    bool HandleGameObjectClick(Player* player, GameObject* gameObject)
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        if (!player || !gameObject)
            return false;

        auto sessionItr = _sessions.find(player->GetGUID().GetCounter());
        if (sessionItr == _sessions.end() || sessionItr->second.mode != EditMode::Armed)
            return false;

        if (!sConfig.Enabled || !IsAuthorized(player))
        {
            _sessions.erase(sessionItr);
            return false;
        }

        Touch(sessionItr->second);
        SelectGameObject(player, gameObject, false);
        return true;
    }

    bool HandleGameObjectUsePacket(WorldSession* worldSession, WorldPacket const& packet)
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        if (!worldSession || !worldSession->GetPlayer())
            return false;

        uint16 const opcode = packet.GetOpcode();
        if (opcode != CMSG_GAMEOBJ_USE && opcode != CMSG_GAMEOBJ_REPORT_USE && opcode != CMSG_GET_MAIL_LIST)
            return false;

        Player* player = worldSession->GetPlayer();
        uint32 const playerGuid = player->GetGUID().GetCounter();
        auto sessionItr = _sessions.find(playerGuid);
        if (sessionItr == _sessions.end())
            return false;

        EditorSession& session = sessionItr->second;
        uint32 const now = GameTime::GetGameTimeMS().count();
        bool const duplicateSelectionPacket = session.mode == EditMode::Selected &&
            session.selectionPacketSuppressionStartedMs &&
            now - session.selectionPacketSuppressionStartedMs <= 500;
        if (session.mode != EditMode::Armed && !duplicateSelectionPacket)
            return false;

        if (packet.size() < sizeof(uint64))
            return false;

        WorldPacket packetCopy(packet);
        packetCopy.rpos(0);
        ObjectGuid gameObjectGuid;
        packetCopy >> gameObjectGuid;

        if (duplicateSelectionPacket)
        {
            if (session.runtimeGuid == gameObjectGuid)
                return true;
            return false;
        }

        GameObject* gameObject = player->GetMap() ? player->GetMap()->GetGameObject(gameObjectGuid) : nullptr;
        bool const handled = HandleGameObjectClick(player, gameObject);
        if (!handled)
            return false;

        sessionItr = _sessions.find(playerGuid);
        if (sessionItr != _sessions.end() && sessionItr->second.mode == EditMode::Selected)
            sessionItr->second.selectionPacketSuppressionStartedMs = now;
        return true;
    }

    void HandleGameObjectRemoved(GameObject* gameObject)
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        if (!gameObject)
            return;

        uint64 const runtimeGuid = gameObject->GetGUID().GetRawValue();
        if (_expectedRemovals.erase(runtimeGuid) != 0)
            return;

        std::vector<uint32> affectedPlayers;
        for (auto const& [playerGuid, session] : _sessions)
        {
            if (session.mode == EditMode::Selected && session.spawnId == gameObject->GetSpawnId() &&
                session.runtimeGuid == gameObject->GetGUID())
                affectedPlayers.push_back(playerGuid);
        }

        for (uint32 playerGuid : affectedPlayers)
        {
            auto itr = _sessions.find(playerGuid);
            if (itr == _sessions.end())
                continue;

            EditorSession& session = itr->second;
            if (Player* player = ObjectAccessor::FindConnectedPlayer(ObjectGuid::Create<HighGuid::Player>(playerGuid)))
            {
                SendError(player, "TARGET_GONE", "The selected GameObject left the world; the preview was discarded.",
                    session.selectionNonce, session.lastClientSequence, uint32(session.spawnId));
                SendAddonMessage(player, "DESELECTED");
            }

            ReleaseLock(playerGuid, session);
            _sessions.erase(itr);
        }
    }

    void OnPlayerLeavingWorld(Player* player)
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        CleanupSession(player, true, false);
        ClearNearbyState(player);
    }

    void CleanupAll()
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        std::vector<uint32> playerGuids;
        playerGuids.reserve(_sessions.size());
        for (auto const& [playerGuid, unused] : _sessions)
            playerGuids.push_back(playerGuid);

        for (uint32 playerGuid : playerGuids)
        {
            Player* player = ObjectAccessor::FindConnectedPlayer(ObjectGuid::Create<HighGuid::Player>(playerGuid));
            if (player)
            {
                CleanupSession(player, true, false);
                continue;
            }

            auto itr = _sessions.find(playerGuid);
            if (itr == _sessions.end())
                continue;
            ReleaseLock(playerGuid, itr->second);
            _sessions.erase(itr);
        }

        _nearbySnapshots.clear();
        _lastNearbyRequestMs.clear();
    }

    void UpdateTimeouts()
    {
        std::lock_guard<std::recursive_mutex> lock(_mutex);
        std::vector<uint32> unauthorized;
        for (auto const& [playerGuid, unused] : _sessions)
        {
            Player* player = ObjectAccessor::FindConnectedPlayer(ObjectGuid::Create<HighGuid::Player>(playerGuid));
            if (player && !IsAuthorized(player))
                unauthorized.push_back(playerGuid);
        }

        for (uint32 playerGuid : unauthorized)
        {
            if (Player* player = ObjectAccessor::FindConnectedPlayer(ObjectGuid::Create<HighGuid::Player>(playerGuid)))
            {
                auto const sessionItr = _sessions.find(playerGuid);
                EditorSession const* session = sessionItr != _sessions.end() ? &sessionItr->second : nullptr;
                SendError(player, "GM_MODE_REQUIRED", "The editor session was closed because GM mode is no longer active.",
                    session ? session->selectionNonce : 0, session ? session->lastClientSequence : 0,
                    session ? uint32(session->spawnId) : 0);
                CleanupSession(player, true, true);
                SendCapabilities(player);
            }
        }

        if (!sConfig.SessionTimeoutSeconds)
            return;

        uint32 const now = GameTime::GetGameTimeMS().count();
        uint32 const timeoutMs = sConfig.SessionTimeoutSeconds * IN_MILLISECONDS;
        std::vector<uint32> expired;
        for (auto const& [playerGuid, session] : _sessions)
        {
            if (session.lastActivityMs && now - session.lastActivityMs >= timeoutMs)
                expired.push_back(playerGuid);
        }

        for (uint32 playerGuid : expired)
        {
            Player* player = ObjectAccessor::FindConnectedPlayer(ObjectGuid::Create<HighGuid::Player>(playerGuid));
            if (player)
            {
                auto const sessionItr = _sessions.find(playerGuid);
                EditorSession const* session = sessionItr != _sessions.end() ? &sessionItr->second : nullptr;
                SendError(player, "TIMEOUT", "The inactive editor session was closed.",
                    session ? session->selectionNonce : 0, session ? session->lastClientSequence : 0,
                    session ? uint32(session->spawnId) : 0);
                CleanupSession(player, true, true);
            }
            else
            {
                auto itr = _sessions.find(playerGuid);
                if (itr == _sessions.end())
                    continue;
                ReleaseLock(playerGuid, itr->second);
                _sessions.erase(itr);
            }
        }
    }

private:
    uint32 NextSelectionNonce()
    {
        if (++_nextSelectionNonce == 0)
            ++_nextSelectionNonce;
        return _nextSelectionNonce;
    }

    void Touch(EditorSession& session)
    {
        session.lastActivityMs = GameTime::GetGameTimeMS().count();
    }

    void ClearNearbyState(Player* player)
    {
        if (!player)
            return;

        uint32 const playerGuid = player->GetGUID().GetCounter();
        _nearbySnapshots.erase(playerGuid);
        _lastNearbyRequestMs.erase(playerGuid);
    }

    bool SelectGameObject(Player* player, GameObject* gameObject, bool replaceExisting)
    {
        if (!player || !gameObject || !gameObject->IsInWorld() || !gameObject->InSamePhase(player))
        {
            SendError(player, "UNSAFE_TARGET", "That GameObject is not visible in your current phase.");
            return false;
        }

        uint32 const playerGuid = player->GetGUID().GetCounter();
        auto sessionItr = _sessions.find(playerGuid);
        if (!replaceExisting && (sessionItr == _sessions.end() || sessionItr->second.mode != EditMode::Armed))
            return false;

        std::string restriction;
        if (!CanSelect(player, gameObject, restriction))
        {
            SendError(player, "UNSAFE_TARGET", restriction);
            return false;
        }

        uint32 const spawnId = uint32(gameObject->GetSpawnId());
        auto lockItr = _spawnLocks.find(spawnId);
        if (lockItr != _spawnLocks.end() && lockItr->second != playerGuid)
        {
            SendError(player, "LOCKED", "That GameObject is already being edited by another GM.");
            return false;
        }

        if (sessionItr != _sessions.end() && sessionItr->second.mode == EditMode::Selected &&
            uint32(sessionItr->second.spawnId) == spawnId)
        {
            Touch(sessionItr->second);
            SendSelected(player, sessionItr->second,
                gameObject->GetGOInfo() ? gameObject->GetGOInfo()->name : "GameObject");
            return true;
        }

        if (replaceExisting)
            CleanupSession(player, true, false);

        EditorSession session;
        session.mode = EditMode::Selected;
        session.spawnId = gameObject->GetSpawnId();
        session.entry = gameObject->GetEntry();
        session.mapId = uint16(gameObject->GetMapId());
        session.runtimeGuid = gameObject->GetGUID();
        session.baseline = TransformFromGameObject(gameObject);
        session.current = session.baseline;
        session.selectionNonce = NextSelectionNonce();
        Touch(session);

        _spawnLocks[spawnId] = playerGuid;
        EditorSession& storedSession = _sessions[playerGuid] = std::move(session);
        SendSelected(player, storedSession,
            gameObject->GetGOInfo() ? gameObject->GetGOInfo()->name : "GameObject");
        return true;
    }

    void HandleNearbyRequest(Player* player, std::vector<std::string_view> const& fields)
    {
        uint32 requestId = 0;
        if (fields.size() != 2 || !ParseUInt32(fields[1], requestId) || requestId == 0)
        {
            SendError(player, "BAD_NEARBY_REQUEST", "NEARBY requires exactly one nonzero request ID.");
            return;
        }

        uint32 const playerGuid = player->GetGUID().GetCounter();
        uint32 const now = GameTime::GetGameTimeMS().count();
        auto const throttleItr = _lastNearbyRequestMs.find(playerGuid);
        if (throttleItr != _lastNearbyRequestMs.end() &&
            now - throttleItr->second < NEARBY_REQUEST_THROTTLE_MS)
        {
            SendError(player, "NEARBY_THROTTLED", "Wait briefly before refreshing the nearby GameObject list.");
            return;
        }
        _lastNearbyRequestMs[playerGuid] = now;

        if (auto sessionItr = _sessions.find(playerGuid); sessionItr != _sessions.end())
            Touch(sessionItr->second);

        std::vector<GameObject*> loadedObjects;
        if (player->GetMap())
        {
            Acore::GameObjectInRangeCheck check(player->GetPositionX(), player->GetPositionY(),
                player->GetPositionZ(), sConfig.MaxSelectionDistance);
            Acore::GameObjectListSearcher<Acore::GameObjectInRangeCheck> searcher(player, loadedObjects, check);
            Cell::VisitObjects(player, searcher, sConfig.MaxSelectionDistance);
        }

        std::vector<NearbyGameObject> nearby;
        nearby.reserve(std::min(loadedObjects.size(), MAX_NEARBY_RESULTS));
        std::unordered_set<uint32> seenSpawnIds;
        for (GameObject* gameObject : loadedObjects)
        {
            if (!gameObject || !gameObject->IsInWorld() || !gameObject->InSamePhase(player))
                continue;

            std::string restriction;
            if (!CanSelect(player, gameObject, restriction))
                continue;

            uint32 const spawnId = uint32(gameObject->GetSpawnId());
            auto const lockItr = _spawnLocks.find(spawnId);
            if (lockItr != _spawnLocks.end() && lockItr->second != playerGuid)
                continue;
            if (!seenSpawnIds.insert(spawnId).second)
                continue;

            NearbyGameObject candidate;
            candidate.spawnId = spawnId;
            candidate.entry = gameObject->GetEntry();
            candidate.distance = player->GetExactDist(gameObject);
            candidate.name = gameObject->GetGOInfo() ? gameObject->GetGOInfo()->name : "GameObject";
            nearby.push_back(std::move(candidate));
        }

        std::sort(nearby.begin(), nearby.end(), [](NearbyGameObject const& left, NearbyGameObject const& right)
        {
            if (left.distance != right.distance)
                return left.distance < right.distance;
            return left.spawnId < right.spawnId;
        });
        if (nearby.size() > MAX_NEARBY_RESULTS)
            nearby.resize(MAX_NEARBY_RESULTS);

        NearbySnapshot snapshot;
        snapshot.requestId = requestId;
        snapshot.spawnIds.reserve(nearby.size());
        for (NearbyGameObject const& candidate : nearby)
            snapshot.spawnIds.push_back(candidate.spawnId);
        _nearbySnapshots[playerGuid] = std::move(snapshot);

        uint32 const count = uint32(nearby.size());
        SendAddonMessage(player, Acore::StringFormat("NEARBY_BEGIN|{}|{}", requestId, count));
        for (size_t index = 0; index < nearby.size(); ++index)
        {
            NearbyGameObject const& candidate = nearby[index];
            SendAddonMessage(player, Acore::StringFormat("NEARBY_ITEM|{}|{}|{}|{}|{:.2f}|{}",
                requestId, index + 1, candidate.spawnId, candidate.entry, candidate.distance,
                SanitizeAddonText(candidate.name, 80)));
        }
        SendAddonMessage(player, Acore::StringFormat("NEARBY_END|{}|{}", requestId, count));
    }

    GameObject* FindLoadedNearbyGameObject(Player* player, uint32 spawnId) const
    {
        if (!player || !player->GetMap() || !spawnId)
            return nullptr;

        auto const bounds = player->GetMap()->GetGameObjectBySpawnIdStore().equal_range(spawnId);
        for (auto itr = bounds.first; itr != bounds.second; ++itr)
        {
            GameObject* gameObject = itr->second;
            if (gameObject && gameObject->IsInWorld() && gameObject->InSamePhase(player) &&
                player->GetDistance(gameObject) <= sConfig.MaxSelectionDistance)
                return gameObject;
        }
        return nullptr;
    }

    void HandleNearbySelection(Player* player, std::vector<std::string_view> const& fields)
    {
        uint32 requestId = 0;
        uint32 spawnId = 0;
        if (fields.size() != 3 || !ParseUInt32(fields[1], requestId) ||
            !ParseUInt32(fields[2], spawnId) || requestId == 0 || spawnId == 0)
        {
            SendError(player, "BAD_NEARBY_SELECTION",
                "SELECT_NEARBY requires a nonzero request ID and spawn GUID.");
            return;
        }

        uint32 const playerGuid = player->GetGUID().GetCounter();
        auto snapshotItr = _nearbySnapshots.find(playerGuid);
        if (snapshotItr == _nearbySnapshots.end() || snapshotItr->second.requestId != requestId)
        {
            SendError(player, "STALE_NEARBY", "Refresh the nearby GameObject list before selecting that row.");
            return;
        }

        std::vector<uint32> const& allowedSpawnIds = snapshotItr->second.spawnIds;
        if (std::find(allowedSpawnIds.begin(), allowedSpawnIds.end(), spawnId) == allowedSpawnIds.end())
        {
            SendError(player, "BAD_NEARBY_SELECTION", "That GameObject was not in the returned nearby list.");
            return;
        }

        GameObject* gameObject = FindLoadedNearbyGameObject(player, spawnId);
        if (!gameObject)
        {
            SendError(player, "NEARBY_TARGET_GONE",
                "That nearby GameObject is no longer loaded, visible, or in range.");
            return;
        }

        if (SelectGameObject(player, gameObject, true))
            _nearbySnapshots.erase(playerGuid);
    }

    void Arm(Player* player)
    {
        CleanupSession(player, true, false);

        EditorSession session;
        session.mode = EditMode::Armed;
        Touch(session);
        _sessions[player->GetGUID().GetCounter()] = std::move(session);
        SendAddonMessage(player, "ARMED");
    }

    void Disarm(Player* player)
    {
        CleanupSession(player, true, false);
        SendAck(player, "DISARM");
    }

    void SendAck(Player* player, std::string_view operation, EditorSession const* session = nullptr) const
    {
        SendAddonMessage(player, Acore::StringFormat("ACK|{}|{}|{}|{}", operation,
            session && !session->undo.empty() ? 1 : 0,
            session ? session->selectionNonce : 0,
            session ? session->lastClientSequence : 0));
    }

    bool GetCorrelatedSession(Player* player, std::vector<std::string_view> const& fields,
        size_t expectedFieldCount, bool requireCurrentSequence, EditorSession*& session,
        uint32& requestNonce, uint32& requestSpawnId, uint32& requestSequence)
    {
        if (fields.size() != expectedFieldCount || !ParseUInt32(fields[1], requestNonce) ||
            !ParseUInt32(fields[2], requestSpawnId) || !ParseUInt32(fields[3], requestSequence) ||
            requestNonce == 0 || requestSpawnId == 0)
        {
            SendError(player, "BAD_REQUEST", "The editor request has an invalid selection identity.",
                requestNonce, requestSequence, requestSpawnId);
            return false;
        }

        auto itr = _sessions.find(player->GetGUID().GetCounter());
        if (itr == _sessions.end() || itr->second.mode != EditMode::Selected)
        {
            SendError(player, "NO_SELECTION", "Select a GameObject first.",
                requestNonce, requestSequence, requestSpawnId);
            return false;
        }

        session = &itr->second;
        Touch(*session);
        if (requestNonce != session->selectionNonce || requestSpawnId != uint32(session->spawnId))
        {
            SendError(player, "STALE_SELECTION", "That request belongs to an earlier GameObject selection.",
                requestNonce, requestSequence, requestSpawnId);
            SendState(player, *session);
            return false;
        }

        if (requireCurrentSequence && requestSequence != session->lastClientSequence)
        {
            SendError(player, "OUT_OF_ORDER", "Wait for the current mouse preview to finish first.",
                requestNonce, requestSequence, requestSpawnId);
            SendState(player, *session);
            return false;
        }

        return true;
    }

    void HandleSpace(Player* player, std::vector<std::string_view> const& fields)
    {
        EditorSession* session = nullptr;
        uint32 requestNonce = 0;
        uint32 requestSpawnId = 0;
        uint32 requestSequence = 0;
        if (!GetCorrelatedSession(player, fields, 5, false, session,
            requestNonce, requestSpawnId, requestSequence))
            return;

        if (fields[4] != "WORLD" && fields[4] != "LOCAL")
        {
            SendError(player, "BAD_SPACE", "SPACE requires WORLD or LOCAL.",
                requestNonce, requestSequence, requestSpawnId);
            return;
        }

        Touch(*session);
        SendAck(player, "SPACE", session);
    }

    bool CanSelect(Player* player, GameObject* gameObject, std::string& reason) const
    {
        if (!gameObject->GetSpawnId() || gameObject->GetOwnerGUID())
        {
            reason = "Only permanent database GameObjects can be edited.";
            return false;
        }

        GameObjectData const* data = gameObject->GetGameObjectData();
        if (!data || !data->dbData)
        {
            reason = "The selected object has no persistent spawn data.";
            return false;
        }

        if (gameObject->IsTransport())
        {
            reason = "Transports cannot be edited with this tool.";
            return false;
        }

        if (!sConfig.AllowInstanceMaps && gameObject->GetMap()->Instanceable())
        {
            reason = "Instance-map GameObjects are disabled by configuration.";
            return false;
        }

        uint32 const spawnId = uint32(gameObject->GetSpawnId());
        if (!sConfig.AllowPooledSpawns && sPoolMgr->IsPartOfAPool<GameObject>(spawnId))
        {
            reason = "Pooled GameObjects are disabled by configuration.";
            return false;
        }

        if (!sConfig.AllowEventSpawns && _eventSpawns.find(spawnId) != _eventSpawns.end())
        {
            reason = "Game-event GameObjects are disabled by configuration.";
            return false;
        }

        if (!sConfig.AllowManualSpawnGroups && data->spawnGroupId)
        {
            if (SpawnGroupTemplateData const* group = sObjectMgr->GetSpawnGroupData(data->spawnGroupId))
            {
                if (group->flags & SPAWNGROUP_FLAG_MANUAL_SPAWN)
                {
                    reason = "Manual spawn-group GameObjects are disabled by configuration.";
                    return false;
                }
            }
        }

        if (!sConfig.AllowScriptedSpawns &&
            (data->ScriptId != 0 || (gameObject->GetGOInfo() && gameObject->GetGOInfo()->ScriptId != 0)))
        {
            reason = "Scripted GameObjects are disabled by configuration.";
            return false;
        }

        if (player->GetMap() != gameObject->GetMap() || player->GetDistance(gameObject) > sConfig.MaxSelectionDistance)
        {
            reason = "The GameObject is too far away.";
            return false;
        }

        return true;
    }

    bool GetSelectedSession(Player* player, EditorSession*& session)
    {
        auto itr = _sessions.find(player->GetGUID().GetCounter());
        if (itr == _sessions.end() || itr->second.mode != EditMode::Selected)
        {
            SendError(player, "NO_SELECTION", "Select a GameObject first.");
            return false;
        }

        session = &itr->second;
        Touch(*session);
        return true;
    }

    bool CheckMutationThrottle(Player* player, EditorSession& session)
    {
        uint32 const now = GameTime::GetGameTimeMS().count();
        if (sConfig.RequestThrottleMs && session.lastMutationMs &&
            now - session.lastMutationMs < sConfig.RequestThrottleMs)
        {
            SendError(player, "THROTTLED", "Transform requests are arriving too quickly.",
                session.selectionNonce, session.lastClientSequence, uint32(session.spawnId));
            return false;
        }

        session.lastMutationMs = now;
        return true;
    }

    GameObject* FindSelectedGameObject(Player* player, EditorSession const& session) const
    {
        if (!player || !player->GetMap() || player->GetMapId() != session.mapId)
            return nullptr;

        if (session.runtimeGuid)
            if (GameObject* gameObject = player->GetMap()->GetGameObject(session.runtimeGuid))
                return gameObject;

        auto const bounds = player->GetMap()->GetGameObjectBySpawnIdStore().equal_range(session.spawnId);
        for (auto itr = bounds.first; itr != bounds.second; ++itr)
            if (itr->second && itr->second->IsInWorld())
                return itr->second;
        return nullptr;
    }

    bool ValidateTransform(EditorSession const& session, Transform& transform, std::string& reason) const
    {
        if (!std::isfinite(transform.x) || !std::isfinite(transform.y) || !std::isfinite(transform.z) ||
            !std::isfinite(transform.rotation.x) || !std::isfinite(transform.rotation.y) ||
            !std::isfinite(transform.rotation.z) || !std::isfinite(transform.rotation.w))
        {
            reason = "The transform contains a non-finite value.";
            return false;
        }

        float const lengthSquared = transform.rotation.x * transform.rotation.x +
            transform.rotation.y * transform.rotation.y + transform.rotation.z * transform.rotation.z +
            transform.rotation.w * transform.rotation.w;
        if (!std::isfinite(lengthSquared) || lengthSquared < 0.000001f)
        {
            reason = "The rotation quaternion is invalid.";
            return false;
        }

        float const inverseLength = 1.0f / std::sqrt(lengthSquared);
        transform.rotation.x *= inverseLength;
        transform.rotation.y *= inverseLength;
        transform.rotation.z *= inverseLength;
        transform.rotation.w *= inverseLength;

        float yaw = 0.0f;
        float pitch = 0.0f;
        float roll = 0.0f;
        GetEuler(transform, yaw, pitch, roll);
        transform.orientation = Position::NormalizeOrientation(yaw);

        Position const position(transform.x, transform.y, transform.z, transform.orientation);
        if (!MapMgr::IsValidMapCoord(session.mapId, position))
        {
            reason = "The requested map coordinates are invalid.";
            return false;
        }

        float const dx = transform.x - session.baseline.x;
        float const dy = transform.y - session.baseline.y;
        float const dz = transform.z - session.baseline.z;
        if (std::sqrt(dx * dx + dy * dy + dz * dz) > sConfig.MaxEditDistance)
        {
            reason = "The preview exceeds the configured edit-distance limit.";
            return false;
        }

        return true;
    }

    bool SetCachedTransform(ObjectGuid::LowType spawnId, Transform const& transform)
    {
        GameObjectData const* existing = sObjectMgr->GetGameObjectData(spawnId);
        if (!existing)
            return false;

        GameObjectData& data = sObjectMgr->NewGOData(spawnId);
        sObjectMgr->RemoveGameobjectFromGrid(spawnId, &data);
        data.posX = transform.x;
        data.posY = transform.y;
        data.posZ = transform.z;
        data.orientation = transform.orientation;
        data.rotation = transform.rotation;
        sObjectMgr->AddGameobjectToGrid(spawnId, &data);
        return true;
    }

    bool SetPreviewTransform(Player* player, EditorSession& session, Transform transform)
    {
        std::string validationError;
        if (!ValidateTransform(session, transform, validationError))
        {
            SendError(player, "BAD_TRANSFORM", validationError,
                session.selectionNonce, session.lastClientSequence, uint32(session.spawnId));
            return false;
        }

        GameObject* gameObject = FindSelectedGameObject(player, session);
        if (!gameObject || !gameObject->IsInWorld() || !gameObject->InSamePhase(player) ||
            gameObject->GetSpawnId() != session.spawnId || gameObject->GetEntry() != session.entry ||
            !sObjectMgr->GetGameObjectData(session.spawnId))
        {
            SendError(player, "TARGET_GONE", "The selected GameObject is no longer loaded in your phase.",
                session.selectionNonce, session.lastClientSequence, uint32(session.spawnId));
            return false;
        }

        // Protocol 4 previews belong only to this editor session. Apply changes the shared world.
        session.runtimeGuid = gameObject->GetGUID();
        session.current = transform;
        return true;
    }

    bool ReplaceLiveGameObject(Player* player, EditorSession& session, Transform transform)
    {
        std::string validationError;
        if (!ValidateTransform(session, transform, validationError))
        {
            SendError(player, "BAD_TRANSFORM", validationError,
                session.selectionNonce, session.lastClientSequence, uint32(session.spawnId));
            return false;
        }

        GameObject* oldObject = FindSelectedGameObject(player, session);
        GameObjectData const* oldData = sObjectMgr->GetGameObjectData(session.spawnId);
        if (!oldObject || !oldObject->IsInWorld() || !oldObject->InSamePhase(player) ||
            oldObject->GetSpawnId() != session.spawnId || oldObject->GetEntry() != session.entry || !oldData)
        {
            SendError(player, "TARGET_GONE", "The selected GameObject is no longer loaded.",
                session.selectionNonce, session.lastClientSequence, uint32(session.spawnId));
            return false;
        }

        Transform const previous = TransformFromData(*oldData);
        Map* map = oldObject->GetMap();
        uint64 const oldRuntimeGuid = oldObject->GetGUID().GetRawValue();

        if (!SetCachedTransform(session.spawnId, transform))
        {
            SendError(player, "CACHE_FAILED", "The GameObject cache could not be updated.",
                session.selectionNonce, session.lastClientSequence, uint32(session.spawnId));
            return false;
        }

        _expectedRemovals.insert(oldRuntimeGuid);
        oldObject->Delete();

        GameObject* replacement = new GameObject();
        if (!replacement->LoadGameObjectFromDB(session.spawnId, map, true))
        {
            delete replacement;
            SetCachedTransform(session.spawnId, previous);

            GameObject* restored = new GameObject();
            if (restored->LoadGameObjectFromDB(session.spawnId, map, true))
                session.runtimeGuid = restored->GetGUID();
            else
            {
                delete restored;
                session.runtimeGuid.Clear();
            }

            session.current = previous;
            SendError(player, "RELOAD_FAILED", "The live update failed and the previous transform was restored.",
                session.selectionNonce, session.lastClientSequence, uint32(session.spawnId));
            return false;
        }

        session.runtimeGuid = replacement->GetGUID();
        session.current = transform;

        if (sConfig.Debug)
            LOG_INFO("module", "WXLGO live update spawn={} oldRuntime={} newRuntime={} pos=({}, {}, {})",
                uint32(session.spawnId), oldRuntimeGuid, session.runtimeGuid.GetRawValue(),
                transform.x, transform.y, transform.z);
        return true;
    }

    void HandleNativePreview(Player* player, std::vector<std::string_view> const& fields)
    {
        EditorSession* session = nullptr;
        if (!GetSelectedSession(player, session))
            return;

        uint32 nonce = 0;
        uint32 spawnId = 0;
        uint32 clientSequence = 0;
        if (fields.size() > 1) ParseUInt32(fields[1], nonce);
        if (fields.size() > 2) ParseUInt32(fields[2], spawnId);
        if (fields.size() > 3) ParseUInt32(fields[3], clientSequence);

        if (fields.size() != 10)
        {
            SendError(player, "BAD_PREVIEW", "PREVIEW2 requires nonce, spawn, sequence, x, y, z, yaw, pitch, and roll.",
                nonce, clientSequence, spawnId);
            SendState(player, *session);
            return;
        }

        if (!ParseUInt32(fields[1], nonce) || !ParseUInt32(fields[2], spawnId) ||
            !ParseUInt32(fields[3], clientSequence) || clientSequence == 0)
        {
            SendError(player, "BAD_PREVIEW", "PREVIEW2 contains an invalid selection identity or sequence.",
                nonce, clientSequence, spawnId);
            SendState(player, *session);
            return;
        }

        if (nonce != session->selectionNonce || spawnId != uint32(session->spawnId))
        {
            SendError(player, "STALE_SELECTION", "That drag belongs to an earlier GameObject selection.",
                nonce, clientSequence, spawnId);
            SendState(player, *session);
            return;
        }

        if (clientSequence <= session->lastClientSequence)
        {
            SendState(player, *session);
            SendAck(player, "PREVIEW2", session);
            return;
        }

        if (!CheckMutationThrottle(player, *session))
        {
            SendState(player, *session);
            return;
        }

        float yawDegrees = 0.0f;
        float pitchDegrees = 0.0f;
        float rollDegrees = 0.0f;
        Transform target = session->current;
        if (!ParseFloat(fields[4], target.x) || !ParseFloat(fields[5], target.y) ||
            !ParseFloat(fields[6], target.z) || !ParseFloat(fields[7], yawDegrees) ||
            !ParseFloat(fields[8], pitchDegrees) || !ParseFloat(fields[9], rollDegrees))
        {
            SendError(player, "BAD_PREVIEW", "PREVIEW2 contains an invalid transform number.",
                nonce, clientSequence, spawnId);
            SendState(player, *session);
            return;
        }

        float const yaw = NormalizeSignedRadians(DegreesToRadians(yawDegrees));
        float const pitch = NormalizeSignedRadians(DegreesToRadians(pitchDegrees));
        float const roll = NormalizeSignedRadians(DegreesToRadians(rollDegrees));
        target.orientation = Position::NormalizeOrientation(yaw);
        target.rotation = G3D::Quat(G3D::Matrix3::fromEulerAnglesZYX(yaw, pitch, roll));

        if (!SetPreviewTransform(player, *session, target))
        {
            SendState(player, *session);
            return;
        }

        session->lastClientSequence = clientSequence;
        SendState(player, *session);
        SendAck(player, "PREVIEW2", session);
    }

    void MoveToPlayer(Player* player, std::vector<std::string_view> const& fields)
    {
        EditorSession* session = nullptr;
        uint32 requestNonce = 0;
        uint32 requestSpawnId = 0;
        uint32 requestSequence = 0;
        if (!GetCorrelatedSession(player, fields, 4, true, session,
            requestNonce, requestSpawnId, requestSequence) || !CheckMutationThrottle(player, *session))
            return;

        Transform target = session->current;
        target.x = player->GetPositionX();
        target.y = player->GetPositionY();
        target.z = player->GetPositionZ();
        if (!SetPreviewTransform(player, *session, target))
        {
            SendState(player, *session);
            return;
        }

        SendState(player, *session);
        SendAck(player, "MOVE_TO_PLAYER", session);
    }

    void Apply(Player* player, std::vector<std::string_view> const& fields)
    {
        EditorSession* session = nullptr;
        uint32 requestNonce = 0;
        uint32 requestSpawnId = 0;
        uint32 requestSequence = 0;
        if (!GetCorrelatedSession(player, fields, 4, true, session,
            requestNonce, requestSpawnId, requestSequence))
            return;

        if (!IsDirty(*session))
        {
            SendAck(player, "APPLY", session);
            SendState(player, *session);
            return;
        }

        Transform const before = session->baseline;
        Transform const after = session->current;
        if (!ReplaceLiveGameObject(player, *session, after))
        {
            SendState(player, *session);
            return;
        }

        if (!PersistTransform(player, *session, before, after, AuditAction::Apply))
        {
            ReplaceLiveGameObject(player, *session, before);
            SendState(player, *session);
            return;
        }

        if (sConfig.MaxUndoDepth)
        {
            session->undo.push_back({ before, after });
            while (session->undo.size() > sConfig.MaxUndoDepth)
                session->undo.pop_front();
        }

        session->baseline = after;
        SendState(player, *session);
        SendAck(player, "APPLY", session);
    }

    void Cancel(Player* player, std::vector<std::string_view> const& fields, bool sendAck)
    {
        EditorSession* session = nullptr;
        uint32 requestNonce = 0;
        uint32 requestSpawnId = 0;
        uint32 requestSequence = 0;
        if (!GetCorrelatedSession(player, fields, 4, false, session,
            requestNonce, requestSpawnId, requestSequence))
            return;

        session->current = session->baseline;
        SendState(player, *session);
        if (sendAck)
            SendAck(player, "CANCEL", session);
    }

    void Undo(Player* player, std::vector<std::string_view> const& fields)
    {
        EditorSession* session = nullptr;
        uint32 requestNonce = 0;
        uint32 requestSpawnId = 0;
        uint32 requestSequence = 0;
        if (!GetCorrelatedSession(player, fields, 4, true, session,
            requestNonce, requestSpawnId, requestSequence) || !CheckMutationThrottle(player, *session))
            return;

        session->current = session->baseline;

        if (session->undo.empty())
        {
            SendError(player, "NOTHING_TO_UNDO", "There is no applied transform to undo for this selection.",
                session->selectionNonce, session->lastClientSequence, uint32(session->spawnId));
            SendState(player, *session);
            return;
        }

        UndoRecord const record = session->undo.back();
        Transform const beforeUndo = session->baseline;
        if (!ReplaceLiveGameObject(player, *session, record.before))
        {
            SendState(player, *session);
            return;
        }

        if (!PersistTransform(player, *session, beforeUndo, record.before, AuditAction::Undo))
        {
            ReplaceLiveGameObject(player, *session, beforeUndo);
            SendState(player, *session);
            return;
        }

        session->undo.pop_back();
        session->baseline = record.before;
        session->current = record.before;
        SendState(player, *session);
        SendAck(player, "UNDO", session);
    }

    void Deselect(Player* player, std::vector<std::string_view> const& fields)
    {
        EditorSession* session = nullptr;
        uint32 requestNonce = 0;
        uint32 requestSpawnId = 0;
        uint32 requestSequence = 0;
        if (!GetCorrelatedSession(player, fields, 4, false, session,
            requestNonce, requestSpawnId, requestSequence))
            return;

        CleanupSession(player, true, true);
    }

    bool PersistTransform(Player* player, EditorSession const& session, Transform const& before,
        Transform const& after, AuditAction action)
    {
        GameObjectData const* data = sObjectMgr->GetGameObjectData(session.spawnId);
        if (!data)
        {
            SendError(player, "PERSIST_FAILED", "The GameObject persistence record is no longer available.",
                session.selectionNonce, session.lastClientSequence, uint32(session.spawnId));
            return false;
        }

        uint32 const zoneId = sMapMgr->GetZoneId(data->phaseMask, data->mapid, after.x, after.y, after.z);
        uint32 const areaId = sMapMgr->GetAreaId(data->phaseMask, data->mapid, after.x, after.y, after.z);
        WorldDatabaseTransaction transaction = WorldDatabase.BeginTransaction();
        transaction->Append(
            "UPDATE `gameobject` SET `zoneId`={}, `areaId`={}, `position_x`={:.9g}, `position_y`={:.9g}, "
            "`position_z`={:.9g}, `orientation`={:.9g}, `rotation0`={:.9g}, `rotation1`={:.9g}, "
            "`rotation2`={:.9g}, `rotation3`={:.9g} WHERE `guid`={}",
            zoneId, areaId, after.x, after.y, after.z, after.orientation,
            after.rotation.x, after.rotation.y, after.rotation.z, after.rotation.w,
            uint32(session.spawnId));

        if (sConfig.AuditHistory)
        {
            transaction->Append(
                "INSERT INTO `mod_warcraftxl_go_edit_history` "
                "(`spawn_guid`,`gameobject_entry`,`map_id`,`editor_account`,`editor_guid`,`action`,"
                "`before_x`,`before_y`,`before_z`,`before_o`,`before_r0`,`before_r1`,`before_r2`,`before_r3`,"
                "`after_x`,`after_y`,`after_z`,`after_o`,`after_r0`,`after_r1`,`after_r2`,`after_r3`) VALUES "
                "({},{},{},{},{},{},{:.9g},{:.9g},{:.9g},{:.9g},{:.9g},{:.9g},{:.9g},{:.9g},"
                "{:.9g},{:.9g},{:.9g},{:.9g},{:.9g},{:.9g},{:.9g},{:.9g})",
                uint32(session.spawnId), session.entry, session.mapId,
                player->GetSession()->GetAccountId(), player->GetGUID().GetCounter(), uint32(action),
                before.x, before.y, before.z, before.orientation,
                before.rotation.x, before.rotation.y, before.rotation.z, before.rotation.w,
                after.x, after.y, after.z, after.orientation,
                after.rotation.x, after.rotation.y, after.rotation.z, after.rotation.w);
        }

        WorldDatabase.CommitTransaction(transaction);
        LOG_INFO("module", "WXLGO {} by account={} character={} spawn={} entry={} map={} from=({}, {}, {}) to=({}, {}, {})",
            action == AuditAction::Apply ? "apply" : "undo", player->GetSession()->GetAccountId(),
            player->GetGUID().GetCounter(), uint32(session.spawnId), session.entry, session.mapId,
            before.x, before.y, before.z, after.x, after.y, after.z);
        return true;
    }

    uint32 SizeRevision(uint32 entry) const
    {
        auto const itr = _templateSizes.find(entry);
        return itr == _templateSizes.end() ? 0 : itr->second.revision;
    }

    bool CanUndoSize(EditorSession const& session) const
    {
        return !session.sizeUndo.empty() && session.sizeRevision == SizeRevision(session.entry);
    }

    void SendSize(Player* player, EditorSession const& session) const
    {
        if (GameObjectTemplate const* info = sObjectMgr->GetGameObjectTemplate(session.entry))
            SendAddonMessage(player, Acore::StringFormat("SIZE|{}|{}|{:.6f}|{}|{}|{:.2f}|{:.2f}",
                session.selectionNonce, uint32(session.spawnId), info->size, CanUndoSize(session) ? 1 : 0,
                SizeRevision(session.entry), MIN_TEMPLATE_SIZE, MAX_TEMPLATE_SIZE));
    }

    bool ReadTemplateSize(uint32 entry, float& size) const
    {
        WorldDatabasePreparedStatement* statement = WorldDatabase.GetPreparedStatement(
            WORLD_SEL_WXL_GAMEOBJECT_TEMPLATE_SIZE);
        statement->SetData(0, entry);
        if (PreparedQueryResult result = WorldDatabase.Query(statement))
        {
            size = result->Fetch()[0].Get<float>();
            return std::isfinite(size) && size > 0.0f;
        }
        return false;
    }

    bool PersistTemplateSize(Player* player, EditorSession const& session, float before, float after,
        AuditAction action) const
    {
        WorldDatabaseTransaction transaction = WorldDatabase.BeginTransaction();
        WorldDatabasePreparedStatement* update = WorldDatabase.GetPreparedStatement(
            WORLD_UPD_WXL_GAMEOBJECT_TEMPLATE_SIZE);
        update->SetData(0, after);
        update->SetData(1, session.entry);
        update->SetData(2, before);
        transaction->Append(update);
        if (sConfig.AuditHistory)
        {
            WorldDatabasePreparedStatement* audit = WorldDatabase.GetPreparedStatement(
                WORLD_INS_WXL_GAMEOBJECT_TEMPLATE_SIZE_HISTORY);
            audit->SetData(0, session.entry);
            audit->SetData(1, uint32(session.spawnId));
            audit->SetData(2, player->GetSession()->GetAccountId());
            audit->SetData(3, player->GetGUID().GetCounter());
            audit->SetData(4, uint8(action));
            audit->SetData(5, before);
            audit->SetData(6, after);
            transaction->Append(audit);
        }
        // GM edits are infrequent. Verify a synchronous commit before acknowledging a saved size.
        WorldDatabase.DirectCommitTransaction(transaction);
        float persisted = 0.0f;
        return ReadTemplateSize(session.entry, persisted) && persisted == after;
    }

    uint32 PublishTemplateSize(uint32 entry, float size)
    {
        auto& update = _templateSizes[entry];
        update.size = size;
        if (++update.revision == 0)
            ++update.revision;
        ++_sizeGeneration;
        return update.revision;
    }

    void ChangeTemplateSize(Player* player, std::vector<std::string_view> const& fields, bool undo)
    {
        EditorSession* session = nullptr;
        uint32 nonce = 0;
        uint32 spawnId = 0;
        uint32 sequence = 0;
        if (!GetCorrelatedSession(player, fields, undo ? 4 : 5, true, session, nonce, spawnId, sequence))
            return;

        auto fail = [&](std::string_view code, std::string message)
        {
            SendError(player, code, std::move(message), nonce, sequence, spawnId);
            SendState(player, *session);
        };
        if (IsDirty(*session))
        {
            fail("UNSAVED_TRANSFORM", "Apply or cancel the position preview before changing template size.");
            return;
        }
        GameObject* object = FindSelectedGameObject(player, *session);
        std::string reason;
        if (!object || !object->IsInWorld() || !object->InSamePhase(player) ||
            object->GetEntry() != session->entry || !CanSelect(player, object, reason))
        {
            fail("TARGET_GONE", reason.empty() ? "The selected GameObject is no longer available." : reason);
            return;
        }
        if (undo && !CanUndoSize(*session))
        {
            fail("SIZE_UNDO_STALE", "No size undo is available, or another GM changed this template afterward.");
            return;
        }
        float after = 0.0f;
        if (undo)
            after = session->sizeUndo.back();
        else if (!ParseFloat(fields[4], after) || after < MIN_TEMPLATE_SIZE || after > MAX_TEMPLATE_SIZE)
        {
            fail("BAD_SIZE", "Template size must be a finite number from 0.01 to 100.");
            return;
        }
        GameObjectTemplate const* info = sObjectMgr->GetGameObjectTemplate(session->entry);
        float before = 0.0f;
        if (!info || !ReadTemplateSize(session->entry, before) || before != info->size)
        {
            fail("SIZE_CONFLICT", "Database and cached sizes differ. Restart worldserver to reload the template.");
            return;
        }
        if (after == before)
        {
            SendState(player, *session);
            SendAck(player, undo ? "UNDO_SIZE" : "SET_SIZE", session);
            return;
        }
        if (!CheckMutationThrottle(player, *session))
        {
            SendState(player, *session);
            return;
        }
        if (!PersistTemplateSize(player, *session, before, after, undo ? AuditAction::Undo : AuditAction::Apply))
        {
            fail("SIZE_SAVE_FAILED", "The template size could not be saved. The live size was left unchanged.");
            return;
        }
        sObjectMgr->SetGameObjectTemplateSize(session->entry, after);
        if (!ReplaceLiveGameObject(player, *session, session->baseline))
        {
            if (PersistTemplateSize(player, *session, after, before, AuditAction::SizeRollback))
                sObjectMgr->SetGameObjectTemplateSize(session->entry, before);
            else
            {
                PublishTemplateSize(session->entry, after);
                LOG_ERROR("module", "WXLGO size rollback failed for entry={}; retained persisted size={}",
                    session->entry, after);
                fail("SIZE_ROLLBACK_FAILED",
                    "Live reload failed; the database retains the new size. Reselect to inspect.");
                return;
            }
            PublishTemplateSize(session->entry, before);
            SendState(player, *session);
            return;
        }
        if (session->sizeRevision != SizeRevision(session->entry))
            session->sizeUndo.clear();
        if (undo)
            session->sizeUndo.pop_back();
        else if (sConfig.MaxUndoDepth)
        {
            session->sizeUndo.push_back(before);
            while (session->sizeUndo.size() > sConfig.MaxUndoDepth)
                session->sizeUndo.pop_front();
        }
        session->sizeRevision = PublishTemplateSize(session->entry, after);
        LOG_INFO("module", "WXLGO template size {} account={} character={} entry={} spawn={} from={} to={}",
            undo ? "undo" : "apply", player->GetSession()->GetAccountId(), player->GetGUID().ToString(),
            session->entry, spawnId, before, after);
        SendState(player, *session);
        SendAck(player, undo ? "UNDO_SIZE" : "SET_SIZE", session);
    }

    void SendSelected(Player* player, EditorSession const& session, std::string name) const
    {
        float yaw = 0.0f;
        float pitch = 0.0f;
        float roll = 0.0f;
        GetEuler(session.current, yaw, pitch, roll);
        SendAddonMessage(player, Acore::StringFormat(
            "SELECTED|{}|{}|{}|{:.4f}|{:.4f}|{:.4f}|{:.3f}|{:.3f}|{:.3f}|{}|{}|{}|{:016X}",
            uint32(session.spawnId), session.entry, SanitizeAddonText(std::move(name), 48),
            session.current.x, session.current.y, session.current.z,
            RadiansToDegrees(yaw), RadiansToDegrees(pitch), RadiansToDegrees(roll),
            IsDirty(session) ? 1 : 0, session.undo.empty() ? 0 : 1,
            session.selectionNonce, session.runtimeGuid.GetRawValue()));
        SendSize(player, session);
    }

    void SendState(Player* player, EditorSession const& session) const
    {
        float yaw = 0.0f;
        float pitch = 0.0f;
        float roll = 0.0f;
        GetEuler(session.current, yaw, pitch, roll);
        SendAddonMessage(player, Acore::StringFormat(
            "STATE|{}|{:.4f}|{:.4f}|{:.4f}|{:.3f}|{:.3f}|{:.3f}|{}|{}|{}|{}|{:016X}",
            uint32(session.spawnId), session.current.x, session.current.y, session.current.z,
            RadiansToDegrees(yaw), RadiansToDegrees(pitch), RadiansToDegrees(roll),
            IsDirty(session) ? 1 : 0, session.undo.empty() ? 0 : 1,
            session.selectionNonce, session.lastClientSequence, session.runtimeGuid.GetRawValue()));
        SendSize(player, session);
    }

    void ReleaseLock(uint32 playerGuid, EditorSession const& session)
    {
        if (session.mode != EditMode::Selected || !session.spawnId)
            return;

        auto lockItr = _spawnLocks.find(uint32(session.spawnId));
        if (lockItr != _spawnLocks.end() && lockItr->second == playerGuid)
            _spawnLocks.erase(lockItr);
    }

    void CleanupSession(Player* player, bool revertPreview, bool notify)
    {
        if (!player)
            return;

        uint32 const playerGuid = player->GetGUID().GetCounter();
        auto itr = _sessions.find(playerGuid);
        if (itr == _sessions.end())
        {
            if (notify)
                SendAddonMessage(player, "DESELECTED");
            return;
        }

        EditorSession& session = itr->second;
        if (session.mode == EditMode::Selected)
        {
            if (revertPreview)
                session.current = session.baseline;
            ReleaseLock(playerGuid, session);
        }

        _sessions.erase(itr);
        if (notify)
            SendAddonMessage(player, "DESELECTED");
    }

    mutable std::recursive_mutex _mutex;
    std::unordered_map<uint32, EditorSession> _sessions;
    std::unordered_map<uint32, uint32> _spawnLocks;
    std::unordered_map<uint32, NearbySnapshot> _nearbySnapshots;
    std::unordered_map<uint32, uint32> _lastNearbyRequestMs;
    std::unordered_set<uint32> _eventSpawns;
    std::unordered_set<uint64> _expectedRemovals;
    std::unordered_map<uint32, TemplateSizeUpdate> _templateSizes;
    std::unordered_map<uint64, uint64> _mapSizeGenerations;
    uint64 _sizeGeneration = 0;
    uint32 _nextSelectionNonce = 0;
};

class WXLGameObjectEditorWorldScript final : public WorldScript
{
public:
    WXLGameObjectEditorWorldScript() : WorldScript("WXLGameObjectEditorWorldScript") { }

    void OnAfterConfigLoad(bool reload) override
    {
        EditorManager::Instance().LoadConfig();
        if (reload)
        {
            EditorManager::Instance().LoadEventSpawns();
            if (!sConfig.Enabled)
                EditorManager::Instance().CleanupAll();
        }
    }

    void OnStartup() override
    {
        EditorManager::Instance().LoadEventSpawns();
    }

    void OnUpdate(uint32 diff) override
    {
        _cleanupTimer += diff;
        if (_cleanupTimer >= IN_MILLISECONDS)
        {
            _cleanupTimer = 0;
            EditorManager::Instance().UpdateTimeouts();
        }
    }

private:
    uint32 _cleanupTimer = 0;
};

class WXLGameObjectEditorPlayerScript final : public PlayerScript
{
public:
    WXLGameObjectEditorPlayerScript() : PlayerScript("WXLGameObjectEditorPlayerScript", {
        PLAYERHOOK_CAN_PLAYER_USE_PRIVATE_CHAT,
        PLAYERHOOK_ON_BEFORE_LOGOUT,
        PLAYERHOOK_ON_MAP_CHANGED,
        PLAYERHOOK_ON_BEFORE_TELEPORT
    }) { }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& message, Player* receiver) override
    {
        if (type != CHAT_MSG_WHISPER || language != LANG_ADDON || !player || receiver != player)
            return true;

        std::string_view const raw(message);
        std::string_view const prefix(ADDON_PREFIX);
        if (raw.size() <= prefix.size() || raw.substr(0, prefix.size()) != prefix || raw[prefix.size()] != '\t')
            return true;

        EditorManager::Instance().HandleRequest(player, raw.substr(prefix.size() + 1));
        return false;
    }

    void OnPlayerBeforeLogout(Player* player) override
    {
        EditorManager::Instance().OnPlayerLeavingWorld(player);
    }

    void OnPlayerMapChanged(Player* player) override
    {
        EditorManager::Instance().OnPlayerLeavingWorld(player);
    }

    bool OnPlayerBeforeTeleport(Player* player, uint32, float, float, float, float, uint32, Unit*) override
    {
        EditorManager::Instance().OnPlayerLeavingWorld(player);
        return true;
    }
};

class WXLGameObjectEditorServerScript final : public ServerScript
{
public:
    WXLGameObjectEditorServerScript() : ServerScript("WXLGameObjectEditorServerScript", {
        SERVERHOOK_CAN_PACKET_RECEIVE
    }) { }

    bool CanPacketReceive(WorldSession* session, WorldPacket const& packet) override
    {
        return !EditorManager::Instance().HandleGameObjectUsePacket(session, packet);
    }
};

class WXLGameObjectEditorAllMapScript final : public AllMapScript
{
public:
    WXLGameObjectEditorAllMapScript() : AllMapScript("WXLGameObjectEditorAllMapScript", {
        ALLMAPHOOK_ON_MAP_UPDATE, ALLMAPHOOK_ON_DESTROY_MAP, ALLMAPHOOK_ON_DESTROY_INSTANCE
    }) { }

    void OnMapUpdate(Map* map, uint32) override
    {
        EditorManager::Instance().RefreshTemplateSizes(map);
    }

    void OnDestroyMap(Map* map) override
    {
        EditorManager::Instance().ForgetMap(map);
    }

    void OnDestroyInstance(MapInstanced*, Map* map) override
    {
        EditorManager::Instance().ForgetMap(map);
    }
};

class WXLGameObjectEditorAllGameObjectScript final : public AllGameObjectScript
{
public:
    WXLGameObjectEditorAllGameObjectScript() : AllGameObjectScript("WXLGameObjectEditorAllGameObjectScript") { }

    bool CanGameObjectGossipHello(Player* player, GameObject* gameObject) override
    {
        return EditorManager::Instance().HandleGameObjectClick(player, gameObject);
    }

    void OnGameObjectRemoveWorld(GameObject* gameObject) override
    {
        EditorManager::Instance().HandleGameObjectRemoved(gameObject);
    }
};
}
}

void AddSC_warcraftxl_gameobject_editor()
{
    new WarcraftXLGameObjectEditor::WXLGameObjectEditorWorldScript();
    new WarcraftXLGameObjectEditor::WXLGameObjectEditorPlayerScript();
    new WarcraftXLGameObjectEditor::WXLGameObjectEditorServerScript();
    new WarcraftXLGameObjectEditor::WXLGameObjectEditorAllGameObjectScript();
    new WarcraftXLGameObjectEditor::WXLGameObjectEditorAllMapScript();
}
