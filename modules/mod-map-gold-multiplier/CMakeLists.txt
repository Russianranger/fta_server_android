# mod-map-gold-multiplier
# Per-map loot gold multipliers for AzerothCore.

AC_ADD_SCRIPT("${CMAKE_CURRENT_LIST_DIR}/src/mod_map_gold_multiplier.cpp")
AC_ADD_SCRIPT("${CMAKE_CURRENT_LIST_DIR}/src/loader.cpp")
AC_ADD_CONFIG_FILE("${CMAKE_CURRENT_LIST_DIR}/conf/map_gold_multiplier.conf.dist")

message("-- mod-map-gold-multiplier configured --")
