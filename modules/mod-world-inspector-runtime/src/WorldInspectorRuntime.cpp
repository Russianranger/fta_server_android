/*
 * Read-only diagnostic adapter for AzerothCore's existing collision and navigation APIs.
 * No actors are created or relocated, no grids are loaded, and no databases are accessed.
 * Distributed under the GNU General Public License, version 2 or later.
 */

#include "Config.h"
#include "Creature.h"
#include "DisableMgr.h"
#include "GameTime.h"
#include "GitRevision.h"
#include "GridTerrainData.h"
#include "Log.h"
#include "Map.h"
#include "MapMgr.h"
#include "ModelIgnoreFlags.h"
#include "ObjectAccessor.h"
#include "PathGenerator.h"
#include "Player.h"
#include "RuntimeJson.h"
#include "TaskScheduler.h"
#include "VMapFactory.h"
#include "VMapMgr2.h"
#include "World.h"
#include "WorldScript.h"
#include <boost/bind/placeholders.hpp>
#include <boost/property_tree/json_parser.hpp>
#include <algorithm>
#include <array>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <limits>
#include <memory>
#include <optional>
#include <set>
#include <sstream>
#include <stdexcept>

namespace WorldInspectorRuntime
{
    namespace fs = std::filesystem;
    using Tree = boost::property_tree::ptree;
    constexpr char Protocol[] = "world-inspector-runtime/v1";
    constexpr char ModuleVersion[] = "1.0.0";
    constexpr std::size_t MaxRequestBytes = 262144;
    constexpr std::size_t MaxPoints = 128;
    constexpr std::size_t MaxPaths = 32;
    constexpr std::size_t MaxSerializedPathPoints = 512;
    constexpr int MaxCorridorPolygons = 512;
    constexpr int MaxStraightPoints = 128;
    constexpr double RequestTtlSeconds = 300.0;

    struct Point
    {
        std::string Id;
        float X;
        float Y;
        float Z;
        std::optional<float> ExpectedFloor;
    };

    struct Path
    {
        std::string Id;
        std::size_t From;
        std::size_t To;
        std::string CandidateId;
    };

    struct Bounds
    {
        float MinX;
        float MaxX;
        float MinY;
        float MaxY;
    };

    struct Job
    {
        std::string Id;
        std::string ExpectedBoot;
        uint32 MapId;
        uint32 InstanceId;
        uint32 PhaseMask;
        uint32 SpawnMask;
        float Height{2.0f};
        float Radius{0.5f};
        std::string ActorKind;
        uint32 ActorGuid{0};
        Bounds Region;
        std::vector<Point> Points;
        std::vector<Path> Paths;
        std::size_t PointIndex{0};
        std::size_t PathIndex{0};
        std::size_t SerializedPathPoints{0};
        fs::path ProcessingPath;
        Json Result{Json::Object{}};
        Json Query{Json::Object{}};
        std::string ActorFingerprint;
        bool ActorStable{true};
        uint64 StartedMs{0};
    };

    double EpochSeconds()
    {
        return std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
    }

    bool IsRequestId(std::string const& value)
    {
        return value.size() == 32 && std::all_of(value.begin(), value.end(), [](unsigned char c)
        {
            return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f');
        });
    }

    bool IsEvidenceId(std::string const& value)
    {
        return !value.empty() && value.size() <= 96 && std::all_of(value.begin(), value.end(), [](unsigned char c)
        {
            return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') ||
                c == '-' || c == '_' || c == ':' || c == '.';
        });
    }

    void Fields(Tree const& node, std::initializer_list<char const*> permitted)
    {
        std::set<std::string> seen;
        for (auto const& [name, value] : node)
        {
            (void)value;
            if (!seen.insert(name).second || std::none_of(permitted.begin(), permitted.end(), [&name](char const* item)
            {
                return name == item;
            }))
                throw std::runtime_error("Unexpected or duplicate request field: " + name);
        }
    }

    float Number(Tree const& node, char const* name, float minimum, float maximum)
    {
        double value = node.get<double>(name);
        if (!std::isfinite(value) || value < minimum || value > maximum)
            throw std::runtime_error(std::string("Out-of-range numeric field: ") + name);
        return float(value);
    }

    Json Coordinates(float x, float y, float z)
    {
        return Json::Array{x, y, z};
    }

    Json Height(float value)
    {
        return std::isfinite(value) && value > INVALID_HEIGHT ? Json(value) : Json();
    }

    bool LoadedRectangle(Map* map, Bounds const& bounds)
    {
        GridCoord a = Acore::ComputeGridCoord(bounds.MinX, bounds.MinY);
        GridCoord b = Acore::ComputeGridCoord(bounds.MaxX, bounds.MaxY);
        for (uint32 x = std::min(a.x_coord, b.x_coord); x <= std::max(a.x_coord, b.x_coord); ++x)
            for (uint32 y = std::min(a.y_coord, b.y_coord); y <= std::max(a.y_coord, b.y_coord); ++y)
                if (!map->IsGridLoaded(GridCoord(x, y)))
                    return false;
        return true;
    }

    bool LoadedSegment(Map* map, Point const& start, Point const& end, float margin)
    {
        return LoadedRectangle(map, {std::min(start.X, end.X) - margin, std::max(start.X, end.X) + margin,
            std::min(start.Y, end.Y) - margin, std::max(start.Y, end.Y) + margin});
    }

    Map* ExistingMap(Job const& job)
    {
        return job.InstanceId ? sMapMgr->FindMap(job.MapId, job.InstanceId) :
            sMapMgr->FindBaseNonInstanceMap(job.MapId);
    }

    bool ContextMatches(Job const& job, Map* map)
    {
        return map && map->GetId() == job.MapId && map->GetInstanceId() == job.InstanceId &&
            job.SpawnMask == (uint32(1) << map->GetSpawnMode());
    }

