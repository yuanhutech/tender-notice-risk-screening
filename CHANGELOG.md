# 更新日志

本文件记录本开源项目的版本变化，格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。

[Unreleased]: https://github.com/yuanhutech/tender-notice-risk-screening/compare/v1.3.1-opencode...HEAD
[v1.3.1-opencode]: https://github.com/yuanhutech/tender-notice-risk-screening/releases/tag/v1.3.1-opencode

## [Unreleased]

## [v1.3.1-opencode] - 2026-12-02

首个独立开源版本：公告层级筛查能力从内部工作区完整切割为自包含仓库，规则、模板、法条库与脚本全部可读可改。

### Added

- 新增 `references/legal-manifest.json` 法源时效清单（25 条，含文号、版本、施行日、状态、核验日期与复核周期）。
- 新增 `scripts/check_legal_status.py`：离线核验法源时效，输出阻塞 / 待联网复核 / 可引用三类清单，支持 `--manifest`、`--today`、`--strict`、`--json`。
- `SKILL.md` 新增「法条时效核验」强制步骤与六态（A–F）处理规则，并写入 Workflow 与硬性约束。
- `scripts/add_aigc_meta.py` 新增 `--provider` / `--creator` 参数：AIGC 标识主体为自由文本，由实际运行本 skill 的宿主工具自报传入，脚本不预设平台清单、任意非空值原样写入不校验不映射；取值优先级 `--provider` > 环境变量 `AIGC_PROVIDER` > 兜底「未指定宿主工具」，公司不作为 AIGC 提供者出现；creator 支持 `--creator` / 环境变量 `AIGC_CREATOR` 覆盖，默认「招标公告风险筛查 v1.3.1-opencode」；命名空间为 `urn:tender-notice-risk-screening:aigc:1.0`，内容编号前缀为 `AIGC-`。
- `scripts/render_pdf.py` 支持透传 `--provider` / `--creator`。
- 报告页脚改为「工具维护方 / 数据来源 / 生成日期」三字段。
- 新增 8 份行业判定库的库顶声明：库内「依据」仅作提示，正式引用以 `legal-basis.md` 与 `legal-manifest.json` 为准，标准须标注标准号、年份与分部。
- 新增 `samples/sample-report.html` 虚构项目样例，兼作机器自检夹具。
- 新增 `README_EN.md` 英文版（与中文 README 对等结构，顶部语言切换互链）：完整覆盖定位、能力、边界、安装、输出物、法条时效、自定义品牌、目录结构、许可与贡献。
- 两份 README 与 `references/terms.md` 新增「适用法域」声明：仅适用于中华人民共和国大陆地区，不适用于中国香港特别行政区、中国澳门特别行政区、中国台湾地区，亦不适用于中华人民共和国以外的任何国家或地区。
- 明确「不代写标书」边界：中英文 README、`references/terms.md` 与 `SKILL.md` 一致声明不代写标书、不生成投标文件、不编制技术方案或商务应答、不提供投标代理或投标咨询服务；报告正文不出现「标书」「代写」等字样。
- LICENSE 末尾与 NOTICE 首行新增中英双语版权署名（Copyright 2026 杭州源乎科技有限公司 (Hangzhou Yuanhu Technology Co., Ltd.)）；README 中英文许可段使用同一署名，许可证正文未改动。
- README 新增「自定义品牌（Fork 后必读）」「法条时效机制」「公告筛查之后：完整招标文件怎么办」三节。
- `SKILL.md` frontmatter 新增技能市场展示字段：`display_name`、`display_name_en`、`description_zh`、`description_en`、`examples_zh`、`examples_en`，`name` 改为 kebab-case `tender-notice-risk-screening`，兼容 opencode 原生解析与市场上架校验。
- 中文展示名定为「招标公告分析小助手」（英文名 Tender Notice Analysis Assistant），`SKILL.md` 正文大标题与两份 README 标题同步。

### Changed

