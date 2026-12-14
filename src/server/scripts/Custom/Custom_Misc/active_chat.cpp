// SPDX-License-Identifier: AGPL-3.0-or-later
/*
 * Active Chat
 *
 * Native replacement for the legacy Eluna ActiveChat timer.
 *
 * The old script was one world-wide random message every few seconds.  This implementation keeps
 * the intended low-population realm ambience, but makes it a bounded conversation scheduler:
 *  - a single world tick and no player/grid scans;
 *  - a configurable online-player gate, cadence, and stream selection;
 *  - short, ordered multi-speaker scenes instead of overlapping random replies;
 *  - topic-aware formatting for World, Trade, LFG, PvP, and optional Guild-style lines;
 *  - SQL-authored content cached once at startup and refreshed only by an explicit GM command;
 *  - placeholder expansion without Lua's repeated random reseeding;
 *  - repeat avoidance for both lines and speakers;
 *  - GM controls for status, temporary enable/disable, and immediate previews.
 *
 * Lines deliberately use CHAT_MSG_SYSTEM with formatted player links.  They are presentation-only
 * ambience, not packets authored by real players, so normal chat validation and player state are
 * never impersonated or modified.
 */

#include "Chat.h"
#include "ChatCommand.h"
#include "Config.h"
#include "DatabaseEnv.h"
#include "Log.h"
#include "Random.h"
#include "ScriptMgr.h"
#include "Tokenize.h"
#include "WorldPacket.h"
#include "WorldSessionMgr.h"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstdint>
#include <iterator>
#include <deque>
#include <limits>
#include <optional>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

using Acore::ChatCommands::ChatCommandTable;
using Acore::ChatCommands::Console;

namespace ActiveChat
{
    constexpr char const* LOG_FILTER = "module.activechat";
    constexpr uint32 OFFLINE_RECHECK_MS = 15000;
    constexpr uint32 MAX_CHAT_LINE_LENGTH = 255;
    constexpr uint8 MAX_SCENE_SPEAKERS = 8;
    constexpr uint32 MAX_CONTENT_WEIGHT = 10000;

    enum class Channel : uint8
    {
        World,
        Trade,
        LookingForGroup,
        Pvp,
        Guild
    };

    struct Settings
    {
        bool enabled = false;
        bool worldEnabled = true;
        bool tradeEnabled = true;
        bool lfgEnabled = true;
        bool pvpEnabled = true;
        bool guildEnabled = false;
        bool usePlayerLinks = true;
        bool logMessages = false;
        uint32 minPlayersOnline = 1;
        uint32 minIntervalMs = 60000;
        uint32 maxIntervalMs = 150000;
        uint32 sceneChancePct = 35;
        uint32 sceneMinDelayMs = 3000;
        uint32 sceneMaxDelayMs = 7000;

        void Load()
        {
            enabled = sConfigMgr->GetOption<bool>("ActiveChat.Enable", false);
            worldEnabled = sConfigMgr->GetOption<bool>("ActiveChat.World.Enable", true);
            tradeEnabled = sConfigMgr->GetOption<bool>("ActiveChat.Trade.Enable", true);
            lfgEnabled = sConfigMgr->GetOption<bool>("ActiveChat.LFG.Enable", true);
            pvpEnabled = sConfigMgr->GetOption<bool>("ActiveChat.PvP.Enable", true);
            guildEnabled = sConfigMgr->GetOption<bool>("ActiveChat.Guild.Enable", false);
            usePlayerLinks = sConfigMgr->GetOption<bool>("ActiveChat.UsePlayerLinks", true);
            logMessages = sConfigMgr->GetOption<bool>("ActiveChat.LogMessages", false);

            minPlayersOnline = std::clamp(
                sConfigMgr->GetOption<uint32>("ActiveChat.MinPlayersOnline", 1), 1u, 10000u);

            uint32 const minIntervalSeconds = std::clamp(
                sConfigMgr->GetOption<uint32>("ActiveChat.MinIntervalSeconds", 60), 10u, 3600u);
            uint32 const maxIntervalSeconds = std::clamp(
                sConfigMgr->GetOption<uint32>("ActiveChat.MaxIntervalSeconds", 150), 10u, 3600u);
            minIntervalMs = minIntervalSeconds * IN_MILLISECONDS;
            maxIntervalMs = std::max(minIntervalSeconds, maxIntervalSeconds) * IN_MILLISECONDS;

            sceneChancePct = std::clamp(
                sConfigMgr->GetOption<uint32>("ActiveChat.SceneChancePct", 35), 0u, 100u);
            uint32 const sceneMinDelaySeconds = std::clamp(
                sConfigMgr->GetOption<uint32>("ActiveChat.SceneMinDelaySeconds", 3), 1u, 60u);
            uint32 const sceneMaxDelaySeconds = std::clamp(
                sConfigMgr->GetOption<uint32>("ActiveChat.SceneMaxDelaySeconds", 7), 1u, 60u);
            sceneMinDelayMs = sceneMinDelaySeconds * IN_MILLISECONDS;
            sceneMaxDelayMs = std::max(sceneMinDelaySeconds, sceneMaxDelaySeconds) * IN_MILLISECONDS;
        }
    } gSettings;

    struct SingleLine
    {
        Channel channel;
        char const* text;
    };

    struct SceneStep
    {
        uint8 speaker;
        char const* text;
    };

    struct Scene
    {
        Channel channel;
        SceneStep const* steps;
        uint8 stepCount;
    };

