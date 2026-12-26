"""插件中心 tools 门禁与签名实现的常驻单测（B-01 后续）。

测试策略（fail-closed 纪律的镜像面 —— CI 红灯必须可解释）：
  - validate_hub.py / sync_index.py 经子进程在临时夹具目录中运行，
    不污染仓库事实源（plugins.json / .minisig）；
  - 签名用例使用**生成密钥**（nacl.SigningKey.generate），不依赖 CI
    secret —— 门禁钉的是 TRUSTED_PUBKEYS 常量，绿色路径的验签由
    sync_index（material 可用时）与发布流水线覆盖；
  - REPOS ↔ ACTIVE_ENGINE_IDS 同源性走「双模块导入」断言：聚合器
    登记表与门禁白名单不允许各自漂移。
"""
import base64
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
TOOLS = REPO_ROOT / "tools"
sys.path.insert(0, str(TOOLS))

import sync_index as si  # noqa: E402  (模块导入无副作用：main 有 __main__ 守卫)


# ── 合法夹具构造（hubVersion 0.4.0 承载形态：4 引擎级插件）───────────────
def make_good_index() -> dict:
    """最小合法索引：恰好覆盖门禁全部分支的正例字段形态。

    hubVersion 取聚合器常量（si.HUB_VERSION）—— 聚合器升版而门禁未同步
    时，本夹具的正例用例即刻红，强制两处常量成对演进。
    """
    linux = {
        "id": "abyss-plugin-linux",
        "name": "Linux 底座",
        "repo": "abyss-tool/abyss-plugin-linux",
        "category": "system",
        "version": "0.2.0",
        "minHost": 2,
        "minApp": "0.9.0",
        "summary": "Linux 运行时底座引擎（PRoot 用户态 + QEMU 虚拟机双执行域）",
        "patchChannel": "https://raw.githubusercontent.com/abyss-tool/abyss-plugin-linux/main/patches/index.json",
        "provides": [{"capability": "linux-runtime-v1", "since": "0.2.0", "stable": True}],
        "assetChannel": "https://raw.githubusercontent.com/abyss-tool/abyss-plugin-linux/main/assets/index.json",
        "shizuku": {"ownAuth": True, "reason": "PRoot/QEMU 执行域需要独立 Shizuku 会话运行特权指令"},
    }
    virus_guard = {
        "id": "abyss-plugin-virus-guard",
        "name": "病毒拦截",
        "repo": "abyss-tool/abyss-plugin-virus-guard",
        "category": "system",
        "version": "0.3.0",
        "minHost": 2,
        "minApp": "0.9.0",
        "summary": "安装事件判定引擎：包名/哈希黑名单 + 人工确认 REVIEW 管线",
        "patchChannel": "https://raw.githubusercontent.com/abyss-tool/abyss-plugin-virus-guard/main/patches/index.json",
        "shizuku": {"ownAuth": True, "reason": "病毒特征引擎需独立 Shizuku 会话扫描安装事件与执行查杀"},
    }
    app_builder = {
        "id": "abyss-plugin-app-builder",
        "name": "应用构建器",
        "repo": "abyss-tool/abyss-plugin-app-builder",
        "category": "dev",
        "version": "0.3.0",
        "minHost": 2,
        "minApp": "0.9.0",
        "summary": "瘦客户端：构建编排依赖 Linux 执行域（经宿主 PluginBroker 中介）",
        "patchChannel": "https://raw.githubusercontent.com/abyss-tool/abyss-plugin-app-builder/main/patches/index.json",
        "depends": [{
            "pluginId": "abyss-plugin-linux",
            "capability": "linux-runtime-v1",
            "versionRange": ">=0.2.0 <1.0.0",
            "optional": False,
            "reason": "构建编排需经宿主中介获取 Linux 执行域会话句柄",
        }],
    }
    phone_server = {
        "id": "abyss-plugin-phone-server",
        "name": "手机变服务器",
        "repo": "abyss-tool/abyss-plugin-phone-server",
        "category": "network",
        "version": "0.1.0",
        "minHost": 2,
        "minApp": "0.10.0",
        "summary": "瘦客户端：局域网服务器以常驻进程运行在 Linux 执行域",
        "patchChannel": "https://raw.githubusercontent.com/abyss-tool/abyss-plugin-phone-server/main/patches/index.json",
        "depends": [{
            "pluginId": "abyss-plugin-linux",
            "capability": "linux-runtime-v1",
            "versionRange": ">=0.6.0 <2.0.0",
            "optional": False,
            "reason": "服务器进程以常驻进程方式运行在 Linux 运行环境里",
        }],
    }
    return {
        "schema": "abyss-plugin-index-v1",
        "generatedAt": "2026-01-01T00:00:00Z",
        "hubVersion": si.HUB_VERSION,
        "plugins": [app_builder, virus_guard, linux, phone_server],
    }


