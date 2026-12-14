#include "mod_guildfunds.h"

GuildFundsSettings& GetGuildFundsSettings()
{
    static GuildFundsSettings settings;
    return settings;
}

GuildFundsLootScript::GuildFundsLootScript() : LootScript("GuildFundsLootScript") { }
GuildFundsPlayerScript::GuildFundsPlayerScript() : PlayerScript("GuildFundsPlayerScript") { }
GuildFundsWorldScript::GuildFundsWorldScript() : WorldScript("GuildFundsWorldScript") { }

void Addmod_guildfundsScripts()
{
    // ScriptMgr owns and deletes every typed registry independently. These
    // must remain separate allocations; one multiply inherited ScriptObject
    // is otherwise registered and deleted once per base registry.
    new GuildFundsLootScript();
    new GuildFundsPlayerScript();
    new GuildFundsWorldScript();
}