    Unit* ExistingActor(Job const& job, Map* map)
    {
        Unit* actor = nullptr;
        if (job.ActorKind == "player")
            actor = ObjectAccessor::FindPlayerByLowGUID(job.ActorGuid);
        else if (job.ActorKind == "creature" && map)
        {
            auto range = map->GetCreatureBySpawnIdStore().equal_range(job.ActorGuid);
            if (range.first != range.second)
            {
                auto next = range.first;
                ++next;
                if (next == range.second)
                    actor = range.first->second;
            }
        }
        if (!actor || !actor->IsInWorld() || actor->GetMap() != map || actor->GetPhaseMask() != job.PhaseMask)
            return nullptr;
        return actor;
    }

    Json ActorProfile(Unit const* actor)
    {
        if (!actor)
            return Json();
        Creature const* creature = actor->ToCreature();
        return Json::Object{
            {"guid", actor->GetGUID().ToString()},
            {"kind", actor->IsPlayer() ? "player" : "creature"},
            {"position", Coordinates(actor->GetPositionX(), actor->GetPositionY(), actor->GetPositionZ())},
            {"phase_mask", actor->GetPhaseMask()},
            {"collision_height_yards", actor->GetCollisionHeight()},
            {"collision_radius_yards", actor->GetCollisionRadius()},
            {"can_walk", creature ? creature->CanWalk() : true},
            {"can_swim", actor->CanSwim()},
            {"can_enter_water", actor->CanEnterWater()},
            {"can_fly", actor->CanFly()},
            {"ignore_pathfinding", actor->HasUnitState(UNIT_STATE_IGNORE_PATHFINDING)},
            {"in_water", actor->IsInWater()},
            {"underwater", actor->IsUnderWater()},
            {"falling", actor->IsFalling()}
        };
    }

    std::string Fingerprint(Unit const* actor)
    {
        std::ostringstream out;
        ActorProfile(actor).Write(out);
        return out.str();
    }

    void AtomicWrite(fs::path const& destination, Json const& value, bool replace)
    {
        fs::path temporary = destination;
        temporary += ".tmp";
        if (fs::is_symlink(destination) || fs::is_symlink(temporary))
            throw std::runtime_error("Refusing symbolic link in diagnostic queue");
        {
            std::ofstream out(temporary, std::ios::binary | std::ios::trunc);
            if (!out)
                throw std::runtime_error("Cannot write diagnostic response");
            value.Write(out);
            out << '\n';
            out.flush();
            if (!out)
                throw std::runtime_error("Failed writing diagnostic response");
        }
        std::error_code ec;
        if (replace && fs::exists(destination))
            fs::remove(destination, ec);
        if (ec)
            throw std::runtime_error("Cannot replace diagnostic status");
        fs::rename(temporary, destination);
    }

    std::unique_ptr<Job> ParseJob(fs::path const& path)
    {
        if (fs::is_symlink(path) || !fs::is_regular_file(path) || fs::file_size(path) > MaxRequestBytes)
            throw std::runtime_error("Request file is not a bounded ordinary file");
        Tree request;
        boost::property_tree::read_json(path.string(), request);
        Fields(request, {"protocol", "request_id", "boot_id", "map_id", "instance_id", "phase_mask", "spawn_mask",
            "bounds",
            "actor", "points", "paths", "created_at_epoch", "collision_height_yards", "collision_radius_yards"});
        auto job = std::make_unique<Job>();
        job->Id = request.get<std::string>("request_id");
        job->ExpectedBoot = request.get<std::string>("boot_id");
        if (request.get<std::string>("protocol") != Protocol || !IsRequestId(job->Id) ||
            path.filename().string() != job->Id + ".request.json")
            throw std::runtime_error("Protocol or request identity mismatch");
        double age = EpochSeconds() - request.get<double>("created_at_epoch");
        if (!std::isfinite(age) || age < -30 || age > RequestTtlSeconds)
            throw std::runtime_error("Request timestamp is stale or in the future");
        job->MapId = request.get<uint32>("map_id");
        job->InstanceId = request.get<uint32>("instance_id", 0);
        job->PhaseMask = request.get<uint32>("phase_mask");
        job->SpawnMask = request.get<uint32>("spawn_mask");
        if (!job->PhaseMask || !job->SpawnMask)
            throw std::runtime_error("Phase and spawn masks must be nonzero");
        Tree const& bounds = request.get_child("bounds");
        Fields(bounds, {"min_x", "max_x", "min_y", "max_y"});
        job->Region = {Number(bounds, "min_x", -17066, 17066), Number(bounds, "max_x", -17066, 17066),
            Number(bounds, "min_y", -17066, 17066), Number(bounds, "max_y", -17066, 17066)};
        if (job->Region.MaxX <= job->Region.MinX || job->Region.MaxY <= job->Region.MinY ||
            job->Region.MaxX - job->Region.MinX > 1000 || job->Region.MaxY - job->Region.MinY > 1000)
            throw std::runtime_error("Runtime region must be positive and at most 1000 yards per side");
        if (request.get_optional<double>("collision_height_yards"))
            job->Height = Number(request, "collision_height_yards", 0.1f, 20.0f);
        if (request.get_optional<double>("collision_radius_yards"))
            job->Radius = Number(request, "collision_radius_yards", 0.0f, 10.0f);
        if (auto actor = request.get_child_optional("actor"); actor && actor->data() != "null")
        {
            Fields(*actor, {"kind", "guid", "collision_height_yards", "collision_radius_yards"});
            job->ActorKind = actor->get<std::string>("kind");
            job->ActorGuid = actor->get<uint32>("guid");
            if ((job->ActorKind != "player" && job->ActorKind != "creature") || !job->ActorGuid)
                throw std::runtime_error("Actor requires player low GUID or unambiguous creature spawn GUID");
            job->Height = Number(*actor, "collision_height_yards", 0.1f, 20.0f);
            job->Radius = Number(*actor, "collision_radius_yards", 0.0f, 10.0f);
        }
        std::map<std::string, std::size_t> ids;
        for (auto const& [arrayKey, node] : request.get_child("points"))
        {
            if (!arrayKey.empty() || job->Points.size() == MaxPoints)
                throw std::runtime_error("Point query budget exceeded or malformed array");
            Fields(node, {"id", "x", "y", "z", "expected_floor_z"});
            Point point{node.get<std::string>("id"), Number(node, "x", job->Region.MinX, job->Region.MaxX),
                Number(node, "y", job->Region.MinY, job->Region.MaxY), Number(node, "z", -10000, 10000), std::nullopt};
            if (node.get_optional<double>("expected_floor_z"))
                point.ExpectedFloor = Number(node, "expected_floor_z", -10000, 10000);
            if (!IsEvidenceId(point.Id) || !ids.emplace(point.Id, job->Points.size()).second ||
                !Acore::IsValidMapCoord(point.X, point.Y, point.Z))
                throw std::runtime_error("Point identity or coordinates invalid");
            job->Points.push_back(point);
        }
        if (job->Points.empty())
            throw std::runtime_error("At least one bounded point is required");
        std::set<std::string> pathIds;
        if (auto paths = request.get_child_optional("paths"))
            for (auto const& [arrayKey, node] : *paths)
            {
                if (!arrayKey.empty() || job->Paths.size() == MaxPaths)
                    throw std::runtime_error("Path query budget exceeded or malformed array");
                Fields(node, {"id", "from_sample_id", "to_sample_id", "candidate_id"});
                std::string id = node.get<std::string>("id");
                std::string candidateId = node.get<std::string>("candidate_id", "");
                if (!IsEvidenceId(id) || !pathIds.insert(id).second)
                    throw std::runtime_error("Path identity invalid or duplicated");
                if (!candidateId.empty() && !IsEvidenceId(candidateId))
                    throw std::runtime_error("Candidate identity invalid");
                job->Paths.push_back({id, ids.at(node.get<std::string>("from_sample_id")),
                    ids.at(node.get<std::string>("to_sample_id")), std::move(candidateId)});
            }
        job->Query = Json::Object{{"protocol", Protocol}, {"request_id", job->Id}, {"boot_id", job->ExpectedBoot},
            {"map_id", job->MapId},
            {"instance_id", job->InstanceId}, {"phase_mask", job->PhaseMask}, {"spawn_mask", job->SpawnMask},
            {"bounds", Json::Object{{"min_x", job->Region.MinX}, {"max_x", job->Region.MaxX},
                {"min_y", job->Region.MinY}, {"max_y", job->Region.MaxY}}},
            {"collision_height_yards", job->Height}, {"collision_radius_yards", job->Radius},
            {"actor", job->ActorKind.empty() ? Json() : Json(Json::Object{{"kind", job->ActorKind},
                {"guid", job->ActorGuid}, {"collision_height_yards", job->Height},
                {"collision_radius_yards", job->Radius}})}, {"points", Json::Array{}}, {"paths", Json::Array{}}};
        for (auto const& point : job->Points)
            job->Query["points"].AsArray().push_back(Json::Object{{"id", point.Id}, {"x", point.X}, {"y", point.Y},
                {"z", point.Z}, {"expected_floor_z", point.ExpectedFloor ? Json(*point.ExpectedFloor) : Json()}});
        for (auto const& path : job->Paths)
            job->Query["paths"].AsArray().push_back(Json::Object{{"id", path.Id},
                {"from_sample_id", job->Points[path.From].Id}, {"to_sample_id", job->Points[path.To].Id},
                {"candidate_id", path.CandidateId}});
        return job;
    }

