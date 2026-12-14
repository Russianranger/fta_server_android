# mod-daily-dungeon-rewards

Achievement-tiered reward overrides for AzerothCore Random Dungeon Finder reward quests.

The module keeps the original RDF reward quests untouched. During worldserver startup it clones only the configured tier reward quests, then the LFG completion path chooses the right reward quest per player based on achievement requirements. The selected reward quest is used for both the actual payout and `SMSG_LFG_PLAYER_REWARD`, so the reward window matches what the player receives.

The original quest is still marked as rewarded for daily/first-run lockout tracking when a cloned tier quest is paid out.

Configure it in `daily_dungeon_rewards.conf` after installing/copying from `conf/daily_dungeon_rewards.conf.dist`.

Example:

```ini
DailyDungeonRewards.Enable = 1

DailyDungeonRewards.Tier.0.Name = "Original"
DailyDungeonRewards.Tier.0.Priority = 0

DailyDungeonRewards.Tier.1.Name = "Naxx"
DailyDungeonRewards.Tier.1.Priority = 10
DailyDungeonRewards.Tier.1.RequiredAchievements = "NAXX_COMPLETE_ACHIEVEMENT_ID"

DailyDungeonRewards.Tier.2.Name = "Ulduar"
DailyDungeonRewards.Tier.2.Priority = 20
DailyDungeonRewards.Tier.2.RequiredAchievements = "ULDUAR_COMPLETE_ACHIEVEMENT_ID"

DailyDungeonRewards.Quest.24788.Enable = 1
DailyDungeonRewards.Quest.24788.Tier.0.InheritOriginal = 1
DailyDungeonRewards.Quest.24788.Tier.1.RewardItems = "47241:2"
DailyDungeonRewards.Quest.24788.Tier.2.RewardItems = "49426:2,47241:2"
DailyDungeonRewards.Quest.24788.Tier.2.Money = 0
```

Replace the placeholder achievement IDs with numeric achievement IDs. `RequiredAchievements` accepts comma or semicolon lists, and `MatchMode = "all"` or `"any"` controls whether every listed achievement is required.

`RewardItems` replaces `RewardItem1-4` and `RewardAmount1-4` on the tier clone when the key exists. `ChoiceItems` replaces `RewardChoiceItemID1-6` and `RewardChoiceItemQuantity1-6`. The scalar keys are `Money`, `MoneyDifficulty`, `XPDifficulty`, `Honor`, `KillHonor`, `DisplaySpell`, `Spell`, `Talents`, and `ArenaPoints`.

Config reload does not rebuild live quest/LFG caches. Restart `worldserver` after changing enabled rules.