    constexpr std::array<std::string_view, 93> FallbackNames =
    {
        "Aethersworn", "Arcaneforge", "Azurebane", "Blazebinder", "Boulderclaw", "Brinestone",
        "Cinderseeker", "Crystalvein", "Dawnstrider", "Dewcaller", "Dreadflame", "Dreamweave",
        "Duskweaver", "Ebonwhisper", "Elderfrost", "Emberstrider", "Frostguard", "Frostveil",
        "Galeheart", "Glimmerblade", "Gloomshade", "Havocbringer", "Heartsong", "Hollowgaze",
        "Ironshaper", "Jadefury", "Jasperlight", "Keenshadow", "Kindlethorn", "Leafmender",
        "Lightwhisper", "Lunarbloom", "Maelstrom", "Mistveil", "Moonshadow", "Mysticwind",
        "Netherbraid", "Nightbloom", "Oathsworn", "Opalflame", "Orchidshade", "Petalbreeze",
        "Phoenixflare", "Pridewalker", "Pyrebrand", "Quartzfang", "Raveneye", "Ravenmoon",
        "Riftblade", "Runebound", "Runekeeper", "Shiverpine", "Solarflare", "Soulkeeper",
        "Starcaller", "Stormbringer", "Stagrunner", "Tempesthowl", "Thornbinder", "Thunderheart",
        "Tidereaver", "Umbrafell", "Umbralight", "Valewhisper", "Valewatcher", "Valkyrion",
        "Viperstrike", "Vortexbinder", "Wildroot", "Wildstorm", "Willowgrace", "Winterwisp",
        "Whisperwind", "Windcaller", "Wraithfire", "Xenostar", "Xylostorm", "Yarrowfrost",
        "Yewshield", "Zephyrwing", "Zenithshadow", "Arielle", "Bromir", "Caelan", "Delyth",
        "Elandra", "Farin", "Garrick", "Hestia", "Ilyra", "Jorren", "Kaelis", "Lorana"
    };

    constexpr std::array<std::string_view, 10> NameColors =
    {
        "C79C6E", "F58CBA", "ABD473", "FFF569", "FFFFFF",
        "C41F3B", "0070DE", "69CCF0", "9482C9", "FF7D0A"
    };

    constexpr std::array<std::string_view, 30> Zones =
    {
        "Elwynn Forest", "Westfall", "Redridge Mountains", "Duskwood", "Stranglethorn Vale",
        "Ashenvale", "Tanaris", "Un'Goro Crater", "Winterspring", "Silithus",
        "Eversong Woods", "Ghostlands", "Hellfire Peninsula", "Zangarmarsh", "Nagrand",
        "Terokkar Forest", "Netherstorm", "Shadowmoon Valley", "Borean Tundra", "Howling Fjord",
        "Dragonblight", "Grizzly Hills", "Zul'Drak", "Sholazar Basin", "The Storm Peaks",
        "Icecrown", "Wintergrasp", "Dalaran", "Crystalsong Forest", "Isle of Quel'Danas"
    };

    constexpr std::array<std::string_view, 30> Dungeons =
    {
        "Deadmines", "Scarlet Monastery", "Zul'Farrak", "Blackrock Depths", "Stratholme",
        "Scholomance", "Karazhan", "Magisters' Terrace", "Utgarde Keep", "The Nexus",
        "Azjol-Nerub", "Drak'Tharon Keep", "The Violet Hold", "Gundrak", "Halls of Stone",
        "Halls of Lightning", "Utgarde Pinnacle", "Forge of Souls", "Pit of Saron", "Halls of Reflection",
        "Naxxramas", "Ulduar", "Trial of the Crusader", "Icecrown Citadel", "Ruby Sanctum",
        "Molten Core", "Blackwing Lair", "Zul'Gurub", "Sunwell Plateau", "Obsidian Sanctum"
    };

    constexpr std::array<std::string_view, 10> Roles =
    {
        "tank", "healer", "melee DPS", "ranged DPS", "off-tank",
        "raid leader", "crowd control", "summoner", "fisher", "crafter"
    };

    constexpr std::array<std::string_view, 10> Classes =
    {
        "warrior", "paladin", "hunter", "rogue", "priest",
        "death knight", "shaman", "mage", "warlock", "druid"
    };

    constexpr std::array<std::string_view, 6> Battlegrounds =
    {
        "Warsong Gulch", "Arathi Basin", "Alterac Valley", "Eye of the Storm",
        "Strand of the Ancients", "Isle of Conquest"
    };