    Json InspectPoint(Job const& job, Point const& point)
    {
        Json result = Json::Object{{"id", point.Id}, {"position", Coordinates(point.X, point.Y, point.Z)},
            {"x", point.X}, {"y", point.Y}, {"z", point.Z}, {"status", "unknown"},
            {"loaded_grid", false}, {"grid_loaded", false}, {"geometry_confirmed", Json()},
            {"dynamic_blocked", Json()}, {"measured_at_epoch", EpochSeconds()}, {"unknowns", Json::Array{}}};
        Map* map = ExistingMap(job);
        if (!ContextMatches(job, map))
        {
            result["unknowns"] = Json::Array{"Map is absent or instance/spawn mask does not match the live map"};
            return result;
        }
        if (!map->IsGridLoaded(point.X, point.Y))
        {
            result["unknowns"] = Json::Array{"Runtime grid is unloaded; adapter deliberately did not load it"};
            return result;
        }
        result["loaded_grid"] = true;
        result["grid_loaded"] = true;
        // IsGridLoaded guarantees GetFullTerrainStatus cannot create a new grid.
        PositionFullTerrainStatus terrain;
        map->GetFullTerrainStatusForPosition(job.PhaseMask, point.X, point.Y, point.Z, job.Height, terrain);
        GridTerrainData* grid = map->GetGridTerrainData(point.X, point.Y);
        float staticHeight = map->GetHeight(point.X, point.Y, point.Z, true, 50.0f);
        float dynamicHeight = map->GetGameObjectFloor(job.PhaseMask, point.X, point.Y, point.Z, 50.0f);
        Json liquid = Json::Object{{"status", uint32(terrain.liquidInfo.Status)},
            {"entry", terrain.liquidInfo.Entry}, {"flags", uint32(terrain.liquidInfo.Flags)},
            {"level", terrain.liquidInfo.Status != LIQUID_MAP_NO_WATER ? Json(terrain.liquidInfo.Level) : Json()},
            {"depth_level", terrain.liquidInfo.Status != LIQUID_MAP_NO_WATER ?
                Json(terrain.liquidInfo.DepthLevel) : Json()},
            {"in_water", bool(terrain.liquidInfo.Status & LIQUID_MAP_IN_WATER)},
            {"underwater", bool(terrain.liquidInfo.Status & LIQUID_MAP_UNDER_WATER)}};
        result["runtime_floor_z"] = Height(terrain.floorZ);
        result["terrain_z"] = grid ? Height(grid->getHeight(point.X, point.Y)) : Json();
        result["dynamic_height_z"] = Height(dynamicHeight);
        result["liquid"] = liquid;
        result["terrain"] = Json::Object{{"floor_z", Height(terrain.floorZ)},
            {"grid_height", grid ? Height(grid->getHeight(point.X, point.Y)) : Json()},
            {"static_height", Height(staticHeight)}, {"dynamic_height", Height(dynamicHeight)},
            {"outdoors", terrain.outdoors}, {"area_id", terrain.areaId}, {"liquid", std::move(liquid)}};
        bool staticPresent = bool(map->GetMapCollisionData().GetStaticTreeSharedPtr());
        bool heightEnabled = VMAP::VMapFactory::createOrGetVMapMgr()->isHeightCalcEnabled() &&
            !DisableMgr::IsVMAPDisabledFor(job.MapId, VMAP::VMAP_DISABLE_HEIGHT);
        result["static_collision_available"] = staticPresent && heightEnabled;
        bool staticLosEnabled = sWorld->getBoolConfig(CONFIG_VMAP_ENABLE_LOS) && staticPresent &&
            !DisableMgr::IsVMAPDisabledFor(job.MapId, VMAP::VMAP_DISABLE_LOS);
        result["static_line_of_sight_enabled"] = staticLosEnabled;
        result["dynamic_model_count"] = map->GetDynamicMapTree().size();
        bool geometryAvailable = staticPresent && heightEnabled && grid && terrain.floorZ > INVALID_HEIGHT;
        result["geometry_confirmed"] = geometryAvailable && point.ExpectedFloor ?
            Json(std::abs(terrain.floorZ - *point.ExpectedFloor) <= 0.5f) : Json();
        result["expected_floor_z"] = point.ExpectedFloor ? Json(*point.ExpectedFloor) : Json();
        if (terrain.floorZ > INVALID_HEIGHT)
        {
            G3D::Vector3 from(point.X, point.Y, terrain.floorZ + 0.1f);
            G3D::Vector3 to(point.X, point.Y, terrain.floorZ + job.Height);
            G3D::Vector3 hit;
            bool blocked = map->GetDynamicMapTree().GetObjectHitPos(job.PhaseMask, from, to, hit, 0.0f);
            result["dynamic_blocked"] = blocked;
            result["dynamic_headroom"] = Json::Object{{"from", Coordinates(from.x, from.y, from.z)},
                {"to", Coordinates(to.x, to.y, to.z)}, {"hit", blocked ? Coordinates(hit.x, hit.y, hit.z) : Json()},
                {"method", "native_dynamic_vertical_center_ray"}};
            float hitX = 0;
            float hitY = 0;
            float hitZ = 0;
            bool staticBlocked = staticLosEnabled && map->GetMapCollisionData().GetStaticTree().GetObjectHitPos(
                from.x, from.y, from.z, to.x, to.y, to.z, hitX, hitY, hitZ, 0.0f);
            result["static_headroom_blocked"] = staticLosEnabled ? Json(staticBlocked) : Json();
            result["static_headroom_hit"] = staticBlocked ? Coordinates(hitX, hitY, hitZ) : Json();
        }
        result["status"] = "available";
        result["unknowns"] = Json::Array{
            "Dynamic headroom is a center ray, not an exhaustive actor volume test",
            "Runtime terrain is the native status at the supplied reference Z and phase"};
        if (!staticPresent || !heightEnabled || !grid)
            result["unknowns"].AsArray().push_back(
                "Static VMAP or terrain data is unavailable or height checks disabled");
        return result;
    }

