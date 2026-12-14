cmake_minimum_required(VERSION 3.20)
project(WarframeAssetConverter LANGUAGES CXX)
set(WXL "F:/Desktop/Dinklepack/Source/WarcraftXL" CACHE PATH "WarcraftXL source checkout")
set(M2 "${WXL}/scripts/wxl-modern-assets/shared/models/m2")
add_executable(warframe_converter converter.cpp
  "${M2}/Downport.cpp" "${M2}/Animations.cpp" "${M2}/Cameras.cpp"
  "${M2}/Particles.cpp" "${M2}/Ribbons.cpp" "${M2}/Textures.cpp")
target_include_directories(warframe_converter PRIVATE "${WXL}/src" "${WXL}/scripts")
target_compile_features(warframe_converter PRIVATE cxx_std_17)
target_compile_definitions(warframe_converter PRIVATE WXL_HOST NOMINMAX)