    constexpr std::array<SingleLine, 48> SingleLines =
    {{
        { Channel::World, "Anyone else doing quests in {zone} tonight?" },
        { Channel::World, "The inn at {zone} is underrated. Quiet hearth, good music." },
        { Channel::World, "I finally cleaned my bags. I found three hearthstones somehow." },
        { Channel::World, "If you see a {class} named after a snack, it is probably not their first alt." },
        { Channel::World, "One more reputation run, then I am absolutely logging off. Probably." },
        { Channel::World, "Reminder: check your durability before queueing anything with a repair bill." },
        { Channel::World, "The view from {zone} is worth the trip even without a quest there." },
        { Channel::World, "A quiet fishing trip sounds better than another pug adventure right now." },
        { Channel::World, "I miss the days when finding a flight path felt like discovering treasure." },
        { Channel::World, "Whoever put that mailbox there knew exactly what adventurers need." },
        { Channel::World, "I am one profession point away from being useful, I can feel it." },
        { Channel::World, "Please do not ask why I have raid consumables in my fishing bag." },

        { Channel::Trade, "WTS crafted bags, fair prices and no mysterious curse attached." },
        { Channel::Trade, "Looking for an enchanter with a moment to spare. Mats are ready." },
        { Channel::Trade, "Buying herbs and ore. Paying more for clean stacks than random singles." },
        { Channel::Trade, "Can make armor kits, glyphs, and a very convincing excuse for being broke." },
        { Channel::Trade, "WTB a stack of cloth. My tailor has grand plans and no materials." },
        { Channel::Trade, "Selling spare gems. Socket your gear before the next raid notices." },
        { Channel::Trade, "Looking for a blacksmith who still remembers how to make things with metal." },
        { Channel::Trade, "Auction House prices are wild today. Check twice before you buy." },
        { Channel::Trade, "Buying enchanting dust in any amount. Even the sad little leftovers." },
        { Channel::Trade, "WTS potions for {dungeon}. Good for courage, terrible for your coin purse." },

        { Channel::LookingForGroup, "LFM {dungeon}: need a {role}, patience, and a working map." },
        { Channel::LookingForGroup, "LFG {dungeon}. I can bring buffs, bandages, and reasonable expectations." },
        { Channel::LookingForGroup, "Putting together a relaxed {dungeon} run. New players welcome." },
        { Channel::LookingForGroup, "Need one more for {dungeon}. Please know which end of the weapon to hold." },
        { Channel::LookingForGroup, "LFM {dungeon}: bringing snacks is optional, interrupting is not." },
        { Channel::LookingForGroup, "Any {role} up for {dungeon}? We are at the door and pretending to be organized." },
        { Channel::LookingForGroup, "LFG a quick {dungeon} clear before I lose the last of my rested experience." },
        { Channel::LookingForGroup, "Recruiting for {dungeon}. Friendly pace, no gear-score sermon." },
        { Channel::LookingForGroup, "Looking for one steady {class} for {dungeon}. Summon available." },
        { Channel::LookingForGroup, "Need a healer for {dungeon}. The tank says they are careful. The tank is optimistic." },

        { Channel::Pvp, "Anyone queueing {bg}? I promise to return flags more often than I borrow them." },
        { Channel::Pvp, "{bg} would go much smoother if we all looked at the objective once." },
        { Channel::Pvp, "Looking for a few people who enjoy {bg} and do not mind a little chaos." },
        { Channel::Pvp, "Queueing {bg}; bringing bandages, stubbornness, and a questionable plan." },
        { Channel::Pvp, "If you see me in {bg}, please remember that tactical retreat is still tactical." },
        { Channel::Pvp, "Who wants some skirmishes outside {zone}? Friendly duels, no hard feelings." },
        { Channel::Pvp, "I need practice against a {class}. Volunteers get a free repair bill." },
        { Channel::Pvp, "{bg} tip of the day: a defended objective is more useful than an impressive corpse run." },

        { Channel::Guild, "Guild bank check: if you take the last stack, please leave a note for the next crafter." },
        { Channel::Guild, "Any guildies up for a calm run through {dungeon} after dinner?" },
        { Channel::Guild, "I put extra food in the guild bank. Please take what you need." },
        { Channel::Guild, "Raid starts soon. Repair, restock, and make peace with your keybinds." },
        { Channel::Guild, "I am happy to help with attunements, professions, or a difficult quest chain." },
        { Channel::Guild, "Good luck to everyone chasing a mount this week. May the roll be kind." },
        { Channel::Guild, "If anyone wants to level an alt in {zone}, I can tag along for a while." },
        { Channel::Guild, "That was a clean run. Same group next time?" }
    }};

    constexpr SceneStep SceneDungeon[] =
    {
        { 0, "LFM {dungeon}. We need one healer and one person who likes marking targets." },
        { 1, "I can heal. Give me two minutes to finish sorting my bags." },
        { 2, "I will bring crowd control. No promises about remembering every patrol." },
        { 0, "Perfect. Summon is going out now. Let us make it a smooth one." }
    };

    constexpr SceneStep SceneCrafting[] =
    {
        { 0, "Anyone know a reliable enchanter for a weapon tonight?" },
        { 1, "I can help if you have the materials. I will be by the bank." },
        { 0, "I do. Much appreciated. I have been carrying these mats for a week." }
    };

    constexpr SceneStep SceneBattleground[] =
    {
        { 0, "Queueing {bg}. Anyone want to join a small group?" },
        { 1, "I am in. I can defend or run flags." },
        { 2, "Count me in too. I have a plan, but it needs at least one healer." },
        { 0, "That is already more planning than most queues get. Let us go." }
    };

    constexpr SceneStep SceneTravel[] =
    {
        { 0, "Heading through {zone}. Does anyone need a hand with a group quest?" },
        { 1, "I do, actually. I have been waiting on the same elite for a while." },
        { 0, "On my way. Meet by the nearest flight master and we will knock it out." }
    };

    constexpr SceneStep SceneRaid[] =
    {
        { 0, "How is everyone feeling about {dungeon} tonight?" },
        { 1, "Prepared. Flasks, food, and a repaired set of armor." },
        { 2, "I brought extra consumables. I learned that lesson the expensive way." },
        { 0, "Excellent. Let us keep the good habits and leave the expensive lessons behind." }
    };

    constexpr SceneStep SceneFishing[] =
    {
        { 0, "I am fishing in {zone} for a bit if anyone wants a quiet break." },
        { 1, "That sounds better than another trip through the auction house." },
        { 0, "Bring a rod. The view is doing most of the work anyway." }
    };

    constexpr std::array<Scene, 6> FallbackScenes =
    {{
        { Channel::LookingForGroup, SceneDungeon, static_cast<uint8>(std::size(SceneDungeon)) },
        { Channel::Trade, SceneCrafting, static_cast<uint8>(std::size(SceneCrafting)) },
        { Channel::Pvp, SceneBattleground, static_cast<uint8>(std::size(SceneBattleground)) },
        { Channel::World, SceneTravel, static_cast<uint8>(std::size(SceneTravel)) },
        { Channel::Guild, SceneRaid, static_cast<uint8>(std::size(SceneRaid)) },
        { Channel::World, SceneFishing, static_cast<uint8>(std::size(SceneFishing)) }
    }};

    template <typename T, size_t N>
    T const& Pick(std::array<T, N> const& entries)
    {
        static_assert(N > 0);
        return entries[urand(0, N - 1)];
    }

    std::string ToLower(std::string_view input)
    {
        std::string result(input);
        std::transform(result.begin(), result.end(), result.begin(), [](unsigned char c)
        {
            return static_cast<char>(std::tolower(c));
        });
        return result;
    }

    void ReplaceAll(std::string& text, std::string_view needle, std::string_view replacement)
    {
        if (needle.empty())
            return;

        size_t position = 0;
        while ((position = text.find(needle, position)) != std::string::npos)
        {
            text.replace(position, needle.length(), replacement);
            position += replacement.length();
        }
    }

    char const* ChannelName(Channel channel)
    {
        switch (channel)
        {
            case Channel::Trade: return "Trade";
            case Channel::LookingForGroup: return "LFG";
            case Channel::Pvp: return "PvP";
            case Channel::Guild: return "Guild";
            case Channel::World:
            default: return "World";
        }
    }

