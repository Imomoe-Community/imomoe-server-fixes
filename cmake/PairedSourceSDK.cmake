# SPDX-License-Identifier: AGPL-3.0-or-later

foreach(required_var SERVER_FIXES_PLUGIFY_INCLUDE_DIR SERVER_FIXES_S2SDK_GENERATED_INCLUDE_DIR
	SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR SERVER_FIXES_SOURCE_SDK_BUILD_DIR SERVER_FIXES_SOURCE_SDK_LIBRARY_DIR
	SERVER_FIXES_SOURCE_SDK_PROTO_INCLUDE_DIR)
	if(NOT IS_DIRECTORY "${${required_var}}")
		message(FATAL_ERROR "${required_var} must point to its matching SDK include, build or library directory")
	endif()
endforeach()

file(REAL_PATH "${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}/.." source_sdk_root)
get_filename_component(paired_s2sdk_source_root "${source_sdk_root}/../.." ABSOLUTE)
file(REAL_PATH "${SERVER_FIXES_SOURCE_SDK_BUILD_DIR}" configured_sdk_build_dir)
set(source_sdk_cache "${configured_sdk_build_dir}/CMakeCache.txt")
if(NOT EXISTS "${source_sdk_cache}")
	message(FATAL_ERROR "SERVER_FIXES_SOURCE_SDK_BUILD_DIR must contain CMakeCache.txt from the paired SDK build")
endif()
file(STRINGS "${source_sdk_cache}" source_sdk_cache_entries REGEX "^sourcesdk_SOURCE_DIR:STATIC=")
if(NOT source_sdk_cache_entries)
	message(FATAL_ERROR "The selected SDK build cache does not identify its SourceSDK source directory")
endif()
string(REGEX REPLACE "^sourcesdk_SOURCE_DIR:STATIC=" "" source_sdk_cached_root "${source_sdk_cache_entries}")
file(REAL_PATH "${source_sdk_cached_root}" configured_source_sdk_root)
if(NOT configured_source_sdk_root STREQUAL source_sdk_root)
	message(FATAL_ERROR "SERVER_FIXES_SOURCE_SDK_BUILD_DIR was not configured from the supplied matching SourceSDK source tree")
endif()

file(REAL_PATH "${SERVER_FIXES_SOURCE_SDK_PROTO_INCLUDE_DIR}" configured_proto_dir)
file(REAL_PATH "${configured_sdk_build_dir}/external/sourcesdk/protos" expected_proto_dir)
if(NOT configured_proto_dir STREQUAL expected_proto_dir)
	message(FATAL_ERROR "SERVER_FIXES_SOURCE_SDK_PROTO_INCLUDE_DIR must be external/sourcesdk/protos from SERVER_FIXES_SOURCE_SDK_BUILD_DIR")
endif()

if(WIN32)
	set(source_sdk_lib_platform win64)
	set(tier0_filename tier0.lib)
else()
	set(source_sdk_lib_platform linuxsteamrt64)
	set(tier0_filename libtier0.so)
endif()
file(REAL_PATH "${source_sdk_root}/lib/${source_sdk_lib_platform}" expected_library_dir)
file(REAL_PATH "${SERVER_FIXES_SOURCE_SDK_LIBRARY_DIR}" configured_library_dir)
if(NOT configured_library_dir STREQUAL expected_library_dir)
	message(FATAL_ERROR "SERVER_FIXES_SOURCE_SDK_LIBRARY_DIR must be lib/${source_sdk_lib_platform} from the matching SourceSDK source tree")
endif()

# Derive the library paths anew on each configure so switching pairs cannot reuse old paths.
if(WIN32 AND DEFINED SERVER_FIXES_TIER0_IMPORT_LIBRARY AND NOT "${SERVER_FIXES_TIER0_IMPORT_LIBRARY}" STREQUAL "")
	if(NOT EXISTS "${SERVER_FIXES_TIER0_IMPORT_LIBRARY}" OR IS_DIRECTORY "${SERVER_FIXES_TIER0_IMPORT_LIBRARY}")
		message(FATAL_ERROR "SERVER_FIXES_TIER0_IMPORT_LIBRARY must name an existing import library: ${SERVER_FIXES_TIER0_IMPORT_LIBRARY}")
	endif()
	set(tier0_library "${SERVER_FIXES_TIER0_IMPORT_LIBRARY}")
