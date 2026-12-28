#!/usr/bin/env python3
"""插件中心索引门禁：plugins.json 的完整性 / 唯一性 / 约定校验。

N-SEC-001（M1 起）：plugins.json 带 detached 签名（.minisig）时必须可被
内置公钥验过 —— 公钥唯一事实源 = 主仓 ChannelSignatureVerifier.kt
TRUSTED_KEYS（此处常量与其同步；轮换走双公钥：新增不替换）。签名缺失
= 首签落地前常态（sync_index.py 材料可用时幂等补签）→ 告警不阻断；
签名存在但验不过 → fail-closed（索引被改/公钥不匹配）。

hubVersion 0.4.0 增量（DC-100 §5 / SRS-102 FR-004 / ADR-100 D-4）：
  - 恰好 4 个活跃引擎级插件（虚拟机已收编归档，Linux 插件入位；
    2026-12-26 手机变服务器 —— 依赖 Linux 运行环境的瘦客户端 —— 入位）；
  - depends 逐条校验：指向存在且未归档的 id、capability 必须命中被依赖
    方 provides[]、versionRange 合法区间形态、optional=false 时 reason 非空；
  - 瘦客户端（声明 depends 而无 provides）不得出现 shizuku 声明
    （授权收敛至 Linux 插件唯一持有方，APP-100 FR-001）；
  - provides / capabilities / assetChannel 形态校验；
  - 归档 id 一律拒收（含 abyss-plugin-virtual-machine）；
  - C-04（2026-12-08）：README 插件矩阵 ↔ plugins.json 零漂移 —— 矩阵
    必须覆盖全部活跃引擎 id，且不得出现归档 id（矩阵曾仍指向已归档的
    abyss-plugin-virtual-machine 而索引第三位是 abyss-plugin-linux）。

hubVersion 0.6.0 增量（Abyss Substratum M0 · DC-024 `abyss-extension-v1`）：
  - 透传 plugin.json v3 的 manifestVersion / negotiation / extensions[]；
  - 扩展声明逐条校验：类型白名单（封顶 10 种）、槽位白名单（6 个）与
    「槽位接受该类型」、id 全局唯一、requiresFeatures ∈ 特性全集、
    requiresCapabilities 必须命中索引内某个插件的 provides —— 宿主
    ExtensionRegistry 的仲裁前提是「声明本身合法」，坏声明在索引侧点名，
    不带病下发；
  - hubVersion 只接受 0.6.0（0.5.0 仅在索引滚动过渡期被接受，已收口）；
  - `apk.releaseTag` ↔ `version`：已发布条目下发的安装包必须就是本条目声明的版本。
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import minisign_py

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
REPO = re.compile(r"^abyss-tool/abyss-plugin-[a-z0-9]+(-[a-z0-9]+)*$")
CHANNEL = re.compile(
    r"^https://raw\.githubusercontent\.com/abyss-tool/abyss-plugin-[a-z0-9-]+/main/patches/index\.json$"
)
ASSET_CHANNEL = re.compile(
    r"^https://raw\.githubusercontent\.com/abyss-tool/abyss-plugin-[a-z0-9-]+/main/assets/index\.json$"
)
CAPABILITY_ID = re.compile(r"^[a-z0-9-]+-v[0-9]+$")
VERSION_RANGE = re.compile(r"^>=\d+\.\d+\.\d+(\s+<\d+\.\d+\.\d+)?$")
REQUIRED = ("id", "name", "repo", "category", "version", "minApp", "summary")
# ── hubVersion 0.6.0：abyss-extension-v1 扩展声明（与 abyss-plugin-linux
#    tools/extension_point_lint.py、主仓 core:plugin ExtensionRegistry 逐项镜像；
#    新增类型 / 槽位须三侧同步并走 ADR）────────────────────────────────
HUB_VERSIONS = ("0.6.0",)  # 0.5.0 仅在索引滚动过渡期被接受；主线索引已是 0.6.0，收口为单一形态
EXTENSION_TYPES = (
    "NAV_ENTRY", "WORKSPACE_PANEL", "TERMINAL_BACKEND", "FILE_SYSTEM", "DISPLAY_BRIDGE",
    "PORT_FORWARDER", "SNAPSHOT_STORE", "TASK_STEP", "SETTINGS_SECTION", "THEME_CONTRIB",
)
EXTENSION_SLOTS = {
    "nav": (("NAV_ENTRY",), 8),
    "workspace": (("WORKSPACE_PANEL", "DISPLAY_BRIDGE"), 12),
    "panel": (("WORKSPACE_PANEL", "FILE_SYSTEM", "SNAPSHOT_STORE"), 12),
    "terminal": (("TERMINAL_BACKEND",), 4),
    "settings": (("SETTINGS_SECTION", "THEME_CONTRIB"), 16),
    "service": (("PORT_FORWARDER", "TASK_STEP"), 32),
}
FEATURES = (
    "EXEC", "PTY", "FILE_IO", "PKG_INSTALL", "PORT_FORWARD", "VNC", "SNAPSHOT",
    "RESIDENT_SESSION", "REAL_KERNEL", "PRIVATE_NETSTACK", "SERVICE_LIFECYCLE",
)
EXTENSION_ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*(\.[a-z0-9]+(-[a-z0-9]+)*)*$")
EXTENSION_REQUIRED = ("id", "type", "provides", "slot", "version")
NEGOTIATION_POLICIES = ("STRICT", "DEGRADE", "PROVISIONAL")
CATEGORIES = {"terminal", "system", "sandbox", "disguise", "media",
              "automation", "desktop", "network", "data", "tools", "dev"}
# 归档仓库（v0.8.0 大内置化 13 仓 + ADR-100 D-4 虚拟机收编）—— 不得再入位
ARCHIVED_IDS = {
    "abyss-plugin-terminal", "abyss-plugin-python-lab", "abyss-plugin-sandbox",
    "abyss-plugin-media-lab", "abyss-plugin-network-guard", "abyss-plugin-backup",
    "abyss-plugin-qr-craft", "abyss-plugin-island", "abyss-plugin-wallpaper",
    "abyss-plugin-shizuku-kit", "abyss-plugin-app-manager", "abyss-plugin-automation",
    "abyss-plugin-disguise", "abyss-plugin-virtual-machine",
}
ACTIVE_ENGINE_IDS = {
    "abyss-plugin-app-builder",   # 瘦客户端（构建编排）
    "abyss-plugin-virus-guard",   # 病毒特征引擎
    "abyss-plugin-linux",         # Linux 底座引擎（linux-runtime-v1 唯一提供方）
    "abyss-plugin-phone-server",  # 瘦客户端（手机变服务器 · 依赖 linux-runtime-v1 常驻进程）
}

errors = []


def fail(msg):
    errors.append(msg)


# ── C-04：README 插件矩阵 ↔ plugins.json 零漂移 ────────────────────────
# README 缺失（如在临时目录跑门禁）时跳过 —— 仓库内恒存在。
_readme = Path("README.md")
if _readme.is_file():
    _text = _readme.read_text(encoding="utf-8")
    _m = re.search(r"## 插件矩阵.*?(?=\n## |\n> \*\*已内置化)", _text, re.DOTALL)
    _matrix_ids = set(re.findall(r"`(abyss-plugin-[a-z0-9-]+)`", _m.group(0))) if _m else set()
    for _pid in ACTIVE_ENGINE_IDS:
        if _pid not in _matrix_ids:
            fail(f"README 插件矩阵缺活跃引擎 id → {_pid}（C-04：矩阵与索引零漂移）")
    _leaked = _matrix_ids & ARCHIVED_IDS
    if _leaked:
        fail(f"README 插件矩阵出现归档 id → {sorted(_leaked)}（应指向活跃引擎，C-04）")


# ── N-SEC-001：plugins.json detached 签名断言（存在必可验；缺失告警）──
TRUSTED_PUBKEYS = [
    """
    untrusted comment: Abyss-Tools manifest signing public key (meng4117222)
    RWRx16ORC4gsdxs6DsnctDYagiRptPX1NgFcVpQNYqh/BXGhPAHebh3B
    """,
]
_index = Path("plugins.json")
_sig = Path("plugins.json.minisig")
if _sig.exists():
    _raw = _index.read_bytes()
    _sig_text = _sig.read_text(encoding="utf-8")
    if not any(minisign_py.verify(pk, _sig_text, _raw) for pk in TRUSTED_PUBKEYS):
        fail("plugins.json.minisig 验签失败 —— 索引字节与签名不配对（公钥不匹配或索引被改）")
    else:
        print("[hub-ci] ✓ plugins.json detached 签名验签通过")
else:
    print("[hub-ci] ⚠ plugins.json.minisig 尚未产出 —— 首签落地前常态（sync_index.py "
          "在 RELEASE_SIGNING_KEY secret 配置后幂等补签；不阻断本轮门禁）")

data = json.loads(Path("plugins.json").read_text(encoding="utf-8"))
if data.get("schema") != "abyss-plugin-index-v1":
    fail("plugins.json.schema 应为 abyss-plugin-index-v1")
if data.get("hubVersion") not in HUB_VERSIONS:
    fail(f"plugins.json.hubVersion 应为 {' / '.join(HUB_VERSIONS)}（0.6.0 起透传扩展声明）→ {data.get('hubVersion')!r}")
plugins = data.get("plugins", [])
if len(plugins) != len(ACTIVE_ENGINE_IDS):
    fail(f"插件中心应恰好登记 {len(ACTIVE_ENGINE_IDS)} 个活跃引擎级插件（当前 {len(plugins)}）—— 位次与 ACTIVE_ENGINE_IDS 白名单一一对应（SRS-102 FR-004；2026-12-26 起含手机变服务器）")

ids = set()
provides_map: dict[str, set[str]] = {}
for p in plugins:
    where = f"plugins.json[{p.get('id')}]"
    for field in REQUIRED:
        if not p.get(field):
            fail(f"{where}: 缺少必填字段 {field}")
    pid = p.get("id", "")
    if pid in ids:
        fail(f"{where}: id 重复")
    ids.add(pid)
    if pid in ARCHIVED_IDS:
        fail(f"{where}: 归档 id 不得再入位（HUB-014 / SRS-004 FR-005）")
    if pid not in ACTIVE_ENGINE_IDS:
        fail(f"{where}: 引擎级插件位次外的新条目需先过 SRS-102 承载形态评审 → {pid!r}")
    if not REPO.match(p.get("repo", "")):
        fail(f"{where}: repo 形态非法 → {p.get('repo')!r}")
    if not p.get("repo", "").endswith(pid):
        fail(f"{where}: repo 末段应等于插件 id")
    if p.get("category") not in CATEGORIES:
        fail(f"{where}: category 非法 → {p.get('category')!r}")
    for key in ("version", "minApp"):
        if not SEMVER.match(p.get(key, "")):
            fail(f"{where}: {key} 非法 SemVer → {p.get(key)!r}")
    if not CHANNEL.match(p.get("patchChannel", "")):
        fail(f"{where}: patchChannel 形态非法 → {p.get('patchChannel')!r}")
    if p.get("apk") is not None and not p["apk"].get("url"):
        fail(f"{where}: apk.url 缺失")
    # ── hubVersion 0.5.0：APK 类插件包名（可选；宿主动态登记消费方的依据）──
    pkg_name = p.get("packageName")
    if pkg_name is not None:
        if not isinstance(pkg_name, str) or not re.fullmatch(r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+", str(pkg_name)):
            fail(f"{where}: packageName 形态非法 → {pkg_name!r}")

    # ── N-APR-001（DC-026）：外观跟随声明（可选；有声明才校验）──────
    appearance = p.get("appearance")
    if appearance is not None and appearance != "abyss-appearance-v1":
        fail(f"{where}: appearance 应为 abyss-appearance-v1 → {appearance!r}")

    # ── T6(N-EXP-001)透明度可选字段校验(有声明才校验)──────────
    _ANTI = {"Root", "Accessibility", "Network", "Experimental"}
    af = p.get("antiFeatures")
    if af is not None:
        if not isinstance(af, list) or any(a not in _ANTI for a in af):
            fail(f"{where}: antiFeatures 应为 {_ANTI} 的子集 → {af!r}")
    sig = p.get("signatureSha256")
    if sig is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", str(sig)):
        fail(f"{where}: signatureSha256 应为 64 位 hex → {sig!r}")
    cl = p.get("changelogUrl")
    if cl is not None and not str(cl).startswith("https://"):
        fail(f"{where}: changelogUrl 应为 https → {cl!r}")
    if p.get("apk") is not None:
        sha = p["apk"].get("sha256")
        if not isinstance(sha, str) or not re.match(r"^[0-9a-fA-F]{64}$", sha):
            fail(f"{where}: apk.sha256 缺失或非 64 位十六进制 → {sha!r}")
        # ── hubVersion 0.6.0：下发的 APK 必须就是本条目声明的版本 ──────────
        #    apk.releaseTag 由聚合器取自 Release 本身；与 version 对不上即拒收
        #    （索引被手改 / 聚合器回归时的索引内兜底，不依赖联网核对）。
        tag = p["apk"].get("releaseTag")
        if not isinstance(tag, str) or not tag:
            fail(f"{where}: apk.releaseTag 缺失（聚合器应带上资产所属 Release 的 tag）")
        else:
            tag_version = tag[1:] if tag[:1] in ("v", "V") else tag
            if tag_version != p.get("version"):
                fail(f"{where}: apk.releaseTag({tag}) 与 version({p.get('version')}) 不一致 —— "
                     "下发的安装包不是本条目声明的版本")
    shizuku = p.get("shizuku")
    if shizuku is not None:
        if not isinstance(shizuku, dict):
            fail(f"{where}: shizuku 应为对象（ownAuth + reason）")
        elif shizuku.get("ownAuth") is not True:
            fail(f"{where}: shizuku.ownAuth 声明即独立授权，必须为 true")
        elif not shizuku.get("reason") or len(shizuku.get("reason", "")) < 10:
            fail(f"{where}: shizuku.reason 缺失或过短 —— 需向用户解释单独授权原因")

    # ── v2 字段：minHost / provides / capabilities / assetChannel ────────
    min_host = p.get("minHost", 1)
    if not isinstance(min_host, int) or min_host < 1:
        fail(f"{where}: minHost 应为正整数 → {min_host!r}")
    provides = p.get("provides")
    if provides is not None:
        if not isinstance(provides, list) or not provides:
            fail(f"{where}: provides 应为非空数组")
        else:
            caps = set()
            for item in provides:
                if not isinstance(item, dict):
                    fail(f"{where}: provides 条目应为对象 → {item!r}")
                    continue
                cap = item.get("capability", "")
                if not CAPABILITY_ID.match(cap):
                    fail(f"{where}: provides.capability 形态非法 → {cap!r}")
                if cap in caps:
                    fail(f"{where}: provides.capability 重复 → {cap!r}")
                caps.add(cap)
                if item.get("since") is not None and not SEMVER.match(str(item.get("since"))):
                    fail(f"{where}: provides[{cap}].since 非法 SemVer → {item.get('since')!r}")
                if not isinstance(item.get("stable", True), bool):
                    fail(f"{where}: provides[{cap}].stable 应为布尔")
            provides_map[pid] = caps
    asset_channel = p.get("assetChannel")
    if asset_channel is not None and not ASSET_CHANNEL.match(asset_channel):
        fail(f"{where}: assetChannel 应为成员仓 assets/index.json 的 raw URL → {asset_channel!r}")
    capabilities = p.get("capabilities")
    if capabilities is not None and not isinstance(capabilities, dict):
        fail(f"{where}: capabilities 应为对象（能力 id → 描述）")
    if capabilities is not None and isinstance(capabilities, dict):
        for cap, desc in capabilities.items():
            if not CAPABILITY_ID.match(cap):
                fail(f"{where}: capabilities 键形态非法 → {cap!r}")
            if not isinstance(desc, dict):
                fail(f"{where}: capabilities[{cap}] 应为对象")
                continue
            if cap in provides_map.get(pid, set()):
                domains = desc.get("domains")
                if not isinstance(domains, list) or {"PROOT_USERLAND", "QEMU_VM"} - {d.get("id") for d in domains if isinstance(d, dict)}:
                    fail(f"{where}: capabilities[{cap}].domains 必须同时含 PROOT_USERLAND 与 QEMU_VM（A-1 双执行域假设）")
                auth = desc.get("auth")
                if not isinstance(auth, dict) or auth.get("mediator") != "PluginBroker":
                    fail(f"{where}: capabilities[{cap}].auth.mediator 必须为 PluginBroker（插件间永不直连）")
                ttl = auth.get("grantTtlSec") if isinstance(auth, dict) else None
                if not isinstance(ttl, int) or not (0 < ttl <= 300):
                    fail(f"{where}: capabilities[{cap}].auth.grantTtlSec 应 ≤300 → {ttl!r}")

# ── hubVersion 0.6.0：扩展声明逐条校验（宿主仲裁的前提是声明本身合法）────
def validate_extension_declarations(entry: dict, provided: set[str]) -> None:
    where = f"plugins.json[{entry.get('id')}]"
    negotiation = entry.get("negotiation")
    if negotiation is not None and negotiation not in NEGOTIATION_POLICIES:
        fail(f"{where}: negotiation 应为 STRICT / DEGRADE / PROVISIONAL → {negotiation!r}")
    manifest_version = entry.get("manifestVersion")
    if manifest_version is not None and (not isinstance(manifest_version, int) or isinstance(manifest_version, bool)
                                         or manifest_version != 3):
        fail(f"{where}: manifestVersion 应为 3 → {manifest_version!r}")
    extensions = entry.get("extensions")
    if extensions is None:
        return
    if not isinstance(extensions, list):
        fail(f"{where}: extensions 应为数组（abyss-extension-v1）")
        return
    if extensions and manifest_version != 3:
        fail(f"{where}: 声明了 extensions 就必须带 manifestVersion=3（plugin.json v3）")
    per_slot: dict[str, int] = {}
    for i, item in enumerate(extensions):
        loc = f"{where}.extensions[{i}]"
        if not isinstance(item, dict):
            fail(f"{loc}: 应为对象 → {item!r}")
            continue
        for field in EXTENSION_REQUIRED:
            if not item.get(field):
                fail(f"{loc}: 缺少必填字段 {field}")
        ext_id = str(item.get("id", ""))
        if ext_id and not EXTENSION_ID.match(ext_id):
            fail(f"{loc}: id 形态非法 → {ext_id!r}（推荐以插件 id 为前缀）")
        if ext_id in _EXTENSION_IDS:
            fail(f"{loc}: id 重复 → {ext_id}（X_EXT_DUPLICATE_ID，扩展点 id 全局唯一）")
        _EXTENSION_IDS.add(ext_id)
        ext_type = item.get("type")
        if ext_type not in EXTENSION_TYPES:
            fail(f"{loc}: type 未登记 → {ext_type!r}（X_EXT_TYPE_UNKNOWN，白名单封顶 10 种）")
        slot = item.get("slot")
        if not isinstance(slot, str) or slot not in EXTENSION_SLOTS:
            fail(f"{loc}: slot 不在槽位白名单 → {slot!r}（X_EXT_SLOT_DENIED）")
        elif ext_type in EXTENSION_TYPES and ext_type not in EXTENSION_SLOTS[slot][0]:
            fail(f"{loc}: 槽位 {slot} 不接受类型 {ext_type}（X_EXT_SLOT_DENIED）")
        else:
            per_slot[slot] = per_slot.get(slot, 0) + 1
        provides = item.get("provides")
        if not isinstance(provides, str) or not provides.strip():
            fail(f"{loc}: provides 应为非空字符串")
        if not SEMVER.match(str(item.get("version", ""))):
            fail(f"{loc}: version 非法 SemVer → {item.get('version')!r}")
        features = item.get("requiresFeatures", [])
        if not isinstance(features, list) or any(f not in FEATURES for f in features):
            fail(f"{loc}: requiresFeatures 含未登记特性 → {features!r}")
        caps = item.get("requiresCapabilities", [])
        if not isinstance(caps, list) or any(not isinstance(c, str) or not CAPABILITY_ID.match(c) for c in caps):
            fail(f"{loc}: requiresCapabilities 应为能力 id 数组 → {caps!r}")
        else:
            missing = sorted(set(caps) - provided)
            if missing:
                fail(f"{loc}: requiresCapabilities 未命中索引内任何插件的 provides → {missing}（X_EXT_UNAVAILABLE）")
        rank = item.get("rank", 0)
        if not isinstance(rank, int) or isinstance(rank, bool) or not 0 <= rank <= 1000:
            fail(f"{loc}: rank 应为 0..1000 的整数 → {rank!r}")
        min_host_api = item.get("minHostApi", 3)
        if not isinstance(min_host_api, int) or isinstance(min_host_api, bool) or min_host_api < 1:
            fail(f"{loc}: minHostApi 应为正整数 → {min_host_api!r}")
        for field, limit in (("title", 40), ("iconKey", 64), ("activity", 255)):
            value = item.get(field, "")
            if not isinstance(value, str) or len(value) > limit:
                fail(f"{loc}: {field} 应为 ≤{limit} 字符的字符串 → {value!r}")
    for slot, count in per_slot.items():
        if count > EXTENSION_SLOTS[slot][1]:
            fail(f"{where}: 槽位 {slot} 声明 {count} 个扩展点，超过上限 {EXTENSION_SLOTS[slot][1]}（X_EXT_SLOT_FULL）")


_EXTENSION_IDS: set[str] = set()
_ALL_PROVIDED: set[str] = set().union(*provides_map.values()) if provides_map else set()
for _p in plugins:
    validate_extension_declarations(_p, _ALL_PROVIDED)

# ── depends 逐条校验（依赖解析事实源，宿主运行时二次校验）────────────────
for p in plugins:
    where = f"plugins.json[{p.get('id')}]"
    depends = p.get("depends")
    if depends is None:
        continue
    if not isinstance(depends, list) or not depends:
        fail(f"{where}: depends 应为非空数组（或省略）")
        continue
    if p.get("provides"):
        fail(f"{where}: 提供方不得同时声明 depends（引擎角色单一化，当前无级联场景）")
    # 瘦客户端不得持有 Shizuku 授权（APP-100 FR-001 / LIN-005 FR-002）
    if p.get("shizuku") is not None:
        fail(f"{where}: 声明 depends 的瘦客户端不得出现 shizuku —— 授权收敛至 Linux 插件唯一持有方")
    for item in depends:
        if not isinstance(item, dict):
            fail(f"{where}: depends 条目应为对象 → {item!r}")
            continue
        dep_id = item.get("pluginId", "")
        if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)+$", dep_id):
            fail(f"{where}: depends[].pluginId 形态非法 → {dep_id!r}")
            continue
        if dep_id in ARCHIVED_IDS:
            fail(f"{where}: depends 指向归档 id → {dep_id}（索引 CI 直接拒收，DC-100 §3）")
        if dep_id not in ids:
            fail(f"{where}: depends 指向不存在的条目 → {dep_id}（E_DEP_MISSING）")
        cap = item.get("capability", "")
        if not CAPABILITY_ID.match(cap):
            fail(f"{where}: depends[{dep_id}].capability 形态非法 → {cap!r}")
        elif dep_id in provides_map and cap not in provides_map[dep_id]:
            fail(f"{where}: depends[{dep_id}].capability({cap}) 未命中被依赖方 provides → {sorted(provides_map[dep_id])}（E_CAPABILITY_MISMATCH）")
        vr = item.get("versionRange", "")
        if not VERSION_RANGE.match(vr):
            fail(f"{where}: depends[{dep_id}].versionRange 应为 SemVer 区间（如 >=0.2.0 <1.0.0）→ {vr!r}")
        if item.get("optional") is False and (not item.get("reason") or len(item.get("reason", "")) < 10):
            fail(f"{where}: depends[{dep_id}].optional=false 时 reason 必填且 ≥10 字符（DC-100 §3）")
        if item.get("optional") is True:
            fail(f"{where}: depends[{dep_id}].optional=true 仅为过渡期形态 —— 收口后一律 fail-closed（ADR-100 §5）")

if errors:
    print(f"[hub-ci] ✗ {len(errors)} 处校验失败：", file=sys.stderr)
    for e in errors:
        print(f"  - {e}", file=sys.stderr)
    sys.exit(1)
_ext_count = sum(len(p.get("extensions") or []) for p in plugins)
print(f"[hub-ci] ✓ 插件索引校验通过（{len(plugins)} 个活跃引擎级插件 · hubVersion {data.get('hubVersion')} · "
      f"依赖图无环且指向未归档 id · {_ext_count} 个扩展声明）")