    char const* ChannelColor(Channel channel)
    {
        switch (channel)
        {
            case Channel::Trade: return "FFA335EE";
            case Channel::LookingForGroup: return "FFFFEE00";
            case Channel::Pvp: return "FFFF8040";
            case Channel::Guild: return "FF40FF40";
            case Channel::World:
            default: return "FFFFC0C0";
        }
    }

    bool IsChannelEnabled(Channel channel)
    {
        switch (channel)
        {
            case Channel::Trade: return gSettings.tradeEnabled;
            case Channel::LookingForGroup: return gSettings.lfgEnabled;
            case Channel::Pvp: return gSettings.pvpEnabled;
            case Channel::Guild: return gSettings.guildEnabled;
            case Channel::World:
            default: return gSettings.worldEnabled;
        }
    }

    std::optional<Channel> ParseChannel(std::string_view input)
    {
        std::string const normalized = ToLower(input);
        if (normalized == "world") return Channel::World;
        if (normalized == "trade") return Channel::Trade;
        if (normalized == "lfg" || normalized == "group") return Channel::LookingForGroup;
        if (normalized == "pvp" || normalized == "bg") return Channel::Pvp;
        if (normalized == "guild") return Channel::Guild;
        return std::nullopt;
    }

    struct WeightedText
    {
        uint32 id = 0;
        uint32 weight = 1;
        std::string text;
    };

    struct CachedLine
    {
        uint32 id = 0;
        Channel channel = Channel::World;
        uint32 weight = 1;
        std::string text;
    };

    struct CachedSceneStep
    {
        uint8 speaker = 0;
        std::string text;
    };

    struct CachedScene
    {
        uint32 id = 0;
        Channel channel = Channel::World;
        uint32 weight = 1;
        std::string name;
        std::vector<CachedSceneStep> steps;
    };

    class ContentStore
    {
    public:
        void LoadAtStartup()
        {
            Cache next;
            if (LoadDatabase(next))
            {
                cache_ = std::move(next);
                databaseBacked_ = true;
                ++revision_;
                LogLoaded("world database");
                return;
            }

            BuildFallback(cache_);
            databaseBacked_ = false;
            ++revision_;
            LOG_WARN(LOG_FILTER,
                "ActiveChat SQL content was unavailable ({}). Using the small compiled emergency pool; apply the ActiveChat world migration to restore the full dialogue library.",
                lastError_);
            LogLoaded("compiled fallback");
        }

        bool ReloadFromDatabase()
        {
            Cache next;
            if (!LoadDatabase(next))
                return false;

            cache_ = std::move(next);
            databaseBacked_ = true;
            ++revision_;
            LogLoaded("world database reload");
            return true;
        }

        std::vector<WeightedText> const& Names() const { return cache_.names; }
        std::vector<CachedLine> const& Lines() const { return cache_.lines; }
        std::vector<CachedScene> const& Scenes() const { return cache_.scenes; }

        std::vector<WeightedText> const& Tokens(std::string const& key) const
        {
            static std::vector<WeightedText> const empty;
            auto const itr = cache_.tokens.find(key);
            return itr != cache_.tokens.end() ? itr->second : empty;
        }

        bool IsDatabaseBacked() const { return databaseBacked_; }
        uint32 Revision() const { return revision_; }
        std::string const& LastError() const { return lastError_; }

    private:
        struct Cache
        {
            std::vector<WeightedText> names;
            std::unordered_map<std::string, std::vector<WeightedText>> tokens;
            std::vector<CachedLine> lines;
            std::vector<CachedScene> scenes;
        };

        Cache cache_;
        bool databaseBacked_ = false;
        uint32 revision_ = 0;
        std::string lastError_;

        static uint32 NormalizeWeight(uint32 weight)
        {
            return std::clamp(weight, 1u, MAX_CONTENT_WEIGHT);
        }

        template <size_t N>
        static void AddFallbackTokens(Cache& cache, std::string const& key,
            std::array<std::string_view, N> const& values)
        {
            std::vector<WeightedText>& target = cache.tokens[key];
            if (!target.empty())
                return;

            uint32 id = 1;
            target.reserve(N);
            for (std::string_view value : values)
                target.push_back({ id++, 1, std::string(value) });
        }

        static void EnsureRequiredTokens(Cache& cache)
        {
            AddFallbackTokens(cache, "zone", Zones);
            AddFallbackTokens(cache, "dungeon", Dungeons);
            AddFallbackTokens(cache, "role", Roles);
            AddFallbackTokens(cache, "class", Classes);
            AddFallbackTokens(cache, "bg", Battlegrounds);
        }

        bool Fail(std::string message)
        {
            lastError_ = std::move(message);
            return false;
        }