- 恢复 `references/legal-basis.md` 中两处法条引文的「商标」原文：《政府采购法实施条例》第二十条第六项与《招标投标法实施条例》第三十二条第五项；此前发布清洗时误将法条原文中的「商标」替换为省略号，法条原文里的「商标」是法律术语而非公司商标，法条引文不得改写。
- 项目以 Apache License 2.0 独立开源，目录自包含，可直接作为独立仓库根目录。
- 品牌 logo 文件更名为 `references/logo.svg`，默认内容不变；`scripts/check_report.py` 的 logo 校验改为「报告内联块与模板自洽」，字形数量与字节数仅作提示、不再作为不合格判定依据。
- 行业库法条更新：工程量清单计价标准改为 GB/T 50500-2024（替代已废止的 GB 50500-2013）；缺陷责任期改为「一般 1 年、最长不超过 2 年」；网络安全法标注 2025 修正；医疗器械监督管理条例标注 2024 修订（国务院令第 797 号）；强制性产品认证管理规定标注 2022 修订；道路交通标志和标线改为按 GB 5768 分部引用。
- `scripts/check_report.py` 合并版本配置、移除编号与修订链路校验，新增页脚三字段、边界用语与受控衔接词校验。
- `scripts/render_pdf.py` 的报告标题改为「招标公告风险筛查报告」。
- 免责声明与使用须知改为开源口径：AIGC 内容责任由使用者承担，维护方仅对代码与技术文档的技术实现负责；AIGC 标识主体由实际运行本 skill 的宿主工具署名，公司不作为生成内容的 AIGC 提供者或创作者出现。
- 使用须知删除跨版本话术与转介表述，仅保留「公告层级分析不覆盖完整招标文件的条款级审查」的事实描述。
- README 补充「如中英文版本存在歧义，以中文版本为准」；英文版末尾加对应条款（the Chinese version shall prevail）。
- 两份 README 的安装小节补齐环境要求（运行时、Python 依赖、系统依赖及各自缺失时的影响），并将使用三步限定为使用者侧动作。
- 两份 README 新增「脚本与参数」小节，逐脚本列明用途、参数、示例与默认值；补「示例」「常见问题与故障排查」「安全」「维护者」小节、徽章与目录、项目状态声明与环境变量表。
- 统一 AIGC 提供者口径：宿主应传 `--provider`，未传标注「未指定宿主工具」，使用者可手工指定；明确 `AIGC_PROVIDER` / `AIGC_CREATOR` 优先级；`NOTICE` 与两份 README 同步该口径。
- 收紧免责口径：中文统一为「不构成法律、商务或投资意见，不构成投标决策建议，亦不构成任何担保」，英文统一为对应英文表述；README、免责声明、使用须知、样例页脚一致。
- 删除模板、样例与自检脚本中整套商业分类语义色与相关表述，仅保留风险等级、判定词与性质语义；`SKILL.md` 指令层的商业取舍表述改为风险判断与风险定档。
- README 承接小节名与 SKILL.md 统一为「公告筛查之后：完整招标文件怎么办」；修正排他分档、法源施行日、复核周期分布、logo 字形数量、自检项数量、预处理格式等事实表述，并补七种采购形式专属核查点与多视角实验性声明。
- 样例正文去除参与倾向表述；logo 字形数量改为 13 并删除写死字节数；logo 校验的历史表述弱化为「提示而非不合格判定」。
- 技能市场简介改为大白话定位：给公告链接/原文/PDF/Word，输出带结论的解读报告；采购方与供应商按各自视角针对性分析；明确只做公告层级、不代写标书文件、仅做公告修改建议与应标策略分析，出品方源乎科技。
- 简介结尾措辞改为「分析范围限于公告正文，结论供你参考」，去掉「不替你决定投不投」；完整简介开头加入中英文名。

### Removed

- 移除报告编号链路：编号生成脚本、编号占位符、编号校验与页脚编号字段全部删除；交付物以报告文件名标识。
- 移除模板中的修订区块容器及对应 CSS 与占位符。
- 移除跨版本分支与内部版本用语；报告正文不出现版本名、内部流程用语、网址或邮箱。

### Security

- AIGC 隐式标识不再默认写入维护方名称；标识主体由实际运行的宿主工具自报（自由文本，不预设平台清单），未传入时标注「未指定宿主工具」，任何时候不默认写公司名称。
- 强化免责：报告由使用者自行运行开源工具生成，不属于维护方出具或背书的正式报告、法律文书或专业意见。
- 模板保持自包含，不引入外部 CDN、外链字体或第三方图片；文本文件统一 LF。
