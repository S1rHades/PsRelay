# PSRelay's streaming engine: libchiaki (protocol) + FFmpeg (decode) + libplacebo (Vulkan presenting).
cmake_minimum_required(VERSION 3.16)
project(psrelay-engine C CXX)

set(CHIAKI_SRC "" CACHE PATH "chiaki-ng source tree (for libchiaki)")
if(NOT EXISTS "${CHIAKI_SRC}/lib/CMakeLists.txt")
	message(FATAL_ERROR "Set CHIAKI_SRC to a chiaki-ng checkout (with submodules)")
endif()

# Only libchiaki: no Qt GUI, CLI or tests.
foreach(opt CHIAKI_ENABLE_GUI CHIAKI_ENABLE_CLI CHIAKI_ENABLE_TESTS CHIAKI_ENABLE_STEAM_SHORTCUT CHIAKI_ENABLE_BOREALIS CHIAKI_ENABLE_ANDROID)
	set(${opt} OFF CACHE BOOL "" FORCE)
endforeach()
foreach(opt CHIAKI_ENABLE_SETSU CHIAKI_ENABLE_STEAMDECK_NATIVE CHIAKI_ENABLE_SPEEX CHIAKI_ENABLE_PI_DECODER)
	set(${opt} OFF CACHE STRING "" FORCE)
endforeach()
set(CHIAKI_ENABLE_FFMPEG_DECODER ON CACHE STRING "" FORCE)
add_subdirectory("${CHIAKI_SRC}" chiaki-ng EXCLUDE_FROM_ALL)

find_package(PkgConfig REQUIRED)
pkg_check_modules(PLACEBO REQUIRED IMPORTED_TARGET libplacebo>=7.349.0)
pkg_check_modules(LIBAV REQUIRED IMPORTED_TARGET libavcodec libavutil)
pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)  # sound and controllers
pkg_check_modules(OPUS REQUIRED IMPORTED_TARGET opus)  # the microphone self-test (libchiaki uses it too)
find_package(Vulkan REQUIRED)

add_executable(psrelay-engine WIN32 psrelay_engine.c psrelay_engine.rc)
target_include_directories(psrelay-engine PRIVATE ${Vulkan_INCLUDE_DIRS})
target_link_libraries(psrelay-engine PRIVATE chiaki-lib PkgConfig::PLACEBO PkgConfig::LIBAV PkgConfig::SDL2 PkgConfig::OPUS dwmapi)
set_property(TARGET psrelay-engine PROPERTY C_STANDARD 11)
