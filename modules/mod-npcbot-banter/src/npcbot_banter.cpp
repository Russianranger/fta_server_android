/*
 * mod-npcbot-banter for AzerothCore 3.3.5
 *
 * DB-configurable companion/fake-player/NPCBot banter system.
 *
 * Design goals:
 *  - Do not hard-require Trickerer NPCBot internals.
 *  - Select speakers from configured nearby creature entries.
 *  - Support real-looking player-style chat packets for SAY/YELL/PARTY/RAID/GUILD/WHISPER.
 *  - Keep native creature chat and formatted-system fallback modes available.
 */

#include "ScriptMgr.h"
#include "Chat.h"
#include "Config.h"
#include "Creature.h"
#include "DatabaseEnv.h"
#include "Group.h"
#include "Guild.h"
#include "GameObject.h"
#include "Channel.h"
#include "Log.h"
#include "ObjectAccessor.h"
#include "Player.h"
#include "World.h"
#include "WorldPacket.h"
#include "WorldSession.h"

#include <algorithm>
#include <chrono>
#include <cctype>
#include <cstdint>
#include <list>
#include <deque>
#include <memory>
#include <random>
#include <shared_mutex>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace NpcBotBanter
{
    enum BanterEvent : uint8
    {
        BANTER_EVENT_LOGIN = 1,
        BANTER_EVENT_LOGOUT = 2,
        BANTER_EVENT_LEVEL_UP = 3,
        BANTER_EVENT_CREATURE_KILL = 4,
        BANTER_EVENT_PLAYER_DEATH = 5,
        BANTER_EVENT_PLAYER_RESURRECT = 6,
        BANTER_EVENT_LOW_HEALTH = 7,
        BANTER_EVENT_IDLE = 8,
        BANTER_EVENT_ENTER_COMBAT = 9,
        BANTER_EVENT_LEAVE_COMBAT = 10,
        BANTER_EVENT_AREA_CHANGE = 11
    };

    enum BanterOutputType : uint8
    {
        // Player-looking channels. Render mode is controlled by NpcBotBanter.ChatPacketMode.
        BANTER_OUTPUT_SAY = 0,
        BANTER_OUTPUT_YELL = 1,
        BANTER_OUTPUT_WHISPER_PLAYER = 2,
        BANTER_OUTPUT_TEXT_EMOTE = 3,
        BANTER_OUTPUT_PARTY = 4,
        BANTER_OUTPUT_RAID = 5,
        BANTER_OUTPUT_GUILD = 6,
        BANTER_OUTPUT_WORLD = 7,

        // Forced old-school NPC outputs. These are deliberately available as fallback/debug tools.
        BANTER_OUTPUT_NATIVE_NPC_SAY = 8,
        BANTER_OUTPUT_NATIVE_NPC_YELL = 9,
        BANTER_OUTPUT_NATIVE_NPC_WHISPER = 10
    };

    enum ChatPacketMode : uint8
    {
        // Kept for config compatibility only. The module no longer tries to impersonate
        // real player chat with creature GUID packets. Fake-player output is rendered by
        // BotSay() as colored system text.
        CHAT_PACKET_MODE_BOTSAY = 0,
        CHAT_PACKET_MODE_BOTSAY_LEGACY_ALIAS = 1,
        CHAT_PACKET_MODE_NATIVE_NPC = 2
    };

    struct EventConfig
    {
        uint8 EventId = 0;
        bool Enabled = true;
        uint8 ChancePct = 100;
        uint32 GlobalCooldownMs = 0;
        uint32 PerPlayerCooldownMs = 0;
        float SpeakerRange = 35.0f;
        uint8 MaxLinesPerEvent = 1;
        bool AllowInCombat = true;
    };

    struct SpeakerTemplate
    {
        uint32 Entry = 0;
        bool Enabled = true;
        std::string NameOverride;
        bool UseNamePool = false;
        uint8 FallbackClass = 0;
        uint8 FallbackRace = 0;
    };

    struct NamePoolEntry
    {
        uint32 Id = 0;
        bool Enabled = true;
        uint32 Weight = 1;
        std::string Name;
        uint8 ClassId = 0;
        uint8 RaceId = 0;
    };

    struct SpeakerIdentity
    {
        std::string Name;
        uint8 ClassId = 0;
        uint8 RaceId = 0;
    };

    struct BanterLine
    {
        uint32 Id = 0;
        uint8 EventId = 0;
        bool Enabled = true;
        uint32 Weight = 1;
        uint8 ChancePct = 100;
        uint32 CooldownMs = 0;
        uint8 OutputType = BANTER_OUTPUT_SAY;
        uint32 SpeakerEntry = 0;
        uint32 TargetEntry = 0;
        int32 MapId = -1;
        int32 ZoneId = -1;
        int32 AreaId = -1;
        uint32 PlayerClassMask = 0;
        uint32 PlayerRaceMask = 0;
        uint32 SpeakerClassMask = 0;
        uint32 SpeakerRaceMask = 0;
        uint8 MinPlayerLevel = 0;
        uint8 MaxPlayerLevel = 0;
        uint8 MinGroupSize = 0;
        uint8 MaxGroupSize = 0;
        uint8 MinPlayerHealthPct = 0;
        uint8 MaxPlayerHealthPct = 100;
        int8 RequirePlayerCombat = -1;
        int8 RequirePlayerDead = -1;
        std::string Text;
    };

    enum ResponseTriggerType : uint8
    {
        RESPONSE_MATCH_CONTAINS_PHRASE = 0,
        RESPONSE_MATCH_EXACT_MESSAGE = 1,
        RESPONSE_MATCH_STARTS_WITH = 2,
        RESPONSE_MATCH_ENDS_WITH = 3,
        RESPONSE_MATCH_ALL_WORDS = 4,
        RESPONSE_MATCH_ANY_WORD = 5
    };

    struct ResponseIntent
    {
        uint32 Id = 0;
        bool Enabled = true;
        std::string Name;
        int32 Priority = 0;
        uint8 ChancePct = 100;
        uint32 CooldownMs = 0;
        uint32 PerPlayerCooldownMs = 0;
        int32 MinScore = 1;
        float SpeakerRange = 35.0f;
        uint8 OutputType = BANTER_OUTPUT_PARTY;
        uint8 MaxResponses = 1;
        int32 MapId = -1;
        int32 ZoneId = -1;
        int32 AreaId = -1;
        uint32 PlayerClassMask = 0;
        uint32 PlayerRaceMask = 0;
        uint8 MinPlayerLevel = 0;
        uint8 MaxPlayerLevel = 0;
        uint8 MinGroupSize = 0;
        uint8 MaxGroupSize = 0;
        int8 RequirePlayerCombat = -1;
        int8 RequirePlayerDead = -1;
        int32 RequiredChatType = -1;
    };

    struct ResponseTrigger
    {
        uint32 Id = 0;
        uint32 IntentId = 0;
        bool Enabled = true;
        uint8 MatchType = RESPONSE_MATCH_CONTAINS_PHRASE;
        std::string Pattern;
        std::string NormalizedPattern;
        std::vector<std::string> Terms;
        int32 Score = 1;
        bool Required = false;
        bool Negative = false;
    };

    struct ResponseLine
    {
        uint32 Id = 0;
        uint32 IntentId = 0;
        bool Enabled = true;
        uint32 Weight = 1;
        uint8 ChancePct = 100;
        uint32 CooldownMs = 0;
        int8 OutputType = -1;
        uint32 SpeakerEntry = 0;
        std::string Text;
    };

    struct ResponseIntentScore
    {
        int32 Score = 0;
        uint8 BestQuality = 0;
        uint32 MatchedTriggerCount = 0;
        uint32 MatchedWords = 0;
        uint32 MatchedChars = 0;
        uint32 BestCoveragePct = 0;
        uint32 BestWordDistance = 0xFFFFFFFFu;
    };

    enum ProximityTargetType : uint8
    {
        PROXIMITY_TARGET_CREATURE = 0,
        PROXIMITY_TARGET_GAMEOBJECT = 1
    };

    struct ProximityLine
    {
        uint32 Id = 0;
        bool Enabled = true;
        uint32 Weight = 1;
        uint8 ChancePct = 100;
        uint32 CooldownMs = 0;
        uint8 OutputType = BANTER_OUTPUT_PARTY;
        uint32 SpeakerEntry = 0;
        uint8 TargetType = PROXIMITY_TARGET_CREATURE;
        uint32 TargetEntry = 0;
        float TriggerRange = 20.0f;
        float SpeakerRange = 35.0f;
        int32 MapId = -1;
        int32 ZoneId = -1;
        int32 AreaId = -1;
        uint32 PlayerClassMask = 0;
        uint32 PlayerRaceMask = 0;
        uint8 MinPlayerLevel = 0;
        uint8 MaxPlayerLevel = 0;
        uint8 MinGroupSize = 0;
        uint8 MaxGroupSize = 0;
        int8 RequirePlayerCombat = -1;
        int8 RequirePlayerDead = -1;
        bool RequireLos = true;
        bool OncePerTarget = true;
        std::string Text;
    };

    struct EmoteResponseLine
    {
        uint32 Id = 0;
        bool Enabled = true;
        uint32 Weight = 1;
        uint8 ChancePct = 100;
        uint32 CooldownMs = 0;
        uint8 OutputType = BANTER_OUTPUT_PARTY;
        uint32 SpeakerEntry = 0;
        uint32 TextEmote = 0;     // TEXT_EMOTE_* id from EmotesText.dbc / SharedDefines.h. 0 = any.
        uint32 EmoteId = 0;       // Emote animation id passed by the core. 0 = any.
        uint32 ReplyEmote = 0;    // Specific emote animation the bot should play. 0 = none unless MirrorEmote is true.
        bool MirrorEmote = true;  // If true, bot plays the player's emote animation.
        bool RequireTargeted = true;
        float TriggerRange = 20.0f;
        float SpeakerRange = 35.0f;
        int32 MapId = -1;
        int32 ZoneId = -1;
        int32 AreaId = -1;
        uint32 PlayerClassMask = 0;
        uint32 PlayerRaceMask = 0;
        uint8 MinPlayerLevel = 0;
        uint8 MaxPlayerLevel = 0;
        uint8 MinGroupSize = 0;
        uint8 MaxGroupSize = 0;
        int8 RequirePlayerCombat = -1;
        int8 RequirePlayerDead = -1;
        bool RequireLos = true;
        std::string Text;
    };

    enum SequenceTriggerType : uint8
    {
        SEQUENCE_TRIGGER_EVENT = 0,
        SEQUENCE_TRIGGER_RESPONSE_INTENT = 1,
        SEQUENCE_TRIGGER_TEXT_EMOTE = 2,
        SEQUENCE_TRIGGER_EMOTE_ID = 3
    };

    struct BanterSequence
    {
        uint32 Id = 0;
        bool Enabled = true;
        uint8 TriggerType = SEQUENCE_TRIGGER_EVENT;
        uint32 TriggerId = 0;
        uint32 Weight = 1;
        uint8 ChancePct = 100;
        uint32 CooldownMs = 0;
        uint32 PerPlayerCooldownMs = 0;
        uint8 OutputType = BANTER_OUTPUT_SAY;
        uint32 SpeakerEntry = 0;
        float TriggerRange = 20.0f;
        float SpeakerRange = 35.0f;
        int32 MapId = -1;
        int32 ZoneId = -1;
        int32 AreaId = -1;
        uint32 PlayerClassMask = 0;
        uint32 PlayerRaceMask = 0;
        uint8 MinPlayerLevel = 0;
        uint8 MaxPlayerLevel = 0;
        uint8 MinGroupSize = 0;
        uint8 MaxGroupSize = 0;
        int8 RequirePlayerCombat = -1;
        int8 RequirePlayerDead = -1;
        bool RequireTargeted = false;
        bool RequireLos = true;
    };

    struct BanterSequenceStep
    {
        uint32 Id = 0;
        uint32 SequenceId = 0;
        bool Enabled = true;
        uint16 StepIndex = 0;
        uint32 DelayMs = 0;
        int8 OutputType = -1;
        uint32 SpeakerEntry = 0;
        uint32 EmoteId = 0;
        std::string Text;
    };

    struct PendingResponse
    {
        uint64 SendAtMs = 0;
        uint64 PlayerKey = 0;
        uint32 IntentId = 0;
        uint32 ResponseLineId = 0;
        uint32 SequenceId = 0;
        uint32 SequenceStepId = 0;
        uint8 OutputType = BANTER_OUTPUT_PARTY;
        uint32 SpeakerEntry = 0;
        uint64 SpeakerKey = 0;
        uint32 EmoteId = 0;
        float SpeakerRange = 35.0f;
        std::string Text;
    };

    struct PlayerState
    {
        bool Seen = false;
        bool Alive = true;
        bool InCombat = false;
        uint32 MapId = 0;
        uint32 ZoneId = 0;
        uint32 AreaId = 0;
        uint64 LastIdleMs = 0;
        uint64 LastLowHealthMs = 0;
        uint64 LastCombatStateMs = 0;
    };

    static uint64 NowMs()
    {
        using namespace std::chrono;
        return duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count();
    }

    static bool ChanceRoll(uint8 chancePct)
    {
        if (chancePct >= 100)
            return true;

        if (chancePct == 0)
            return false;

        static thread_local std::mt19937 generator(std::random_device{}());
        std::uniform_int_distribution<uint32> distribution(1, 100);
        return distribution(generator) <= chancePct;
    }

    static uint32 RandomUInt(uint32 minValue, uint32 maxValue)
    {
        if (maxValue <= minValue)
            return minValue;

        static thread_local std::mt19937 generator(std::random_device{}());
        std::uniform_int_distribution<uint32> distribution(minValue, maxValue);
        return distribution(generator);
    }

    static uint32 MaskForId(uint8 id)
    {
        if (id == 0 || id > 31)
            return 0;

        return 1u << (id - 1);
    }

    static uint8 GetUnitHealthPct(Unit const* unit)
    {
        if (!unit || unit->GetMaxHealth() == 0)
            return 0;

        uint64 pct = (uint64(unit->GetHealth()) * 100) / uint64(unit->GetMaxHealth());
        return uint8(std::min<uint64>(pct, 100));
    }

    static uint8 GetUnitPowerPct(Unit const* unit)
    {
        if (!unit)
            return 0;

        Powers powerType = unit->getPowerType();
        uint32 maxPower = unit->GetMaxPower(powerType);
        if (maxPower == 0)
            return 0;

        uint64 pct = (uint64(unit->GetPower(powerType)) * 100) / uint64(maxPower);
        return uint8(std::min<uint64>(pct, 100));
    }

    static void ReplaceAll(std::string& text, std::string const& from, std::string const& to)
    {
        if (from.empty())
            return;

        size_t startPos = 0;
        while ((startPos = text.find(from, startPos)) != std::string::npos)
        {
            text.replace(startPos, from.length(), to);
            startPos += to.length();
        }
    }

    static std::string ClassName(uint8 classId)
    {
        switch (classId)
        {
        case CLASS_WARRIOR:      return "warrior";
        case CLASS_PALADIN:      return "paladin";
        case CLASS_HUNTER:       return "hunter";
        case CLASS_ROGUE:        return "rogue";
        case CLASS_PRIEST:       return "priest";
        case CLASS_DEATH_KNIGHT: return "death knight";
        case CLASS_SHAMAN:       return "shaman";
        case CLASS_MAGE:         return "mage";
        case CLASS_WARLOCK:      return "warlock";
        case CLASS_DRUID:        return "druid";
        default:                 return "adventurer";
        }
    }

    static std::string ClassColor(uint8 classId)
    {
        switch (classId)
        {
        case CLASS_WARRIOR:      return "C79C6E";
        case CLASS_PALADIN:      return "F58CBA";
        case CLASS_HUNTER:       return "ABD473";
        case CLASS_ROGUE:        return "FFF569";
        case CLASS_PRIEST:       return "FFFFFF";
        case CLASS_DEATH_KNIGHT: return "C41F3B";
        case CLASS_SHAMAN:       return "0070DE";
        case CLASS_MAGE:         return "69CCF0";
        case CLASS_WARLOCK:      return "9482C9";
        case CLASS_DRUID:        return "FF7D0A";
        default:                 return "FFD100";
        }
    }

    static std::string NormalizeChatText(std::string const& input)
    {
        std::string out;
        out.reserve(input.size());

        bool previousSpace = true;
        for (unsigned char ch : input)
        {
            unsigned char lowered = static_cast<unsigned char>(std::tolower(ch));

            if (lowered == '\'')
                continue;

            bool wordChar = std::isalnum(lowered) != 0;

            if (wordChar)
            {
                out.push_back(char(lowered));
                previousSpace = false;
            }
            else if (!previousSpace)
            {
                out.push_back(' ');
                previousSpace = true;
            }
        }

        while (!out.empty() && out.back() == ' ')
            out.pop_back();

        return out;
    }

    static std::vector<std::string> SplitWords(std::string const& normalized)
    {
        std::vector<std::string> words;
        std::istringstream stream(normalized);
        std::string word;
        while (stream >> word)
            words.push_back(word);

        return words;
    }

    static bool ContainsNormalizedPhrase(std::string const& normalizedMessage, std::string const& normalizedPattern)
    {
        if (normalizedMessage.empty() || normalizedPattern.empty())
            return false;

        std::string haystack = " " + normalizedMessage + " ";
        std::string needle = " " + normalizedPattern + " ";
        return haystack.find(needle) != std::string::npos;
    }

    static bool StartsWithNormalized(std::string const& normalizedMessage, std::string const& normalizedPattern)
    {
        if (normalizedPattern.empty() || normalizedMessage.size() < normalizedPattern.size())
            return false;

        if (normalizedMessage.compare(0, normalizedPattern.size(), normalizedPattern) != 0)
            return false;

        return normalizedMessage.size() == normalizedPattern.size() || normalizedMessage[normalizedPattern.size()] == ' ';
    }

    static bool EndsWithNormalized(std::string const& normalizedMessage, std::string const& normalizedPattern)
    {
        if (normalizedPattern.empty() || normalizedMessage.size() < normalizedPattern.size())
            return false;

        size_t offset = normalizedMessage.size() - normalizedPattern.size();
        if (normalizedMessage.compare(offset, normalizedPattern.size(), normalizedPattern) != 0)
            return false;

        return offset == 0 || normalizedMessage[offset - 1] == ' ';
    }

    static bool WordSetContains(std::vector<std::string> const& messageWords, std::string const& needle)
    {
        return std::find(messageWords.begin(), messageWords.end(), needle) != messageWords.end();
    }

    class BanterMgr
    {
    public:
        static BanterMgr& Instance()
        {
            static BanterMgr instance;
            return instance;
        }

        void EnsureLoaded()
        {
            if (_loaded)
                return;

            LoadConfig();
            LoadFromDB();
            _loaded = true;
        }

        void LoadConfig()
        {
            _enabled = sConfigMgr->GetOption<bool>("NpcBotBanter.Enable", true);
            _debug = sConfigMgr->GetOption<bool>("NpcBotBanter.Debug", false);
            _worldTickMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.WorldTickMs", 5000);
            _defaultSpeakerRange = sConfigMgr->GetOption<float>("NpcBotBanter.DefaultSpeakerRange", 35.0f);
            _requireFriendlySpeakers = sConfigMgr->GetOption<bool>("NpcBotBanter.RequireFriendlySpeakers", true);
            _requireAliveSpeakers = sConfigMgr->GetOption<bool>("NpcBotBanter.RequireAliveSpeakers", true);
            _idleEventIntervalMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.IdleEventIntervalSeconds", 180) * 1000u;
            _lowHealthPct = sConfigMgr->GetOption<uint8>("NpcBotBanter.LowHealthPct", 30);
            _lowHealthCooldownMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.LowHealthCooldownSeconds", 45) * 1000u;
            _combatStateCooldownMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.CombatStateCooldownSeconds", 60) * 1000u;
            _reloadIntervalMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.ReloadIntervalSeconds", 0) * 1000u;
            _chatPacketMode = sConfigMgr->GetOption<uint8>("NpcBotBanter.ChatPacketMode", CHAT_PACKET_MODE_BOTSAY);
            _sayPacketRange = sConfigMgr->GetOption<float>("NpcBotBanter.SayPacketRange", 35.0f);
            _yellPacketRange = sConfigMgr->GetOption<float>("NpcBotBanter.YellPacketRange", 300.0f);
            _sendToSelfInParty = sConfigMgr->GetOption<bool>("NpcBotBanter.SendPartyChatToTriggerPlayer", true);

            _responsesEnabled = sConfigMgr->GetOption<bool>("NpcBotBanter.Responses.Enable", true);
            _responseMinMessageLength = sConfigMgr->GetOption<uint32>("NpcBotBanter.Responses.MinMessageLength", 2);
            _responseMaxMessageLength = sConfigMgr->GetOption<uint32>("NpcBotBanter.Responses.MaxMessageLength", 240);
            _responseGlobalCooldownMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.Responses.GlobalCooldownMs", 1500);
            _responsePerPlayerCooldownMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.Responses.PerPlayerCooldownMs", 4500);
            _responseMinDelayMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.Responses.MinDelayMs", 800);
            _responseMaxDelayMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.Responses.MaxDelayMs", 3500);
            _responseMaxQueued = sConfigMgr->GetOption<uint32>("NpcBotBanter.Responses.MaxQueued", 200);
            _responseIgnoreCommands = sConfigMgr->GetOption<bool>("NpcBotBanter.Responses.IgnoreCommands", true);
            _responseIgnoreGMChat = sConfigMgr->GetOption<bool>("NpcBotBanter.Responses.IgnoreGMChat", false);
            _respondToSay = sConfigMgr->GetOption<bool>("NpcBotBanter.Responses.RespondToSay", true);
            _respondToYell = sConfigMgr->GetOption<bool>("NpcBotBanter.Responses.RespondToYell", true);
            _respondToWhisper = sConfigMgr->GetOption<bool>("NpcBotBanter.Responses.RespondToWhisper", true);
            _respondToParty = sConfigMgr->GetOption<bool>("NpcBotBanter.Responses.RespondToParty", true);
            _respondToRaid = sConfigMgr->GetOption<bool>("NpcBotBanter.Responses.RespondToRaid", true);
            _respondToGuild = sConfigMgr->GetOption<bool>("NpcBotBanter.Responses.RespondToGuild", true);
            _respondToChannel = sConfigMgr->GetOption<bool>("NpcBotBanter.Responses.RespondToChannel", true);
            _formattedChatUsePlayerLinks = sConfigMgr->GetOption<bool>("NpcBotBanter.FormattedChat.UsePlayerLinks", false);
            _proximityEnabled = sConfigMgr->GetOption<bool>("NpcBotBanter.Proximity.Enable", true);
            _proximityGlobalCooldownMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.Proximity.GlobalCooldownMs", 8000);
            _proximityMaxLinesPerTick = sConfigMgr->GetOption<uint8>("NpcBotBanter.Proximity.MaxLinesPerTick", 1);
            _proximityPlayersPerTick = sConfigMgr->GetOption<uint32>("NpcBotBanter.Proximity.PlayersPerTick", 8);
            _emotesEnabled = sConfigMgr->GetOption<bool>("NpcBotBanter.Emotes.Enable", true);
            _emoteGlobalCooldownMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.Emotes.GlobalCooldownMs", 1000);
            _emoteMirrorAnyTargeted = sConfigMgr->GetOption<bool>("NpcBotBanter.Emotes.MirrorAnyTargeted", true);
            _emoteFallbackTriggerRange = sConfigMgr->GetOption<float>("NpcBotBanter.Emotes.FallbackTriggerRange", 35.0f);
            _nativeChatColorText = sConfigMgr->GetOption<bool>("NpcBotBanter.NativeChat.ColorText", true);
            _sequencesEnabled = sConfigMgr->GetOption<bool>("NpcBotBanter.Sequences.Enable", true);
            _sequenceGlobalCooldownMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.Sequences.GlobalCooldownMs", 1000);
            _sequenceBlockNewWhilePlayerActive = sConfigMgr->GetOption<bool>("NpcBotBanter.Sequences.BlockNewWhilePlayerActive", true);
            _sequenceBlockNewWhileSpeakerActive = sConfigMgr->GetOption<bool>("NpcBotBanter.Sequences.BlockNewWhileSpeakerActive", true);
            _sequenceSuppressOneShotWhilePlayerActive = sConfigMgr->GetOption<bool>("NpcBotBanter.Sequences.SuppressOneShotWhilePlayerActive", true);
            _sequenceActiveGraceMs = sConfigMgr->GetOption<uint32>("NpcBotBanter.Sequences.ActiveGraceMs", 1500);

            if (_worldTickMs < 500)
                _worldTickMs = 500;

            if (_defaultSpeakerRange < 5.0f)
                _defaultSpeakerRange = 5.0f;

            if (_chatPacketMode > CHAT_PACKET_MODE_NATIVE_NPC)
                _chatPacketMode = CHAT_PACKET_MODE_BOTSAY;

            if (_sayPacketRange < 5.0f)
                _sayPacketRange = 5.0f;

            if (_yellPacketRange < _sayPacketRange)
                _yellPacketRange = _sayPacketRange;

            if (_responseMinMessageLength < 1)
                _responseMinMessageLength = 1;

            if (_responseMaxMessageLength < _responseMinMessageLength)
                _responseMaxMessageLength = _responseMinMessageLength;

            if (_responseMaxDelayMs < _responseMinDelayMs)
                _responseMaxDelayMs = _responseMinDelayMs;

            if (_responseMaxQueued < 1)
                _responseMaxQueued = 1;

            if (_proximityMaxLinesPerTick < 1)
                _proximityMaxLinesPerTick = 1;

            if (_emoteFallbackTriggerRange < 2.0f)
                _emoteFallbackTriggerRange = 2.0f;

            if (_sequenceActiveGraceMs > 60000)
                _sequenceActiveGraceMs = 60000;
        }

        void LoadFromDB()
        {
            _events.clear();
            _linesByEvent.clear();
            _speakerEntries.clear();
            _speakerInfoByEntry.clear();
            _namePool.clear();
            _lastEventMs.clear();
            _lastLineMs.clear();
            _lastPlayerEventMs.clear();
            _identityByCreatureGuid.clear();
            _responseIntents.clear();
            _responseTriggersByIntent.clear();
            _responseLinesByIntent.clear();
            _lastResponseIntentMs.clear();
            _lastPlayerResponseIntentMs.clear();
            _lastResponseLineMs.clear();
            _pendingResponses.clear();
            _proximityLines.clear();
            _lastProximityLineMs.clear();
            _proximityOnceKeys.clear();
            _lastAnyProximityMs = 0;
            _emoteResponses.clear();
            _lastEmoteResponseLineMs.clear();
            _lastAnyEmoteMs = 0;
            _sequencesByTrigger.clear();
            _sequenceStepsBySequence.clear();
            _lastSequenceMs.clear();
            _lastPlayerSequenceMs.clear();
            _activeSequenceUntilByPlayer.clear();
            _activeSequenceUntilBySpeaker.clear();
            _lastAnySequenceMs = 0;

            QueryResult eventResult = WorldDatabase.Query(
                "SELECT event_id, enabled, chance_pct, global_cooldown_ms, per_player_cooldown_ms, speaker_range, max_lines_per_event, allow_in_combat "
                "FROM mod_npcbot_banter_events");

            if (eventResult)
            {
                do
                {
                    Field* fields = eventResult->Fetch();
                    EventConfig config;
                    config.EventId = fields[0].Get<uint8>();
                    config.Enabled = fields[1].Get<uint8>() != 0;
                    config.ChancePct = fields[2].Get<uint8>();
                    config.GlobalCooldownMs = fields[3].Get<uint32>();
                    config.PerPlayerCooldownMs = fields[4].Get<uint32>();
                    config.SpeakerRange = fields[5].Get<float>();
                    config.MaxLinesPerEvent = fields[6].Get<uint8>();
                    config.AllowInCombat = fields[7].Get<uint8>() != 0;

                    if (config.SpeakerRange <= 0.0f)
                        config.SpeakerRange = _defaultSpeakerRange;

                    if (config.MaxLinesPerEvent == 0)
                        config.MaxLinesPerEvent = 1;

                    _events[config.EventId] = config;
                } while (eventResult->NextRow());
            }

            QueryResult speakerResult = WorldDatabase.Query(
                "SELECT entry, enabled, name_override, use_name_pool, fallback_class, fallback_race "
                "FROM mod_npcbot_banter_speakers WHERE enabled = 1");

            if (speakerResult)
            {
                do
                {
                    Field* fields = speakerResult->Fetch();
                    SpeakerTemplate speaker;
                    speaker.Entry = fields[0].Get<uint32>();
                    speaker.Enabled = fields[1].Get<uint8>() != 0;
                    speaker.NameOverride = fields[2].Get<std::string>();
                    speaker.UseNamePool = fields[3].Get<uint8>() != 0;
                    speaker.FallbackClass = fields[4].Get<uint8>();
                    speaker.FallbackRace = fields[5].Get<uint8>();

                    if (speaker.Enabled && speaker.Entry != 0)
                    {
                        _speakerEntries.push_back(speaker.Entry);
                        _speakerInfoByEntry[speaker.Entry] = speaker;
                    }
                } while (speakerResult->NextRow());
            }

            QueryResult nameResult = WorldDatabase.Query(
                "SELECT id, enabled, weight, name, class_id, race_id "
                "FROM mod_npcbot_banter_names WHERE enabled = 1 AND name <> ''");

            if (nameResult)
            {
                do
                {
                    Field* fields = nameResult->Fetch();
                    NamePoolEntry name;
                    name.Id = fields[0].Get<uint32>();
                    name.Enabled = fields[1].Get<uint8>() != 0;
                    name.Weight = fields[2].Get<uint32>();
                    name.Name = fields[3].Get<std::string>();
                    name.ClassId = fields[4].Get<uint8>();
                    name.RaceId = fields[5].Get<uint8>();

                    if (name.Weight == 0)
                        name.Weight = 1;

                    if (name.Enabled && !name.Name.empty())
                        _namePool.push_back(name);
                } while (nameResult->NextRow());
            }

            QueryResult lineResult = WorldDatabase.Query(
                "SELECT id, event_id, enabled, weight, chance_pct, cooldown_ms, output_type, speaker_entry, target_entry, "
                "map_id, zone_id, area_id, player_class_mask, player_race_mask, speaker_class_mask, speaker_race_mask, "
                "min_player_level, max_player_level, min_group_size, max_group_size, min_player_health_pct, max_player_health_pct, "
                "require_player_combat, require_player_dead, text "
                "FROM mod_npcbot_banter_lines WHERE enabled = 1");

            if (lineResult)
            {
                do
                {
                    Field* fields = lineResult->Fetch();
                    BanterLine line;
                    line.Id = fields[0].Get<uint32>();
                    line.EventId = fields[1].Get<uint8>();
                    line.Enabled = fields[2].Get<uint8>() != 0;
                    line.Weight = fields[3].Get<uint32>();
                    line.ChancePct = fields[4].Get<uint8>();
                    line.CooldownMs = fields[5].Get<uint32>();
                    line.OutputType = fields[6].Get<uint8>();
                    line.SpeakerEntry = fields[7].Get<uint32>();
                    line.TargetEntry = fields[8].Get<uint32>();
                    line.MapId = fields[9].Get<int32>();
                    line.ZoneId = fields[10].Get<int32>();
                    line.AreaId = fields[11].Get<int32>();
                    line.PlayerClassMask = fields[12].Get<uint32>();
                    line.PlayerRaceMask = fields[13].Get<uint32>();
                    line.SpeakerClassMask = fields[14].Get<uint32>();
                    line.SpeakerRaceMask = fields[15].Get<uint32>();
                    line.MinPlayerLevel = fields[16].Get<uint8>();
                    line.MaxPlayerLevel = fields[17].Get<uint8>();
                    line.MinGroupSize = fields[18].Get<uint8>();
                    line.MaxGroupSize = fields[19].Get<uint8>();
                    line.MinPlayerHealthPct = fields[20].Get<uint8>();
                    line.MaxPlayerHealthPct = fields[21].Get<uint8>();
                    line.RequirePlayerCombat = fields[22].Get<int8>();
                    line.RequirePlayerDead = fields[23].Get<int8>();
                    line.Text = fields[24].Get<std::string>();

                    if (line.Weight == 0)
                        line.Weight = 1;

                    if (line.MaxPlayerHealthPct == 0)
                        line.MaxPlayerHealthPct = 100;

                    if (line.Enabled && !line.Text.empty())
                        _linesByEvent[line.EventId].push_back(line);
                } while (lineResult->NextRow());
            }

            QueryResult intentResult = WorldDatabase.Query(
                "SELECT id, enabled, intent_name, priority, chance_pct, cooldown_ms, per_player_cooldown_ms, min_score, speaker_range, output_type, max_responses, "
                "map_id, zone_id, area_id, player_class_mask, player_race_mask, min_player_level, max_player_level, min_group_size, max_group_size, "
                "require_player_combat, require_player_dead, required_chat_type "
                "FROM mod_npcbot_banter_response_intents WHERE enabled = 1");

            if (intentResult)
            {
                do
                {
                    Field* fields = intentResult->Fetch();
                    ResponseIntent intent;
                    intent.Id = fields[0].Get<uint32>();
                    intent.Enabled = fields[1].Get<uint8>() != 0;
                    intent.Name = fields[2].Get<std::string>();
                    intent.Priority = fields[3].Get<int32>();
                    intent.ChancePct = fields[4].Get<uint8>();
                    intent.CooldownMs = fields[5].Get<uint32>();
                    intent.PerPlayerCooldownMs = fields[6].Get<uint32>();
                    intent.MinScore = fields[7].Get<int32>();
                    intent.SpeakerRange = fields[8].Get<float>();
                    intent.OutputType = fields[9].Get<uint8>();
                    intent.MaxResponses = fields[10].Get<uint8>();
                    intent.MapId = fields[11].Get<int32>();
                    intent.ZoneId = fields[12].Get<int32>();
                    intent.AreaId = fields[13].Get<int32>();
                    intent.PlayerClassMask = fields[14].Get<uint32>();
                    intent.PlayerRaceMask = fields[15].Get<uint32>();
                    intent.MinPlayerLevel = fields[16].Get<uint8>();
                    intent.MaxPlayerLevel = fields[17].Get<uint8>();
                    intent.MinGroupSize = fields[18].Get<uint8>();
                    intent.MaxGroupSize = fields[19].Get<uint8>();
                    intent.RequirePlayerCombat = fields[20].Get<int8>();
                    intent.RequirePlayerDead = fields[21].Get<int8>();
                    intent.RequiredChatType = fields[22].Get<int32>();

                    if (intent.MinScore < 1)
                        intent.MinScore = 1;

                    if (intent.SpeakerRange <= 0.0f)
                        intent.SpeakerRange = _defaultSpeakerRange;

                    if (intent.MaxResponses == 0)
                        intent.MaxResponses = 1;

                    if (intent.Enabled && intent.Id != 0)
                        _responseIntents[intent.Id] = intent;
                } while (intentResult->NextRow());
            }

            QueryResult triggerResult = WorldDatabase.Query(
                "SELECT id, intent_id, enabled, match_type, pattern, score, required, negative "
                "FROM mod_npcbot_banter_response_triggers WHERE enabled = 1");

            if (triggerResult)
            {
                do
                {
                    Field* fields = triggerResult->Fetch();
                    ResponseTrigger trigger;
                    trigger.Id = fields[0].Get<uint32>();
                    trigger.IntentId = fields[1].Get<uint32>();
                    trigger.Enabled = fields[2].Get<uint8>() != 0;
                    trigger.MatchType = fields[3].Get<uint8>();
                    trigger.Pattern = fields[4].Get<std::string>();
                    trigger.Score = fields[5].Get<int32>();
                    trigger.Required = fields[6].Get<uint8>() != 0;
                    trigger.Negative = fields[7].Get<uint8>() != 0;

                    if (trigger.MatchType > RESPONSE_MATCH_ANY_WORD)
                        trigger.MatchType = RESPONSE_MATCH_CONTAINS_PHRASE;

                    trigger.NormalizedPattern = NormalizeChatText(trigger.Pattern);
                    trigger.Terms = SplitWords(trigger.NormalizedPattern);

                    if (trigger.Score == 0)
                        trigger.Score = 1;

                    if (trigger.Enabled && trigger.IntentId != 0 && !trigger.NormalizedPattern.empty())
                        _responseTriggersByIntent[trigger.IntentId].push_back(trigger);
                } while (triggerResult->NextRow());
            }

            QueryResult responseLineResult = WorldDatabase.Query(
                "SELECT id, intent_id, enabled, weight, chance_pct, cooldown_ms, output_type, speaker_entry, text "
                "FROM mod_npcbot_banter_response_lines WHERE enabled = 1");

            if (responseLineResult)
            {
                do
                {
                    Field* fields = responseLineResult->Fetch();
                    ResponseLine response;
                    response.Id = fields[0].Get<uint32>();
                    response.IntentId = fields[1].Get<uint32>();
                    response.Enabled = fields[2].Get<uint8>() != 0;
                    response.Weight = fields[3].Get<uint32>();
                    response.ChancePct = fields[4].Get<uint8>();
                    response.CooldownMs = fields[5].Get<uint32>();
                    response.OutputType = fields[6].Get<int8>();
                    response.SpeakerEntry = fields[7].Get<uint32>();
                    response.Text = fields[8].Get<std::string>();

                    if (response.Weight == 0)
                        response.Weight = 1;

                    if (response.Enabled && response.IntentId != 0 && !response.Text.empty())
                        _responseLinesByIntent[response.IntentId].push_back(response);
                } while (responseLineResult->NextRow());
            }

            QueryResult proximityResult = WorldDatabase.Query(
                "SELECT id, enabled, weight, chance_pct, cooldown_ms, output_type, speaker_entry, target_type, target_entry, "
                "trigger_range, speaker_range, map_id, zone_id, area_id, player_class_mask, player_race_mask, "
                "min_player_level, max_player_level, min_group_size, max_group_size, require_player_combat, require_player_dead, "
                "require_los, once_per_target, text "
                "FROM mod_npcbot_banter_proximity_lines WHERE enabled = 1");

            if (proximityResult)
            {
                do
                {
                    Field* fields = proximityResult->Fetch();
                    ProximityLine line;
                    line.Id = fields[0].Get<uint32>();
                    line.Enabled = fields[1].Get<uint8>() != 0;
                    line.Weight = fields[2].Get<uint32>();
                    line.ChancePct = fields[3].Get<uint8>();
                    line.CooldownMs = fields[4].Get<uint32>();
                    line.OutputType = fields[5].Get<uint8>();
                    line.SpeakerEntry = fields[6].Get<uint32>();
                    line.TargetType = fields[7].Get<uint8>();
                    line.TargetEntry = fields[8].Get<uint32>();
                    line.TriggerRange = fields[9].Get<float>();
                    line.SpeakerRange = fields[10].Get<float>();
                    line.MapId = fields[11].Get<int32>();
                    line.ZoneId = fields[12].Get<int32>();
                    line.AreaId = fields[13].Get<int32>();
                    line.PlayerClassMask = fields[14].Get<uint32>();
                    line.PlayerRaceMask = fields[15].Get<uint32>();
                    line.MinPlayerLevel = fields[16].Get<uint8>();
                    line.MaxPlayerLevel = fields[17].Get<uint8>();
                    line.MinGroupSize = fields[18].Get<uint8>();
                    line.MaxGroupSize = fields[19].Get<uint8>();
                    line.RequirePlayerCombat = fields[20].Get<int8>();
                    line.RequirePlayerDead = fields[21].Get<int8>();
                    line.RequireLos = fields[22].Get<uint8>() != 0;
                    line.OncePerTarget = fields[23].Get<uint8>() != 0;
                    line.Text = fields[24].Get<std::string>();

                    if (line.Weight == 0)
                        line.Weight = 1;

                    if (line.TargetType > PROXIMITY_TARGET_GAMEOBJECT)
                        line.TargetType = PROXIMITY_TARGET_CREATURE;

                    if (line.TriggerRange <= 0.0f)
                        line.TriggerRange = 20.0f;

                    if (line.SpeakerRange <= 0.0f)
                        line.SpeakerRange = _defaultSpeakerRange;

                    if (line.Enabled && line.TargetEntry != 0 && !line.Text.empty())
                        _proximityLines.push_back(line);
                } while (proximityResult->NextRow());
            }

            QueryResult emoteResult = WorldDatabase.Query(
                "SELECT id, enabled, weight, chance_pct, cooldown_ms, output_type, speaker_entry, text_emote, emote_id, "
                "reply_emote, mirror_emote, require_targeted, trigger_range, speaker_range, map_id, zone_id, area_id, "
                "player_class_mask, player_race_mask, min_player_level, max_player_level, min_group_size, max_group_size, "
                "require_player_combat, require_player_dead, require_los, text "
                "FROM mod_npcbot_banter_emote_responses WHERE enabled = 1");

            if (emoteResult)
            {
                do
                {
                    Field* fields = emoteResult->Fetch();
                    EmoteResponseLine line;
                    line.Id = fields[0].Get<uint32>();
                    line.Enabled = fields[1].Get<uint8>() != 0;
                    line.Weight = fields[2].Get<uint32>();
                    line.ChancePct = fields[3].Get<uint8>();
                    line.CooldownMs = fields[4].Get<uint32>();
                    line.OutputType = fields[5].Get<uint8>();
                    line.SpeakerEntry = fields[6].Get<uint32>();
                    line.TextEmote = fields[7].Get<uint32>();
                    line.EmoteId = fields[8].Get<uint32>();
                    line.ReplyEmote = fields[9].Get<uint32>();
                    line.MirrorEmote = fields[10].Get<uint8>() != 0;
                    line.RequireTargeted = fields[11].Get<uint8>() != 0;
                    line.TriggerRange = fields[12].Get<float>();
                    line.SpeakerRange = fields[13].Get<float>();
                    line.MapId = fields[14].Get<int32>();
                    line.ZoneId = fields[15].Get<int32>();
                    line.AreaId = fields[16].Get<int32>();
                    line.PlayerClassMask = fields[17].Get<uint32>();
                    line.PlayerRaceMask = fields[18].Get<uint32>();
                    line.MinPlayerLevel = fields[19].Get<uint8>();
                    line.MaxPlayerLevel = fields[20].Get<uint8>();
                    line.MinGroupSize = fields[21].Get<uint8>();
                    line.MaxGroupSize = fields[22].Get<uint8>();
                    line.RequirePlayerCombat = fields[23].Get<int8>();
                    line.RequirePlayerDead = fields[24].Get<int8>();
                    line.RequireLos = fields[25].Get<uint8>() != 0;
                    line.Text = fields[26].Get<std::string>();

                    if (line.Weight == 0)
                        line.Weight = 1;

                    if (line.TriggerRange <= 0.0f)
                        line.TriggerRange = 20.0f;

                    if (line.SpeakerRange <= 0.0f)
                        line.SpeakerRange = _defaultSpeakerRange;

                    if (line.Enabled && (line.TextEmote != 0 || line.EmoteId != 0 || line.MirrorEmote || line.ReplyEmote != 0 || !line.Text.empty()))
                        _emoteResponses.push_back(line);
                } while (emoteResult->NextRow());
            }

            QueryResult sequenceResult = WorldDatabase.Query(
                "SELECT id, enabled, trigger_type, trigger_id, weight, chance_pct, cooldown_ms, per_player_cooldown_ms, "
                "output_type, speaker_entry, trigger_range, speaker_range, map_id, zone_id, area_id, player_class_mask, player_race_mask, "
                "min_player_level, max_player_level, min_group_size, max_group_size, require_player_combat, require_player_dead, require_targeted, require_los "
                "FROM mod_npcbot_banter_sequences WHERE enabled = 1");

            if (sequenceResult)
            {
                do
                {
                    Field* fields = sequenceResult->Fetch();
                    BanterSequence sequence;
                    sequence.Id = fields[0].Get<uint32>();
                    sequence.Enabled = fields[1].Get<uint8>() != 0;
                    sequence.TriggerType = fields[2].Get<uint8>();
                    sequence.TriggerId = fields[3].Get<uint32>();
                    sequence.Weight = fields[4].Get<uint32>();
                    sequence.ChancePct = fields[5].Get<uint8>();
                    sequence.CooldownMs = fields[6].Get<uint32>();
                    sequence.PerPlayerCooldownMs = fields[7].Get<uint32>();
                    sequence.OutputType = fields[8].Get<uint8>();
                    sequence.SpeakerEntry = fields[9].Get<uint32>();
                    sequence.TriggerRange = fields[10].Get<float>();
                    sequence.SpeakerRange = fields[11].Get<float>();
                    sequence.MapId = fields[12].Get<int32>();
                    sequence.ZoneId = fields[13].Get<int32>();
                    sequence.AreaId = fields[14].Get<int32>();
                    sequence.PlayerClassMask = fields[15].Get<uint32>();
                    sequence.PlayerRaceMask = fields[16].Get<uint32>();
                    sequence.MinPlayerLevel = fields[17].Get<uint8>();
                    sequence.MaxPlayerLevel = fields[18].Get<uint8>();
                    sequence.MinGroupSize = fields[19].Get<uint8>();
                    sequence.MaxGroupSize = fields[20].Get<uint8>();
                    sequence.RequirePlayerCombat = fields[21].Get<int8>();
                    sequence.RequirePlayerDead = fields[22].Get<int8>();
                    sequence.RequireTargeted = fields[23].Get<uint8>() != 0;
                    sequence.RequireLos = fields[24].Get<uint8>() != 0;

                    if (sequence.TriggerType > SEQUENCE_TRIGGER_EMOTE_ID)
                        sequence.TriggerType = SEQUENCE_TRIGGER_EVENT;

                    if (sequence.Weight == 0)
                        sequence.Weight = 1;

                    if (sequence.TriggerRange <= 0.0f)
                        sequence.TriggerRange = 20.0f;

                    if (sequence.SpeakerRange <= 0.0f)
                        sequence.SpeakerRange = _defaultSpeakerRange;

                    if (sequence.Enabled && sequence.Id != 0)
                        _sequencesByTrigger[std::make_pair(sequence.TriggerType, sequence.TriggerId)].push_back(sequence);
                } while (sequenceResult->NextRow());
            }

            QueryResult sequenceStepResult = WorldDatabase.Query(
                "SELECT id, sequence_id, enabled, step_index, delay_ms, output_type, speaker_entry, emote_id, text "
                "FROM mod_npcbot_banter_sequence_steps WHERE enabled = 1 ORDER BY sequence_id, step_index, id");

            if (sequenceStepResult)
            {
                do
                {
                    Field* fields = sequenceStepResult->Fetch();
                    BanterSequenceStep step;
                    step.Id = fields[0].Get<uint32>();
                    step.SequenceId = fields[1].Get<uint32>();
                    step.Enabled = fields[2].Get<uint8>() != 0;
                    step.StepIndex = fields[3].Get<uint16>();
                    step.DelayMs = fields[4].Get<uint32>();
                    step.OutputType = fields[5].Get<int8>();
                    step.SpeakerEntry = fields[6].Get<uint32>();
                    step.EmoteId = fields[7].Get<uint32>();
                    step.Text = fields[8].Get<std::string>();

                    if (step.Enabled && step.SequenceId != 0 && (!step.Text.empty() || step.EmoteId != 0))
                        _sequenceStepsBySequence[step.SequenceId].push_back(step);
                } while (sequenceStepResult->NextRow());
            }

            for (auto& pair : _sequenceStepsBySequence)
            {
                std::sort(pair.second.begin(), pair.second.end(), [](BanterSequenceStep const& left, BanterSequenceStep const& right)
                    {
                        if (left.StepIndex != right.StepIndex)
                            return left.StepIndex < right.StepIndex;
                        return left.Id < right.Id;
                    });
            }

            _lastReloadMs = NowMs();

            if (_debug)
            {
                uint32 lineCount = 0;
                for (auto const& pair : _linesByEvent)
                    lineCount += uint32(pair.second.size());

                uint32 triggerCount = 0;
                for (auto const& pair : _responseTriggersByIntent)
                    triggerCount += uint32(pair.second.size());

                uint32 responseLineCount = 0;
                for (auto const& pair : _responseLinesByIntent)
                    responseLineCount += uint32(pair.second.size());

                uint32 proximityLineCount = uint32(_proximityLines.size());
                uint32 emoteLineCount = uint32(_emoteResponses.size());
                uint32 sequenceCount = 0;
                for (auto const& pair : _sequencesByTrigger)
                    sequenceCount += uint32(pair.second.size());

                uint32 sequenceStepCount = 0;
                for (auto const& pair : _sequenceStepsBySequence)
                    sequenceStepCount += uint32(pair.second.size());

#ifdef TC_LOG_INFO
                TC_LOG_INFO("module", "NpcBotBanter: loaded %u event configs, %u speaker entries, %u names, %u lines, %u response intents, %u response triggers, %u response lines, %u proximity lines, %u emote responses, %u sequences, %u sequence steps", uint32(_events.size()), uint32(_speakerEntries.size()), uint32(_namePool.size()), lineCount, uint32(_responseIntents.size()), triggerCount, responseLineCount, proximityLineCount, emoteLineCount, sequenceCount, sequenceStepCount);
#endif
            }
        }

        void OnPlayerLogin(Player* player)
        {
            EnsureLoaded();
            TryBanter(player, BANTER_EVENT_LOGIN, nullptr);
        }

        void OnPlayerLogout(Player* player)
        {
            EnsureLoaded();
            TryBanter(player, BANTER_EVENT_LOGOUT, nullptr);
            _activeSequenceUntilByPlayer.erase(PlayerKey(player));
            _playerStates.erase(PlayerKey(player));
        }

        void OnLevelChanged(Player* player)
        {
            EnsureLoaded();
            TryBanter(player, BANTER_EVENT_LEVEL_UP, nullptr);
        }

        void OnCreatureKill(Player* player, Creature* killed)
        {
            EnsureLoaded();
            TryBanter(player, BANTER_EVENT_CREATURE_KILL, killed);
        }

        void OnPlayerChat(Player* player, uint32 type, uint32 /*language*/, std::string const& message)
        {
            EnsureLoaded();
            TryResponse(player, type, message);
        }

        void OnPlayerTextEmote(Player* player, uint32 textEmote, uint32 emoteNum, ObjectGuid targetGuid)
        {
            EnsureLoaded();
            TryEmoteResponse(player, textEmote, emoteNum, targetGuid);
        }

        void OnWorldUpdate(uint32 diff)
        {
            EnsureLoaded();

            if (!_enabled)
                return;

            uint64 now = NowMs();
            PurgeExpiredActiveSequences(now);
            DispatchQueuedResponses(now);

            _worldAccumulator += diff;
            if (_worldAccumulator < _worldTickMs)
                return;

            _worldAccumulator = 0;

            if (_reloadIntervalMs > 0 && now >= _lastReloadMs + _reloadIntervalMs)
                LoadFromDB();

            std::vector<Player*> players;
            players.reserve(64);

            {
                std::shared_lock lock(*HashMapHolder<Player>::GetLock());
                for (auto const& itr : ObjectAccessor::GetPlayers())
                {
                    Player* player = itr.second;
                    if (!player || !player->IsInWorld() || player->IsBeingTeleported())
                        continue;

                    players.push_back(player);
                }
            }

            for (Player* player : players)
            {
                if (!player || !player->IsInWorld() || player->IsBeingTeleported())
                    continue;

                UpdatePlayerState(player);
            }

            TryProximityBanterForPlayers(players, now);
        }

    private:
        BanterMgr() = default;

        uint64 PlayerKey(Player const* player) const
        {
            return player ? player->GetGUID().GetCounter() : 0;
        }

        uint64 SpeakerKey(Creature const* speaker) const
        {
            return speaker ? speaker->GetGUID().GetCounter() : 0;
        }

        uint8 GroupSize(Player const* player) const
        {
            if (!player || !player->GetGroup())
                return 1;

            return uint8(std::min<uint32>(player->GetGroup()->GetMembersCount(), 255));
        }

        bool EventCooldownReady(Player* player, EventConfig const& eventConfig, uint64 now)
        {
            uint64 lastGlobal = _lastEventMs[eventConfig.EventId];
            if (eventConfig.GlobalCooldownMs > 0 && lastGlobal > 0 && now < lastGlobal + eventConfig.GlobalCooldownMs)
                return false;

            if (eventConfig.PerPlayerCooldownMs > 0)
            {
                uint64 key = PlayerKey(player);
                auto eventKey = std::make_pair(key, uint32(eventConfig.EventId));
                uint64 lastPlayer = _lastPlayerEventMs[eventKey];
                if (lastPlayer > 0 && now < lastPlayer + eventConfig.PerPlayerCooldownMs)
                    return false;
            }

            return true;
        }

        void StampEventCooldown(Player* player, EventConfig const& eventConfig, uint64 now)
        {
            _lastEventMs[eventConfig.EventId] = now;

            if (eventConfig.PerPlayerCooldownMs > 0)
            {
                uint64 key = PlayerKey(player);
                auto eventKey = std::make_pair(key, uint32(eventConfig.EventId));
                _lastPlayerEventMs[eventKey] = now;
            }
        }

        bool LineCooldownReady(BanterLine const& line, uint64 now)
        {
            if (line.CooldownMs == 0)
                return true;

            uint64 last = _lastLineMs[line.Id];
            return last == 0 || now >= last + line.CooldownMs;
        }

        void StampLineCooldown(BanterLine const& line, uint64 now)
        {
            if (line.CooldownMs > 0)
                _lastLineMs[line.Id] = now;
        }

        bool MatchesPlayerFilters(Player* player, BanterLine const& line, Unit* target) const
        {
            if (!player)
                return false;

            if (line.MapId >= 0 && int32(player->GetMapId()) != line.MapId)
                return false;

            if (line.ZoneId >= 0 && int32(player->GetZoneId()) != line.ZoneId)
                return false;

            if (line.AreaId >= 0 && int32(player->GetAreaId()) != line.AreaId)
                return false;

            if (line.PlayerClassMask != 0 && !(line.PlayerClassMask & MaskForId(player->getClass())))
                return false;

            if (line.PlayerRaceMask != 0 && !(line.PlayerRaceMask & MaskForId(player->getRace())))
                return false;

            if (line.MinPlayerLevel != 0 && player->GetLevel() < line.MinPlayerLevel)
                return false;

            if (line.MaxPlayerLevel != 0 && player->GetLevel() > line.MaxPlayerLevel)
                return false;

            uint8 groupSize = GroupSize(player);
            if (line.MinGroupSize != 0 && groupSize < line.MinGroupSize)
                return false;

            if (line.MaxGroupSize != 0 && groupSize > line.MaxGroupSize)
                return false;

            uint8 healthPct = GetUnitHealthPct(player);
            if (healthPct < line.MinPlayerHealthPct || healthPct > line.MaxPlayerHealthPct)
                return false;

            if (line.RequirePlayerCombat != -1 && player->IsInCombat() != bool(line.RequirePlayerCombat))
                return false;

            if (line.RequirePlayerDead != -1 && player->IsAlive() == bool(line.RequirePlayerDead))
                return false;

            if (line.TargetEntry != 0)
            {
                if (!target || target->GetEntry() != line.TargetEntry)
                    return false;
            }

            return true;
        }

        bool MatchesSpeakerFilters(Player* player, Creature* speaker, BanterLine const& line) const
        {
            if (!player || !speaker || !speaker->IsInWorld())
                return false;

            if (_requireAliveSpeakers && !speaker->IsAlive())
                return false;

            if (_requireFriendlySpeakers && !speaker->IsFriendlyTo(player))
                return false;

            if (line.SpeakerClassMask != 0 && !(line.SpeakerClassMask & MaskForId(speaker->getClass())))
                return false;

            if (line.SpeakerRaceMask != 0 && !(line.SpeakerRaceMask & MaskForId(speaker->getRace())))
                return false;

            return true;
        }

        std::vector<uint32> SpeakerEntriesForLine(BanterLine const& line) const
        {
            if (line.SpeakerEntry != 0)
                return { line.SpeakerEntry };

            return _speakerEntries;
        }

        Creature* SelectSpeaker(Player* player, BanterLine const& line, float range) const
        {
            std::vector<uint32> entries = SpeakerEntriesForLine(line);
            if (entries.empty())
                return nullptr;

            std::list<Creature*> creatures;
            for (uint32 entry : entries)
                player->GetCreatureListWithEntryInGrid(creatures, entry, range);

            std::vector<Creature*> candidates;
            candidates.reserve(creatures.size());

            for (Creature* creature : creatures)
            {
                if (MatchesSpeakerFilters(player, creature, line))
                    candidates.push_back(creature);
            }

            if (candidates.empty())
                return nullptr;

            return candidates[RandomUInt(0, uint32(candidates.size() - 1))];
        }

        SpeakerTemplate const* GetSpeakerTemplate(Creature const* speaker) const
        {
            if (!speaker)
                return nullptr;

            auto itr = _speakerInfoByEntry.find(speaker->GetEntry());
            if (itr == _speakerInfoByEntry.end())
                return nullptr;

            return &itr->second;
        }

        NamePoolEntry const* SelectNamePoolEntryForCreature(Creature const* speaker) const
        {
            if (!speaker || _namePool.empty())
                return nullptr;

            uint32 totalWeight = 0;
            for (NamePoolEntry const& entry : _namePool)
                totalWeight += entry.Weight;

            if (totalWeight == 0)
                return nullptr;

            uint32 seed = uint32(speaker->GetGUID().GetCounter() ^ (speaker->GetEntry() * 2654435761u));
            uint32 roll = (seed % totalWeight) + 1;
            uint32 running = 0;

            for (NamePoolEntry const& entry : _namePool)
            {
                running += entry.Weight;
                if (roll <= running)
                    return &entry;
            }

            return &_namePool.front();
        }

        SpeakerIdentity GetSpeakerIdentity(Creature const* speaker)
        {
            SpeakerIdentity identity;

            if (!speaker)
            {
                identity.Name = "Companion";
                return identity;
            }

            uint64 creatureKey = speaker->GetGUID().GetCounter();
            auto cached = _identityByCreatureGuid.find(creatureKey);
            if (cached != _identityByCreatureGuid.end())
                return cached->second;

            SpeakerTemplate const* speakerTemplate = GetSpeakerTemplate(speaker);

            if (speakerTemplate && !speakerTemplate->NameOverride.empty())
            {
                identity.Name = speakerTemplate->NameOverride;
                identity.ClassId = speakerTemplate->FallbackClass;
                identity.RaceId = speakerTemplate->FallbackRace;
            }
            else if (speakerTemplate && speakerTemplate->UseNamePool)
            {
                if (NamePoolEntry const* nameEntry = SelectNamePoolEntryForCreature(speaker))
                {
                    identity.Name = nameEntry->Name;
                    identity.ClassId = nameEntry->ClassId;
                    identity.RaceId = nameEntry->RaceId;
                }
            }

            if (identity.Name.empty())
                identity.Name = speaker->GetName();

            if (identity.Name.empty())
                identity.Name = "Companion";

            if (identity.ClassId == 0)
            {
                if (speakerTemplate && speakerTemplate->FallbackClass != 0)
                    identity.ClassId = speakerTemplate->FallbackClass;
                else
                    identity.ClassId = speaker->getClass();
            }

            if (identity.RaceId == 0)
            {
                if (speakerTemplate && speakerTemplate->FallbackRace != 0)
                    identity.RaceId = speakerTemplate->FallbackRace;
                else
                    identity.RaceId = speaker->getRace();
            }

            _identityByCreatureGuid[creatureKey] = identity;
            return identity;
        }

        std::string PlainNameForSpeaker(Creature* speaker)
        {
            SpeakerIdentity identity = GetSpeakerIdentity(speaker);
            return identity.Name.empty() ? "Companion" : identity.Name;
        }

        std::string ColoredNameForSpeaker(Creature* speaker)
        {
            SpeakerIdentity identity = GetSpeakerIdentity(speaker);
            std::string name = identity.Name.empty() ? "Companion" : identity.Name;

            std::ostringstream stream;
            stream << "|cff" << ClassColor(identity.ClassId) << "[" << name << "]|r";
            return stream.str();
        }

        std::string PlayerLinkForSpeaker(Creature* speaker)
        {
            // Kept as a token helper for existing DB rows using {speakerlink}.
            // Do not use |Hplayer links for bot output. On 3.3.5 they can be stripped
            // when no real Player object owns the name, producing the cursed "says: text" bug.
            return ColoredNameForSpeaker(speaker);
        }

        std::string FormatText(std::string text, Player* player, Creature* speaker, Unit* target)
        {
            SpeakerIdentity speakerIdentity = GetSpeakerIdentity(speaker);
            std::string playerName = player ? player->GetName() : "player";
            std::string speakerName = !speakerIdentity.Name.empty() ? speakerIdentity.Name : "companion";
            std::string targetName = target ? target->GetName() : "that";

            ReplaceAll(text, "{player}", playerName);
            ReplaceAll(text, "{speaker}", speakerName);
            ReplaceAll(text, "{speakerlink}", PlayerLinkForSpeaker(speaker));
            ReplaceAll(text, "{target}", targetName);
            ReplaceAll(text, "{level}", player ? std::to_string(player->GetLevel()) : "0");
            ReplaceAll(text, "{map}", player ? std::to_string(player->GetMapId()) : "0");
            ReplaceAll(text, "{zone}", player ? std::to_string(player->GetZoneId()) : "0");
            ReplaceAll(text, "{area}", player ? std::to_string(player->GetAreaId()) : "0");
            ReplaceAll(text, "{class}", player ? ClassName(player->getClass()) : "adventurer");
            ReplaceAll(text, "{hp}", player ? std::to_string(GetUnitHealthPct(player)) : "0");
            ReplaceAll(text, "{mana}", player ? std::to_string(GetUnitPowerPct(player)) : "0");

            return text;
        }

        float RangeForOutput(uint8 outputType) const
        {
            switch (outputType)
            {
            case BANTER_OUTPUT_YELL:
            case BANTER_OUTPUT_NATIVE_NPC_YELL:
                return _yellPacketRange;
            case BANTER_OUTPUT_SAY:
            case BANTER_OUTPUT_NATIVE_NPC_SAY:
            default:
                return _sayPacketRange;
            }
        }

        void AddRecipient(std::vector<Player*>& recipients, std::unordered_set<uint64>& seen, Player* recipient) const
        {
            if (!recipient || !recipient->IsInWorld() || !recipient->GetSession())
                return;

            uint64 key = recipient->GetGUID().GetCounter();
            if (seen.insert(key).second)
                recipients.push_back(recipient);
        }

        std::vector<Player*> GetNearbyRecipients(Creature* speaker, Player* player, float range) const
        {
            std::vector<Player*> recipients;
            std::unordered_set<uint64> seen;

            if (!speaker || !speaker->IsInWorld())
            {
                AddRecipient(recipients, seen, player);
                return recipients;
            }

            {
                std::shared_lock lock(*HashMapHolder<Player>::GetLock());
                for (auto const& itr : ObjectAccessor::GetPlayers())
                {
                    Player* candidate = itr.second;
                    if (!candidate || !candidate->IsInWorld() || !candidate->GetSession())
                        continue;

                    if (candidate->GetMap() != speaker->GetMap())
                        continue;

                    if (!speaker->IsWithinDistInMap(candidate, range))
                        continue;

                    AddRecipient(recipients, seen, candidate);
                }
            }

            AddRecipient(recipients, seen, player);
            return recipients;
        }

        std::vector<Player*> GetGroupRecipients(Player* player, bool raidOnly) const
        {
            std::vector<Player*> recipients;
            std::unordered_set<uint64> seen;

            if (!player)
                return recipients;

            Group* group = player->GetGroup();
            if (!group)
            {
                if (_sendToSelfInParty)
                    AddRecipient(recipients, seen, player);
                return recipients;
            }

            if (raidOnly && !group->isRaidGroup())
            {
                if (_sendToSelfInParty)
                    AddRecipient(recipients, seen, player);
                return recipients;
            }

            for (GroupReference* itr = group->GetFirstMember(); itr != nullptr; itr = itr->next())
            {
                Player* member = itr->GetSource();
                AddRecipient(recipients, seen, member);
            }

            if (_sendToSelfInParty)
                AddRecipient(recipients, seen, player);

            return recipients;
        }

        std::vector<Player*> GetGuildRecipients(Player* player) const
        {
            std::vector<Player*> recipients;
            std::unordered_set<uint64> seen;

            if (!player || player->GetGuildId() == 0)
            {
                AddRecipient(recipients, seen, player);
                return recipients;
            }

            uint32 guildId = player->GetGuildId();

            std::shared_lock lock(*HashMapHolder<Player>::GetLock());
            for (auto const& itr : ObjectAccessor::GetPlayers())
            {
                Player* candidate = itr.second;
                if (!candidate || !candidate->IsInWorld() || !candidate->GetSession())
                    continue;

                if (candidate->GetGuildId() != guildId)
                    continue;

                AddRecipient(recipients, seen, candidate);
            }

            AddRecipient(recipients, seen, player);
            return recipients;
        }

        std::vector<Player*> RecipientsForOutput(Creature* speaker, Player* player, uint8 outputType) const
        {
            switch (outputType)
            {
            case BANTER_OUTPUT_WHISPER_PLAYER:
                return player ? std::vector<Player*>{ player } : std::vector<Player*>{};
            case BANTER_OUTPUT_PARTY:
                return GetGroupRecipients(player, false);
            case BANTER_OUTPUT_RAID:
                return GetGroupRecipients(player, true);
            case BANTER_OUTPUT_GUILD:
                return GetGuildRecipients(player);
            case BANTER_OUTPUT_YELL:
                return GetNearbyRecipients(speaker, player, _yellPacketRange);
            case BANTER_OUTPUT_SAY:
            default:
                return GetNearbyRecipients(speaker, player, _sayPacketRange);
            }
        }

        std::string ChannelPrefix(uint8 outputType) const
        {
            switch (outputType)
            {
            case BANTER_OUTPUT_PARTY:          return "|cffaaaaff[Party]|r ";
            case BANTER_OUTPUT_RAID:           return "|cffff7f00[Raid]|r ";
            case BANTER_OUTPUT_GUILD:          return "|cff40ff40[Guild]|r ";
            case BANTER_OUTPUT_WORLD:          return "|cffffc0c0[World]|r ";
            case BANTER_OUTPUT_WHISPER_PLAYER: return "|cffff80ff[Whisper]|r ";
            case BANTER_OUTPUT_YELL:           return "|cffff6060[Yell]|r ";
            case BANTER_OUTPUT_SAY:
            default:                           return "";
            }
        }

        std::string TextColorForOutput(uint8 outputType) const
        {
            switch (outputType)
            {
            case BANTER_OUTPUT_PARTY:          return "aaaaff";
            case BANTER_OUTPUT_RAID:           return "ff7f00";
            case BANTER_OUTPUT_GUILD:          return "40ff40";
            case BANTER_OUTPUT_WORLD:          return "ffc0c0";
            case BANTER_OUTPUT_WHISPER_PLAYER: return "ff80ff";
            case BANTER_OUTPUT_YELL:           return "ff6060";
            case BANTER_OUTPUT_SAY:
            default:                           return "ffffff";
            }
        }

        std::string BotSayLine(Creature* speaker, uint8 outputType, std::string const& text)
        {
            std::string name = ColoredNameForSpeaker(speaker);
            std::string color = TextColorForOutput(outputType);

            std::ostringstream stream;
            stream << ChannelPrefix(outputType) << name;

            switch (outputType)
            {
            case BANTER_OUTPUT_YELL:
                stream << " yells: ";
                break;
            case BANTER_OUTPUT_WHISPER_PLAYER:
                stream << " whispers: ";
                break;
            default:
                stream << ": ";
                break;
            }

            stream << "|cff" << color << text << "|r";
            return stream.str();
        }

        void SendBotSay(Player* recipient, std::string const& text) const
        {
            if (!recipient || !recipient->GetSession() || text.empty())
                return;

            ChatHandler handler(recipient->GetSession());
            handler.SendSysMessage(text.c_str());
        }

        std::string NativeColoredText(uint8 outputType, std::string const& text) const
        {
            if (!_nativeChatColorText || text.empty())
                return text;

            // Native mode still uses real creature Say/Yell/Whisper, but the message body
            // keeps the same cff color family as BotSay. The NPC name remains the normal
            // monster-chat name supplied by the client/core.
            uint8 colorOutput = outputType;
            switch (outputType)
            {
            case BANTER_OUTPUT_NATIVE_NPC_YELL:
                colorOutput = BANTER_OUTPUT_YELL;
                break;
            case BANTER_OUTPUT_NATIVE_NPC_WHISPER:
                colorOutput = BANTER_OUTPUT_WHISPER_PLAYER;
                break;
            case BANTER_OUTPUT_NATIVE_NPC_SAY:
                colorOutput = BANTER_OUTPUT_SAY;
                break;
            default:
                break;
            }

            std::ostringstream stream;
            stream << "|cff" << TextColorForOutput(colorOutput) << text << "|r";
            return stream.str();
        }

        void NativeSpeak(Creature* speaker, Player* player, uint8 outputType, std::string const& text) const
        {
            if (!speaker || !player || text.empty())
                return;

            // Do not color native text emotes. TextEmote strings are already rendered as an
            // emote sentence, and some clients/addons can show raw escape codes there.
            std::string coloredText = outputType == BANTER_OUTPUT_TEXT_EMOTE ? text : NativeColoredText(outputType, text);

            switch (outputType)
            {
            case BANTER_OUTPUT_YELL:
            case BANTER_OUTPUT_NATIVE_NPC_YELL:
                speaker->Yell(coloredText, LANG_UNIVERSAL, player);
                break;
            case BANTER_OUTPUT_WHISPER_PLAYER:
            case BANTER_OUTPUT_NATIVE_NPC_WHISPER:
                speaker->Whisper(coloredText, LANG_UNIVERSAL, player);
                break;
            case BANTER_OUTPUT_TEXT_EMOTE:
                speaker->TextEmote(text, player);
                break;
            case BANTER_OUTPUT_SAY:
            case BANTER_OUTPUT_NATIVE_NPC_SAY:
            default:
                speaker->Say(coloredText, LANG_UNIVERSAL, player);
                break;
            }
        }

        bool ForceNativeOutput(uint8 outputType) const
        {
            return outputType == BANTER_OUTPUT_NATIVE_NPC_SAY ||
                outputType == BANTER_OUTPUT_NATIVE_NPC_YELL ||
                outputType == BANTER_OUTPUT_NATIVE_NPC_WHISPER;
        }

        void Speak(Creature* speaker, Player* player, BanterLine const& line, Unit* target)
        {
            SpeakText(speaker, player, line.OutputType, line.Text, target);
        }

        void SpeakText(Creature* speaker, Player* player, uint8 outputType, std::string const& rawText, Unit* target)
        {
            if (!speaker || !player)
                return;

            std::string text = FormatText(rawText, player, speaker, target);
            if (text.empty())
                return;

            if (outputType == BANTER_OUTPUT_TEXT_EMOTE || ForceNativeOutput(outputType) || _chatPacketMode == CHAT_PACKET_MODE_NATIVE_NPC)
            {
                NativeSpeak(speaker, player, outputType, text);
                return;
            }

            // BotSay path: no fake player packets, no creature GUID pretending to be a player,
            // no |Hplayer links. Just a colored system message that mimics party/guild/etc.
            std::string formatted = BotSayLine(speaker, outputType, text);
            std::vector<Player*> recipients = outputType == BANTER_OUTPUT_WORLD ? GetNearbyRecipients(speaker, player, _yellPacketRange) : RecipientsForOutput(speaker, player, outputType);

            for (Player* recipient : recipients)
                SendBotSay(recipient, formatted);
        }

        bool ChatTypeAllowed(uint32 type) const
        {
            switch (type)
            {
            case CHAT_MSG_SAY:     return _respondToSay;
            case CHAT_MSG_YELL:    return _respondToYell;
            case CHAT_MSG_WHISPER: return _respondToWhisper;
            case CHAT_MSG_PARTY:   return _respondToParty;
            case CHAT_MSG_RAID:    return _respondToRaid;
            case CHAT_MSG_GUILD:   return _respondToGuild;
            case CHAT_MSG_CHANNEL: return _respondToChannel;
            default:               return false;
            }
        }

        uint8 DefaultOutputForIncomingChat(uint32 type) const
        {
            switch (type)
            {
            case CHAT_MSG_SAY:     return BANTER_OUTPUT_SAY;
            case CHAT_MSG_YELL:    return BANTER_OUTPUT_YELL;
            case CHAT_MSG_WHISPER: return BANTER_OUTPUT_WHISPER_PLAYER;
            case CHAT_MSG_RAID:    return BANTER_OUTPUT_RAID;
            case CHAT_MSG_GUILD:   return BANTER_OUTPUT_GUILD;
            case CHAT_MSG_CHANNEL: return BANTER_OUTPUT_WORLD;
            case CHAT_MSG_PARTY:
            default:               return BANTER_OUTPUT_PARTY;
            }
        }

        bool ShouldIgnoreIncomingMessage(Player* player, std::string const& message) const
        {
            if (!player || message.empty())
                return true;

            if (_responseIgnoreGMChat && player->GetSession() && player->GetSession()->GetSecurity() > SEC_PLAYER)
                return true;

            if (message.size() < _responseMinMessageLength || message.size() > _responseMaxMessageLength)
                return true;

            if (_responseIgnoreCommands)
            {
                char first = message[0];
                if (first == '.' || first == '/' || first == '!' || first == '#')
                    return true;
            }

            return false;
        }

        bool MatchesResponseIntentFilters(Player* player, ResponseIntent const& intent, uint32 chatType) const
        {
            if (!player)
                return false;

            if (intent.RequiredChatType >= 0 && int32(chatType) != intent.RequiredChatType)
                return false;

            if (intent.MapId >= 0 && int32(player->GetMapId()) != intent.MapId)
                return false;

            if (intent.ZoneId >= 0 && int32(player->GetZoneId()) != intent.ZoneId)
                return false;

            if (intent.AreaId >= 0 && int32(player->GetAreaId()) != intent.AreaId)
                return false;

            if (intent.PlayerClassMask != 0 && !(intent.PlayerClassMask & MaskForId(player->getClass())))
                return false;

            if (intent.PlayerRaceMask != 0 && !(intent.PlayerRaceMask & MaskForId(player->getRace())))
                return false;

            if (intent.MinPlayerLevel != 0 && player->GetLevel() < intent.MinPlayerLevel)
                return false;

            if (intent.MaxPlayerLevel != 0 && player->GetLevel() > intent.MaxPlayerLevel)
                return false;

            uint8 groupSize = GroupSize(player);
            if (intent.MinGroupSize != 0 && groupSize < intent.MinGroupSize)
                return false;

            if (intent.MaxGroupSize != 0 && groupSize > intent.MaxGroupSize)
                return false;

            if (intent.RequirePlayerCombat != -1 && player->IsInCombat() != bool(intent.RequirePlayerCombat))
                return false;

            if (intent.RequirePlayerDead != -1 && player->IsAlive() == bool(intent.RequirePlayerDead))
                return false;

            return true;
        }

        bool ResponseIntentCooldownReady(Player* player, ResponseIntent const& intent, uint64 now) const
        {
            auto globalItr = _lastResponseIntentMs.find(intent.Id);
            if (intent.CooldownMs > 0 && globalItr != _lastResponseIntentMs.end() && now < globalItr->second + intent.CooldownMs)
                return false;

            if (intent.PerPlayerCooldownMs > 0)
            {
                auto key = std::make_pair(PlayerKey(player), intent.Id);
                auto playerItr = _lastPlayerResponseIntentMs.find(key);
                if (playerItr != _lastPlayerResponseIntentMs.end() && now < playerItr->second + intent.PerPlayerCooldownMs)
                    return false;
            }

            return true;
        }

        void StampResponseIntentCooldown(Player* player, ResponseIntent const& intent, uint64 now)
        {
            if (intent.CooldownMs > 0)
                _lastResponseIntentMs[intent.Id] = now;

            if (intent.PerPlayerCooldownMs > 0)
                _lastPlayerResponseIntentMs[std::make_pair(PlayerKey(player), intent.Id)] = now;
        }

        bool ResponseLineCooldownReady(ResponseLine const& line, uint64 now) const
        {
            if (line.CooldownMs == 0)
                return true;

            auto itr = _lastResponseLineMs.find(line.Id);
            return itr == _lastResponseLineMs.end() || now >= itr->second + line.CooldownMs;
        }

        void StampResponseLineCooldown(ResponseLine const& line, uint64 now)
        {
            if (line.CooldownMs > 0)
                _lastResponseLineMs[line.Id] = now;
        }

        bool TriggerMatches(ResponseTrigger const& trigger, std::string const& normalizedMessage, std::vector<std::string> const& messageWords) const
        {
            switch (trigger.MatchType)
            {
            case RESPONSE_MATCH_EXACT_MESSAGE:
                return normalizedMessage == trigger.NormalizedPattern;
            case RESPONSE_MATCH_STARTS_WITH:
                return StartsWithNormalized(normalizedMessage, trigger.NormalizedPattern);
            case RESPONSE_MATCH_ENDS_WITH:
                return EndsWithNormalized(normalizedMessage, trigger.NormalizedPattern);
            case RESPONSE_MATCH_ALL_WORDS:
                for (std::string const& term : trigger.Terms)
                    if (!WordSetContains(messageWords, term))
                        return false;
                return !trigger.Terms.empty();
            case RESPONSE_MATCH_ANY_WORD:
                for (std::string const& term : trigger.Terms)
                    if (WordSetContains(messageWords, term))
                        return true;
                return false;
            case RESPONSE_MATCH_CONTAINS_PHRASE:
            default:
                return ContainsNormalizedPhrase(normalizedMessage, trigger.NormalizedPattern);
            }
        }

        uint8 MatchQualityForTrigger(ResponseTrigger const& trigger) const
        {
            switch (trigger.MatchType)
            {
            case RESPONSE_MATCH_EXACT_MESSAGE:
                return 6;
            case RESPONSE_MATCH_STARTS_WITH:
            case RESPONSE_MATCH_ENDS_WITH:
                return 5;
            case RESPONSE_MATCH_ALL_WORDS:
                return 4;
            case RESPONSE_MATCH_CONTAINS_PHRASE:
                return 3;
            case RESPONSE_MATCH_ANY_WORD:
                return 1;
            default:
                return 0;
            }
        }

        void MatchedTriggerSize(ResponseTrigger const& trigger, std::vector<std::string> const& messageWords, uint32& matchedWords, uint32& matchedChars) const
        {
            matchedWords = uint32(trigger.Terms.size());
            matchedChars = uint32(trigger.NormalizedPattern.size());

            // ANY_WORD patterns often contain a whole synonym bag, e.g.
            // "hello hi hey yo sup greetings". If one term matches, do not
            // credit the trigger as though every synonym matched. That would
            // let broad dictionary rows punch far above their weight.
            if (trigger.MatchType != RESPONSE_MATCH_ANY_WORD)
                return;

            matchedWords = 0;
            matchedChars = 0;

            for (std::string const& term : trigger.Terms)
            {
                if (WordSetContains(messageWords, term))
                {
                    ++matchedWords;
                    matchedChars += uint32(term.size());
                }
            }
        }

        ResponseIntentScore ScoreIntent(ResponseIntent const& intent, std::string const& normalizedMessage, std::vector<std::string> const& messageWords) const
        {
            ResponseIntentScore result;

            auto itr = _responseTriggersByIntent.find(intent.Id);
            if (itr == _responseTriggersByIntent.end() || itr->second.empty())
                return result;

            bool hasPositiveTrigger = false;
            bool matchedPositiveTrigger = false;

            uint32 messageWordCount = uint32(messageWords.size());
            uint32 messageCharCount = uint32(normalizedMessage.size());

            for (ResponseTrigger const& trigger : itr->second)
            {
                if (!trigger.Enabled)
                    continue;

                bool matched = TriggerMatches(trigger, normalizedMessage, messageWords);

                if (trigger.Negative)
                {
                    if (matched)
                        return ResponseIntentScore();

                    continue;
                }

                hasPositiveTrigger = true;

                if (trigger.Required && !matched)
                    return ResponseIntentScore();

                if (!matched)
                    continue;

                matchedPositiveTrigger = true;

                uint8 quality = MatchQualityForTrigger(trigger);

                uint32 matchedWords = 0;
                uint32 matchedChars = 0;
                MatchedTriggerSize(trigger, messageWords, matchedWords, matchedChars);

                uint32 coveragePct = 0;
                if (messageCharCount > 0)
                    coveragePct = std::min<uint32>(100u, uint32((uint64(matchedChars) * 100u) / messageCharCount));

                uint32 wordDistance = 0;
                if (messageWordCount >= matchedWords)
                    wordDistance = messageWordCount - matchedWords;

                int32 adjustedScore = trigger.Score;

                // Match type is stronger evidence than hand-authored DB score.
                // Exacts should feel exact; broad partials should behave like hints.
                switch (trigger.MatchType)
                {
                case RESPONSE_MATCH_EXACT_MESSAGE:
                    adjustedScore += 500;
                    break;
                case RESPONSE_MATCH_STARTS_WITH:
                case RESPONSE_MATCH_ENDS_WITH:
                    adjustedScore += 160;
                    break;
                case RESPONSE_MATCH_ALL_WORDS:
                    adjustedScore += 120;
                    break;
                case RESPONSE_MATCH_CONTAINS_PHRASE:
                    adjustedScore += 80;
                    break;
                case RESPONSE_MATCH_ANY_WORD:
                    adjustedScore += 15;
                    break;
                default:
                    break;
                }

                // Reward specificity, but only for the words/chars that actually matched.
                adjustedScore += int32(matchedWords) * 10;
                adjustedScore += int32(matchedChars / 3);
                adjustedScore += int32(coveragePct / 3);

                // A single loose word inside a longer sentence is useful context,
                // not a commandment from Mount Sinai. This prevents rows like
                // contains("dawn") from stealing "Dawn, that was rude" or
                // "Dawn heal me" from the more meaningful intent.
                if (messageWordCount > 1 && matchedWords == 1 &&
                    (trigger.MatchType == RESPONSE_MATCH_CONTAINS_PHRASE || trigger.MatchType == RESPONSE_MATCH_ANY_WORD))
                {
                    adjustedScore -= 90;
                }

                if (adjustedScore < 1)
                    adjustedScore = 1;

                result.Score += adjustedScore;
                result.BestQuality = std::max<uint8>(result.BestQuality, quality);
                result.MatchedTriggerCount += 1;
                result.MatchedWords += matchedWords;
                result.MatchedChars += matchedChars;
                result.BestCoveragePct = std::max<uint32>(result.BestCoveragePct, coveragePct);
                result.BestWordDistance = std::min<uint32>(result.BestWordDistance, wordDistance);
            }

            if (!hasPositiveTrigger || !matchedPositiveTrigger)
                return ResponseIntentScore();

            if (result.BestWordDistance == 0xFFFFFFFFu)
                result.BestWordDistance = 0;

            return result;
        }

        ResponseLine const* SelectResponseLine(ResponseIntent const& intent, uint64 now) const
        {
            auto itr = _responseLinesByIntent.find(intent.Id);
            if (itr == _responseLinesByIntent.end() || itr->second.empty())
                return nullptr;

            std::vector<ResponseLine const*> candidates;
            uint32 totalWeight = 0;

            for (ResponseLine const& line : itr->second)
            {
                if (!line.Enabled)
                    continue;

                if (!ChanceRoll(line.ChancePct))
                    continue;

                if (!ResponseLineCooldownReady(line, now))
                    continue;

                candidates.push_back(&line);
                totalWeight += line.Weight;
            }

            if (candidates.empty() || totalWeight == 0)
                return nullptr;

            uint32 roll = RandomUInt(1, totalWeight);
            uint32 running = 0;

            for (ResponseLine const* line : candidates)
            {
                running += line->Weight;
                if (roll <= running)
                    return line;
            }

            return candidates.front();
        }

        Player* FindPlayerByKey(uint64 key) const
        {
            if (key == 0)
                return nullptr;

            std::shared_lock lock(*HashMapHolder<Player>::GetLock());
            for (auto const& itr : ObjectAccessor::GetPlayers())
            {
                Player* player = itr.second;
                if (player && player->GetGUID().GetCounter() == key)
                    return player;
            }

            return nullptr;
        }

        void QueueResponse(Player* player, ResponseIntent const& intent, ResponseLine const& line, uint8 outputType, uint64 now)
        {
            if (!player)
                return;

            if (_pendingResponses.size() >= _responseMaxQueued)
                return;

            uint32 delay = _responseMinDelayMs;
            if (_responseMaxDelayMs > _responseMinDelayMs)
                delay = RandomUInt(_responseMinDelayMs, _responseMaxDelayMs);

            PendingResponse response;
            response.SendAtMs = now + delay;
            response.PlayerKey = PlayerKey(player);
            response.IntentId = intent.Id;
            response.ResponseLineId = line.Id;
            response.OutputType = outputType;
            response.SpeakerEntry = line.SpeakerEntry;
            response.SpeakerRange = intent.SpeakerRange;
            response.Text = line.Text;

            _pendingResponses.push_back(response);
        }

        bool DispatchResponse(Player* player, PendingResponse const& response)
        {
            if (!player || !player->IsInWorld() || player->IsBeingTeleported())
                return false;

            Creature* speaker = nullptr;
            if (response.SpeakerKey != 0)
            {
                std::list<Creature*> creatures;
                if (response.SpeakerEntry != 0)
                    player->GetCreatureListWithEntryInGrid(creatures, response.SpeakerEntry, response.SpeakerRange);

                for (Creature* candidate : creatures)
                {
                    if (SpeakerKey(candidate) == response.SpeakerKey && MatchesSpeakerFilters(player, candidate, BanterLine()))
                    {
                        speaker = candidate;
                        break;
                    }
                }
            }

            if (!speaker)
            {
                BanterLine selector;
                selector.SpeakerEntry = response.SpeakerEntry;
                speaker = SelectSpeaker(player, selector, response.SpeakerRange);
            }

            if (!speaker)
                return false;

            if (response.EmoteId != 0)
                PlayBotEmote(speaker, response.EmoteId);

            if (!response.Text.empty())
                SpeakText(speaker, player, response.OutputType, response.Text, nullptr);

            return response.EmoteId != 0 || !response.Text.empty();
        }

        void DispatchQueuedResponses(uint64 now)
        {
            if (_pendingResponses.empty())
                return;

            std::deque<PendingResponse> remaining;

            for (PendingResponse const& response : _pendingResponses)
            {
                if (response.SendAtMs > now)
                {
                    remaining.push_back(response);
                    continue;
                }

                Player* player = FindPlayerByKey(response.PlayerKey);
                if (!DispatchResponse(player, response) && player && player->IsInWorld())
                {
                    // If no speaker is nearby at send time, keep it briefly. This prevents one grid hiccup from eating a good response.
                    PendingResponse retry = response;
                    retry.SendAtMs = now + 1000;
                    remaining.push_back(retry);
                }
            }

            _pendingResponses.swap(remaining);
        }

        void PurgeExpiredActiveSequences(uint64 now)
        {
            for (auto itr = _activeSequenceUntilByPlayer.begin(); itr != _activeSequenceUntilByPlayer.end();)
            {
                if (itr->second <= now)
                    itr = _activeSequenceUntilByPlayer.erase(itr);
                else
                    ++itr;
            }

            for (auto itr = _activeSequenceUntilBySpeaker.begin(); itr != _activeSequenceUntilBySpeaker.end();)
            {
                if (itr->second <= now)
                    itr = _activeSequenceUntilBySpeaker.erase(itr);
                else
                    ++itr;
            }
        }

        bool HasActiveSequenceForPlayer(Player const* player, uint64 now) const
        {
            uint64 key = PlayerKey(player);
            if (key == 0)
                return false;

            auto itr = _activeSequenceUntilByPlayer.find(key);
            return itr != _activeSequenceUntilByPlayer.end() && itr->second > now;
        }

        bool HasActiveSequenceForSpeaker(Creature const* speaker, uint64 now) const
        {
            uint64 key = SpeakerKey(speaker);
            if (key == 0)
                return false;

            auto itr = _activeSequenceUntilBySpeaker.find(key);
            return itr != _activeSequenceUntilBySpeaker.end() && itr->second > now;
        }

        uint32 SequenceDurationMs(std::vector<BanterSequenceStep> const& steps) const
        {
            uint32 durationMs = 0;
            for (BanterSequenceStep const& step : steps)
                durationMs = std::max(durationMs, step.DelayMs);

            return durationMs;
        }

        void MarkSequenceActive(Player* player, Creature* speaker, uint64 now, uint32 durationMs)
        {
            uint64 until = now + uint64(durationMs) + uint64(_sequenceActiveGraceMs);

            uint64 playerKey = PlayerKey(player);
            if (playerKey != 0)
                _activeSequenceUntilByPlayer[playerKey] = std::max(_activeSequenceUntilByPlayer[playerKey], until);

            uint64 speakerKey = SpeakerKey(speaker);
            if (speakerKey != 0)
                _activeSequenceUntilBySpeaker[speakerKey] = std::max(_activeSequenceUntilBySpeaker[speakerKey], until);
        }

        void AddSequenceCandidatesForTrigger(std::vector<BanterSequence const*>& out, uint8 triggerType, uint32 triggerId) const
        {
            if (!_sequencesEnabled)
                return;

            auto exactItr = _sequencesByTrigger.find(std::make_pair(triggerType, triggerId));
            if (exactItr != _sequencesByTrigger.end())
            {
                for (BanterSequence const& sequence : exactItr->second)
                    out.push_back(&sequence);
            }

            if (triggerId == 0)
                return;

            // TriggerId 0 is a wildcard bucket for this trigger type.
            auto wildcardItr = _sequencesByTrigger.find(std::make_pair(triggerType, uint32(0)));
            if (wildcardItr != _sequencesByTrigger.end())
            {
                for (BanterSequence const& sequence : wildcardItr->second)
                    out.push_back(&sequence);
            }
        }

        bool HasSequenceForTrigger(uint8 triggerType, uint32 triggerId) const
        {
            std::vector<BanterSequence const*> sequences;
            AddSequenceCandidatesForTrigger(sequences, triggerType, triggerId);
            return !sequences.empty();
        }

        bool SequenceCooldownReady(Player* player, BanterSequence const& sequence, uint64 now) const
        {
            if (_sequenceGlobalCooldownMs > 0 && _lastAnySequenceMs > 0 && now < _lastAnySequenceMs + _sequenceGlobalCooldownMs)
                return false;

            if (sequence.CooldownMs > 0)
            {
                auto globalItr = _lastSequenceMs.find(sequence.Id);
                if (globalItr != _lastSequenceMs.end() && now < globalItr->second + sequence.CooldownMs)
                    return false;
            }

            if (sequence.PerPlayerCooldownMs > 0)
            {
                auto playerItr = _lastPlayerSequenceMs.find(std::make_pair(PlayerKey(player), sequence.Id));
                if (playerItr != _lastPlayerSequenceMs.end() && now < playerItr->second + sequence.PerPlayerCooldownMs)
                    return false;
            }

            return true;
        }

        void StampSequenceCooldown(Player* player, BanterSequence const& sequence, uint64 now)
        {
            _lastAnySequenceMs = now;

            if (sequence.CooldownMs > 0)
                _lastSequenceMs[sequence.Id] = now;

            if (sequence.PerPlayerCooldownMs > 0)
                _lastPlayerSequenceMs[std::make_pair(PlayerKey(player), sequence.Id)] = now;
        }

        bool MatchesSequencePlayerFilters(Player* player, BanterSequence const& sequence, Creature* targetedSpeaker) const
        {
            if (!player)
                return false;

            if (sequence.MapId >= 0 && int32(player->GetMapId()) != sequence.MapId)
                return false;

            if (sequence.ZoneId >= 0 && int32(player->GetZoneId()) != sequence.ZoneId)
                return false;

            if (sequence.AreaId >= 0 && int32(player->GetAreaId()) != sequence.AreaId)
                return false;

            if (sequence.PlayerClassMask != 0 && !(sequence.PlayerClassMask & MaskForId(player->getClass())))
                return false;

            if (sequence.PlayerRaceMask != 0 && !(sequence.PlayerRaceMask & MaskForId(player->getRace())))
                return false;

            if (sequence.MinPlayerLevel != 0 && player->GetLevel() < sequence.MinPlayerLevel)
                return false;

            if (sequence.MaxPlayerLevel != 0 && player->GetLevel() > sequence.MaxPlayerLevel)
                return false;

            uint8 groupSize = GroupSize(player);
            if (sequence.MinGroupSize != 0 && groupSize < sequence.MinGroupSize)
                return false;

            if (sequence.MaxGroupSize != 0 && groupSize > sequence.MaxGroupSize)
                return false;

            if (sequence.RequirePlayerCombat != -1 && player->IsInCombat() != bool(sequence.RequirePlayerCombat))
                return false;

            if (sequence.RequirePlayerDead != -1 && player->IsAlive() == bool(sequence.RequirePlayerDead))
                return false;

            if (sequence.RequireTargeted && !targetedSpeaker)
                return false;

            if (targetedSpeaker)
            {
                if (sequence.SpeakerEntry != 0 && targetedSpeaker->GetEntry() != sequence.SpeakerEntry)
                    return false;

                if (!player->IsWithinDistInMap(targetedSpeaker, sequence.TriggerRange))
                    return false;

                if (sequence.RequireLos && !player->IsWithinLOSInMap(targetedSpeaker))
                    return false;
            }

            return true;
        }

        Creature* SelectSequenceSpeaker(Player* player, BanterSequence const& sequence, Creature* targetedSpeaker) const
        {
            if (!player)
                return nullptr;

            if (targetedSpeaker && (sequence.SpeakerEntry == 0 || targetedSpeaker->GetEntry() == sequence.SpeakerEntry))
                return targetedSpeaker;

            BanterLine selector;
            selector.SpeakerEntry = sequence.SpeakerEntry;
            return SelectSpeaker(player, selector, sequence.SpeakerRange);
        }

        bool QueueSequence(Player* player, BanterSequence const& sequence, Creature* speaker, uint64 now)
        {
            if (!player)
                return false;

            auto stepItr = _sequenceStepsBySequence.find(sequence.Id);
            if (stepItr == _sequenceStepsBySequence.end() || stepItr->second.empty())
                return false;

            if (_pendingResponses.size() + stepItr->second.size() > _responseMaxQueued)
                return false;

            uint64 speakerKey = SpeakerKey(speaker);
            uint32 durationMs = SequenceDurationMs(stepItr->second);

            for (BanterSequenceStep const& step : stepItr->second)
            {
                PendingResponse response;
                response.SendAtMs = now + step.DelayMs;
                response.PlayerKey = PlayerKey(player);
                response.SequenceId = sequence.Id;
                response.SequenceStepId = step.Id;
                response.OutputType = step.OutputType >= 0 ? uint8(step.OutputType) : sequence.OutputType;
                response.SpeakerEntry = step.SpeakerEntry != 0 ? step.SpeakerEntry : (sequence.SpeakerEntry != 0 ? sequence.SpeakerEntry : (speaker ? speaker->GetEntry() : 0));
                response.SpeakerKey = step.SpeakerEntry == 0 ? speakerKey : 0;
                response.SpeakerRange = sequence.SpeakerRange;
                response.EmoteId = step.EmoteId;
                response.Text = step.Text;

                _pendingResponses.push_back(response);
            }

            MarkSequenceActive(player, speaker, now, durationMs);
            return true;
        }

        bool SelectAndQueueSequence(Player* player, uint8 triggerType, uint32 triggerId, uint64 now, Creature* targetedSpeaker = nullptr)
        {
            if (!_sequencesEnabled || !player || !player->IsInWorld())
                return false;

            PurgeExpiredActiveSequences(now);

            if (_sequenceBlockNewWhilePlayerActive && HasActiveSequenceForPlayer(player, now))
                return false;

            std::vector<BanterSequence const*> sequences;
            AddSequenceCandidatesForTrigger(sequences, triggerType, triggerId);
            if (sequences.empty())
                return false;

            struct Candidate
            {
                BanterSequence const* Sequence = nullptr;
                Creature* Speaker = nullptr;
            };

            std::vector<Candidate> candidates;
            uint32 totalWeight = 0;

            for (BanterSequence const* sequence : sequences)
            {
                if (!sequence || !sequence->Enabled)
                    continue;

                if (!SequenceCooldownReady(player, *sequence, now))
                    continue;

                if (!MatchesSequencePlayerFilters(player, *sequence, targetedSpeaker))
                    continue;

                if (!ChanceRoll(sequence->ChancePct))
                    continue;

                auto stepItr = _sequenceStepsBySequence.find(sequence->Id);
                if (stepItr == _sequenceStepsBySequence.end() || stepItr->second.empty())
                    continue;

                Creature* speaker = SelectSequenceSpeaker(player, *sequence, targetedSpeaker);
                if (!speaker)
                    continue;

                if (_sequenceBlockNewWhileSpeakerActive && HasActiveSequenceForSpeaker(speaker, now))
                    continue;

                candidates.push_back({ sequence, speaker });
                totalWeight += sequence->Weight;
            }

            if (candidates.empty() || totalWeight == 0)
                return false;

            uint32 roll = RandomUInt(1, totalWeight);
            uint32 runningWeight = 0;
            Candidate const* chosen = nullptr;

            for (Candidate const& candidate : candidates)
            {
                runningWeight += candidate.Sequence->Weight;
                if (roll <= runningWeight)
                {
                    chosen = &candidate;
                    break;
                }
            }

            if (!chosen || !chosen->Sequence)
                return false;

            if (!QueueSequence(player, *chosen->Sequence, chosen->Speaker, now))
                return false;

            StampSequenceCooldown(player, *chosen->Sequence, now);
            return true;
        }

        void TryResponse(Player* player, uint32 chatType, std::string const& message)
        {
            if (!_enabled || !_responsesEnabled || !player || !player->IsInWorld())
                return;

            if (!ChatTypeAllowed(chatType) || ShouldIgnoreIncomingMessage(player, message))
                return;

            uint64 now = NowMs();
            PurgeExpiredActiveSequences(now);

            if (_sequenceSuppressOneShotWhilePlayerActive && HasActiveSequenceForPlayer(player, now))
                return;

            if (_responseGlobalCooldownMs > 0 && _lastAnyResponseMs > 0 && now < _lastAnyResponseMs + _responseGlobalCooldownMs)
                return;

            if (_responsePerPlayerCooldownMs > 0)
            {
                auto itr = _lastPlayerAnyResponseMs.find(PlayerKey(player));
                if (itr != _lastPlayerAnyResponseMs.end() && now < itr->second + _responsePerPlayerCooldownMs)
                    return;
            }

            std::string normalizedMessage = NormalizeChatText(message);
            if (normalizedMessage.empty())
                return;

            std::vector<std::string> messageWords = SplitWords(normalizedMessage);

            struct IntentCandidate
            {
                ResponseIntent const* Intent = nullptr;
                ResponseIntentScore Match;
            };

            std::vector<IntentCandidate> candidates;

            for (auto const& pair : _responseIntents)
            {
                ResponseIntent const& intent = pair.second;
                if (!intent.Enabled)
                    continue;

                if (!MatchesResponseIntentFilters(player, intent, chatType))
                    continue;

                if (!ResponseIntentCooldownReady(player, intent, now))
                    continue;

                if (!ChanceRoll(intent.ChancePct))
                    continue;

                ResponseIntentScore match = ScoreIntent(intent, normalizedMessage, messageWords);
                if (match.Score < intent.MinScore)
                    continue;

                if (_responseLinesByIntent.find(intent.Id) == _responseLinesByIntent.end() && !HasSequenceForTrigger(SEQUENCE_TRIGGER_RESPONSE_INTENT, intent.Id))
                    continue;

                candidates.push_back({ &intent, match });
            }

            if (candidates.empty())
                return;

            std::sort(candidates.begin(), candidates.end(), [](IntentCandidate const& left, IntentCandidate const& right)
                {
                    // 1. Prefer the strongest kind of match first. Exact beats prefix/suffix,
                    // prefix/suffix beat all-words, all-words beats contains, contains beats any-word.
                    if (left.Match.BestQuality != right.Match.BestQuality)
                        return left.Match.BestQuality > right.Match.BestQuality;

                    // 2. Prefer the intent that explains more of the player's actual message.
                    if (left.Match.BestCoveragePct != right.Match.BestCoveragePct)
                        return left.Match.BestCoveragePct > right.Match.BestCoveragePct;

                    // 3. Prefer more matched words, then more matched characters.
                    if (left.Match.MatchedWords != right.Match.MatchedWords)
                        return left.Match.MatchedWords > right.Match.MatchedWords;

                    if (left.Match.MatchedChars != right.Match.MatchedChars)
                        return left.Match.MatchedChars > right.Match.MatchedChars;

                    // 4. Prefer less leftover/unmatched message.
                    if (left.Match.BestWordDistance != right.Match.BestWordDistance)
                        return left.Match.BestWordDistance < right.Match.BestWordDistance;

                    // 5. Then use the adjusted relevance score.
                    if (left.Match.Score != right.Match.Score)
                        return left.Match.Score > right.Match.Score;

                    // 6. Priority remains a tiebreaker, not a black hole.
                    if (left.Intent->Priority != right.Intent->Priority)
                        return left.Intent->Priority > right.Intent->Priority;

                    return left.Intent->Id < right.Intent->Id;
                });

            ResponseIntent const* chosenIntent = candidates.front().Intent;
            if (!chosenIntent)
                return;

            if (SelectAndQueueSequence(player, SEQUENCE_TRIGGER_RESPONSE_INTENT, chosenIntent->Id, now))
            {
                StampResponseIntentCooldown(player, *chosenIntent, now);
                _lastAnyResponseMs = now;
                _lastPlayerAnyResponseMs[PlayerKey(player)] = now;
                return;
            }

            uint8 responsesQueued = 0;
            for (uint8 i = 0; i < chosenIntent->MaxResponses; ++i)
            {
                ResponseLine const* line = SelectResponseLine(*chosenIntent, now);
                if (!line)
                    break;

                uint8 outputType = line->OutputType >= 0 ? uint8(line->OutputType) : chosenIntent->OutputType;
                if (chosenIntent->OutputType == BANTER_OUTPUT_PARTY && line->OutputType < 0)
                    outputType = DefaultOutputForIncomingChat(chatType);

                BanterLine selector;
                selector.SpeakerEntry = line->SpeakerEntry;
                if (!SelectSpeaker(player, selector, chosenIntent->SpeakerRange))
                    break;

                QueueResponse(player, *chosenIntent, *line, outputType, now);
                StampResponseLineCooldown(*line, now);
                ++responsesQueued;
            }

            if (responsesQueued > 0)
            {
                StampResponseIntentCooldown(player, *chosenIntent, now);
                _lastAnyResponseMs = now;
                _lastPlayerAnyResponseMs[PlayerKey(player)] = now;
            }
        }

        bool ProximityCooldownReady(ProximityLine const& line, uint64 now) const
        {
            if (_proximityGlobalCooldownMs > 0 && _lastAnyProximityMs > 0 && now < _lastAnyProximityMs + _proximityGlobalCooldownMs)
                return false;

            if (line.CooldownMs == 0)
                return true;

            auto itr = _lastProximityLineMs.find(line.Id);
            return itr == _lastProximityLineMs.end() || now >= itr->second + line.CooldownMs;
        }

        void StampProximityCooldown(ProximityLine const& line, uint64 now)
        {
            _lastAnyProximityMs = now;
            if (line.CooldownMs > 0)
                _lastProximityLineMs[line.Id] = now;
        }

        bool ProximityGloballyCoolingDown(uint64 now) const
        {
            return _proximityGlobalCooldownMs > 0 && _lastAnyProximityMs > 0 && now < _lastAnyProximityMs + _proximityGlobalCooldownMs;
        }

        bool MatchesProximityPlayerFilters(Player* player, ProximityLine const& line) const
        {
            if (!player)
                return false;

            if (line.MapId >= 0 && int32(player->GetMapId()) != line.MapId)
                return false;

            if (line.ZoneId >= 0 && int32(player->GetZoneId()) != line.ZoneId)
                return false;

            if (line.AreaId >= 0 && int32(player->GetAreaId()) != line.AreaId)
                return false;

            if (line.PlayerClassMask != 0 && !(line.PlayerClassMask & MaskForId(player->getClass())))
                return false;

            if (line.PlayerRaceMask != 0 && !(line.PlayerRaceMask & MaskForId(player->getRace())))
                return false;

            if (line.MinPlayerLevel != 0 && player->GetLevel() < line.MinPlayerLevel)
                return false;

            if (line.MaxPlayerLevel != 0 && player->GetLevel() > line.MaxPlayerLevel)
                return false;

            uint8 groupSize = GroupSize(player);
            if (line.MinGroupSize != 0 && groupSize < line.MinGroupSize)
                return false;

            if (line.MaxGroupSize != 0 && groupSize > line.MaxGroupSize)
                return false;

            if (line.RequirePlayerCombat != -1 && player->IsInCombat() != bool(line.RequirePlayerCombat))
                return false;

            if (line.RequirePlayerDead != -1 && player->IsAlive() == bool(line.RequirePlayerDead))
                return false;

            return true;
        }

        bool FindProximityTarget(Creature* speaker, ProximityLine const& line, Unit*& targetUnit, std::string& targetName, uint64& targetKey) const
        {
            targetUnit = nullptr;
            targetName = "that";
            targetKey = 0;

            if (!speaker || !speaker->IsInWorld() || line.TargetEntry == 0)
                return false;

            if (line.TargetType == PROXIMITY_TARGET_GAMEOBJECT)
            {
                std::list<GameObject*> gameObjects;
                speaker->GetGameObjectListWithEntryInGrid(gameObjects, line.TargetEntry, line.TriggerRange);

                for (GameObject* gameObject : gameObjects)
                {
                    if (!gameObject || !gameObject->IsInWorld())
                        continue;

                    if (line.RequireLos && !speaker->IsWithinLOSInMap(gameObject))
                        continue;

                    targetName = gameObject->GetName();
                    if (targetName.empty())
                        targetName = "that object";

                    targetKey = gameObject->GetGUID().GetCounter();
                    return true;
                }

                return false;
            }

            if (Creature* creature = speaker->FindNearestCreature(line.TargetEntry, line.TriggerRange, true))
            {
                if (line.RequireLos && !speaker->IsWithinLOSInMap(creature))
                    return false;

                targetUnit = creature;
                targetName = creature->GetName();
                if (targetName.empty())
                    targetName = "that creature";

                targetKey = creature->GetGUID().GetCounter();
                return true;
            }

            return false;
        }

        std::string ProximityOnceKey(Player* player, ProximityLine const& line, uint64 targetKey) const
        {
            std::ostringstream stream;
            stream << PlayerKey(player) << ':' << line.Id << ':' << targetKey;
            return stream.str();
        }

        void TryProximityBanterForPlayers(std::vector<Player*> const& players, uint64 now)
        {
            if (!_enabled || !_proximityEnabled || _proximityLines.empty() || players.empty() || ProximityGloballyCoolingDown(now))
                return;

            std::size_t const playerCount = players.size();
            std::size_t const budget = _proximityPlayersPerTick == 0
                ? playerCount
                : std::min<std::size_t>(playerCount, _proximityPlayersPerTick);

            std::size_t const start = _nextProximityPlayerOffset % playerCount;
            for (std::size_t i = 0; i < budget; ++i)
            {
                Player* player = players[(start + i) % playerCount];
                if (!player || !player->IsInWorld() || player->IsBeingTeleported())
                    continue;

                TryProximityBanter(player, now);
            }

            _nextProximityPlayerOffset = (start + budget) % playerCount;
        }

        void TryProximityBanter(Player* player, uint64 now)
        {
            if (!_enabled || !_proximityEnabled || !player || !player->IsInWorld() || _proximityLines.empty())
                return;

            if (ProximityGloballyCoolingDown(now))
                return;

            if (_sequenceSuppressOneShotWhilePlayerActive && HasActiveSequenceForPlayer(player, now))
                return;

            uint8 spoken = 0;

            for (ProximityLine const& line : _proximityLines)
            {
                if (spoken >= _proximityMaxLinesPerTick)
                    break;

                if (!line.Enabled || !MatchesProximityPlayerFilters(player, line))
                    continue;

                if (!ProximityCooldownReady(line, now))
                    continue;

                if (!ChanceRoll(line.ChancePct))
                    continue;

                BanterLine selector;
                selector.SpeakerEntry = line.SpeakerEntry;

                Creature* speaker = SelectSpeaker(player, selector, line.SpeakerRange);
                if (!speaker)
                    continue;

                Unit* targetUnit = nullptr;
                std::string targetName;
                uint64 targetKey = 0;
                if (!FindProximityTarget(speaker, line, targetUnit, targetName, targetKey))
                    continue;

                if (line.OncePerTarget)
                {
                    std::string onceKey = ProximityOnceKey(player, line, targetKey);
                    if (_proximityOnceKeys.find(onceKey) != _proximityOnceKeys.end())
                        continue;

                    _proximityOnceKeys.insert(onceKey);
                }

                std::string preparedText = line.Text;
                ReplaceAll(preparedText, "{target}", targetName);
                SpeakText(speaker, player, line.OutputType, preparedText, targetUnit);
                StampProximityCooldown(line, now);
                ++spoken;
            }
        }

        bool IsConfiguredSpeaker(Creature const* creature) const
        {
            if (!creature)
                return false;

            return _speakerInfoByEntry.find(creature->GetEntry()) != _speakerInfoByEntry.end();
        }

        Creature* GetTargetedSpeaker(Player* player, ObjectGuid targetGuid, float range, bool requireLos) const
        {
            if (!player || targetGuid.IsEmpty())
                return nullptr;

            Creature* creature = ObjectAccessor::GetCreature(*player, targetGuid);
            if (!creature || !creature->IsInWorld())
                return nullptr;

            if (!IsConfiguredSpeaker(creature))
                return nullptr;

            if (_requireAliveSpeakers && !creature->IsAlive())
                return nullptr;

            if (_requireFriendlySpeakers && !creature->IsFriendlyTo(player))
                return nullptr;

            if (!player->IsWithinDistInMap(creature, range))
                return nullptr;

            if (requireLos && !player->IsWithinLOSInMap(creature))
                return nullptr;

            return creature;
        }

        bool EmoteResponseCooldownReady(EmoteResponseLine const& line, uint64 now) const
        {
            if (_emoteGlobalCooldownMs > 0 && _lastAnyEmoteMs > 0 && now < _lastAnyEmoteMs + _emoteGlobalCooldownMs)
                return false;

            if (line.CooldownMs == 0)
                return true;

            auto itr = _lastEmoteResponseLineMs.find(line.Id);
            return itr == _lastEmoteResponseLineMs.end() || now >= itr->second + line.CooldownMs;
        }

        void StampEmoteResponseCooldown(EmoteResponseLine const& line, uint64 now)
        {
            _lastAnyEmoteMs = now;
            if (line.CooldownMs > 0)
                _lastEmoteResponseLineMs[line.Id] = now;
        }

        bool MatchesEmotePlayerFilters(Player* player, EmoteResponseLine const& line) const
        {
            if (!player)
                return false;

            if (line.MapId >= 0 && int32(player->GetMapId()) != line.MapId)
                return false;

            if (line.ZoneId >= 0 && int32(player->GetZoneId()) != line.ZoneId)
                return false;

            if (line.AreaId >= 0 && int32(player->GetAreaId()) != line.AreaId)
                return false;

            if (line.PlayerClassMask != 0 && !(line.PlayerClassMask & MaskForId(player->getClass())))
                return false;

            if (line.PlayerRaceMask != 0 && !(line.PlayerRaceMask & MaskForId(player->getRace())))
                return false;

            if (line.MinPlayerLevel != 0 && player->GetLevel() < line.MinPlayerLevel)
                return false;

            if (line.MaxPlayerLevel != 0 && player->GetLevel() > line.MaxPlayerLevel)
                return false;

            uint8 groupSize = GroupSize(player);
            if (line.MinGroupSize != 0 && groupSize < line.MinGroupSize)
                return false;

            if (line.MaxGroupSize != 0 && groupSize > line.MaxGroupSize)
                return false;

            if (line.RequirePlayerCombat != -1 && player->IsInCombat() != bool(line.RequirePlayerCombat))
                return false;

            if (line.RequirePlayerDead != -1 && player->IsAlive() == bool(line.RequirePlayerDead))
                return false;

            return true;
        }

        bool MatchesEmoteResponse(Player* player, EmoteResponseLine const& line, uint32 textEmote, uint32 emoteNum, Creature* targetedSpeaker, uint64 now) const
        {
            if (!line.Enabled)
                return false;

            if (line.TextEmote != 0 && line.TextEmote != textEmote)
                return false;

            if (line.EmoteId != 0 && line.EmoteId != emoteNum)
                return false;

            if (!MatchesEmotePlayerFilters(player, line))
                return false;

            if (!EmoteResponseCooldownReady(line, now))
                return false;

            if (line.RequireTargeted && !targetedSpeaker)
                return false;

            if (targetedSpeaker)
            {
                if (line.SpeakerEntry != 0 && targetedSpeaker->GetEntry() != line.SpeakerEntry)
                    return false;

                if (!player->IsWithinDistInMap(targetedSpeaker, line.TriggerRange))
                    return false;

                if (line.RequireLos && !player->IsWithinLOSInMap(targetedSpeaker))
                    return false;
            }

            return true;
        }

        EmoteResponseLine const* SelectEmoteResponseLine(Player* player, uint32 textEmote, uint32 emoteNum, Creature* targetedSpeaker, uint64 now) const
        {
            std::vector<EmoteResponseLine const*> candidates;
            uint32 totalWeight = 0;

            for (EmoteResponseLine const& line : _emoteResponses)
            {
                if (!MatchesEmoteResponse(player, line, textEmote, emoteNum, targetedSpeaker, now))
                    continue;

                if (!ChanceRoll(line.ChancePct))
                    continue;

                candidates.push_back(&line);
                totalWeight += line.Weight;
            }

            if (candidates.empty() || totalWeight == 0)
                return nullptr;

            uint32 roll = RandomUInt(1, totalWeight);
            uint32 running = 0;
            for (EmoteResponseLine const* line : candidates)
            {
                running += line->Weight;
                if (roll <= running)
                    return line;
            }

            return candidates.front();
        }

        uint32 FallbackAnimationForTextEmote(uint32 textEmote) const
        {
            // These are common 3.3.5 mappings from TEXT_EMOTE_* ids to actual Emote ids.
            // Some older AzerothCore/Trinity-derived forks pass textEmote correctly but pass
            // emoteNum as 0, or pass a value that is not useful for Creature::HandleEmoteCommand().
            // If we feed TEXT_EMOTE_DANCE (34) straight into HandleEmoteCommand(), the creature
            // will usually say the response line but not visually dance. The visual dance emote is 10.
            switch (textEmote)
            {
            case 17:  return 2;   // /bow      TEXT_EMOTE_BOW      -> EMOTE_ONESHOT_BOW
            case 21:  return 4;   // /cheer    TEXT_EMOTE_CHEER    -> EMOTE_ONESHOT_CHEER
            case 31:  return 18;  // /cry      TEXT_EMOTE_CRY      -> EMOTE_ONESHOT_CRY
            case 34:  return 10;  // /dance    TEXT_EMOTE_DANCE    -> EMOTE_STATE_DANCE
            case 41:  return 23;  // /flex     TEXT_EMOTE_FLEX     -> EMOTE_ONESHOT_FLEX
            case 55:  return 3;   // /hello    TEXT_EMOTE_HELLO    -> EMOTE_ONESHOT_WAVE
            case 56:  return 2;   // /hug      no strong visual; use a small bow/lean-in proxy
            case 58:  return 17;  // /kiss     TEXT_EMOTE_KISS     -> EMOTE_ONESHOT_KISS
            case 60:  return 11;  // /laugh    TEXT_EMOTE_LAUGH    -> EMOTE_ONESHOT_LAUGH
            case 72:  return 25;  // /point    TEXT_EMOTE_POINT    -> EMOTE_ONESHOT_POINT
            case 74:  return 16;  // /pray     use kneel as the visible prayer proxy
            case 77:  return 14;  // /rude     TEXT_EMOTE_RUDE     -> EMOTE_ONESHOT_RUDE
            case 78:  return 66;  // /salute   common 3.3.5 salute animation id
            case 84:  return 24;  // /shy      TEXT_EMOTE_SHY      -> EMOTE_ONESHOT_SHY
            case 97:  return 2;   // /thank    use bow as the visible thanks proxy
            case 101: return 3;   // /wave     TEXT_EMOTE_WAVE     -> EMOTE_ONESHOT_WAVE
            case 110: return 2;   // /comfort  no strong visual; use bow as gentle proxy
            case 163: return 1;   // /smile    use talk as a small visible acknowledgment
            case 225: return 17;  // /love     use kiss as the visible affection proxy
            case 329: return 11;  // /silly or /joke TEXT_EMOTE_JOKE -> EMOTE_ONESHOT_LAUGH
            default:  return 0;
            }
        }

        uint32 ResolveBotReplyEmote(EmoteResponseLine const* line, uint32 textEmote, uint32 emoteNum) const
        {
            if (line && line->ReplyEmote != 0)
                return line->ReplyEmote;

            if (!line || !line->MirrorEmote)
                return 0;

            uint32 fallback = FallbackAnimationForTextEmote(textEmote);
            if (fallback != 0)
                return fallback;

            return emoteNum;
        }

        void PlayBotEmote(Creature* speaker, uint32 emoteId) const
        {
            if (!speaker || emoteId == 0)
                return;

            if (!speaker->IsInWorld() || !speaker->IsAlive())
                return;

            // Keep this lightweight and NPCBot-friendly. We do not force movement generators
            // or AI state here; we just ask the client/core to play the emote. For state emotes
            // like dance, the creature should remain dancing until movement/AI changes its state.
            speaker->HandleEmoteCommand(emoteId);
        }

        void TryEmoteResponse(Player* player, uint32 textEmote, uint32 emoteNum, ObjectGuid targetGuid)
        {
            if (!_enabled || !_emotesEnabled || !player || !player->IsInWorld())
                return;

            uint64 now = NowMs();
            PurgeExpiredActiveSequences(now);
            bool suppressOneShotDueActiveSequence = _sequenceSuppressOneShotWhilePlayerActive && HasActiveSequenceForPlayer(player, now);

            Creature* targetedSpeaker = GetTargetedSpeaker(player, targetGuid, _emoteFallbackTriggerRange, false);

            if (_debug)
            {
#ifdef TC_LOG_INFO
                TC_LOG_INFO("module", "NpcBotBanter: text emote from %s textEmote=%u emoteNum=%u hasTargetSpeaker=%u", player->GetName().c_str(), textEmote, emoteNum, targetedSpeaker ? 1 : 0);
#endif
            }

            if (!suppressOneShotDueActiveSequence &&
                (SelectAndQueueSequence(player, SEQUENCE_TRIGGER_TEXT_EMOTE, textEmote, now, targetedSpeaker) ||
                    (emoteNum != 0 && SelectAndQueueSequence(player, SEQUENCE_TRIGGER_EMOTE_ID, emoteNum, now, targetedSpeaker))))
            {
                if (targetedSpeaker)
                    PlayBotEmote(targetedSpeaker, FallbackAnimationForTextEmote(textEmote) != 0 ? FallbackAnimationForTextEmote(textEmote) : emoteNum);

                _lastAnyEmoteMs = now;
                return;
            }

            if (suppressOneShotDueActiveSequence)
                return;

            EmoteResponseLine const* line = SelectEmoteResponseLine(player, textEmote, emoteNum, targetedSpeaker, now);
            if (!line)
            {
                if (_emoteMirrorAnyTargeted && targetedSpeaker)
                    PlayBotEmote(targetedSpeaker, FallbackAnimationForTextEmote(textEmote) != 0 ? FallbackAnimationForTextEmote(textEmote) : emoteNum);

                return;
            }

            Creature* speaker = targetedSpeaker;
            if (!speaker || (line->SpeakerEntry != 0 && speaker->GetEntry() != line->SpeakerEntry))
            {
                BanterLine selector;
                selector.SpeakerEntry = line->SpeakerEntry;
                speaker = SelectSpeaker(player, selector, line->SpeakerRange);
            }

            if (!speaker)
                return;

            PlayBotEmote(speaker, ResolveBotReplyEmote(line, textEmote, emoteNum));

            if (!line->Text.empty())
                SpeakText(speaker, player, line->OutputType, line->Text, player);

            StampEmoteResponseCooldown(*line, now);
        }

        void TryBanter(Player* player, uint8 eventId, Unit* target)
        {
            if (!_enabled || !player || !player->IsInWorld())
                return;

            auto eventItr = _events.find(eventId);
            if (eventItr == _events.end() || !eventItr->second.Enabled)
                return;

            EventConfig const& eventConfig = eventItr->second;
            if (!eventConfig.AllowInCombat && player->IsInCombat())
                return;

            uint64 now = NowMs();
            PurgeExpiredActiveSequences(now);

            if (_sequenceSuppressOneShotWhilePlayerActive && HasActiveSequenceForPlayer(player, now))
                return;

            if (!EventCooldownReady(player, eventConfig, now))
                return;

            if (!ChanceRoll(eventConfig.ChancePct))
                return;

            if (SelectAndQueueSequence(player, SEQUENCE_TRIGGER_EVENT, eventId, now))
            {
                StampEventCooldown(player, eventConfig, now);
                return;
            }

            auto lineItr = _linesByEvent.find(eventId);
            if (lineItr == _linesByEvent.end() || lineItr->second.empty())
                return;

            struct Candidate
            {
                BanterLine const* Line = nullptr;
                Creature* Speaker = nullptr;
            };

            std::vector<Candidate> candidates;
            uint32 totalWeight = 0;

            for (BanterLine const& line : lineItr->second)
            {
                if (!line.Enabled)
                    continue;

                if (!ChanceRoll(line.ChancePct))
                    continue;

                if (!LineCooldownReady(line, now))
                    continue;

                if (!MatchesPlayerFilters(player, line, target))
                    continue;

                Creature* speaker = SelectSpeaker(player, line, eventConfig.SpeakerRange);
                if (!speaker)
                    continue;

                candidates.push_back({ &line, speaker });
                totalWeight += line.Weight;
            }

            if (candidates.empty() || totalWeight == 0)
                return;

            uint8 spoken = 0;
            std::unordered_set<uint32> usedLineIds;

            while (!candidates.empty() && spoken < eventConfig.MaxLinesPerEvent)
            {
                uint32 roll = RandomUInt(1, totalWeight);
                Candidate const* chosen = nullptr;
                uint32 runningWeight = 0;

                for (Candidate const& candidate : candidates)
                {
                    runningWeight += candidate.Line->Weight;
                    if (roll <= runningWeight)
                    {
                        chosen = &candidate;
                        break;
                    }
                }

                if (!chosen || !chosen->Line || !chosen->Speaker || usedLineIds.count(chosen->Line->Id))
                    break;

                if (!chosen->Speaker->IsInWorld() || (_requireAliveSpeakers && !chosen->Speaker->IsAlive()))
                    break;

                Speak(chosen->Speaker, player, *chosen->Line, target);
                StampLineCooldown(*chosen->Line, now);
                usedLineIds.insert(chosen->Line->Id);
                ++spoken;

                uint32 chosenLineId = chosen->Line->Id;
                uint32 chosenWeight = chosen->Line->Weight;
                totalWeight -= chosenWeight;
                candidates.erase(std::remove_if(candidates.begin(), candidates.end(), [chosenLineId](Candidate const& candidate)
                    {
                        return candidate.Line && candidate.Line->Id == chosenLineId;
                    }), candidates.end());
            }

            if (spoken > 0)
                StampEventCooldown(player, eventConfig, now);
        }

        void UpdatePlayerState(Player* player)
        {
            if (!player)
                return;

            uint64 key = PlayerKey(player);
            uint64 now = NowMs();
            PlayerState& state = _playerStates[key];

            bool alive = player->IsAlive();
            bool inCombat = player->IsInCombat();
            uint32 mapId = player->GetMapId();
            uint32 zoneId = player->GetZoneId();
            uint32 areaId = player->GetAreaId();

            if (!state.Seen)
            {
                state.Seen = true;
                state.Alive = alive;
                state.InCombat = inCombat;
                state.MapId = mapId;
                state.ZoneId = zoneId;
                state.AreaId = areaId;
                state.LastIdleMs = now;
                state.LastLowHealthMs = 0;
                state.LastCombatStateMs = 0;
                return;
            }

            if (state.Alive && !alive)
                TryBanter(player, BANTER_EVENT_PLAYER_DEATH, nullptr);
            else if (!state.Alive && alive)
                TryBanter(player, BANTER_EVENT_PLAYER_RESURRECT, nullptr);

            if (state.ZoneId != zoneId || state.AreaId != areaId || state.MapId != mapId)
                TryBanter(player, BANTER_EVENT_AREA_CHANGE, nullptr);

            if (state.InCombat != inCombat && now >= state.LastCombatStateMs + _combatStateCooldownMs)
            {
                TryBanter(player, inCombat ? BANTER_EVENT_ENTER_COMBAT : BANTER_EVENT_LEAVE_COMBAT, nullptr);
                state.LastCombatStateMs = now;
            }

            if (alive && inCombat && GetUnitHealthPct(player) <= _lowHealthPct && now >= state.LastLowHealthMs + _lowHealthCooldownMs)
            {
                TryBanter(player, BANTER_EVENT_LOW_HEALTH, nullptr);
                state.LastLowHealthMs = now;
            }

            if (alive && !inCombat && now >= state.LastIdleMs + _idleEventIntervalMs)
            {
                TryBanter(player, BANTER_EVENT_IDLE, nullptr);
                state.LastIdleMs = now;
            }

            state.Alive = alive;
            state.InCombat = inCombat;
            state.MapId = mapId;
            state.ZoneId = zoneId;
            state.AreaId = areaId;
        }

    private:
        struct PairHash
        {
            template <typename TFirst, typename TSecond>
            size_t operator()(std::pair<TFirst, TSecond> const& value) const noexcept
            {
                return std::hash<uint64>{}(uint64(value.first)) ^ (std::hash<uint64>{}(uint64(value.second)) << 1);
            }
        };

        bool _loaded = false;
        bool _enabled = true;
        bool _debug = false;
        bool _requireFriendlySpeakers = true;
        bool _requireAliveSpeakers = true;
        bool _sendToSelfInParty = true;
        bool _responsesEnabled = true;
        bool _responseIgnoreCommands = true;
        bool _responseIgnoreGMChat = false;
        bool _respondToSay = true;
        bool _respondToYell = true;
        bool _respondToWhisper = true;
        bool _respondToParty = true;
        bool _respondToRaid = true;
        bool _respondToGuild = true;
        bool _respondToChannel = true;
        bool _formattedChatUsePlayerLinks = true;
        bool _proximityEnabled = true;
        bool _emotesEnabled = true;
        bool _emoteMirrorAnyTargeted = true;
        bool _nativeChatColorText = true;
        bool _sequencesEnabled = true;
        bool _sequenceBlockNewWhilePlayerActive = true;
        bool _sequenceBlockNewWhileSpeakerActive = true;
        bool _sequenceSuppressOneShotWhilePlayerActive = true;
        uint8 _chatPacketMode = CHAT_PACKET_MODE_BOTSAY;
        uint32 _worldTickMs = 3000;
        uint32 _worldAccumulator = 0;
        uint32 _idleEventIntervalMs = 180000;
        uint8 _lowHealthPct = 30;
        uint32 _lowHealthCooldownMs = 45000;
        uint32 _combatStateCooldownMs = 60000;
        uint32 _reloadIntervalMs = 0;
        uint32 _responseMinMessageLength = 2;
        uint32 _responseMaxMessageLength = 240;
        uint32 _responseGlobalCooldownMs = 1500;
        uint32 _responsePerPlayerCooldownMs = 4500;
        uint32 _responseMinDelayMs = 800;
        uint32 _responseMaxDelayMs = 3500;
        uint32 _responseMaxQueued = 200;
        uint32 _proximityGlobalCooldownMs = 8000;
        uint32 _proximityPlayersPerTick = 8;
        uint8 _proximityMaxLinesPerTick = 1;
        uint32 _emoteGlobalCooldownMs = 1000;
        uint32 _sequenceGlobalCooldownMs = 1000;
        uint32 _sequenceActiveGraceMs = 1500;
        uint64 _lastReloadMs = 0;
        uint64 _lastAnyResponseMs = 0;
        uint64 _lastAnyProximityMs = 0;
        uint64 _lastAnyEmoteMs = 0;
        std::size_t _nextProximityPlayerOffset = 0;
        uint64 _lastAnySequenceMs = 0;
        float _defaultSpeakerRange = 35.0f;
        float _sayPacketRange = 35.0f;
        float _yellPacketRange = 300.0f;
        float _emoteFallbackTriggerRange = 35.0f;

        std::unordered_map<uint8, EventConfig> _events;
        std::unordered_map<uint8, std::vector<BanterLine>> _linesByEvent;
        std::unordered_map<uint32, ResponseIntent> _responseIntents;
        std::unordered_map<uint32, std::vector<ResponseTrigger>> _responseTriggersByIntent;
        std::unordered_map<uint32, std::vector<ResponseLine>> _responseLinesByIntent;
        std::vector<uint32> _speakerEntries;
        std::unordered_map<uint32, SpeakerTemplate> _speakerInfoByEntry;
        std::vector<NamePoolEntry> _namePool;
        std::unordered_map<uint64, SpeakerIdentity> _identityByCreatureGuid;
        std::vector<ProximityLine> _proximityLines;
        std::vector<EmoteResponseLine> _emoteResponses;
        std::unordered_map<std::pair<uint8, uint32>, std::vector<BanterSequence>, PairHash> _sequencesByTrigger;
        std::unordered_map<uint32, std::vector<BanterSequenceStep>> _sequenceStepsBySequence;

        std::unordered_map<uint8, uint64> _lastEventMs;
        std::unordered_map<uint32, uint64> _lastLineMs;
        std::unordered_map<uint32, uint64> _lastResponseIntentMs;
        std::unordered_map<uint32, uint64> _lastResponseLineMs;
        std::unordered_map<uint32, uint64> _lastProximityLineMs;
        std::unordered_map<uint32, uint64> _lastEmoteResponseLineMs;
        std::unordered_map<uint32, uint64> _lastSequenceMs;
        std::unordered_map<uint64, uint64> _lastPlayerAnyResponseMs;
        std::unordered_map<std::pair<uint64, uint32>, uint64, PairHash> _lastPlayerEventMs;
        std::unordered_map<std::pair<uint64, uint32>, uint64, PairHash> _lastPlayerResponseIntentMs;
        std::unordered_map<std::pair<uint64, uint32>, uint64, PairHash> _lastPlayerSequenceMs;
        std::unordered_map<uint64, uint64> _activeSequenceUntilByPlayer;
        std::unordered_map<uint64, uint64> _activeSequenceUntilBySpeaker;
        std::unordered_map<uint64, PlayerState> _playerStates;
        std::unordered_set<std::string> _proximityOnceKeys;
        std::deque<PendingResponse> _pendingResponses;
    };
}

