<div align="center">

# 🧩 Abyss-Plugins —— 深渊工具插件中心

### 四个引擎级插件的聚合索引 · 小功能内置主壳 · 引擎级能力插件化 · 独立 CI / 独立补丁通道

[![Hub CI](https://github.com/abyss-tool/Abyss-Plugins/actions/workflows/hub-ci.yml/badge.svg?branch=main)](https://github.com/abyss-tool/Abyss-Plugins/actions/workflows/hub-ci.yml)
[![目录页](https://img.shields.io/badge/%E7%9B%AE%E5%BD%95%E9%A1%B5-abyss--tool.github.io%2FAbyss--Plugins-7cc4ff)](https://abyss-tool.github.io/Abyss-Plugins/)

</div>

---

## 这是什么

> 🌐 **插件目录页（GitHub Pages）**：<https://abyss-tool.github.io/Abyss-Plugins/> —— 浏览器里浏览全部引擎级插件的说明、权限、依赖与来源；
> 脚本模块（anurjs）生态的目录页在 <https://abyss-tool.github.io/Abyss-Modules/>。

深渊工具（[abyss-tool/Abyss-Tools](https://github.com/abyss-tool/Abyss-Tools)）的插件生态中枢：
本仓库的 [`plugins.json`](plugins.json) 是 App「插件中心」页的**唯一数据源** ——
App 拉取该索引渲染插件列表；每个插件是独立仓库（独立 CI 门禁 + 独立补丁通道
`patches/index.json`）。

> **v0.8.0 承载形态定界：小功能内置，引擎级能力插件化。** v0.2 七个轻量
> 工具、v0.3 伪装四件套、**v0.8.0 六个重型插件（终端 / Python / 沙箱 /
> 媒体 / 网络 / 备份）**相继并入主壳 `ToolStatus.BUILT_IN`，对应仓库全部
> 归档。插件生态收缩为「自带完整引擎」的三个代表 —— 应用构建器（构建
> 底座）/ 病毒拦截（特征引擎）/ Linux 运行环境（PRoot + QEMU；ADR-100
> 起收编原虚拟机的 QEMU 执行域）。2026-12-26 起「手机变服务器」入位：把手机
> 变成局域网服务器（Nginx / Python / Node.js / PHP / SSH），依赖 Linux 运行环境。
> 框架预览期：APK 资产自各自发布流水线起发布。

## 插件矩阵（四个引擎级插件）

| | 插件 | ID | 分类 | 说明 |
| --- | --- | --- | --- | --- |
| 🏗 | [应用构建器](https://github.com/abyss-tool/abyss-plugin-app-builder) | `abyss-plugin-app-builder` | 开发与构建 | 旗舰：Alpine+PRoot 三路径 APK 构建 · **Shizuku 独立授权** |
| 🦠 | [病毒拦截](https://github.com/abyss-tool/abyss-plugin-virus-guard) | `abyss-plugin-virus-guard` | 系统 | 🆕 v0.8.0：安装事件拦截 + ClamAV 级特征引擎 + VirusTotal 云查询 · **Shizuku 独立授权** |
| 🐧 | [Linux 运行环境](https://github.com/abyss-tool/abyss-plugin-linux) | `abyss-plugin-linux` | 工具 | 自包含 Linux 运行环境：PRoot 用户态 + QEMU 双执行域 · `linux-runtime-v1` 唯一提供方 · **Shizuku 统一授权** |
| 📡 | [手机变服务器](https://github.com/abyss-tool/abyss-plugin-phone-server) | `abyss-plugin-phone-server` | 网络 | 把手机变成局域网服务器：Nginx / Python / Node.js / PHP / Busybox httpd / SSH 一键托管 + 自定义常驻命令 · Material 3 · 依赖 Linux 运行环境 |

> **已内置化（归档）**：`abyss-plugin-app-manager` / `abyss-plugin-shizuku-kit` /
> `abyss-plugin-automation` / `abyss-plugin-island` / `abyss-plugin-wallpaper` /
> `abyss-plugin-qr-craft`（v0.2）+ `abyss-plugin-disguise`（v0.3：伪装四件套）+
> **`abyss-plugin-terminal` / `abyss-plugin-python-lab` / `abyss-plugin-sandbox` /
> `abyss-plugin-media-lab` / `abyss-plugin-network-guard` / `abyss-plugin-backup`
> （v0.8.0 大内置化 —— 终端 / 脚本实验室 / 隔离空间 / 媒体实验室 /
> 流量审计 / 备份迁移，见主仓库 v0.8.1 发布说明）。

## 索引 schema（abyss-plugin-index-v1）

每个条目：`id / name / repo / category / version / minApp / summary / icon /
permissions / shizuku（可选，独立授权声明）/ apk / patchChannel / roadmap /
appearance（可选，N-APR-001：abyss-appearance-v1 = 跟随主壳界面设置）`。完整契约见开发仓
[docs/PLUGIN_SDK.md](https://github.com/abyss-tool/Abyss-Tools/blob/main/docs/PLUGIN_SDK.md)。

**hubVersion 0.6.0（Abyss Substratum M0）**在条目上新增三个可选透传字段，来自插件仓
`plugin.json` v3（契约 `abyss-extension-v1`，规格见主仓 `DC-024` / `N-SUB-001`）：

| 字段 | 说明 |
| --- | --- |
| `extensions[]` | 插件贡献的扩展点声明（`id / type / provides / slot / version / requiresFeatures / requiresCapabilities / minHostApi / rank / title …`）。类型白名单 10 种、槽位 6 个（`nav / workspace / panel / terminal / settings / service`） |
| `negotiation` | 宿主 API 不足时的协商策略：`STRICT`（缺省，硬拒）/ `DEGRADE`（降级放行）/ `PROVISIONAL`（仅注册描述符） |
| `manifestVersion` | `3` = 带 `extensions` / `negotiation` 的清单 |

宿主只认本索引里**经 minisign 签名**的扩展声明并按槽位仲裁（不采信 APK 自报），所以扩展
元数据随索引一并签名下发；`apk` 只在插件仓最新 Release 的 tag 与 `version` 一致时才填入
（如 `v0.5.0` ↔ `0.5.0`），否则置空并告警 —— 不把旧二进制当新版本下发。已填入的 `apk`
带 `releaseTag`（资产所属 Release 的 tag），门禁在索引内部复核它与 `version` 一致。

## 纪律

- 插件仓库先改先验（各自 CI），再同步本索引 —— 索引与仓库零漂移；
- `tools/validate_hub.py` 在 CI 中校验：恰好 4 个引擎级插件（与 `ACTIVE_ENGINE_IDS` 白名单一一对应）/ id 唯一 / repo 形态 /
  SemVer / 补丁通道 URL 约定 / shizuku 声明形状（声明即 ownAuth=true +
  reason 必填）/ 扩展声明（类型与槽位白名单、id 全局唯一、所需能力必须命中
  索引内某个插件的 `provides`）；
- 新插件接入流程见 [docs/ADDING_PLUGINS.md](docs/ADDING_PLUGINS.md)。

## 许可

受限许可（UGRL v1.0）—— 见 [LICENSE](LICENSE)。