    bool AllNavTileGridsLoaded(Map* map, dtNavMesh const* mesh)
    {
        // PathGenerator::NormalizePath asks the owner to sample terrain at its
        // returned points. Require all currently loaded mesh tile bounds first,
        // so an alternate native corridor cannot cause an implicit grid create.
        for (int i = 0; i < mesh->getMaxTiles(); ++i)
        {
            dtMeshTile const* tile = mesh->getTile(i);
            if (!tile || !tile->header)
                continue;
            auto const& header = *tile->header;
            if (!LoadedRectangle(map, {header.bmin[2] + 0.01f, header.bmax[2] - 0.01f,
                header.bmin[0] + 0.01f, header.bmax[0] - 0.01f}))
                return false;
        }
        return true;
    }

    Json SweepPath(Job const& job, Map* map, std::vector<Point> const& points)
    {
        Json result = Json::Object{{"blocked", Json()}, {"segments", Json::Array{}},
            {"static_blocked", Json()}, {"method", "native_dynamic_9_ray_segment_sweep"},
            {"complete_actor_volume_test", false}};
        if (points.size() < 2)
            return result;
        for (std::size_t i = 1; i < points.size(); ++i)
            if (!LoadedSegment(map, points[i - 1], points[i], job.Radius))
                return result;
        bool blocked = false;
        bool staticBlocked = false;
        bool staticEnabled = bool(map->GetMapCollisionData().GetStaticTreeSharedPtr()) &&
            sWorld->getBoolConfig(CONFIG_VMAP_ENABLE_LOS) &&
            !DisableMgr::IsVMAPDisabledFor(job.MapId, VMAP::VMAP_DISABLE_LOS);
        std::array<float, 3> offsets{0.0f, job.Radius, -job.Radius};
        for (std::size_t i = 1; i < points.size(); ++i)
        {
            Point const& from = points[i - 1];
            Point const& to = points[i];
            float dx = to.X - from.X;
            float dy = to.Y - from.Y;
            float distance = std::hypot(dx, dy);
            float px = distance > 0.001f ? -dy / distance : 1.0f;
            float py = distance > 0.001f ? dx / distance : 0.0f;
            bool segmentBlocked = false;
            Json hits = Json::Array{};
            Json staticHits = Json::Array{};
            for (auto const& offset : offsets)
                for (float height : {0.1f, job.Height * 0.5f, job.Height})
                {
                    G3D::Vector3 start(from.X + px * offset, from.Y + py * offset, from.Z + height);
                    G3D::Vector3 end(to.X + px * offset, to.Y + py * offset, to.Z + height);
                    G3D::Vector3 hit;
                    if (map->GetDynamicMapTree().GetObjectHitPos(job.PhaseMask, start, end, hit, 0.0f))
                    {
                        segmentBlocked = true;
                        hits.AsArray().push_back(Coordinates(hit.x, hit.y, hit.z));
                    }
                    float hitX = 0;
                    float hitY = 0;
                    float hitZ = 0;
                    if (staticEnabled && map->GetMapCollisionData().GetStaticTree().GetObjectHitPos(
                        start.x, start.y, start.z, end.x, end.y, end.z, hitX, hitY, hitZ, 0.0f))
                    {
                        staticBlocked = true;
                        staticHits.AsArray().push_back(Coordinates(hitX, hitY, hitZ));
                    }
                }
            blocked = blocked || segmentBlocked;
            result["segments"].AsArray().push_back(Json::Object{{"index", uint32(i - 1)},
                {"from", Coordinates(from.X, from.Y, from.Z)}, {"to", Coordinates(to.X, to.Y, to.Z)},
                {"blocked", segmentBlocked}, {"hits", std::move(hits)}, {"static_hits", std::move(staticHits)}});
        }
        result["blocked"] = blocked;
        result["static_blocked"] = staticEnabled ? Json(staticBlocked) : Json();
        return result;
    }