class npcbot_banter_playerscript : public PlayerScript
{
public:
    npcbot_banter_playerscript() : PlayerScript("npcbot_banter_playerscript") {}

    void OnPlayerLogin(Player* player) override
    {
        NpcBotBanter::BanterMgr::Instance().OnPlayerLogin(player);
    }

    void OnPlayerLogout(Player* player) override
    {
        NpcBotBanter::BanterMgr::Instance().OnPlayerLogout(player);
    }

    void OnPlayerLevelChanged(Player* player, uint8 /*oldLevel*/) override
    {
        NpcBotBanter::BanterMgr::Instance().OnLevelChanged(player);
    }

    void OnPlayerCreatureKill(Player* player, Creature* killed) override
    {
        NpcBotBanter::BanterMgr::Instance().OnCreatureKill(player, killed);
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg) override
    {
        NpcBotBanter::BanterMgr::Instance().OnPlayerChat(player, type, language, msg);
        return true;
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Player* /*receiver*/) override
    {
        NpcBotBanter::BanterMgr::Instance().OnPlayerChat(player, type, language, msg);
        return true;
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Group* /*group*/) override
    {
        NpcBotBanter::BanterMgr::Instance().OnPlayerChat(player, type, language, msg);
        return true;
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Guild* /*guild*/) override
    {
        NpcBotBanter::BanterMgr::Instance().OnPlayerChat(player, type, language, msg);
        return true;
    }

    bool OnPlayerCanUseChat(Player* player, uint32 type, uint32 language, std::string& msg, Channel* /*channel*/) override
    {
        NpcBotBanter::BanterMgr::Instance().OnPlayerChat(player, type, language, msg);
        return true;
    }

    void OnPlayerTextEmote(Player* player, uint32 textEmote, uint32 emoteNum, ObjectGuid guid) override
    {
        NpcBotBanter::BanterMgr::Instance().OnPlayerTextEmote(player, textEmote, emoteNum, guid);
    }
};

class npcbot_banter_worldscript : public WorldScript
{
public:
    npcbot_banter_worldscript() : WorldScript("npcbot_banter_worldscript") {}

    void OnUpdate(uint32 diff) override
    {
        NpcBotBanter::BanterMgr::Instance().OnWorldUpdate(diff);
    }
};

void AddSC_npcbot_banter()
{
    new npcbot_banter_playerscript();
    new npcbot_banter_worldscript();
}