        bool LoadDatabase(Cache& next)
        {
            QueryResult nameResult = WorldDatabase.Query(
                "SELECT `id`, `name`, `weight`, `enabled` FROM `active_chat_name` ORDER BY `id`");
            if (!nameResult)
                return Fail("active_chat_name is missing or empty");

            QueryResult tokenResult = WorldDatabase.Query(
                "SELECT `id`, `token_key`, `value`, `weight`, `enabled` FROM `active_chat_token` ORDER BY `token_key`, `id`");
            if (!tokenResult)
                return Fail("active_chat_token is missing or empty");

            QueryResult lineResult = WorldDatabase.Query(
                "SELECT `id`, `channel`, `text`, `weight`, `enabled` FROM `active_chat_line` ORDER BY `id`");
            if (!lineResult)
                return Fail("active_chat_line is missing or empty");

            QueryResult sceneResult = WorldDatabase.Query(
                "SELECT `id`, `channel`, `name`, `weight`, `enabled` FROM `active_chat_scene` ORDER BY `id`");
            if (!sceneResult)
                return Fail("active_chat_scene is missing or empty");

            QueryResult stepResult = WorldDatabase.Query(
                "SELECT `scene_id`, `step_order`, `speaker_slot`, `text`, `enabled` FROM `active_chat_scene_step` ORDER BY `scene_id`, `step_order`");
            if (!stepResult)
                return Fail("active_chat_scene_step is missing or empty");

            do
            {
                Field* fields = nameResult->Fetch();
                if (!fields[3].Get<uint8>())
                    continue;

                std::string name = fields[1].Get<std::string>();
                if (name.empty())
                {
                    LOG_WARN(LOG_FILTER, "Ignoring empty ActiveChat speaker name id {}.", fields[0].Get<uint32>());
                    continue;
                }

                next.names.push_back({ fields[0].Get<uint32>(), NormalizeWeight(fields[2].Get<uint32>()), std::move(name) });
            } while (nameResult->NextRow());

            do
            {
                Field* fields = tokenResult->Fetch();
                if (!fields[4].Get<uint8>())
                    continue;

                std::string key = ToLower(fields[1].Get<std::string>());
                std::string value = fields[2].Get<std::string>();
                if (key.empty() || value.empty())
                    continue;

                next.tokens[key].push_back(
                    { fields[0].Get<uint32>(), NormalizeWeight(fields[3].Get<uint32>()), std::move(value) });
            } while (tokenResult->NextRow());

            do
            {
                Field* fields = lineResult->Fetch();
                if (!fields[4].Get<uint8>())
                    continue;

                std::optional<Channel> channel = ParseChannel(fields[1].Get<std::string>());
                std::string text = fields[2].Get<std::string>();
                if (!channel || text.empty())
                {
                    LOG_WARN(LOG_FILTER, "Ignoring invalid ActiveChat line id {} (channel='{}', empty={}).",
                        fields[0].Get<uint32>(), fields[1].Get<std::string>(), text.empty() ? "true" : "false");
                    continue;
                }

                next.lines.push_back(
                    { fields[0].Get<uint32>(), *channel, NormalizeWeight(fields[3].Get<uint32>()), std::move(text) });
            } while (lineResult->NextRow());

            std::unordered_map<uint32, size_t> sceneIndexes;
            do
            {
                Field* fields = sceneResult->Fetch();
                if (!fields[4].Get<uint8>())
                    continue;

                uint32 const id = fields[0].Get<uint32>();
                std::optional<Channel> channel = ParseChannel(fields[1].Get<std::string>());
                if (!channel)
                {
                    LOG_WARN(LOG_FILTER, "Ignoring ActiveChat scene id {} with invalid channel '{}'.",
                        id, fields[1].Get<std::string>());
                    continue;
                }

                sceneIndexes[id] = next.scenes.size();
                next.scenes.push_back(
                    { id, *channel, NormalizeWeight(fields[3].Get<uint32>()), fields[2].Get<std::string>(), {} });
            } while (sceneResult->NextRow());

            do
            {
                Field* fields = stepResult->Fetch();
                if (!fields[4].Get<uint8>())
                    continue;

                uint32 const sceneId = fields[0].Get<uint32>();
                auto const sceneItr = sceneIndexes.find(sceneId);
                if (sceneItr == sceneIndexes.end())
                    continue;

                uint8 const speaker = fields[2].Get<uint8>();
                std::string text = fields[3].Get<std::string>();
                if (speaker >= MAX_SCENE_SPEAKERS || text.empty())
                {
                    LOG_WARN(LOG_FILTER,
                        "Ignoring invalid ActiveChat scene step scene={} order={} speaker={} empty={}.",
                        sceneId, fields[1].Get<uint16>(), speaker, text.empty() ? "true" : "false");
                    continue;
                }

                next.scenes[sceneItr->second].steps.push_back({ speaker, std::move(text) });
            } while (stepResult->NextRow());

            next.scenes.erase(
                std::remove_if(next.scenes.begin(), next.scenes.end(), [](CachedScene const& scene)
                {
                    return scene.steps.empty();
                }),
                next.scenes.end());

            if (next.names.empty())
            {
                LOG_WARN(LOG_FILTER, "No enabled ActiveChat names were found; using compiled fallback names.");
                uint32 id = 1;
                for (std::string_view name : FallbackNames)
                    next.names.push_back({ id++, 1, std::string(name) });
            }

            EnsureRequiredTokens(next);
            if (next.lines.empty() && next.scenes.empty())
                return Fail("no enabled lines or populated scenes were found");

            lastError_.clear();
            return true;
        }

        static void BuildFallback(Cache& cache)
        {
            cache = {};

            uint32 id = 1;
            cache.names.reserve(FallbackNames.size());
            for (std::string_view name : FallbackNames)
                cache.names.push_back({ id++, 1, std::string(name) });

            EnsureRequiredTokens(cache);

            id = 1;
            cache.lines.reserve(SingleLines.size());
            for (SingleLine const& line : SingleLines)
                cache.lines.push_back({ id++, line.channel, 1, line.text });

            id = 1;
            cache.scenes.reserve(FallbackScenes.size());
            for (Scene const& source : FallbackScenes)
            {
                CachedScene scene;
                scene.id = id;
                scene.channel = source.channel;
                scene.weight = 1;
                scene.name = "Compiled fallback scene " + std::to_string(id++);
                scene.steps.reserve(source.stepCount);
                for (uint8 step = 0; step < source.stepCount; ++step)
                    scene.steps.push_back({ source.steps[step].speaker, source.steps[step].text });
                cache.scenes.push_back(std::move(scene));
            }
        }

        void LogLoaded(char const* source) const
        {
            size_t stepCount = 0;
            for (CachedScene const& scene : cache_.scenes)
                stepCount += scene.steps.size();

            LOG_INFO(LOG_FILTER,
                "Loaded ActiveChat content from {}: {} names, {} token values, {} standalone lines, {} scenes, {} scene steps (revision {}).",
                source,
                cache_.names.size(),
                TokenCount(),
                cache_.lines.size(),
                cache_.scenes.size(),
                stepCount,
                revision_);
        }

        size_t TokenCount() const
        {
            size_t count = 0;
            for (auto const& [key, values] : cache_.tokens)
            {
                (void)key;
                count += values.size();
            }
            return count;
        }
    } gContent;