    Json InspectPath(Job& job, Path const& path)
    {
        Point const& from = job.Points[path.From];
        Point const& to = job.Points[path.To];
        Json result = Json::Object{{"id", path.Id}, {"from_sample_id", from.Id}, {"to_sample_id", to.Id},
            {"candidate_id", path.CandidateId},
            {"status", "unknown"}, {"runtime_reachable", Json()}, {"actor_reachable", Json()},
            {"native_detour_reachable", Json()}, {"pathgenerator_accepted", Json()}, {"dynamic_blocked", Json()},
            {"native_detour", Json::Object{{"reachable", Json()}}},
            {"actor_path", Json::Object{{"reachable", Json()}, {"profile_matches", Json()}}},
            {"dynamic_collision", Json::Object{{"blocked", Json()}, {"segments", Json::Array{}}}},
            {"measured_at_epoch", EpochSeconds()}, {"unknowns", Json::Array{}}};
        auto unknown = [&result](char const* text) { result["unknowns"].AsArray().push_back(text); };
        Map* map = ExistingMap(job);
        if (!ContextMatches(job, map) || !map->IsGridLoaded(from.X, from.Y) || !map->IsGridLoaded(to.X, to.Y))
        {
            unknown("Map context or endpoint grids unavailable; no grids were loaded");
            return result;
        }
        auto& data = map->GetMapCollisionData().GetMMapData();
        dtNavMesh const* mesh = data.GetNavMesh();
        dtNavMeshQuery const* query = data.GetNavMeshQuery();
        if (!mesh || !query || !DisableMgr::IsPathfindingEnabled(map))
        {
            unknown("Runtime native navigation unavailable or pathfinding disabled");
            return result;
        }
        float start[3] = {from.Y, from.Z, from.X};
        float end[3] = {to.Y, to.Z, to.X};
        float extents[3] = {1.0f, 2.0f, 1.0f};
        float startNearest[3]{};
        float endNearest[3]{};
        dtPolyRef startRef = 0;
        dtPolyRef endRef = 0;
        dtQueryFilterExt filter;
        filter.setIncludeFlags(NAV_GROUND);
        filter.setExcludeFlags(0);
        dtStatus startStatus = query->findNearestPoly(start, extents, &filter, &startRef, startNearest);
        dtStatus endStatus = query->findNearestPoly(end, extents, &filter, &endRef, endNearest);
        Json native = Json::Object{{"reachable", Json()}, {"filter", "NAV_GROUND"},
            {"start_status", uint32(startStatus)}, {"end_status", uint32(endStatus)},
            {"start_poly", uint64(startRef)}, {"end_poly", uint64(endRef)}, {"corridor", Json::Array{}},
            {"points", Json::Array{}}, {"cross_tile", false}, {"route_grids_loaded", false}};
        if (dtStatusFailed(startStatus) || dtStatusFailed(endStatus) || !startRef || !endRef)
        {
            result["native_detour"] = std::move(native);
            unknown("A native ground polygon could not be located at an endpoint; missing coverage stays unknown");
            return result;
        }
        float startSnap = std::hypot(startNearest[0] - start[0], startNearest[2] - start[2]);
        float endSnap = std::hypot(endNearest[0] - end[0], endNearest[2] - end[2]);
        native["start_snap_yards"] = startSnap;
        native["end_snap_yards"] = endSnap;
        native["start_snap_z_yards"] = std::abs(startNearest[1] - start[1]);
        native["end_snap_z_yards"] = std::abs(endNearest[1] - end[1]);
        if (startSnap > 0.75f || endSnap > 0.75f || std::abs(startNearest[1] - start[1]) > 1.0f ||
            std::abs(endNearest[1] - end[1]) > 1.0f)
        {
            result["native_detour"] = std::move(native);
            unknown("Endpoint polygon snap exceeds the bounded XY/Z tolerance");
            return result;
        }
        dtPolyRef corridor[MaxCorridorPolygons]{};
        int corridorCount = 0;
        dtStatus status = query->findPath(startRef, endRef, startNearest, endNearest, &filter, corridor,
            &corridorCount, MaxCorridorPolygons);
        native["status"] = uint32(status);
        native["corridor_count"] = corridorCount;
        bool limited = bool(status & (DT_BUFFER_TOO_SMALL | DT_OUT_OF_NODES));
        bool complete = dtStatusSucceed(status) && !limited && corridorCount &&
            corridor[corridorCount - 1] == endRef && !(status & DT_PARTIAL_RESULT);
        bool loaded = true;
        bool profileSupported = true;
        bool offMeshLinks = false;
        std::set<std::pair<int, int>> tileIds;
        for (int i = 0; i < corridorCount; ++i)
        {
            dtMeshTile const* tile = nullptr;
            dtPoly const* polygon = nullptr;
            if (dtStatusFailed(mesh->getTileAndPolyByRef(corridor[i], &tile, &polygon)) || !tile || !tile->header)
            {
                loaded = false;
                continue;
            }
            auto const& header = *tile->header;
            offMeshLinks = offMeshLinks || polygon->getType() == DT_POLYTYPE_OFFMESH_CONNECTION;
            tileIds.emplace(header.x, header.y);
            bool tileLoaded = LoadedRectangle(map, {header.bmin[2] + 0.05f, header.bmax[2] - 0.05f,
                header.bmin[0] + 0.05f, header.bmax[0] - 0.05f});
            loaded = loaded && tileLoaded;
            profileSupported = profileSupported && job.Height <= header.walkableHeight + 0.01f &&
                job.Radius <= header.walkableRadius + 0.01f;
            if (i < 128)
                native["corridor"].AsArray().push_back(Json::Object{{"poly", uint64(corridor[i])},
                    {"tile_x", header.x}, {"tile_y", header.y}, {"layer", header.layer},
                    {"grid_loaded", tileLoaded}, {"walkable_height_yards", header.walkableHeight},
                    {"walkable_radius_yards", header.walkableRadius}, {"walkable_climb_yards", header.walkableClimb}});
        }
        native["corridor_evidence_truncated"] = corridorCount > 128;
        native["cross_tile"] = tileIds.size() > 1;
        native["route_grids_loaded"] = loaded;
        native["requested_profile_supported"] = profileSupported;
        native["off_mesh_links"] = offMeshLinks;
        if (!complete || !loaded)
        {
            // Partial routes often reflect unloaded coverage, not a proven wall.
            native["reachable"] = !limited && loaded && dtStatusSucceed(status) && !(status & DT_PARTIAL_RESULT) ?
                Json(false) : Json();
            result["native_detour"] = std::move(native);
            unknown("Native corridor is incomplete, limited, or passes unloaded runtime grids");
            return result;
        }
        native["reachable"] = true;
        result["native_detour_reachable"] = true;
        float straight[MaxStraightPoints * 3]{};
        unsigned char flags[MaxStraightPoints]{};
        dtPolyRef references[MaxStraightPoints]{};
        int straightCount = 0;
        dtStatus straightStatus = query->findStraightPath(startNearest, endNearest, corridor, corridorCount,
            straight, flags, references, &straightCount, MaxStraightPoints);
        native["straight_status"] = uint32(straightStatus);
        std::vector<Point> route;
        if (dtStatusSucceed(straightStatus) && !(straightStatus & DT_BUFFER_TOO_SMALL) && straightCount >= 2 &&
            job.SerializedPathPoints + std::size_t(straightCount) <= MaxSerializedPathPoints)
        {
            for (int i = 0; i < straightCount; ++i)
            {
                route.push_back({"", straight[3 * i + 2], straight[3 * i], straight[3 * i + 1], std::nullopt});
                native["points"].AsArray().push_back(Coordinates(route.back().X, route.back().Y, route.back().Z));
            }
            job.SerializedPathPoints += std::size_t(straightCount);
        }
        else
            unknown("Straight path evidence budget or native result is incomplete");
        Json dynamic = SweepPath(job, map, route);
        bool dynamicKnown = false;
        bool dynamicBlocked = false;
        // Inspect the native rays again through their stored outcomes, preserving
        // unknown separately from a measured clear set of diagnostic rays.
        if (route.size() >= 2)
        {
            dynamicKnown = true;
            for (std::size_t i = 1; i < route.size(); ++i)
                if (!LoadedSegment(map, route[i - 1], route[i], job.Radius))
                    dynamicKnown = false;
            if (dynamicKnown)
            {
                dynamicBlocked = dynamic["blocked"].AsBool();
            }
        }
        bool staticKnown = dynamic["static_blocked"].IsBool();
        bool staticBlocked = staticKnown && dynamic["static_blocked"].AsBool();
        result["runtime_reachable"] = dynamicKnown && staticKnown && !offMeshLinks && !staticBlocked ?
            Json(!dynamicBlocked) : Json();
        result["native_static_blocked"] = dynamic["static_blocked"];
        result["dynamic_blocked"] = dynamicKnown ? Json(dynamicBlocked) : Json();
        result["dynamic_collision"] = std::move(dynamic);
        result["native_detour"] = std::move(native);
        Unit* actor = ExistingActor(job, map);
        if (!actor)
            unknown("No matching live actor selected; PathGenerator and actor reachability remain unknown");
        else
        {
            bool dimensionsMatch = std::abs(actor->GetCollisionHeight() - job.Height) <= 0.01f &&
                std::abs(actor->GetCollisionRadius() - job.Radius) <= 0.01f;
            Json actorPath = Json::Object{{"reachable", Json()}, {"profile_matches", dimensionsMatch},
                {"profile", ActorProfile(actor)}, {"points", Json::Array{}}};
            if (!dimensionsMatch || !profileSupported)
                unknown("Requested actor dimensions differ from the live actor or exceed the baked navigation profile");
            else if (!AllNavTileGridsLoaded(map, mesh) ||
                !map->IsGridLoaded(actor->GetPositionX(), actor->GetPositionY()))
                unknown("PathGenerator withheld because normalization could sample unloaded native mesh tile grids");
            else if (actor->HasUnitState(UNIT_STATE_IGNORE_PATHFINDING) || actor->CanFly() || actor->IsFalling())
                unknown("Actor flying, falling, or ignoring pathfinding; a ground actor claim is not supported");
            else if (actor->GetTransport() || offMeshLinks)
                unknown("Transport actor or off-mesh connection requires movement validation "
                    "beyond this ground diagnostic");
            else
            {
                std::string before = Fingerprint(actor);
                PathGenerator generator(actor);
                generator.SetSlopeCheck(true);
                bool calculated = generator.CalculatePath(from.X, from.Y, from.Z, to.X, to.Y, to.Z, false);
                uint32 type = uint32(generator.GetPathType());
                G3D::Vector3 const& actual = generator.GetActualEndPosition();
                float delta = std::sqrt((actual.x - to.X) * (actual.x - to.X) +
                    (actual.y - to.Y) * (actual.y - to.Y) + (actual.z - to.Z) * (actual.z - to.Z));
                bool accepted = calculated && (type & PATHFIND_NORMAL) &&
                    !(type & (PATHFIND_SHORTCUT | PATHFIND_INCOMPLETE | PATHFIND_NOPATH | PATHFIND_NOT_USING_PATH |
                        PATHFIND_SHORT | PATHFIND_FARFROMPOLY)) && delta <= 1.0f;
                actorPath["calculated"] = calculated;
                actorPath["flags"] = type;
                actorPath["endpoint_delta_yards"] = delta;
                actorPath["pathgenerator_accepted"] = accepted;
                result["pathgenerator_accepted"] = accepted;
                actorPath["profile_stable_during_query"] = before == Fingerprint(actor);
                std::vector<Point> actorRoute;
                for (auto const& point : generator.GetPath())
                    actorRoute.push_back({"", point.x, point.y, point.z, std::nullopt});
                if (job.SerializedPathPoints + actorRoute.size() > MaxSerializedPathPoints)
                    unknown("Actor path evidence exceeds the per-request serialized point budget");
                else
                {
                    job.SerializedPathPoints += actorRoute.size();
                    for (auto const& point : actorRoute)
                        actorPath["points"].AsArray().push_back(Coordinates(point.X, point.Y, point.Z));
                    Json actorDynamic = SweepPath(job, map, actorRoute);
                    bool known = actorDynamic["blocked"].IsBool();
                    bool blocked = known && actorDynamic["blocked"].AsBool();
                    if (!actorDynamic["static_blocked"].IsBool() || actorDynamic["static_blocked"].AsBool())
                        known = false;
                    bool stable = before == Fingerprint(actor);
                    actorPath["dynamic_collision"] = std::move(actorDynamic);
                    actorPath["reachable"] = known && stable && job.ActorStable && (accepted || blocked) ?
                        Json(accepted && !blocked) : Json();
                    result["actor_reachable"] = actorPath["reachable"];
                }
            }
            result["actor_path"] = std::move(actorPath);
        }
        result["status"] = "available";
        unknown("Native corridor and finite dynamic rays are computational evidence, "
            "not an observed in-game actor walk");
        return result;
    }

