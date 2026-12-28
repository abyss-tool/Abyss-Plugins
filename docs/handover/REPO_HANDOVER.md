# REPO_HANDOVER · Abyss-Plugins（插件中心交接档案）

> 建档：2026-12-29（主仓工程档案批次，联动 [主仓 PR #404](https://github.com/abyss-tool/Abyss-Tools/pull/404)，已合并至主仓 main `f59d2355`）｜ 快照：main `184e4de`（2026-12-28）

> 生效条件：本档案随本仓归档 PR 合并进入 main；合并前仅存在于 PR 分支 `docs/project-process-archive`。

## 1. 仓库定位

深渊工具**插件中心**：引擎级插件仓的聚合索引（plugins.json 自动滚动 + N-SEC-001 签名）；小功能内置主壳、引擎级能力插件化。

## 2. 当前状态（2026-12-29 实测）

| 项 | 值 |
|---|---|
| 默认分支 | main（聚合机器人 `[skip ci]` 提交 + 成员仓 PR 合并） |
| 最新 | appearance 字段透传与形态校验（abyss-appearance-v1，PR #12）+ 自动聚合 |
| 开放 PR | #3（feat(gate): 插件索引跨仓版本门禁 FIND-06） |
| 结构 | docs/ADDING_PLUGINS.md（插件接入指南）· tests · tools |

## 3. 本仓材料与流程入口

- 插件接入流程：`docs/ADDING_PLUGINS.md`（本仓权威）；
- 索引滚动规则：成员仓（linux / app-builder / virus-guard）改动后先改插件仓、再同步本索引（主仓 AGENTS.md「仓库矩阵」）；
- appearance 镜像契约：abyss-appearance-v1（N-APR-001 主仓规格的插件侧镜像）。

## 4. 开放事项

1. PR #3 跨仓版本门禁待负责人审核。

## 5. 与主仓档案体系的联动

同发布仓 §5：过程文件总索引在主仓 `docs/handover/ARCHIVE_INDEX.md`；本仓只存本仓材料。

## 6. 变更记录

| 版本 | 日期 | 说明 |
|---|---|---|
| 0.1 | 2026-12-29 | 首版（主仓档案批次联动建档）。 |
| 0.2 | 2026-12-29 | 独立审查修正：主仓 PR 改为 Markdown 链接并标注合并状态；补生效条件。 |