    template <typename T>
    T const* PickWeighted(std::vector<T const*> const& entries)
    {
        if (entries.empty())
            return nullptr;

        uint64 total = 0;
        for (T const* entry : entries)
            total += entry->weight;

        uint32 const boundedTotal = static_cast<uint32>(std::min<uint64>(total, std::numeric_limits<uint32>::max()));
        uint32 roll = urand(1, boundedTotal);
        for (T const* entry : entries)
        {
            if (roll <= entry->weight)
                return entry;
            roll -= entry->weight;
        }

        return entries.back();
    }

    template <typename T>
    T const* PickWeighted(std::vector<T> const& entries)
    {
        std::vector<T const*> pointers;
        pointers.reserve(entries.size());
        for (T const& entry : entries)
            pointers.push_back(&entry);
        return PickWeighted(pointers);
    }

    struct ExpansionContext
    {
        std::string zone;
        std::string dungeon;
        std::string role;
        std::string className;
        std::string battleground;
        std::string online;
    };

    class Scheduler
    {
    public:
        void Configure()
        {
            if (!IsEnabled() || (scene_ && (!scene_->definition || !IsChannelEnabled(scene_->definition->channel))))
                CancelScene();

            ScheduleNextInterval();
        }

        void Update(uint32 diff)
        {
            if (!IsEnabled())
                return;

            if (remainingMs_ > diff)
            {
                remainingMs_ -= diff;
                return;
            }
            remainingMs_ = 0;

            if (sWorldSessionMgr->GetPlayerCount() < gSettings.minPlayersOnline)
            {
                remainingMs_ = OFFLINE_RECHECK_MS;
                return;
            }

            if (scene_)
            {
                EmitSceneStep();
                return;
            }

            if (gSettings.sceneChancePct != 0 && urand(1, 100) <= gSettings.sceneChancePct && StartScene())
                return;

            if (!EmitSingle(std::nullopt))
                ScheduleNextInterval();
        }

        void SetRuntimeEnabled(bool enabled)
        {
            runtimeEnabled_ = enabled;
            CancelScene();
            ScheduleNextInterval();
        }

        void ResetRuntimeEnabled()
        {
            runtimeEnabled_.reset();
            CancelScene();
            ScheduleNextInterval();
        }

        bool IsEnabled() const
        {
            return runtimeEnabled_.value_or(gSettings.enabled);
        }

        bool HasRuntimeOverride() const
        {
            return runtimeEnabled_.has_value();
        }

        bool RuntimeOverrideValue() const
        {
            return runtimeEnabled_.value_or(gSettings.enabled);
        }

        uint32 RemainingMs() const { return remainingMs_; }
        bool HasScene() const { return scene_.has_value(); }
        uint64 MessagesSent() const { return messagesSent_; }

        void PrepareForContentReload()
        {
            CancelScene();
            recentNames_.clear();
            recentLines_.clear();
            recentScenes_.clear();
        }

        bool ForceNext(std::optional<Channel> channel, bool sceneOnly)
        {
            CancelScene();
            return sceneOnly ? StartScene(channel) : EmitSingle(channel);
        }

    private:
        struct ActiveScene
        {
            CachedScene const* definition = nullptr;
            std::array<std::string, MAX_SCENE_SPEAKERS> speakers{};
            ExpansionContext expansion;
            size_t nextStep = 0;
        };

        std::optional<bool> runtimeEnabled_;
        std::optional<ActiveScene> scene_;
        std::deque<std::string> recentNames_;
        std::deque<uint32> recentLines_;
        std::deque<uint32> recentScenes_;
        uint32 remainingMs_ = 0;
        uint64 messagesSent_ = 0;

        void CancelScene()
        {
            scene_.reset();
        }

        void ScheduleNextInterval()
        {
            remainingMs_ = urand(gSettings.minIntervalMs, gSettings.maxIntervalMs);
        }

        template <typename T>
        static void Remember(std::deque<T>& history, T const& value, size_t limit)
        {
            history.push_back(value);
            while (history.size() > limit)
                history.pop_front();
        }

        std::string PickName(std::vector<std::string> const& unavailable = {})
        {
            std::vector<WeightedText const*> candidates;
            for (WeightedText const& name : gContent.Names())
            {
                bool const unavailableName = std::find(unavailable.begin(), unavailable.end(), name.text) != unavailable.end();
                bool const recentName = std::find(recentNames_.begin(), recentNames_.end(), name.text) != recentNames_.end();
                if (!unavailableName && !recentName)
                    candidates.push_back(&name);
            }

            if (candidates.empty())
            {
                for (WeightedText const& name : gContent.Names())
                {
                    if (std::find(unavailable.begin(), unavailable.end(), name.text) == unavailable.end())
                        candidates.push_back(&name);
                }
            }

            if (candidates.empty())
                return "Traveler";

            std::string name = PickWeighted(candidates)->text;
            Remember(recentNames_, name, 10);
            return name;
        }

        static std::string PickToken(std::string const& key, std::string_view fallback)
        {
            if (WeightedText const* value = PickWeighted(gContent.Tokens(key)))
                return value->text;
            return std::string(fallback);
        }

        static ExpansionContext BuildExpansionContext()
        {
            return
            {
                PickToken("zone", "the open world"),
                PickToken("dungeon", "a dungeon"),
                PickToken("role", "adventurer"),
                PickToken("class", "hero"),
                PickToken("bg", "a battleground"),
                std::to_string(sWorldSessionMgr->GetPlayerCount())
            };
        }

        static std::string Expand(std::string_view source, ExpansionContext const& context)
        {
            std::string text(source);
            for (std::string_view token : { "{zone}", "%zone%" }) ReplaceAll(text, token, context.zone);
            for (std::string_view token : { "{dungeon}", "{instance}", "%instance%" }) ReplaceAll(text, token, context.dungeon);
            for (std::string_view token : { "{role}", "%role%" }) ReplaceAll(text, token, context.role);
            for (std::string_view token : { "{class}", "%class%" }) ReplaceAll(text, token, context.className);
            for (std::string_view token : { "{bg}", "%bg%" }) ReplaceAll(text, token, context.battleground);
            ReplaceAll(text, "{online}", context.online);
            return text;
        }