    class RuntimeBridge : public WorldScript
    {
    public:
        RuntimeBridge() : WorldScript("world_inspector_runtime", {WORLDHOOK_ON_AFTER_CONFIG_LOAD,
            WORLDHOOK_ON_STARTUP, WORLDHOOK_ON_UPDATE, WORLDHOOK_ON_SHUTDOWN}) { }

        void OnAfterConfigLoad(bool /*reload*/) override
        {
            _enabled = sConfigMgr->GetOption<bool>("WorldInspectorRuntime.Enable", false);
            _queue = sConfigMgr->GetOption<std::string>("WorldInspectorRuntime.QueueDir", "");
            _serverId = sConfigMgr->GetOption<std::string>("WorldInspectorRuntime.ServerId", "local-worldserver");
            _interval = std::clamp(sConfigMgr->GetOption<uint32>("WorldInspectorRuntime.IntervalMs", 100), 50u, 5000u);
            _pointsPerTick = std::clamp(
                sConfigMgr->GetOption<uint32>("WorldInspectorRuntime.PointsPerTick", 8), 1u, 16u);
            _pathsPerTick = std::clamp(sConfigMgr->GetOption<uint32>("WorldInspectorRuntime.PathsPerTick", 1), 1u, 2u);
            _tickBudget = std::clamp(sConfigMgr->GetOption<uint32>("WorldInspectorRuntime.TickBudgetMs", 5), 1u, 20u);
            if (_enabled && (!_queue.is_absolute() || !fs::is_directory(_queue) || fs::is_symlink(_queue)))
            {
                LOG_ERROR("module.worldinspector",
                    "Runtime bridge needs an existing absolute non-symlink queue directory");
                _enabled = false;
            }
        }

