cmake_minimum_required(VERSION 3.20)
project(CorpseLootIntegrationVerification LANGUAGES CXX)
add_executable(verify-corpse-loot IntegrationTests.cpp)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/stubs")
foreach(name IN ITEMS Bag Chat Config Creature DatabaseEnv Group Item ItemTemplate LevelingChallengeMgr Log
    LootMgr Map ObjectMgr Player ScriptMgr)
  file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/stubs/${name}.h" "#pragma once\n#include \"Fixture.h\"\n")
endforeach()
target_include_directories(verify-corpse-loot PRIVATE "${CMAKE_CURRENT_BINARY_DIR}/stubs" stubs
  "${CMAKE_CURRENT_SOURCE_DIR}/../../../src/common/Utilities")
target_compile_features(verify-corpse-loot PRIVATE cxx_std_20)
set_property(TARGET verify-corpse-loot PROPERTY MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
enable_testing()
add_test(NAME production-corpse-loot-integration COMMAND verify-corpse-loot)