        static void TruncateUtf8(std::string& text, size_t maximumBytes)
        {
            if (text.size() <= maximumBytes)
                return;

            size_t newSize = maximumBytes;
            while (newSize > 0 && newSize < text.size() &&
                (static_cast<unsigned char>(text[newSize]) & 0xC0) == 0x80)
            {
                --newSize;
            }
            text.resize(newSize);
        }

        static std::string Format(Channel channel, std::string_view speaker, std::string_view text)
        {
            std::string message = "|c";
            message += ChannelColor(channel);
            message += "[";
            message += ChannelName(channel);
            message += "] |r";

            std::string_view const nameColor = Pick(NameColors);
            message += "|cff";
            message += nameColor;
            if (gSettings.usePlayerLinks)
            {
                message += "|Hplayer:";
                message += speaker;
                message += "|h[";
                message += speaker;
                message += "]|h|r: ";
            }
            else
            {
                message += "[";
                message += speaker;
                message += "]|r: ";
            }

            // The packet intentionally remains CHAT_MSG_SYSTEM: ActiveChat does not impersonate
            // a real channel member or guild member.  Do not leave the actual dialogue after the
            // name's |r, though, or the client renders it with the system-message yellow instead
            // of the configured World/Guild (and other stream) presentation color.
            message += "|c";
            message += ChannelColor(channel);
            message += text;
            message += "|r";
            if (message.size() > MAX_CHAT_LINE_LENGTH)
            {
                TruncateUtf8(message, MAX_CHAT_LINE_LENGTH - 5);
                message += "...|r";
            }
            return message;
        }

        void Broadcast(Channel channel, std::string const& speaker, std::string_view line,
            ExpansionContext const& expansion)
        {
            std::string const text = Expand(line, expansion);
            std::string const message = Format(channel, speaker, text);

            WorldPacket packet;
            ChatHandler::BuildChatPacket(
                packet, CHAT_MSG_SYSTEM, LANG_UNIVERSAL, nullptr, nullptr, message);
            sWorldSessionMgr->SendGlobalMessage(&packet);

            ++messagesSent_;
            if (gSettings.logMessages)
                LOG_INFO(LOG_FILTER, "{} {}: {}", ChannelName(channel), speaker, text);
        }

        bool EmitSingle(std::optional<Channel> forcedChannel)
        {
            std::vector<CachedLine const*> candidates;
            std::vector<CachedLine const*> freshCandidates;
            for (CachedLine const& line : gContent.Lines())
            {
                if ((forcedChannel && line.channel != *forcedChannel) || !IsChannelEnabled(line.channel))
                    continue;

                candidates.push_back(&line);
                if (std::find(recentLines_.begin(), recentLines_.end(), line.id) == recentLines_.end())
                    freshCandidates.push_back(&line);
            }

            if (candidates.empty())
                return false;

            CachedLine const* line = PickWeighted(freshCandidates.empty() ? candidates : freshCandidates);
            ExpansionContext const expansion = BuildExpansionContext();
            Broadcast(line->channel, PickName(), line->text, expansion);
            Remember(recentLines_, line->id, 24);
            ScheduleNextInterval();
            return true;
        }

        bool StartScene(std::optional<Channel> forcedChannel = std::nullopt)
        {
            std::vector<CachedScene const*> candidates;
            std::vector<CachedScene const*> freshCandidates;
            for (CachedScene const& scene : gContent.Scenes())
            {
                if ((forcedChannel && scene.channel != *forcedChannel) || !IsChannelEnabled(scene.channel))
                    continue;

                candidates.push_back(&scene);
                if (std::find(recentScenes_.begin(), recentScenes_.end(), scene.id) == recentScenes_.end())
                    freshCandidates.push_back(&scene);
            }

            if (candidates.empty())
                return false;

            CachedScene const* selected = PickWeighted(freshCandidates.empty() ? candidates : freshCandidates);
            ActiveScene active;
            active.definition = selected;
            active.expansion = BuildExpansionContext();

            uint8 speakerCount = 1;
            for (CachedSceneStep const& step : selected->steps)
                speakerCount = std::max<uint8>(speakerCount, step.speaker + 1);

            std::vector<std::string> used;
            for (uint8 i = 0; i < speakerCount; ++i)
            {
                active.speakers[i] = PickName(used);
                used.push_back(active.speakers[i]);
            }

            Remember(recentScenes_, selected->id, 12);
            scene_ = std::move(active);
            EmitSceneStep();
            return true;
        }

        void EmitSceneStep()
        {
            if (!scene_ || !scene_->definition)
                return;

            ActiveScene& active = *scene_;
            if (active.nextStep >= active.definition->steps.size())
            {
                CancelScene();
                ScheduleNextInterval();
                return;
            }

            CachedSceneStep const& step = active.definition->steps[active.nextStep++];
            Broadcast(active.definition->channel, active.speakers[step.speaker], step.text, active.expansion);

            if (active.nextStep < active.definition->steps.size())
                remainingMs_ = urand(gSettings.sceneMinDelayMs, gSettings.sceneMaxDelayMs);
            else
            {
                CancelScene();
                ScheduleNextInterval();
            }
        }
    } gScheduler;

    class active_chat_worldscript final : public WorldScript
    {
    public:
        active_chat_worldscript() : WorldScript("active_chat_worldscript") { }

        void OnAfterConfigLoad(bool /*reload*/) override
        {
            gSettings.Load();
            gScheduler.Configure();
            LOG_INFO(LOG_FILTER,
                "Config: enabled={} minPlayers={} interval={}..{}s scenes={}%, links={} streams=[world:{} trade:{} lfg:{} pvp:{} guild:{}]",
                gSettings.enabled ? "true" : "false",
                gSettings.minPlayersOnline,
                gSettings.minIntervalMs / IN_MILLISECONDS,
                gSettings.maxIntervalMs / IN_MILLISECONDS,
                gSettings.sceneChancePct,
                gSettings.usePlayerLinks ? "true" : "false",
                gSettings.worldEnabled ? "on" : "off",
                gSettings.tradeEnabled ? "on" : "off",
                gSettings.lfgEnabled ? "on" : "off",
                gSettings.pvpEnabled ? "on" : "off",
                gSettings.guildEnabled ? "on" : "off");
        }

