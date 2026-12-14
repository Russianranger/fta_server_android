# mod-daily-dungeon-rewards
# Config-driven reward overrides for random dungeon reward quests.

AC_ADD_SCRIPT("${CMAKE_CURRENT_LIST_DIR}/src/mod_daily_dungeon_rewards.cpp")
AC_ADD_SCRIPT("${CMAKE_CURRENT_LIST_DIR}/src/loader.cpp")
AC_ADD_CONFIG_FILE("${CMAKE_CURRENT_LIST_DIR}/conf/daily_dungeon_rewards.conf.dist")

message("-- mod-daily-dungeon-rewards configured --")
