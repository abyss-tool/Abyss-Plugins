#!/usr/bin/env python3
"""插件中心索引聚合器：从插件仓库群（abyss-plugin-*）重新生成 plugins.json。

数据源（每个成员仓库，main 分支）：
  1. 根 plugin.json          —— manifest（id / name / version / category / …
                                以及 hubVersion 0.4.0 起透传的 v2 字段：
                                minHost / provides / depends / capabilities /
                                assetChannel）
  2. patches/index.json      —— 补丁通道（latest 版本，容忍缺失）
  3. GitHub Releases API     —— APK 资产（url / sizeBytes / digest 摘要）；
                                无发布 → apk 保持 null（框架预览期常态）

聚合纪律：
  - 成员仓库清单是插件中心仓的注册表（本文件 REPOS）—— 新插件仓库加入
    时在此登记（docs/ADDING_PLUGINS.md 有全流程）；
  - **归档仓库不再聚合**（HUB-014）：abyss-plugin-virtual-machine 已按
    ADR-100 D-4 归档，其 QEMU 能力由 abyss-plugin-linux 的 QEMU_VM 执行
    域承接，索引随之移除（SRS-102 FR-004）；
  - 单个成员仓库拉取失败 → 保留旧索引条目并告警（不让一个坏仓库阻塞
    整个生态的索引滚动）；全部失败 → 非零退出；
  - 版本以插件仓库 plugin.json 为准（补丁通道 latest 仅用于交叉校验告警）；
  - 输出排序 (category, id) 稳定，字段与 PluginIndexEntry 契约一一对应。

凭据：GITHUB_TOKEN 环境变量（可选；API 读取公开仓库本可匿名，带上可避
免速率限制）。raw.githubusercontent.com 直读无需凭据。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import minisign_py

ORG = "abyss-tool"
# hubVersion 0.4.0 承载形态（SRS-102 / ADR-100 D-4）：
#   - abyss-plugin-linux 新引擎级插件入位（linux-runtime-v1 唯一提供方）；
#   - abyss-plugin-virtual-machine 归档（QEMU 能力收编为 QEMU_VM 执行域）；
#   - 活跃引擎级插件维持 3 个：应用构建器（瘦客户端）/ 病毒拦截 / Linux。
REPOS = [
    "abyss-plugin-app-builder",
    "abyss-plugin-virus-guard",
    "abyss-plugin-linux",
]
INDEX_PATH = "plugins.json"
# hubVersion 语义化滚动：0.3.0 → 0.4.0（索引字段增量：depends / provides /
# capabilities / assetChannel / minHost 透传，DC-100 §4）。
HUB_VERSION = "0.5.0"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
UA = "abyss-plugin-hub-sync/1.1"


def http_get(url: str, accept: str = "application/vnd.github+json", retries: int = 3) -> bytes:
    req = urllib.request.Request(url)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", accept)
    if TOKEN and "api.github.com" in url:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    last: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise
            last = e
            time.sleep(1.5 * (attempt + 1))
        except urllib.error.URLError as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"GET {url} 失败：{last}")


def fetch_json(url: str) -> dict:
    return json.loads(http_get(url).decode())


def raw(repo: str, path: str) -> str:
    return f"https://raw.githubusercontent.com/{ORG}/{repo}/main/{path}"


def latest_apk_asset(repo: str) -> dict | None:
    """该插件仓库最新 Release 的 APK 资产（无则 null）。"""
    try:
        release = fetch_json(f"https://api.github.com/repos/{ORG}/{repo}/releases/latest")
    except Exception:
        return None
    for asset in release.get("assets", []):
        name = asset.get("name", "")
        if name.endswith(".apk"):
            digest = asset.get("digest") or ""
            sha = digest.split(":", 1)[1] if digest.startswith("sha256:") else None
            return {
                "url": asset.get("browser_download_url"),
                "sizeBytes": asset.get("size", 0),
                "sha256": sha,
            }
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="插件中心索引聚合（hubVersion 0.4.0 · N-SEC-001 签名）")
    parser.add_argument("--seed-file", type=Path, default=None,
                        help="清单签名私钥（raw seed base64 单行；CI secret 原文）。"
                        "索引有变化时必填，缺失即 fail-closed 拒绝滚动")
    parser.add_argument("--pubkey-file", type=Path, default=None,
                        help="清单签名公钥文本（与客户端 TRUSTED_KEYS 一致）")
    args = parser.parse_args()

    old: dict = {}
    try:
        old = json.loads(open(INDEX_PATH, encoding="utf-8").read())
    except Exception:
        pass
    old_entries = {p.get("id"): p for p in old.get("plugins", [])}

    entries: list[dict] = []
    warnings: list[str] = []
    for repo in REPOS:
        try:
            manifest = fetch_json(raw(repo, "plugin.json"))
        except Exception as e:
            warnings.append(f"{repo}: plugin.json 拉取失败 → {e}（保留旧条目）")
            if repo in old_entries:
                entries.append(old_entries[repo])
            continue
        pid = manifest.get("id", repo)
        if pid != repo:
            warnings.append(f"{repo}: manifest.id({pid}) 与仓库名不一致")
        try:
            channel = fetch_json(raw(repo, "patches/index.json"))
            channel_latest = channel.get("latest")
        except Exception:
            channel_latest = None

        entry = {
            "id": pid,
            "name": manifest.get("name", pid),
            "repo": f"{ORG}/{repo}",
            "category": manifest.get("category", "tools"),
            "version": manifest.get("version", "0.0.0"),
            "minHost": manifest.get("minHost", 1),
            "minApp": manifest.get("minApp", "0.1.0"),
            "summary": manifest.get("summary", ""),
            "icon": manifest.get("icon"),
            "permissions": manifest.get("permissions", []),
            "apk": latest_apk_asset(repo),
            "patchChannel": raw(repo, "patches/index.json"),
            "roadmap": manifest.get("roadmap", []),
        }
        # Shizuku 独立授权声明透传（独立 APK 插件按 per-app 授权，宿主
        # 授权不继承 —— 客户端详情页据此展示单独授权引导）
        shizuku = manifest.get("shizuku")
        if isinstance(shizuku, dict):
            entry["shizuku"] = shizuku
        # ── hubVersion 0.5.0 增量：APK 类插件的 Android 包名透传（宿主
        #    据此把「包名 → 插件 id」登记进 Linux 消费方信任源，替代静态名单；
        #    manifest 缺该字段的旧插件不透传，宿主回退静态登记）──────────
        package_name = manifest.get("packageName")
        if isinstance(package_name, str) and package_name.strip():
            entry["packageName"] = package_name.strip()

        # ── hubVersion 0.4.0 增量：v2 manifest 字段透传（DC-100 §4，
        #    不手工维护 —— 宿主 PluginBroker 依赖解析的事实源）──────────
        for field in ("provides", "depends", "assetChannel"):
            value = manifest.get(field)
            if value:
                entry[field] = value
        # ── T6(N-EXP-001)透明度可选字段:manifest 有则透传,无则省略 ──
        # antiFeatures 对标 F-Droid 枚举(Root/Accessibility/Network/Experimental),
        # signatureSha256 为插件 APK 签名证书指纹(由各仓 CI 回填),changelogUrl
        # 指向插件仓 CHANGELOG.md raw(缺省按约定推导)。
        for field in ("antiFeatures", "signatureSha256"):
            value = manifest.get(field)
            if value:
                entry[field] = value
        entry["changelogUrl"] = manifest.get(
            "changelogUrl", raw(repo, "CHANGELOG.md"))
        if isinstance(manifest.get("capabilities"), dict) and manifest["capabilities"]:
            entry["capabilities"] = manifest["capabilities"]
        if channel_latest is not None and channel_latest != entry["version"]:
            warnings.append(
                f"{repo}: 补丁通道 latest({channel_latest}) 与 manifest 版本({entry['version']}) 不一致"
            )
        entries.append(entry)

    if not entries:
        print("[sync] ✗ 全部成员仓库拉取失败，保留现有索引", file=sys.stderr)
        sys.exit(1)

    entries.sort(key=lambda p: (p["category"], p["id"]))
    index = {
        "schema": "abyss-plugin-index-v1",
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hubVersion": HUB_VERSION,
        "plugins": entries,
    }

    # ── 幂等写回：与现文件语义等价则不动（避免无意义的 CI 提交）────────
    # generatedAt 不参与等价判定（每日滚动仅时间戳变化 = 无变化 → 跳过，
    # 不触发签名材料强制 —— 真实变化才需要签名与提交）。
    def normalize(obj: dict) -> dict:
        semantic = {k: v for k, v in obj.items() if k != "generatedAt"}
        return semantic

    changed = normalize(index) != normalize(old)
    sig_path = Path(INDEX_PATH + ".minisig")

    if not changed:
        print(f"[sync] 索引无变化（{len(entries)} 个插件），跳过提交")
        # ── N-SEC-001 补签：索引静止但签名缺失（首签落地前常态），或磁盘
        # 上的签名与磁盘内容不配对（rebase / 手改后的常态）—— 材料可用
        # 时幂等补签（不产生空提交）。
        def _sig_mismatch() -> bool:
            try:
                return not minisign_py.verify(
                    args.pubkey_file.read_text(encoding="utf-8"),
                    sig_path.read_text(encoding="ascii"),
                    Path(INDEX_PATH).read_bytes(),
                )
            except Exception:
                return True

        if (args.seed_file and args.pubkey_file
                and Path(INDEX_PATH).exists()
                and (not sig_path.exists() or _sig_mismatch())):
            try:
                seed, keynum, _ = minisign_py.load_seed(
                    args.seed_file.read_text(encoding="utf-8"),
                    args.pubkey_file.read_text(encoding="utf-8"),
                )
                pubkey_text = args.pubkey_file.read_text(encoding="utf-8")
                existing_raw = Path(INDEX_PATH).read_bytes()
                sig = minisign_py.sign_message(
                    seed, keynum, existing_raw,
                    "signature from abyss release key", "plugins.json")
                if not minisign_py.verify(pubkey_text, sig, existing_raw):
                    print("[sync] ✗ 补签自验失败 —— 拒绝写入", file=sys.stderr)
                    sys.exit(1)
                sig_path.write_text(sig, encoding="ascii")
                print("[sync] ✓ 首签补齐：plugins.json.minisig 已产出（本 commit 一并上库）")
            except minisign_py.MinisignError as e:
                print(f"[sync] ⚠ 补签失败（索引未变更，保持无签名态）：{e}", file=sys.stderr)
    else:
        text = json.dumps(index, ensure_ascii=False, indent=2) + "\n"
        index_raw = text.encode("utf-8")
        # ── N-SEC-001：索引有变化 → 签名材料强制（fail-closed）────────
        if not args.seed_file or not args.pubkey_file:
            print("[sync] ✗ 索引有变化但缺清单签名材料（--seed-file/--pubkey-file，"
                  "CI secret RELEASE_SIGNING_KEY）—— N-SEC-001 强制签名，拒绝滚动",
                  file=sys.stderr)
            sys.exit(1)
        try:
            seed, keynum, _ = minisign_py.load_seed(
                args.seed_file.read_text(encoding="utf-8"),
                args.pubkey_file.read_text(encoding="utf-8"),
            )
        except minisign_py.MinisignError as e:
            print(f"[sync] ✗ 签名材料校验失败：{e}", file=sys.stderr)
            sys.exit(1)
        pubkey_text = args.pubkey_file.read_text(encoding="utf-8")
        sig = minisign_py.sign_message(
            seed, keynum, index_raw, "signature from abyss release key", "plugins.json")
        if not minisign_py.verify(pubkey_text, sig, index_raw):
            print("[sync] ✗ plugins.json.minisig 签名自验失败 —— 拒绝滚动", file=sys.stderr)
            sys.exit(1)
        with open(INDEX_PATH, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        sig_path.write_text(sig, encoding="ascii")
        print(f"[sync] plugins.json 已重新生成并签名（{len(entries)} 个插件 · "
              f"hubVersion {HUB_VERSION}，.minisig 同 commit 上库）")

    for w in warnings:
        print(f"[sync] ⚠ {w}", file=sys.stderr)
    apk_count = sum(1 for e in entries if e["apk"])
    print(f"[sync] ✓ 聚合完成：{len(entries)} 插件 · {apk_count} 个已发布 APK · "
          f"hubVersion {HUB_VERSION}")


if __name__ == "__main__":
    main()
