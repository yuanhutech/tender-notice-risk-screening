# 更新日志

本文件记录本开源项目的版本变化，格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。`v1.3.1-opencode` 为初始版本，不单列更新日志。

[v1.3.2-opencode]: https://github.com/yuanhutech/tender-notice-risk-screening/releases/tag/v1.3.2-opencode

## [v1.3.2-opencode] - 2026-12-23

「源招采招标公告分析小助手」开源版 v1.3.2-opencode 更新：按 WorkBuddy Skill 规范补齐上架字段与业务口吻描述，强化行动化输出与关键命门呈现，并修复预处理、PDF 渲染与报告自检脚本；判定规则、等级取值、节计数与列宽契约零变化。

### Changed

- 版本升为 `1.3.2-opencode`；`SKILL.md` frontmatter 按 WorkBuddy Skill 规范补齐 `display_name` / `display_name_en` / `description_zh` / `description_en` / `examples_zh` / `examples_en` / `author`，中文展示名定为「源招采招标公告分析小助手」，`description` 改为业务口吻的 1–2 句直白描述；`AIGC_CREATOR` 默认值同步为「招标公告风险筛查 v1.3.2-opencode」，AIGC 命名空间保持 `urn:tender-notice-risk-screening:aigc:1.0`。
- `SKILL.md` 新增「行动化输出与呈现（角色化 · 做减法 · 可追溯）」整节，并在交付前自查补第 28 项：招标人每条风险齐备「定位 + 原因 / 后果 + 改法」与 `【必须改】/【建议改】/【可留意】` 优先级、投标人每条风险带原文定位与可执行应对；红框只列最重要的 3–5 项，缺失或无法确认处标 `需人工确认`；不得输出投标与否的决策结论。
- 结论前置红框标题改为独立成行 / 块级（推荐 `<div class="redbox-title"><b>【结论前置 · 关键命门】</b></div>`），模板与样例同步 `.redbox-title` 结构与样式，`check_report.py` 新增对应校验。
- 统一 `{{PB2}}` 视角身份表述为「招标公告风险筛查 · 视角身份」，去掉版本名残留；免责声明保留产品责任边界，去掉「不属于维护方出具或背书」句；两份 README 的「为什么开源」与标准版获取渠道按现行口径包装。
- 两份 README 的版本号与徽章同步为 `v1.3.2-opencode`；`NOTICE` 中产品名同步为「源招采招标公告分析小助手（tender-notice-risk-screening）」。

### Fixed

- `scripts/preprocess.py`：`.html` / `.htm` 走去标签文本分支；`.doc` 转换临时目录在 `finally` 中清理。
- `scripts/check_legal_status.py`：默认模式遇阻塞项返回 1、仅 review 返回 0 并告警；`--strict` 下 block 或 review 均返回 1；修正 `repealed_date` 判定与退出码文档。
- `scripts/render_pdf.py`：新增 `is_usable_pdf`（存在、体积 >0、`%PDF-` 头、页数 ≥1），后端回退不再被 0 字节或非 PDF 文件阻断；`--provider` / `--creator` 透传并支持无输入参数提示。
- `scripts/check_report.py`：法条白名单路径改用 `--source` 根目录，支持 `A–E` 与 `1–21` 编号（全 26 条），文件缺失 / 解析为空 / 少于 26 条时 fail-closed；新增关键命门标题独立成行 / 块级校验；法名归一化去除空白与「中华人民共和国」前缀；修正最易忽略标记正则。
- `scripts/add_aigc_meta.py`：`--provider` / `--creator` 优先级 CLI > 环境变量（`AIGC_PROVIDER` / `AIGC_CREATOR`）> 默认值，支持 `main(argv)` 与输出参数默认值；`--provider` 仍兜底「未指定宿主工具」，任何时候不默认写公司名。

### Verified

- `scripts/check_report.py` 对 `samples/sample-report.html` 机器初筛通过 105 项 / 0 失败；`scripts/check_legal_status.py` 默认模式阻塞项 0、待联网复核 2。
- 全部脚本 `python3 -m py_compile` 通过；`SKILL.md` 20 个模板占位符全覆盖；文本文件统一 LF。