        void OnStartup() override
        {
            _dataDirectory = fs::weakly_canonical(fs::absolute(sWorld->GetDataPath())).string();
            if (!_enabled)
            {
                LOG_INFO("module.worldinspector", "World Inspector native runtime bridge is disabled");
                return;
            }
            LOG_INFO("module.worldinspector", "World Inspector native read-only bridge enabled for {}",
                _queue.string());
            _scheduler.Schedule(std::chrono::milliseconds(1), [this](TaskContext context)
            {
                Tick();
                context.Repeat(std::chrono::milliseconds(_interval));
            });
            _scheduler.Schedule(std::chrono::milliseconds(1), [this](TaskContext context)
            {
                Status("ready");
                context.Repeat(std::chrono::seconds(2));
            });
        }

        void OnUpdate(uint32 diff) override
        {
            if (_enabled)
                _scheduler.Update(diff);
        }

        void OnShutdown() override
        {
            if (_enabled)
                Status("stopped");
        }

    private:
        bool _enabled{false};
        std::string _bootId{std::to_string(std::chrono::steady_clock::now().time_since_epoch().count())};
        std::string _dataDirectory;
        fs::path _queue;
        std::string _serverId;
        uint32 _interval{100};
        uint32 _pointsPerTick{8};
        uint32 _pathsPerTick{1};
        uint32 _tickBudget{5};
        TaskScheduler _scheduler;
        std::unique_ptr<Job> _job;

        Json Identity() const
        {
            return Json::Object{{"protocol", Protocol}, {"module_version", ModuleVersion}, {"server_id", _serverId},
                {"boot_id", _bootId}, {"enabled", _enabled}, {"source_revision", GitRevision::GetHash()},
                {"read_only", true}, {"build_hash_kind", "source_revision"},
                {"build_identity", GitRevision::GetFullVersion()}, {"build_hash", GitRevision::GetHash()},
                {"data_dir", _dataDirectory}, {"data_dir_configured", sWorld->GetDataPath()},
                {"server_started_epoch", uint64(GameTime::GetStartTime().count())},
                {"server_uptime_seconds", uint64(GameTime::GetUptime().count())}, {"measured_at_epoch", EpochSeconds()},
                {"generated_at_epoch", EpochSeconds()}};
        }

