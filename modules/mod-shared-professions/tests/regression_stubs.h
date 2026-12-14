#ifndef SHARED_PROFESSIONS_REGRESSION_STUBS_H
#define SHARED_PROFESSIONS_REGRESSION_STUBS_H

#include <algorithm>
#include <chrono>
#include <functional>
#include <map>
#include <memory>
#include <regex>
#include <set>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

using uint16 = unsigned short;
using uint32 = unsigned int;
using Milliseconds = std::chrono::milliseconds;

struct ObjectGuid
{
    uint32 value = 0;
    ObjectGuid(uint32 v = 0) : value(v)
    {
    }
    uint32 GetCounter() const
    {
        return value;
    }
    bool operator==(ObjectGuid const&) const = default;
    bool operator<(ObjectGuid const& other) const
    {
        return value < other.value;
    }
};

namespace std
{
    template <> struct hash<ObjectGuid>
    {
        size_t operator()(ObjectGuid const& guid) const
        {
            return guid.value;
        }
    };
} // namespace std

constexpr uint32 SKILL_FIRST_AID = 129;
constexpr uint32 SKILL_COOKING = 185;
constexpr uint32 SKILL_FISHING = 356;
constexpr uint16 WORLDHOOK_ON_AFTER_CONFIG_LOAD = 1;
constexpr uint16 PLAYERHOOK_ON_LOGIN = 1;
constexpr uint16 PLAYERHOOK_ON_LOGOUT = 2;
constexpr uint16 PLAYERHOOK_ON_LEARN_SPELL = 3;
constexpr uint16 PLAYERHOOK_ON_UPDATE_SKILL = 4;
constexpr uint16 PLAYERHOOK_ON_SET_SKILL = 5;

inline bool IsPrimaryProfessionSkill(uint32 skill)
{
    static std::set<uint32> const primary = {164, 165, 171, 182, 186, 197, 202, 333, 393, 755, 773};
    return primary.contains(skill);
}

struct SkillLineEntry
{
    uint32 id;
};
struct SkillLineAbilityEntry
{
    uint32 ID, SkillLine, Spell;
};
struct SpellLearnSkillNode
{
    uint16 skill, step, value, maxvalue;
};

template <class T> struct FixtureStore
{
    std::map<uint32, T> rows;
    uint32 GetNumRows() const
    {
        return rows.empty() ? 0 : rows.rbegin()->first + 1;
    }
    T const* LookupEntry(uint32 id) const
    {
        auto itr = rows.find(id);
        return itr == rows.end() ? nullptr : &itr->second;
    }
};

inline FixtureStore<SkillLineEntry> sSkillLineStore;
inline FixtureStore<SkillLineAbilityEntry> sSkillLineAbilityStore;

struct FixtureSpellMgr
{
    std::map<uint32, SpellLearnSkillNode> ranks;
    std::multimap<uint32, SkillLineAbilityEntry const*> abilities;
    auto GetSkillLineAbilityMapBounds(uint32 spell) const
    {
        return abilities.equal_range(spell);
    }
    SpellLearnSkillNode const* GetSpellLearnSkill(uint32 spell) const
    {
        auto itr = ranks.find(spell);
        return itr == ranks.end() ? nullptr : &itr->second;
    }
};

inline FixtureSpellMgr fixtureSpellMgr;
inline FixtureSpellMgr* sSpellMgr = &fixtureSpellMgr;

class Player;
struct PlayerScript
{
    PlayerScript(char const*, std::vector<uint16>)
    {
    }
    virtual ~PlayerScript() = default;
    virtual void OnPlayerLogin(Player*)
    {
    }
    virtual void OnPlayerLogout(Player*)
    {
    }
    virtual void OnPlayerLearnSpell(Player*, uint32)
    {
    }
    virtual void OnPlayerSetSkill(Player*, uint32, uint32, uint32, uint32, uint32)
    {
    }
    virtual void OnPlayerUpdateSkill(Player*, uint32, uint32, uint32, uint32, uint32)
    {
    }
};

struct WorldScript
{
    WorldScript(char const*, std::vector<uint16>)
    {
    }
    virtual ~WorldScript() = default;
    virtual void OnAfterConfigLoad(bool)
    {
    }
};

struct FixtureConfig
{
    template <class T> T GetOption(char const*, T fallback) const
    {
        return fallback;
    }
};
inline FixtureConfig fixtureConfig;
inline FixtureConfig* sConfigMgr = &fixtureConfig;
#define LOG_INFO(...)                                                                                                  \
    do                                                                                                                 \
    {                                                                                                                  \
    } while (false)

inline PlayerScript* fixtureScript = nullptr;
inline std::map<ObjectGuid, Player*> fixturePlayers;

struct FixtureEvents
{
    std::vector<std::function<void()>> callbacks;
    template <class F> void AddEventAtOffset(F callback, Milliseconds)
    {
        callbacks.emplace_back(std::move(callback));
    }
    void Run()
    {
        auto ready = std::move(callbacks);
        callbacks.clear();
        for (auto& callback : ready)
            callback();
    }
};

struct FixtureSkill
{
    uint16 step, value, max;
    int bonus = 0;
};
struct FixtureSession
{
    uint32 account;
    uint32 GetAccountId() const
    {
        return account;
    }
};