else()
	set(tier0_library "${configured_library_dir}/${tier0_filename}")
	if(NOT EXISTS "${tier0_library}")
		message(FATAL_ERROR "The matching SourceSDK library directory is missing ${tier0_library}")
	endif()
endif()
set(source_sdk_archive_dir "${configured_sdk_build_dir}/external/sourcesdk")
foreach(archive IN ITEMS tier0_perproject math)
	set(archive_filename "${CMAKE_STATIC_LIBRARY_PREFIX}${archive}${CMAKE_STATIC_LIBRARY_SUFFIX}")
	set(archive_path "${source_sdk_archive_dir}/${archive_filename}")
	if(NOT EXISTS "${archive_path}")
		set(archive_path "${source_sdk_archive_dir}/Release/${archive_filename}")
	endif()
	if(NOT EXISTS "${archive_path}")
		message(FATAL_ERROR "The matching SourceSDK build is missing ${archive_filename} in ${source_sdk_archive_dir} or its Release subdirectory")
	endif()
	set(${archive}_library "${archive_path}")
endforeach()

set(source_sdk_include_dirs
	"${SERVER_FIXES_SOURCE_SDK_PROTO_INCLUDE_DIR}"
	"${paired_s2sdk_source_root}/external/parallel-hashmap"
	"${source_sdk_root}/thirdparty/protobuf/src"
	"${source_sdk_root}/game/server"
	"${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}/game/server"
	"${source_sdk_root}/game/shared"
	"${source_sdk_root}/common"
	"${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}/engine"
	"${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}/entity2"
	"${source_sdk_root}/interfaces"
	"${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}/mathlib"
	"${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}/networksystem"
	"${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}"
	"${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}/steam"
	"${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}/tier0"
	"${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}/tier1"
	"${SERVER_FIXES_SOURCE_SDK_PUBLIC_INCLUDE_DIR}/kv3lib"
)
foreach(include_dir IN LISTS source_sdk_include_dirs)
	if(NOT IS_DIRECTORY "${include_dir}")
		message(FATAL_ERROR "The matched SourceSDK include directory is missing: ${include_dir}")
	endif()
endforeach()

function(server_fixes_apply_paired_sourcesdk target)
	target_include_directories(${target} SYSTEM PRIVATE ${source_sdk_include_dirs})
	if(MSVC)
		set_target_properties(${target} PROPERTIES MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
		target_compile_definitions(${target} PRIVATE
			PLATFORM_64BITS X64BITS WIN32 _WIN32 _WINDOWS
			_ALLOW_KEYWORD_MACROS __STDC_LIMIT_MACROS
			_CRT_SECURE_NO_WARNINGS=1 _CRT_SECURE_NO_DEPRECATE=1 _CRT_NONSTDC_NO_DEPRECATE=1 _CRT_NOFORCE_MANIFEST=1
			_SHARED_LIB COMPILER_MSVC COMPILER_MSVC64 CORE
			"SE_NAME=\"Counter-Strike 2\"" "SE_GAME_DIR=\"csgo\""
			CSGO=23 CS2=25 _LIB TIER1_STATIC_LIB
		)
	else()
		target_compile_definitions(${target} PRIVATE
			PLATFORM_64BITS X64BITS POSIX _LINUX LINUX _SHARED_LIB CORE
			"SE_NAME=\"Counter-Strike 2\"" "SE_GAME_DIR=\"csgo\""
			CSGO=23 CS2=25 _LIB TIER1_STATIC_LIB
			bswap_16=__bswap_16 bswap_32=__bswap_32 bswap_64=__bswap_64
			_GLIBCXX_USE_CXX11_ABI=0
		)
		target_link_options(${target} PRIVATE -static-libstdc++ -static-libgcc)
	endif()
	target_link_libraries(${target} PRIVATE "${math_library}"
		"${tier0_perproject_library}" "${tier0_library}" ${CMAKE_DL_LIBS})
endfunction()
