"""hubVersion 0.6.0（Abyss Substratum M0 · abyss-extension-v1）门禁与聚合器单测。

覆盖面：
  - 聚合器透传 plugin.json v3 增量（manifestVersion / negotiation / extensions），
    旧 manifest 不产生新键（只增不减）；
  - Release tag ↔ manifest 版本一致性：不一致 → apk 置空并告警（不把旧包当新版本下发）；
  - 门禁逐分支 fail-closed：类型 / 槽位 / id 唯一 / 特性 / 能力命中 / manifestVersion /
    negotiation / 槽位上限；
  - hubVersion 只接受 0.6.0（过渡期已收口）；
  - 契约夹具三仓同源：本仓夹具与 abyss-plugin-linux / 主仓的夹具逐字节一致
    （sha256 钉死；任一侧改契约必须三侧同步并走 ADR）。

网络依赖为零：Release API 经 monkeypatch 注入。
"""
import hashlib
import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS = REPO_ROOT / "tools"
sys.path.insert(0, str(TOOLS))

import sync_index as si  # noqa: E402

from test_hub_gate import make_good_index, run_gate, write_index  # noqa: E402

FIXTURE = REPO_ROOT / "tests" / "fixtures" / "abyss-extension-v1.json"
# 与 abyss-plugin-linux tools/tests/fixtures/ 及主仓 core/plugin/src/test/resources/ 同源
FIXTURE_SHA256 = "273a9e8750f8d31a"


def fixture_extensions() -> list:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["extensions"]


def make_v3_index() -> dict:
    index = make_good_index()
    linux = index["plugins"][2]
    assert linux["id"] == "abyss-plugin-linux"
    linux.update(manifestVersion=3, negotiation="DEGRADE", extensions=fixture_extensions())
    return index


def _bad(tmp_path, mutate, expect):
    index = make_v3_index()
    mutate(index)
    write_index(tmp_path, index)
    r = run_gate(tmp_path)
    assert r.returncode == 1, f"应被拒收: {expect}\nstderr:\n{r.stderr}\nstdout:\n{r.stdout}"
    assert expect in r.stderr


# ── 聚合器：v3 增量透传 ────────────────────────────────────────────────────
def _manifest(**extra) -> dict:
    manifest = {
        "id": "abyss-plugin-linux", "name": "Linux 运行环境", "version": "0.5.0",
        "category": "tools", "minHost": 2, "minApp": "0.10.0", "summary": "x",
    }
    manifest.update(extra)
    return manifest


def test_build_entry_passes_through_v3_fields():
    entry = si.build_entry(
        "abyss-plugin-linux",
        _manifest(manifestVersion=3, negotiation="DEGRADE", extensions=fixture_extensions()),
        channel_latest="0.5.0", apk={"url": "https://example/x.apk"},
    )
    assert entry["manifestVersion"] == 3
    assert entry["negotiation"] == "DEGRADE"
    assert [e["id"] for e in entry["extensions"]] == [
        "abyss-plugin-linux.status", "abyss-plugin-linux.terminal", "abyss-plugin-linux.packages",
        "abyss-plugin-linux.files", "abyss-plugin-linux.about",
    ]
    assert entry["version"] == "0.5.0" and entry["apk"] == {"url": "https://example/x.apk"}


def test_build_entry_legacy_manifest_has_no_v3_keys():
    entry = si.build_entry("abyss-plugin-linux", _manifest(), channel_latest=None, apk=None)
    for key in ("manifestVersion", "negotiation", "extensions"):
        assert key not in entry


def test_hub_version_is_0_6_0():
    assert si.HUB_VERSION == "0.6.0"


# ── N-APR-001：appearance 声明透传（abyss-appearance-v1）──────────────────
def test_build_entry_passes_through_appearance():
    m = _manifest()
    m["appearance"] = "abyss-appearance-v1"
    entry = si.build_entry("abyss-plugin-linux", m, channel_latest=None, apk=None)
    assert entry.get("appearance") == "abyss-appearance-v1"


def test_build_entry_legacy_manifest_has_no_appearance():
    entry = si.build_entry("abyss-plugin-linux", _manifest(), channel_latest=None, apk=None)
    assert "appearance" not in entry


# ── 聚合器：Release tag ↔ manifest 版本一致性 ─────────────────────────────
def _release(tag: str, assets: list | None = None) -> dict:
    return {"tag_name": tag, "assets": assets if assets is not None else [
        {"name": "app-release.apk", "browser_download_url": "https://example/x.apk",
         "size": 926224, "digest": "sha256:" + "0" * 64},
    ]}


def test_release_tag_version_strips_v_prefix():
    assert si.release_tag_version("v0.5.0") == "0.5.0"
    assert si.release_tag_version("V0.5.0") == "0.5.0"
    assert si.release_tag_version("0.5.0") == "0.5.0"


def test_release_matching_version_yields_apk(monkeypatch):
    monkeypatch.setattr(si, "fetch_json", lambda url: _release("v0.5.0"))
    apk, warning = si.latest_apk_asset("abyss-plugin-linux", "0.5.0")
    assert warning is None
    assert apk == {"url": "https://example/x.apk", "sizeBytes": 926224, "sha256": "0" * 64,
                   "releaseTag": "v0.5.0"}


