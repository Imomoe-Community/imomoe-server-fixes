# SPDX-License-Identifier: AGPL-3.0-or-later
cmake_minimum_required(VERSION 3.24)
project(imomoe_server_fixes LANGUAGES CXX)

option(SERVER_FIXES_POLICY_TESTS_ONLY "Build only SDK-independent policy tests" OFF)
option(SERVER_FIXES_CALLBACK_TESTS "Build focused tests against production callbacks and matching S2SDK imports" OFF)

if(NOT SERVER_FIXES_POLICY_TESTS_ONLY OR SERVER_FIXES_CALLBACK_TESTS)
	include(cmake/PairedSourceSDK.cmake)
endif()

function(server_fixes_add_policy_test target test_name source_file)
	add_executable(${target} "${source_file}")
	target_include_directories(${target} PRIVATE src)
	target_compile_features(${target} PRIVATE cxx_std_20)
	if(MSVC)
		target_compile_options(${target} PRIVATE /W4 /WX)
	else()
		target_compile_options(${target} PRIVATE -Wall -Wextra -Wconversion -Wshadow -Werror)
	endif()
	add_test(NAME ${test_name} COMMAND ${target})
endfunction()

if(SERVER_FIXES_POLICY_TESTS_ONLY)
	include(CTest)
	server_fixes_add_policy_test(server_fixes_chat_policy_test server_fixes_chat_policy tests/chat_policy_test.cpp)
	server_fixes_add_policy_test(server_fixes_chat_listener_test server_fixes_chat_listener tests/chat_listener_test.cpp)
	server_fixes_add_policy_test(server_fixes_hostage_policy_test server_fixes_hostage_policy tests/hostage_policy_test.cpp)
	server_fixes_add_policy_test(server_fixes_spawn_capacity_policy_test server_fixes_spawn_capacity_policy tests/spawn_capacity_policy_test.cpp)
	server_fixes_add_policy_test(server_fixes_spectator_compat_policy_test server_fixes_spectator_compat_policy tests/spectator_compat_policy_test.cpp)
	server_fixes_add_policy_test(server_fixes_compat_guard_policy_test server_fixes_compat_guard_policy tests/compat_guard_policy_test.cpp)
	server_fixes_add_policy_test(server_fixes_map_maintenance_policy_test server_fixes_map_maintenance_policy tests/map_maintenance_policy_test.cpp)
	server_fixes_add_policy_test(server_fixes_ramp_policy_test server_fixes_ramp_policy tests/ramp_policy_test.cpp)
	if(SERVER_FIXES_CALLBACK_TESTS)
		set(callback_test_include "${CMAKE_CURRENT_BINARY_DIR}/callback-test-include")
		file(MAKE_DIRECTORY "${callback_test_include}")
		file(WRITE "${callback_test_include}/plugin_export.h" "#pragma once\n#define PLUGIN_API\n")

		function(server_fixes_add_callback_test target test_name)
			add_executable(${target} ${ARGN}
				"${SERVER_FIXES_PLUGIFY_INCLUDE_DIR}/polyhook/polyhook.cpp"
				"${SERVER_FIXES_S2SDK_GENERATED_INCLUDE_DIR}/s2sdk/s2sdk.cpp"
			)
			target_include_directories(${target} PRIVATE src "${callback_test_include}"
				"${SERVER_FIXES_PLUGIFY_INCLUDE_DIR}" "${SERVER_FIXES_S2SDK_GENERATED_INCLUDE_DIR}")
			server_fixes_apply_paired_sourcesdk(${target})
			target_compile_features(${target} PRIVATE cxx_std_23)
			if(MSVC)
				target_compile_options(${target} PRIVATE /W4 /WX /EHsc /Zc:preprocessor)
			else()
				target_compile_options(${target} PRIVATE -Wall -Wextra -Wconversion -Wshadow -Werror)
			endif()
			add_test(NAME ${test_name} COMMAND ${target})
		endfunction()

		server_fixes_add_callback_test(server_fixes_spawn_capacity_callback_test server_fixes_spawn_capacity_callbacks
			tests/spawn_capacity_callback_test.cpp src/hostage_compat.cpp src/runtime_lifecycle.cpp src/compat_guards.cpp)
		server_fixes_add_callback_test(server_fixes_game_ban_fix_callback_test server_fixes_game_ban_fix_callbacks tests/game_ban_fix_callback_test.cpp)
		server_fixes_add_callback_test(server_fixes_native_faults_callback_test server_fixes_native_faults_callbacks
			tests/native_faults_callback_test.cpp src/ramp_movement.cpp)
	endif()
	return()