        void OnStartup() override
        {
            gSettings.Load();
            gContent.LoadAtStartup();
            gScheduler.Configure();
        }

        void OnUpdate(uint32 diff) override
        {
            gScheduler.Update(diff);
        }
    };

    class active_chat_commandscript final : public CommandScript
    {
    public:
        active_chat_commandscript() : CommandScript("active_chat_commandscript") { }

        ChatCommandTable GetCommands() const override
        {
            static ChatCommandTable table =
            {
                { "activechat",        HandleHelp,   SEC_GAMEMASTER, Console::No },
                { "activechat status", HandleStatus, SEC_GAMEMASTER, Console::No },
                { "activechat on",     HandleOn,     SEC_GAMEMASTER, Console::No },
                { "activechat off",    HandleOff,    SEC_GAMEMASTER, Console::No },
                { "activechat reset",  HandleReset,  SEC_GAMEMASTER, Console::No },
                { "activechat reload", HandleReload, SEC_GAMEMASTER, Console::No },
                { "activechat next",   HandleNext,   SEC_GAMEMASTER, Console::No }
            };
            return table;
        }

    private:
        static bool HandleHelp(ChatHandler* handler, char const* /*args*/)
        {
            handler->SendSysMessage("ActiveChat commands:");
            handler->SendSysMessage(".activechat status");
            handler->SendSysMessage(".activechat on | off | reset (reset returns to ActiveChat.Enable)");
            handler->SendSysMessage(".activechat reload (reloads SQL content into memory once)");
            handler->SendSysMessage(".activechat next [world|trade|lfg|pvp|guild|scene]");
            return true;
        }

        static bool HandleStatus(ChatHandler* handler, char const* /*args*/)
        {
            handler->PSendSysMessage(
                "ActiveChat: config={} runtime={} active={} players={}/{} next={}s scene={} messages={} content={} revision={} names={} lines={} scenes={}",
                gSettings.enabled ? "on" : "off",
                gScheduler.HasRuntimeOverride() ? (gScheduler.RuntimeOverrideValue() ? "forced on" : "forced off") : "config",
                gScheduler.IsEnabled() ? "on" : "off",
                sWorldSessionMgr->GetPlayerCount(),
                gSettings.minPlayersOnline,
                gScheduler.RemainingMs() / IN_MILLISECONDS,
                gScheduler.HasScene() ? "active" : "none",
                gScheduler.MessagesSent(),
                gContent.IsDatabaseBacked() ? "SQL cache" : "compiled fallback",
                gContent.Revision(),
                gContent.Names().size(),
                gContent.Lines().size(),
                gContent.Scenes().size());
            return true;
        }

        static bool HandleOn(ChatHandler* handler, char const* /*args*/)
        {
            gScheduler.SetRuntimeEnabled(true);
            handler->SendSysMessage("ActiveChat enabled for this worldserver session. Use .activechat reset to return to config.");
            return true;
        }

        static bool HandleOff(ChatHandler* handler, char const* /*args*/)
        {
            gScheduler.SetRuntimeEnabled(false);
            handler->SendSysMessage("ActiveChat disabled for this worldserver session. Use .activechat reset to return to config.");
            return true;
        }

        static bool HandleReset(ChatHandler* handler, char const* /*args*/)
        {
            gScheduler.ResetRuntimeEnabled();
            handler->PSendSysMessage("ActiveChat now follows ActiveChat.Enable (currently {}).", gSettings.enabled ? "on" : "off");
            return true;
        }

        static bool HandleReload(ChatHandler* handler, char const* /*args*/)
        {
            // Active scenes hold pointers into the immutable cache. Cancel them before a successful
            // cache swap so a GM reload can never leave a dangling scene pointer behind.
            gScheduler.PrepareForContentReload();
            if (!gContent.ReloadFromDatabase())
            {
                gScheduler.Configure();
                handler->PSendSysMessage(
                    "ActiveChat SQL reload failed: {}. The previous cache remains active.", gContent.LastError());
                return false;
            }

            gScheduler.Configure();
            handler->PSendSysMessage(
                "ActiveChat SQL cache reloaded: {} names, {} standalone lines, {} scenes (revision {}).",
                gContent.Names().size(), gContent.Lines().size(), gContent.Scenes().size(), gContent.Revision());
            return true;
        }

        static bool HandleNext(ChatHandler* handler, char const* args)
        {
            std::string_view requested = args ? std::string_view(args) : std::string_view();
            while (!requested.empty() && std::isspace(static_cast<unsigned char>(requested.front())))
                requested.remove_prefix(1);

            bool sceneOnly = false;
            std::optional<Channel> channel;
            if (!requested.empty())
            {
                std::vector<std::string_view> const tokens = Acore::Tokenize(requested, ' ', false);
                if (tokens.empty())
                    return HandleHelp(handler, args);

                if (ToLower(tokens.front()) == "scene")
                    sceneOnly = true;
                else
                {
                    channel = ParseChannel(tokens.front());
                    if (!channel)
                    {
                        handler->SendSysMessage("Usage: .activechat next [world|trade|lfg|pvp|guild|scene]");
                        return false;
                    }
                }
            }

            if (!gScheduler.ForceNext(channel, sceneOnly))
            {
                handler->SendSysMessage("ActiveChat has no enabled lines for that topic. Check its stream settings.");
                return false;
            }

            handler->SendSysMessage(sceneOnly ? "ActiveChat scene started." : "ActiveChat line sent.");
            return true;
        }
    };
}

void AddActiveChatScripts()
{
    new ActiveChat::active_chat_worldscript();
    new ActiveChat::active_chat_commandscript();
}
