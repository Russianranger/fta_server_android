cmake_minimum_required(VERSION 3.20)
project(QuestLootPartyVerification LANGUAGES CXX)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
get_filename_component(CORE_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../../.." ABSOLUTE)
set(CORE_METHODS "${CMAKE_CURRENT_BINARY_DIR}/CoreMethods.h")
add_custom_command(OUTPUT "${CORE_METHODS}"
  COMMAND "${Python3_EXECUTABLE}" -B "${CMAKE_CURRENT_SOURCE_DIR}/extract_core.py"
    --repo "${CORE_ROOT}" --output "${CMAKE_CURRENT_BINARY_DIR}"
  DEPENDS extract_core.py
    "${CORE_ROOT}/src/server/game/Loot/LootMgr.cpp"
    "${CORE_ROOT}/src/server/game/Entities/Player/Player.cpp"
    "${CORE_ROOT}/src/server/game/Entities/Player/PlayerStorage.cpp"
  VERBATIM)
add_executable(verify-quest-loot-party IntegrationTests.cpp "${CORE_METHODS}")
file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/stubs")
foreach(name IN ITEMS Chat Config Creature GameTime Group ItemTemplate Log LootMgr ObjectMgr Player ScriptMgr
    UpdateFieldFlags)
  file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/stubs/${name}.h" "#pragma once\n#include \"Fixture.h\"\n")
endforeach()
target_include_directories(verify-quest-loot-party PRIVATE
  "${CMAKE_CURRENT_BINARY_DIR}" "${CMAKE_CURRENT_BINARY_DIR}/stubs" stubs)
target_compile_features(verify-quest-loot-party PRIVATE cxx_std_20)
set_property(TARGET verify-quest-loot-party PROPERTY MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
enable_testing()
add_test(NAME quest-loot-party-production-core-and-beams COMMAND verify-quest-loot-party)
