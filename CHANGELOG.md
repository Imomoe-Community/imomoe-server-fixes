# Changelog / 更新日志

All notable changes to this project are documented in this file.
本项目的所有重要变更均记录在此文件中。

---

## [0.3.2] - 2026-12-26

### 简体中文

- **ConVar 与原生碰撞故障收尾加固**：规范化无效 ConVar 句柄返回处理，补全 `native_faults` 在停用/卸载时的清理路径；当 `RestoreEnemyCollisionMasks()` 恢复失败时保留活 trampoline 供 `OnPluginUpdate` 重试，并在 `hooks[1]` 释放时同步清空回调指针防止悬垂调用。

### English

- **ConVar & Native Collision Cleanup Hardening**: Normalized invalid ConVar handle handling and completed `native_faults` shutdown cleanup; retains the live trampoline for `OnPluginUpdate` retry when `RestoreEnemyCollisionMasks()` fails and clears the callback pointer whenever `hooks[1]` releases.

## [0.3.1] - 2026-12-18

### 简体中文

- **破坏性变更（人质所有权信号退役）**：`GetOwnedFixes()` 现固定返回 `1`（仅位 0：`chat_admission`），不再声明旧的人质所有权位，并移除旧版 `tools/migrate_config.py` 迁移脚本；并装下游插件时请同步升级至仅查询聊天准入位的版本。
- **CS2 `2000955` 双端 Gamedata 与 Win64 按名链接 `tier0.dll`**：更新 Windows x64 与 Linux x64 的 `2000955` 特征码并对可唯一匹配的 `rel32`/RIP 偏移脱敏；Windows 配对构建、打包器与 Release 工作流统一改为离线生成按名导入库（`tier0-named.lib`）并强制零 ordinal 导入校验。
- **Workshop 地图与生命周期加固**：支持 `workshop/<id>/<map>` 创意工坊地图的手动出生点持久化，按事件绑定细化 `spawn_capacity` 所有权跟踪，并统一启动失败与正常卸载的清理路径。

### English

- **Breaking change (hostage ownership signaling retired)**: `GetOwnedFixes()` now always returns `1` (bit 0: `chat_admission`) and drops the legacy hostage ownership bit; removed `tools/migrate_config.py`. Upgrade any downstream consumer that previously queried the hostage bit alongside ServerFixes `0.3.1`.
- **CS2 `2000955` Win64/Linux gamedata & named `tier0.dll` linking**: Updated Win64 and Linux x64 signatures for CS2 `2000955`, wildcarded rel32/RIP displacements where unique, and updated Windows paired builds, packaging, and the release workflow to link against an offline by-name `tier0-named.lib` import library with zero-ordinal PE validation.
- **Workshop maps & lifecycle hardening**: Added Workshop map identity support for saved spawn points, tracked `spawn_capacity` ownership per event binding, and unified cleanup across startup failures and shutdown.

---

## [0.2.1] - 2026-12-01

### 简体中文

- 从源码配对构建时，ZIP 可以输出到 SDK 工作区以外；SDK 中间产物仍留在 SDK 自己的工作区。
- 本地和发版流程使用同一个打包器，从实际 SDK 检出目录收集许可证，保留其相对路径。
- 运行时直接读取布尔 ConVar 判断功能是否开启，不再在回调里解析字符串。

### English

- Paired source builds can write the ZIP outside the SDK workspace while keeping SDK intermediates inside it.
- Local and release builds use the same packager. Third-party licenses are collected from the actual SDK checkout and keep their relative paths.
- Feature switches now read boolean ConVars directly instead of parsing strings in callbacks.

---

## [0.2.0] - 2026-11-27

### 简体中文

- **配对依赖**：使用官方 S2SDK 3.5.1 构建，移除自定义 S2SDK 导出依赖，最低运行版本为 3.4.3；PolyHook 最低运行版本提高到 2.5.9，Windows 和 Linux 均使用官方 2.5.9 验证。
- **按需兼容与防护**：新增语音检查和限流、Workshop 地图语音分流、换队限流、观察者残留活体修复，以及可选游戏封禁残留修复（`sf_game_ban_fix`）；关闭 `sv_cheats` 时清除 noclip 状态，重生后不再继承飞行，若加载可选 `imomoe_admin`（≥ 0.1.0）则仅保留其认领的当前 pawn 飞行。
- **按需原生修复与运维**：新增光束坐标、过滤器空触发者与装备预缓存默认修复，以及 Hammer ID 保留、CSTV 配额筛选、水中跳跃、单 tick 起跳上限、斜坡接缝、敌人移动碰撞跟随队友规则、KeyValues 限流、赛末换图恢复和长图时钟刷新；`spawn_capacity` 扩展至所有地图自动扩容；通过 `sf_status` 查看可用性。
- **配置与构建运维**：启动和切换不同地图时自动生成（缺失时）并加载 `game/csgo/cfg/imomoe/imomoe_server_fixes.cfg`，无需在 `server.cfg` 手动 `exec`；配对构建工具支持显式 `--work-dir`。
- **Gamedata 维护**：更新至 CS2 `26879581` 特征码，按模块验证所需原生入口和指令，不再按整份引擎映像的构建身份停用修复。

### English