endif()

add_library(imomoe-server-fixes SHARED
	src/plugin.cpp
	src/compat_guards.cpp
	src/game_ban_fix.cpp
	src/map_maintenance.cpp
	src/native_faults.cpp
	src/ramp_movement.cpp
	src/runtime_lifecycle.cpp
	src/hostage_compat.cpp
	src/spawn_capacity.cpp
	src/spectator_compat.cpp
	"${SERVER_FIXES_PLUGIFY_INCLUDE_DIR}/polyhook/polyhook.cpp"
	"${SERVER_FIXES_S2SDK_GENERATED_INCLUDE_DIR}/s2sdk/s2sdk.cpp"
)
target_include_directories(imomoe-server-fixes PRIVATE
	"${CMAKE_CURRENT_SOURCE_DIR}/src"
	"${CMAKE_CURRENT_BINARY_DIR}/exports"
	"${SERVER_FIXES_PLUGIFY_INCLUDE_DIR}"
	"${SERVER_FIXES_S2SDK_GENERATED_INCLUDE_DIR}"
)
server_fixes_apply_paired_sourcesdk(imomoe-server-fixes)
target_compile_features(imomoe-server-fixes PRIVATE cxx_std_23)
set_target_properties(imomoe-server-fixes PROPERTIES
	OUTPUT_NAME "imomoe-server-fixes"
	LIBRARY_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/bin"
	RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/bin"
)
foreach(config DEBUG RELEASE RELWITHDEBINFO MINSIZEREL)
	set_target_properties(imomoe-server-fixes PROPERTIES
		LIBRARY_OUTPUT_DIRECTORY_${config} "${CMAKE_CURRENT_BINARY_DIR}/bin"
		RUNTIME_OUTPUT_DIRECTORY_${config} "${CMAKE_CURRENT_BINARY_DIR}/bin"
	)
endforeach()
target_compile_definitions(imomoe-server-fixes PRIVATE
	PLUGIFY_IS_DEBUG=$<CONFIG:Debug>
	PLUGIFY_IS_RELEASE=$<CONFIG:Release>
	PLUGIFY_ARCH_BITS=$<IF:$<EQUAL:${CMAKE_SIZEOF_VOID_P},8>,64,32>
	PLUGIFY_MODULE="imomoe_server_fixes"
)
include(GenerateExportHeader)
file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/exports")
set(server_fixes_cfg "${CMAKE_CURRENT_SOURCE_DIR}/configs/imomoe_server_fixes.cfg")
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${server_fixes_cfg}")
file(READ "${server_fixes_cfg}" SERVER_FIXES_DEFAULT_CFG)
configure_file(src/cvar_config_defaults.hpp.in exports/cvar_config_defaults.hpp @ONLY)
generate_export_header(imomoe-server-fixes
	EXPORT_MACRO_NAME PLUGIN_API
	EXPORT_FILE_NAME "${CMAKE_CURRENT_BINARY_DIR}/exports/plugin_export.h"
)
if(MSVC)
	target_compile_options(imomoe-server-fixes PRIVATE /W4 /WX /EHsc /Zc:preprocessor /utf-8)
else()
	target_compile_options(imomoe-server-fixes PRIVATE -Wall -Wextra -Wconversion -Wshadow -Werror)
endif()

file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/gamedata")
configure_file(
	"${CMAKE_CURRENT_SOURCE_DIR}/gamedata/imomoe_server_fixes.jsonc"
	"${CMAKE_CURRENT_BINARY_DIR}/gamedata/imomoe_server_fixes.jsonc"
	COPYONLY
)
configure_file(
	"${CMAKE_CURRENT_SOURCE_DIR}/imomoe_server_fixes.pplugin"
	"${CMAKE_CURRENT_BINARY_DIR}/imomoe_server_fixes.pplugin"
	COPYONLY
)
