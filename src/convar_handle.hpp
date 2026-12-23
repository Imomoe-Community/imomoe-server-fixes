// Copyright (C) 2026 Mai Ooizumi
// SPDX-License-Identifier: AGPL-3.0-or-later

#pragma once

#include <cstdint>

namespace imomoe::server_fixes {

// S2SDK ConVarRef{} packs m_iAccessIndex=0xFFFF, m_iCommandIndex=0xFFFF into uint64_t 0xFFFFFFFFULL.
inline constexpr std::uint64_t kInvalidConVarHandle = 0xFFFFFFFFULL;

constexpr bool IsValidConVarHandle( std::uint64_t handle ) noexcept {
	return ( handle & 0xFFFFu ) != 0xFFFFu;
}

constexpr std::uint64_t NormalizeConVarHandle( std::uint64_t handle ) noexcept {
	return IsValidConVarHandle( handle ) ? handle : kInvalidConVarHandle;
}

} // namespace imomoe::server_fixes