- **Paired dependencies**: Build with official S2SDK 3.5.1, remove custom S2SDK export dependencies, and require at least 3.4.3 at runtime. Raise the minimum PolyHook runtime to 2.5.9; validate Windows and Linux against the official 2.5.9 release.
- **Opt-in compatibility guards**: Add voice validation and rate limiting, Workshop map speaker separation, team-switch limits, stale spectator pawn reconciliation, and optional stale GC ban cleanup (`sf_game_ban_fix`). Disabling `sv_cheats` clears noclip so it does not carry over to a respawn, while preserving noclip for the exact current pawn claimed by optional `imomoe_admin` (>= 0.1.0).
- **Opt-in native fixes and maintenance**: Add default beam, filter activator, and equipment precache fixes plus opt-in Hammer ID retention, CSTV bot quota exclusion, water jumping, one jump per tick, ramp seam handling, enemy movement collision following teammate rules, KeyValues rate limiting, match-end map recovery, and long-running map refresh; expand `spawn_capacity` to all maps. Check availability with `sf_status`.
- **Configuration and build tooling**: Auto-generate (when missing) and load `game/csgo/cfg/imomoe/imomoe_server_fixes.cfg` on startup and map changes without requiring a manual `server.cfg` `exec`; add explicit `--work-dir` support to paired build tooling.
- **Gamedata maintenance**: Update signatures for CS2 build `26879581` and verify native entry points and instructions per module rather than requiring a whole engine image to match a fixed build identity.

---

## [0.1.0] - 2026-11-18

### 简体中文

- **独立插件架构 (`imomoe_server_fixes`)**：将服务器底层修复能力独立为 C++ Plugify 插件，通过导出 `GetOwnedFixes()` 掩码（`0x3`）与下游插件协同工作，也可单独部署。
- **聊天准入拦截 (`chat_admission`)**：拦截尚未完全进入游戏（Pre-InGame）的客户端通过 `say`、`say_team` 或聊天别名通道发送的聊天指令，不影响 RCON、服务端命令及非聊天指令。
- **人质救援与背负兼容 (`hostage_compat`)**：
  - **CT 救援触发补偿**：针对自定义玩法或高负载下玩家接触救援区（`Touch`）已完成派发但原生 `CHostage_API::OnRescueZoneTouch` 未被调用的情况，在核验地图、回合、存活状态及实体句柄后执行一次性原生救援输入补偿。
  - **T 阵营背负人质**：当 `mp_only_cts_rescue_hostages` 设为 `0` 时，放开原生人质交互目标选择器的阵营检查，允许 T 阵营背起人质；禁用模块或切回 `1` 时自动还原内存补丁。
- **出生点容量扩展 (`spawn_capacity`)**：
  - 在 `de_poseidon` 上基于原生有效出生点自动为 T / CT 补足出生点实体至服务器实际 `maxplayers`，并按需同步阵营上限。
  - 当客户端因出生点容量刚完成扩展而在首次 `jointeam 2/3` 时被拒，支持安全重放一次加队请求。
  - 提供服务端控制台手动出生点工具（`sf_spawn_add`、`sf_spawn_list`、`sf_spawn_remove`、`sf_spawn_save`），支持跨地图重载持久化。
- **观察者容量同步 (`spectator_compat`)**：自动将 `mp_spectators_max` 与 `CCSGameRules::m_iSpectatorSlotCount` 对齐至服务器实际 `maxplayers`；若外部插件或管理员在运行期主动修改了这两个值，本模块会自动让出控制权并在卸载或换图时仅还原自身持有的改动。
- **状态查询与配置迁移**：新增 `sf_status` 控制台命令及 `tools/migrate_config.py` 配置迁移脚本。

### English

- **Standalone Plugin Architecture (`imomoe_server_fixes`)**: Published server-level fixes as a standalone C++ Plugify plugin exporting `GetOwnedFixes()` (`0x3`) for downstream coordination while remaining usable on its own.
- **Chat Admission (`chat_admission`)**: Blocks `say`, `say_team`, and SDK chat-alias commands from client slots that have not yet reached the `InGame` state, leaving RCON, server commands, and non-chat client commands untouched.
- **Hostage Compatibility (`hostage_compat`)**:
  - **CT Rescue Compensation**: Observes `CBaseEntity::Touch`, the pawn rescue dispatch site, and `CHostage_API::OnRescueZoneTouch`. When a valid CT carrying a hostage reaches the rescue dispatch path without entering the native hostage input handler, submits a single verified `OnRescueZoneTouch` input.
  - **T Hostage Pickup**: When `mp_only_cts_rescue_hostages` is `false`, patches the native hostage target selector's team check so Terrorists can pick up hostages, and cleanly restores the original bytes when disabled.
- **Spawn Capacity (`spawn_capacity`)**:
  - Automatically supplements `info_player_terrorist` and `info_player_counterterrorist` entities on `de_poseidon` up to the server's actual `maxplayers`, adjusting per-team maximums when needed.
  - Replays a single rejected `jointeam 2/3` command via `IServerGameClients::ClientCommand` when capacity was just expanded.
  - Provides server console commands (`sf_spawn_add`, `sf_spawn_list`, `sf_spawn_remove`, `sf_spawn_save`) to manage persistent manual spawn points per map.
- **Spectator Capacity (`spectator_compat`)**: Synchronizes `mp_spectators_max` and `CCSGameRules::m_iSpectatorSlotCount` with the server's actual `maxplayers`. Yields ownership if an external writer modifies either property during an active cycle and restores only plugin-owned values on disable, map end, or unload.
- **Diagnostics & Migration**: Added the `sf_status` console command and `tools/migrate_config.py` for legacy TOML migration.