def test_release_mismatch_blanks_apk_and_warns(monkeypatch):
    """索引声称 0.5.0、最新 Release 却是 v0.3.0（骨架包）→ apk 置空（fail-closed）。"""
    monkeypatch.setattr(si, "fetch_json", lambda url: _release("v0.3.0"))
    apk, warning = si.latest_apk_asset("abyss-plugin-linux", "0.5.0")
    assert apk is None
    assert warning is not None and "v0.3.0" in warning and "0.5.0" in warning


def test_apk_release_tag_must_match_version(tmp_path):
    """门禁在索引内部复核：带 apk 的条目，其 releaseTag 必须与 version 一致。"""
    index = make_good_index()
    index["plugins"][2]["apk"] = {"url": "https://example/x.apk", "sha256": "0" * 64, "releaseTag": "v0.3.0"}
    write_index(tmp_path, index)
    r = run_gate(tmp_path)
    assert r.returncode == 1 and "apk.releaseTag(v0.3.0) 与 version(0.2.0) 不一致" in r.stderr


def test_apk_without_release_tag_rejected(tmp_path):
    index = make_good_index()
    index["plugins"][2]["apk"] = {"url": "https://example/x.apk", "sha256": "0" * 64}
    write_index(tmp_path, index)
    r = run_gate(tmp_path)
    assert r.returncode == 1 and "apk.releaseTag 缺失" in r.stderr


def test_apk_with_matching_release_tag_passes(tmp_path):
    index = make_good_index()
    index["plugins"][2]["apk"] = {"url": "https://example/x.apk", "sha256": "0" * 64, "releaseTag": "v0.2.0"}
    write_index(tmp_path, index)
    assert run_gate(tmp_path).returncode == 0


def test_release_without_apk_asset_warns(monkeypatch):
    monkeypatch.setattr(si, "fetch_json", lambda url: _release("v0.5.0", assets=[]))
    apk, warning = si.latest_apk_asset("abyss-plugin-linux", "0.5.0")
    assert apk is None and "没有 .apk 资产" in warning


# ── 门禁：合法 v3 索引全绿；过渡期 hubVersion ─────────────────────────────
def test_v3_index_with_extensions_passes(tmp_path):
    write_index(tmp_path, make_v3_index())
    r = run_gate(tmp_path)
    assert r.returncode == 0, f"stderr:\n{r.stderr}"
    assert "5 个扩展声明" in r.stdout


@pytest.mark.parametrize("version", ["0.5.0", "0.4.0", "0.7.0", "1.0.0", None])
def test_any_other_hub_version_rejected(tmp_path, version):
    """索引已滚到 0.6.0：过渡期结束，其余版本号一律拒收（含回退到 0.5.0）。"""
    index = make_good_index()
    index["hubVersion"] = version
    write_index(tmp_path, index)
    r = run_gate(tmp_path)
    assert r.returncode == 1 and "hubVersion 应为" in r.stderr


# ── 门禁：扩展声明逐分支 fail-closed ───────────────────────────────────────
def _ext(index, i=0):
    return index["plugins"][2]["extensions"][i]


def test_unknown_type_rejected(tmp_path):
    _bad(tmp_path, lambda i: _ext(i).update(type="ROOT_SHELL"), "X_EXT_TYPE_UNKNOWN")


def test_slot_denied_rejected(tmp_path):
    _bad(tmp_path, lambda i: _ext(i).update(slot="nav"), "X_EXT_SLOT_DENIED")


def test_unknown_slot_rejected(tmp_path):
    _bad(tmp_path, lambda i: _ext(i).update(slot="overlay"), "不在槽位白名单")


def test_duplicate_id_across_plugins_rejected(tmp_path):
    def dup(index):
        index["plugins"][1]["extensions"] = [dict(fixture_extensions()[0])]
    _bad(tmp_path, dup, "X_EXT_DUPLICATE_ID")


def test_unknown_feature_rejected(tmp_path):
    _bad(tmp_path, lambda i: _ext(i, 1).update(requiresFeatures=["ROOT"]), "未登记特性")


def test_capability_not_provided_rejected(tmp_path):
    _bad(tmp_path, lambda i: _ext(i).update(requiresCapabilities=["linux-runtime-v9"]),
         "未命中索引内任何插件的 provides")


def test_extensions_require_manifest_version_3(tmp_path):
    def drop(index):
        index["plugins"][2].pop("manifestVersion")
    _bad(tmp_path, drop, "manifestVersion=3")


def test_bad_negotiation_rejected(tmp_path):
    _bad(tmp_path, lambda i: i["plugins"][2].update(negotiation="MAYBE"), "negotiation 应为")


def test_bad_rank_rejected(tmp_path):
    _bad(tmp_path, lambda i: _ext(i).update(rank=1001), "rank 应为 0..1000")


def test_bad_min_host_api_rejected(tmp_path):
    _bad(tmp_path, lambda i: _ext(i).update(minHostApi=0), "minHostApi 应为正整数")


def test_slot_overflow_rejected(tmp_path):
    def overflow(index):
        terminal = dict(fixture_extensions()[1])
        index["plugins"][2]["extensions"] = [
            dict(terminal, id=f"abyss-plugin-linux.t{n}", rank=n) for n in range(5)
        ]
    _bad(tmp_path, overflow, "X_EXT_SLOT_FULL")


def test_extensions_not_a_list_rejected(tmp_path):
    _bad(tmp_path, lambda i: i["plugins"][2].update(extensions={"id": "x"}), "extensions 应为数组")


# ── 契约夹具三仓同源 ──────────────────────────────────────────────────────
def test_fixture_is_byte_identical_to_base_and_host_copies():
    digest = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    assert digest.startswith(FIXTURE_SHA256), digest