class Player
{
  public:
    Player(uint32 guid, uint32 account = 1) : _guid(guid), _session{account}
    {
        fixturePlayers[_guid] = this;
    }
    ~Player()
    {
        fixturePlayers.erase(_guid);
    }
    ObjectGuid GetGUID() const
    {
        return _guid;
    }
    FixtureSession* GetSession()
    {
        return &_session;
    }
    bool IsInWorld() const
    {
        return inWorld;
    }
    bool HasSkill(uint32 id) const
    {
        return skills.contains(id) && skills.at(id).value;
    }
    uint16 GetSkillStep(uint32 id) const
    {
        return HasSkill(id) ? skills.at(id).step : 0;
    }
    uint16 GetPureSkillValue(uint32 id) const
    {
        return HasSkill(id) ? skills.at(id).value : 0;
    }
    uint16 GetPureMaxSkillValue(uint32 id) const
    {
        return HasSkill(id) ? skills.at(id).max : 0;
    }
    uint16 GetSkillValue(uint32 id) const
    {
        return HasSkill(id) ? static_cast<uint16>(skills.at(id).value + skills.at(id).bonus) : 0;
    }
    bool HasSpell(uint32 id) const
    {
        return spells.contains(id);
    }
    bool HasActiveSpell(uint32 id) const
    {
        return HasSpell(id) && spells.at(id);
    }
    void SetSkill(uint16 id, uint16 step, uint16 value, uint16 max)
    {
        uint16 old = GetPureSkillValue(id);
        int bonus = HasSkill(id) ? skills.at(id).bonus : 0;
        if (value)
            skills[id] = {step, value, max, bonus};
        else
            skills.erase(id);
        if (fixtureScript)
            fixtureScript->OnPlayerSetSkill(this, id, old, max, step, value);
    }
    void learnSpell(uint32 id)
    {
        if (HasActiveSpell(id))
            return;
        bool isNew = !HasSpell(id);
        spells[id] = true;
        if (auto rank = sSpellMgr->GetSpellLearnSkill(id))
        {
            if (isNew)
                SetSkill(rank->skill, rank->step, std::max(GetPureSkillValue(rank->skill), rank->value),
                         std::max(GetPureMaxSkillValue(rank->skill), rank->maxvalue));
            for (auto& [known, active] : spells)
            {
                auto other = sSpellMgr->GetSpellLearnSkill(known);
                if (other && other->skill == rank->skill && other->step < rank->step)
                    active = false;
                if (other && other->skill == rank->skill && other->step > rank->step)
                    spells[id] = false;
            }
        }
        if (fixtureScript)
            fixtureScript->OnPlayerLearnSpell(this, id);
    }

    bool inWorld = true;
    FixtureEvents m_Events;
    std::map<uint32, FixtureSkill> skills;
    std::map<uint32, bool> spells;

  private:
    ObjectGuid _guid;
    FixtureSession _session;
};

namespace ObjectAccessor
{
    inline Player* FindPlayer(ObjectGuid guid)
    {
        auto itr = fixturePlayers.find(guid);
        return itr == fixturePlayers.end() ? nullptr : itr->second;
    }
} // namespace ObjectAccessor

struct Field
{
    uint32 value;
    template <class T> T Get() const
    {
        return static_cast<T>(value);
    }
};

struct FixtureResult
{
    std::vector<std::vector<Field>> rows;
    size_t position = 0;
    Field* Fetch()
    {
        return rows.at(position).data();
    }
    bool NextRow()
    {
        return ++position < rows.size();
    }
};
using QueryResult = std::shared_ptr<FixtureResult>;

struct FixtureDatabase;
struct FixtureTransaction
{
    std::vector<std::function<void()>> writes;
    template <class... T> void Append(char const* sql, T... values);
    void Append(std::string const& sql);
    size_t GetSize() const
    {
        return writes.size();
    }
};
using CharacterDatabaseTransaction = std::shared_ptr<FixtureTransaction>;

struct FixtureDatabase
{
    std::map<std::pair<uint32, uint32>, FixtureSkill> skills;
    std::map<uint32, std::set<uint32>> spells;
    template <class... T> void Execute(char const*, T... values)
    {
        std::vector<uint32> args{static_cast<uint32>(values)...};
        if constexpr (sizeof...(T) == 5)
        {
            auto& row = skills[{args[0], args[1]}];
            row.value = std::max(row.value, static_cast<uint16>(args[2]));
            row.max = std::max(row.max, static_cast<uint16>(args[3]));
            row.step = std::max(row.step, static_cast<uint16>(args[4]));
        }
        else if constexpr (sizeof...(T) == 2)
            spells[args[0]].insert(args[1]);
    }
    QueryResult Query(char const* sql, uint32 account)
    {
        auto result = std::make_shared<FixtureResult>();
        if (std::string(sql).find("account_skills") != std::string::npos)
        {
            for (auto const& [key, skill] : skills)
                if (key.first == account)
                    result->rows.push_back({{key.second}, {skill.value}, {skill.max}, {skill.step}});
        }
        else
        {
            for (uint32 spell : spells[account])
                result->rows.push_back({{spell}});
        }
        return result->rows.empty() ? nullptr : result;
    }
    CharacterDatabaseTransaction BeginTransaction()
    {
        return std::make_shared<FixtureTransaction>();
    }
    void DirectCommitTransaction(CharacterDatabaseTransaction const& transaction)
    {
        for (auto const& write : transaction->writes)
            write();
    }
};

inline FixtureDatabase CharacterDatabase;

template <class... T> void FixtureTransaction::Append(char const* sql, T... values)
{
    writes.emplace_back(
        [sql, values...]
        {
            CharacterDatabase.Execute(sql, values...);
        });
}

inline void FixtureTransaction::Append(std::string const& sql)
{
    writes.emplace_back(
        [sql]
        {
            std::regex const pair("\\(([0-9]+),([0-9]+)\\)");
            for (auto itr = std::sregex_iterator(sql.begin(), sql.end(), pair); itr != std::sregex_iterator(); ++itr)
                CharacterDatabase.spells[std::stoul((*itr)[1])].insert(std::stoul((*itr)[2]));
        });
}

#endif
