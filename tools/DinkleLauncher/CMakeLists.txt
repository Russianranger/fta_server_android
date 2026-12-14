cmake_minimum_required(VERSION 3.20)

project(DinklepackLauncher VERSION 1.7.0 LANGUAGES CXX)

if(WIN32)
    add_executable(DinklepackLauncher WIN32
        src/main.cpp
        src/DinklepackLauncher.rc
    )

    target_compile_definitions(DinklepackLauncher PRIVATE
        UNICODE
        _UNICODE
        WIN32_LEAN_AND_MEAN
        NOMINMAX
    )
    target_link_libraries(DinklepackLauncher PRIVATE comctl32 shell32 msimg32 ole32)

    set_source_files_properties(src/DinklepackLauncher.rc PROPERTIES
        OBJECT_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/assets/from-the-ashes.ico"
    )

    if(MSVC)
        set_property(TARGET DinklepackLauncher PROPERTY
            MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
        target_compile_options(DinklepackLauncher PRIVATE /W4 /permissive- /EHsc)
    endif()
elseif(UNIX AND NOT APPLE)
    find_package(PkgConfig REQUIRED)
    pkg_check_modules(GTK3 REQUIRED IMPORTED_TARGET gtk+-3.0)

    add_executable(DinklepackLauncher src/main_linux.cpp)
    target_link_libraries(DinklepackLauncher PRIVATE PkgConfig::GTK3)
    target_compile_options(DinklepackLauncher PRIVATE -Wall -Wextra -Wpedantic)

    # Linux desktop environments load the title-bar/task-switcher icon from a
    # PNG next to the portable launcher. It is not drawn inside the interface.
    configure_file(
        assets/from-the-ashes-icon.png
        ${CMAKE_CURRENT_BINARY_DIR}/DinklepackLauncher.png
        COPYONLY
    )
    install(TARGETS DinklepackLauncher RUNTIME DESTINATION .)
    install(FILES assets/from-the-ashes-icon.png
        DESTINATION .
        RENAME DinklepackLauncher.png
    )
else()
    message(FATAL_ERROR "DinklepackLauncher currently supports Windows and Linux.")
endif()

target_compile_features(DinklepackLauncher PRIVATE cxx_std_17)

# Explicit verification target; excluded from normal launcher builds.
if(WIN32)
    add_executable(DatabaseReadyTests EXCLUDE_FROM_ALL tests/DatabaseReadyTests.cpp)
    target_compile_features(DatabaseReadyTests PRIVATE cxx_std_17)
    target_compile_definitions(DatabaseReadyTests PRIVATE UNICODE _UNICODE WIN32_LEAN_AND_MEAN NOMINMAX)
    target_link_libraries(DatabaseReadyTests PRIVATE comctl32 shell32 msimg32 ole32)
    if(MSVC)
        set_property(TARGET DatabaseReadyTests PROPERTY MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
        target_compile_options(DatabaseReadyTests PRIVATE /W4 /permissive- /EHsc)
    endif()
endif()
