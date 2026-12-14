# Copyright (C) AzerothCore
#
# Module: mod-reward-all-quest-choices
#
# Grants every quest choice reward item instead of only the one selected by the player.

AC_ADD_SCRIPT("${CMAKE_CURRENT_LIST_DIR}/src/mod_reward_all_quest_choices.cpp")
AC_ADD_SCRIPT("${CMAKE_CURRENT_LIST_DIR}/src/loader_reward_all_quest_choices.cpp")

AC_ADD_CONFIG_FILE("${CMAKE_CURRENT_LIST_DIR}/conf/mod_reward_all_quest_choices.conf.dist")