def run_gate(tmp_path: Path):
    return subprocess.run(
        [sys.executable, str(TOOLS / "validate_hub.py")],
        cwd=tmp_path, capture_output=True, text=True, timeout=60,
    )


def write_index(tmp_path: Path, index: dict) -> None:
    (tmp_path / "plugins.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ── 正例：合法索引全绿（签名缺失 = 首签前常态，告警不阻断）────────────────
def test_good_index_passes(tmp_path):
    write_index(tmp_path, make_good_index())
    r = run_gate(tmp_path)
    assert r.returncode == 0, f"stderr:\n{r.stderr}"
    assert "插件索引校验通过" in r.stdout
    assert "4 个活跃引擎级插件" in r.stdout


def test_missing_signature_warns_but_does_not_block(tmp_path):
    write_index(tmp_path, make_good_index())
    r = run_gate(tmp_path)
    assert r.returncode == 0
    assert "尚未产出" in r.stdout


# ── 反例：逐分支 fail-closed ─────────────────────────────────────────────
def _bad(tmp_path, mutate, expect):
    index = make_good_index()
    mutate(index)
    write_index(tmp_path, index)
    r = run_gate(tmp_path)
    assert r.returncode == 1, f"应被拒收: {expect}\nstderr:\n{r.stderr}\nstdout:\n{r.stdout}"
    assert expect in r.stderr


def test_bad_schema_rejected(tmp_path):
    _bad(tmp_path, lambda i: i.update(schema="abyss-plugin-index-v2"), "schema 应为 abyss-plugin-index-v1")


def test_wrong_hub_version_rejected(tmp_path):
    _bad(tmp_path, lambda i: i.update(hubVersion="0.3.0"), "hubVersion 应为")


def test_plugin_count_redline_rejected(tmp_path):
    _bad(tmp_path, lambda i: i["plugins"].pop(), "应恰好登记 4 个活跃引擎级插件")


def test_archived_id_rejected(tmp_path):
    def rename_archived(index):
        index["plugins"][2]["id"] = "abyss-plugin-virtual-machine"  # HUB-014 收编归档位
    _bad(tmp_path, rename_archived, "归档 id 不得再入位")


def test_duplicate_id_rejected(tmp_path):
    _bad(tmp_path, lambda i: i["plugins"][1].update(id=i["plugins"][0]["id"]), "id 重复")


def test_repo_tail_mismatch_rejected(tmp_path):
    _bad(tmp_path,
         lambda i: i["plugins"][1].update(repo="abyss-tool/abyss-plugin-other-name"),
         "repo 末段应等于插件 id")


def test_dep_capability_mismatch_rejected(tmp_path):
    _bad(tmp_path,
         lambda i: i["plugins"][0]["depends"][0].update(capability="foo-v1"),
         "未命中被依赖方 provides")


def test_dep_missing_target_rejected(tmp_path):
    _bad(tmp_path,
         lambda i: i["plugins"][0]["depends"][0].update(pluginId="abyss-plugin-notexist"),
         "E_DEP_MISSING")


def test_optional_true_transition_form_rejected(tmp_path):
    _bad(tmp_path,
         lambda i: i["plugins"][0]["depends"][0].update(optional=True),
         "optional=true 仅为过渡期形态")


def test_provider_with_depends_rejected(tmp_path):
    _bad(tmp_path,
         lambda i: i["plugins"][2].update(
             depends=[{"pluginId": "abyss-plugin-virus-guard", "capability": "scan-v1",
                       "versionRange": ">=0.1.0", "reason": "test"}]),
         "提供方不得同时声明 depends")


def test_thin_client_with_shizuku_rejected(tmp_path):
    _bad(tmp_path,
         lambda i: i["plugins"][0].update(
             shizuku={"ownAuth": True, "reason": "瘦客户端误声明独立授权"}),
         "不得出现 shizuku")


def test_bad_minhost_rejected(tmp_path):
    _bad(tmp_path, lambda i: i["plugins"][2].update(minHost=0), "minHost 应为正整数")


# ── minisign 实现：签名/验签回路（生成密钥，不依赖 secret）───────────────
def _make_keypair():
    nacl = pytest.importorskip("nacl")
    import nacl.signing
    key = nacl.signing.SigningKey.generate()
    seed_b64 = base64.b64encode(bytes(key)).decode("ascii")
    pub = bytes(key.verify_key)
    pubkey_text = ("untrusted comment: test key\n"
                   + base64.b64encode(b"Ed" + b"12345678" + pub).decode("ascii") + "\n")
    return nacl, seed_b64, pubkey_text


def test_minisign_sign_verify_roundtrip():
    import minisign_py
    _, seed_b64, pubkey_text = _make_keypair()
    seed, keynum, pub = minisign_py.load_seed(seed_b64, pubkey_text)
    assert pub == base64.b64decode(pubkey_text.splitlines()[1])[-32:]
    msg = "plugins.json 内容字节".encode("utf-8")
    sig = minisign_py.sign_message(seed, keynum, msg, "untrusted c", "trusted c")
    assert minisign_py.verify(pubkey_text, sig, msg) is True
    # 篡改一字节即拒（fail-closed）
    assert minisign_py.verify(pubkey_text, sig, msg + b"x") is False


def test_minisign_seed_pubkey_mismatch_fails_closed():
    import minisign_py
    nacl, _, pubkey_text = _make_keypair()
    import nacl.signing
    other = nacl.signing.SigningKey.generate()
    with pytest.raises(minisign_py.MinisignError):
        minisign_py.load_seed(base64.b64encode(bytes(other)).decode("ascii"), pubkey_text)


# ── 聚合器登记表 ↔ 门禁白名单同源（防双头漂移）────────────────────────────
def test_sync_repos_track_active_engine_ids(tmp_path):
    write_index(tmp_path, make_good_index())
    # tools 用绝对路径注入（子进程 cwd = 临时夹具目录，仓库事实源零污染）
    code = (
        f"import sys, json; sys.path.insert(0, {str(TOOLS)!r}); "
        "import validate_hub as vh, sync_index as si; "
        "print('@@' + json.dumps({'active': sorted(vh.ACTIVE_ENGINE_IDS), 'repos': si.REPOS}))"
    )
    r = subprocess.run([sys.executable, "-c", code], cwd=tmp_path,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, f"stderr:\n{r.stderr}"
    line = [ln for ln in r.stdout.splitlines() if ln.startswith("@@")][-1]
    data = json.loads(line[2:])
    # 聚合器只允许聚合门禁白名单内的仓库（HUB-014：归档仓永不回归）
    assert set(data["repos"]) == set(data["active"])
    assert len(data["repos"]) == 4


# ── C-04：README 插件矩阵 ↔ plugins.json 零漂移 ──────────────────────
GOOD_README = """# Hub

## 插件矩阵（四个引擎级插件）

| | 插件 | ID | 分类 | 说明 |
| --- | --- | --- | --- | --- |
| 🏗 | 应用构建器 | `abyss-plugin-app-builder` | 开发与构建 | 旗舰 |
| 🦠 | 病毒拦截 | `abyss-plugin-virus-guard` | 系统 | 特征引擎 |
| 🐧 | Linux 运行环境 | `abyss-plugin-linux` | 工具 | PRoot + QEMU 双执行域 |
| 📡 | 手机变服务器 | `abyss-plugin-phone-server` | 网络 | 局域网服务器托管 |

> **已内置化（归档）**：`abyss-plugin-terminal` 等 14 仓。
"""


def write_readme(tmp_path: Path, text: str) -> None:
    (tmp_path / "README.md").write_text(text, encoding="utf-8")


def test_readme_matrix_consistent_passes(tmp_path):
    write_index(tmp_path, make_good_index())
    write_readme(tmp_path, GOOD_README)
    r = run_gate(tmp_path)
    assert r.returncode == 0, f"stderr:\n{r.stderr}"


def test_readme_matrix_archived_id_rejected(tmp_path):
    write_index(tmp_path, make_good_index())
    write_readme(tmp_path, GOOD_README.replace(
        "`abyss-plugin-linux` | 工具",
        "`abyss-plugin-virtual-machine` | 沙箱", 1))
    r = run_gate(tmp_path)
    assert r.returncode == 1
    assert "归档 id" in r.stderr and "abyss-plugin-virtual-machine" in r.stderr


def test_readme_matrix_missing_active_id_rejected(tmp_path):
    write_index(tmp_path, make_good_index())
    write_readme(tmp_path, "".join(
        l for l in GOOD_README.splitlines(keepends=True)
        if "abyss-plugin-linux" not in l))
    r = run_gate(tmp_path)
    assert r.returncode == 1
    assert "缺活跃引擎 id" in r.stderr and "abyss-plugin-linux" in r.stderr