        void Status(char const* status)
        {
            try
            {
                Json value = Identity();
                value["status"] = status;
                value["active_request_id"] = _job ? Json(_job->Id) : Json();
                value["capabilities"] = Json::Array{"native_terrain", "native_liquid", "dynamic_collision",
                    "native_detour_cross_tile", "real_actor_pathgenerator"};
                value["limits"] = Json::Object{{"max_points", uint32(MaxPoints)}, {"max_paths", uint32(MaxPaths)},
                    {"max_request_bytes", uint32(MaxRequestBytes)},
                    {"max_serialized_path_points", uint32(MaxSerializedPathPoints)},
                    {"request_ttl_seconds", RequestTtlSeconds}, {"no_grid_loads", true}, {"no_world_edits", true}};
                AtomicWrite(_queue / "runtime.status.json", value, true);
            }
            catch (std::exception const& error)
            {
                LOG_ERROR("module.worldinspector", "Diagnostic heartbeat failed: {}", error.what());
            }
        }

        void Claim()
        {
            std::vector<fs::path> paths;
            for (auto const& entry : fs::directory_iterator(_queue))
            {
                std::string name = entry.path().filename().string();
                if (name.ends_with(".request.json"))
                {
                    std::string id = name.substr(0, name.size() - std::string(".request.json").size());
                    if (IsRequestId(id) && !fs::exists(_queue / (id + ".response.json")) &&
                        !fs::exists(_queue / (id + ".processing.json")))
                        paths.push_back(entry.path());
                }
                if (paths.size() == 64)
                    break;
            }
            std::sort(paths.begin(), paths.end());
            if (paths.empty())
                return;
            fs::path path = paths.front();
            std::string file = path.filename().string();
            std::string id = file.substr(0, file.size() - std::string(".request.json").size());
            if (!IsRequestId(id))
                return;
            fs::path response = _queue / (id + ".response.json");
            fs::path processing = _queue / (id + ".processing.json");
            if (fs::exists(response) || fs::exists(processing))
                return;
            try
            {
                auto job = ParseJob(path);
                if (job->ExpectedBoot != _bootId)
                    throw std::runtime_error("Request boot identity does not match the current runtime process");
                fs::rename(path, processing);
                job->ProcessingPath = processing;
                job->StartedMs = uint64(GameTime::GetGameTimeMS().count());
                job->Result = Identity();
                job->Result["request_id"] = job->Id;
                job->Result["query"] = job->Query;
                job->Result["status"] = "available";
                job->Result["map_id"] = job->MapId;
                job->Result["instance_id"] = job->InstanceId;
                job->Result["phase_mask"] = job->PhaseMask;
                job->Result["spawn_mask"] = job->SpawnMask;
                job->Result["started_at_epoch"] = EpochSeconds();
                job->Result["requested_profile"] = Json::Object{{"collision_height_yards", job->Height},
                    {"collision_radius_yards", job->Radius}};
                job->Result["points"] = Json::Array{};
                job->Result["paths"] = Json::Array{};
                Unit* actor = ExistingActor(*job, ExistingMap(*job));
                job->ActorFingerprint = Fingerprint(actor);
                job->Result["actor_initial_profile"] = ActorProfile(actor);
                _job = std::move(job);
            }
            catch (std::exception const& error)
            {
                Json value = Identity();
                value["request_id"] = id;
                value["status"] = "rejected";
                value["error"] = error.what();
                value["points"] = Json::Array{};
                value["paths"] = Json::Array{};
                AtomicWrite(response, value, false);
                fs::rename(path, _queue / (id + ".rejected.json"));
            }
        }

        void Tick()
        {
            try
            {
                if (!_job)
                    Claim();
                if (!_job)
                    return;
                auto started = std::chrono::steady_clock::now();
                auto hasTime = [&]()
                {
                    return std::chrono::steady_clock::now() - started < std::chrono::milliseconds(_tickBudget);
                };
                Unit* actor = ExistingActor(*_job, ExistingMap(*_job));
                _job->ActorStable = _job->ActorStable && Fingerprint(actor) == _job->ActorFingerprint;
                for (uint32 count = 0;
                    count < _pointsPerTick && _job->PointIndex < _job->Points.size() && hasTime(); ++count)
                {
                    _job->Result["points"].AsArray().push_back(InspectPoint(*_job, _job->Points[_job->PointIndex]));
                    ++_job->PointIndex;
                }
                if (_job->PointIndex == _job->Points.size())
                    for (uint32 count = 0;
                        count < _pathsPerTick && _job->PathIndex < _job->Paths.size() && hasTime(); ++count)
                    {
                        _job->Result["paths"].AsArray().push_back(InspectPath(*_job, _job->Paths[_job->PathIndex]));
                        ++_job->PathIndex;
                    }
                if (_job->PointIndex != _job->Points.size() || _job->PathIndex != _job->Paths.size())
                    return;
                if (!_job->ActorStable)
                    for (Json& path : _job->Result["paths"].AsArray())
                    {
                        path["actor_reachable"] = Json();
                        path["actor_path"]["reachable"] = Json();
                        path["unknowns"].AsArray().push_back(
                            "Live actor identity, position, state, or dimensions changed during this request");
                    }
                _job->Result["actor_snapshot_stable"] = _job->ActorStable;
                _job->Result["completed_at_epoch"] = EpochSeconds();
                _job->Result["snapshot_duration_ms"] = uint64(GameTime::GetGameTimeMS().count()) - _job->StartedMs;
                _job->Result["atomic_world_snapshot"] = false;
                _job->Result["world_edits"] = false;
                _job->Result["forced_grid_loads"] = false;
                AtomicWrite(_queue / (_job->Id + ".response.json"), _job->Result, false);
                fs::rename(_job->ProcessingPath, _queue / (_job->Id + ".completed.json"));
                _job.reset();
            }
            catch (std::exception const& error)
            {
                LOG_ERROR("module.worldinspector", "Native runtime request failed: {}", error.what());
                if (_job)
                {
                    _job->Result["status"] = "error";
                    _job->Result["error"] = error.what();
                    try
                    {
                        AtomicWrite(_queue / (_job->Id + ".response.json"), _job->Result, false);
                    }
                    catch (std::exception const& outputError)
                    {
                        LOG_ERROR("module.worldinspector", "Native runtime response failed: {}", outputError.what());
                    }
                    _job.reset();
                }
            }
        }
    };
}

void AddSC_world_inspector_runtime()
{
    new WorldInspectorRuntime::RuntimeBridge();
}
