# 招标公告分析小助手（tender-notice-risk-screening）

**简体中文** ｜ [English](README_EN.md)

![版本 v1.3.1-opencode](https://img.shields.io/badge/version-v1.3.1--opencode-blue) ![许可证 Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-green) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)

> **项目状态**：可用——公告层级的风险筛查、单文件 HTML 报告、可选 PDF 与法条时效核验均已实现并通过样例自检；尚未宣称生产就绪，部署前请按环境要求核对依赖并自行验证。

## 目录

- [适用法域](#适用法域)
- [输出语言](#输出语言)
- [为什么开源](#为什么开源)
- [能力清单](#能力清单)
- [能力边界与不做什么](#能力边界与不做什么)
- [公告筛查之后：完整招标文件怎么办](#公告筛查之后完整招标文件怎么办)
- [安装与使用](#安装与使用)
- [输出物](#输出物)
- [脚本与参数](#脚本与参数)
- [AIGC 隐式标识（宿主工具署名）](#aigc-隐式标识宿主工具署名)
- [法条时效机制](#法条时效机制)
- [自定义品牌（Fork 后必读）](#自定义品牌fork-后必读)
- [目录结构](#目录结构)
- [许可与品牌标识](#许可与品牌标识)
- [贡献方式](#贡献方式)
- [更新日志](#更新日志)
- [联系方式](#联系方式)

只读一份招标公告，就能得到一份第三人称、客观中立的公告风险筛查报告——输出为 A4 可打印的单文件 HTML，按需渲染 PDF。

> **本目录可直接作为独立仓库根目录**：资源全部自包含，`git init` 后即可作为独立仓库发布，不依赖任何外部目录或服务。

- 版本：`v1.3.1-opencode`（2026-11-26）
- 许可：Apache License 2.0（见 [LICENSE](LICENSE)）
- 形态：AI Agent Skill（`SKILL.md` + `references/` + `scripts/`），报告模板为自包含单文件
- 维护方：杭州源乎科技有限公司

## 适用法域

本产品仅适用于中华人民共和国大陆地区，不适用于中国香港特别行政区、中国澳门特别行政区、中国台湾地区，亦不适用于中华人民共和国以外的任何国家或地区。法条库与判定规则基于中华人民共和国大陆地区现行法律法规，其他法域不适用。

## 输出语言

本项目生成的报告及相关产物仅提供简体中文版本，不提供繁体中文、英文或其他语种版本。如需其他语种版本，请自行翻译，并自行承担翻译准确性责任。

## 为什么开源

招标公告是公开信息，任何人都可以无成本获取。但拿到公告，和快速看清里面的资格条件、否决项、时间节点、付款验收安排，是两件事。

我们把公告层级的筛查能力开源，是希望公开的信息能被快速用起来：在本地跑一次，就能得到一份结构化报告；不需要购买软件，不需要注册账号，也不需要把公告上传到任何服务器。数据流向取决于你所用的 Agent 宿主：若要求完全离线，请自备可本地运行的模型宿主。

工具不替使用者做判断，也不承诺结论正确。判断权仍然在使用者手里。

## 能力清单

- **双视角**：投标人视角（投标前风险筛查，6 节）/ 招标人视角（公告合规检测，7 节）；使用前工具会先询问你的身份，确认后再按对应视角生成报告。
- **形式与阶段自识别**：公开招标、邀请招标、竞争性谈判、竞争性磋商、询价、单一来源、框架协议 7 种形式；采购意向至合同签约 11 个阶段；识别不确定时会先追问使用者确认。
- **八个行业判定库**：通用 / 工程 / IT软件 / 医疗 / 环卫固废 / 车辆交通 / 安保消防 / 文创，按公告关键词自动加载并轻量叠加；七种采购形式各有专属核查点，不只是分类标签。
- **排他性条款检测**：资质门槛、业绩门槛、人员配置、认证与奖项、品牌指向等维度逐条对照，结论表固定为六列；其中「性质」列按硬 / 软区分，「风险」列按极高 / 高 / 中 / 低分档，两者分属不同列、不得混用。
- **公告要素缺项与一致性核对**：预算与限价、截止与开标时间、代理机构与联系方式等披露完整性。
- **法条时效核验**：内置 25 条法源清单与离线核验脚本，报告引用的每一条依据都可追溯。
- **报告即文件**：单文件 HTML，样式与 logo 全部内联，不依赖 CDN、外链字体或第三方图片；A4 可打印，可渲染 PDF 并写入 AIGC 隐式标识。
- **机器自检**：`scripts/check_report.py` 按契约校验占位符、节序节名、列宽列名、结论容器、页脚字段、logo 自洽与禁用词等 102 项，交付前先过机器关。
- **多视角（实验性）**：招标人视角等额外视角为实验性能力，默认不启用、需显式开启（opt-in），不计入投标人 6 节或招标人 7 节的节数结构。

## 能力边界与不做什么

- 只做**公告/公示层级**分析：输入为公告链接或公告 PDF/Word 原件，只读公告正文；公告页随附的章节化完整文件（招标文件正文、评分办法、★条款、需求书、合同草案等）不纳入分析。
- 报告「已读文件清单」只列公告类材料，并注明「另有随附文件 N 份，未纳入」；写了未纳入就不使用其内容。
- 文本未披露的内容一律标「需提供完整文件核实」，不臆测、不补全。
- 不审查特定主体资格，不作点名定性（如围标、量身定制、倾向性锁标等动机指控），不替代律师意见或正式法律意见。
- 不代写标书、不生成投标文件、不编制技术方案或商务应答，也不提供投标代理或投标咨询服务。
- 不提供报价测算、投标文件编制、中标概率预测等公告层级之外的能力。
- 报告正文不出现内部用语与版本信息；**完整招标文件的条款级审查不在本工具范围内**。

## 公告筛查之后：完整招标文件怎么办

如需更完整的分析能力，可前往 [www.yuanzhaocai.cn](https://www.yuanzhaocai.cn) 在线使用，或联系 [contact@yuanhutech.com](mailto:contact@yuanhutech.com) 安排人工交付。标准版的开源已在计划中，具体时间尚未确定。

提醒：本工具不具备处理涉密信息的资质与能力，请勿上传涉密文件或信息。

## 安装与使用

### 环境要求

脚本为 Python 3 程序（建议 Python 3.9 及以上）。仅生成 HTML 报告时无需第三方依赖；下列依赖按你要用的路径安装，缺失时对应路径不可用，不会静默产出残缺报告。

- **运行时**：Python 3.9+（`python3 --version` 可查）；生成 PDF 与 OCR 均为可选路径，不影响 HTML 报告。
- **Python 依赖**：`pypdf`、`reportlab` 为必装——缺失时公告 PDF 无法预解析、`render_pdf.py` 的兜底渲染不可用；`pandas`、`openpyxl`、`python-docx`、`pytesseract` 按需——分别用于 CSV/Excel、Excel、Word(.docx)、OCR 文本提取，缺失时对应格式在 `preprocess.py` 中打印提示并跳过，不中断其余文件。
- **系统依赖**：Chromium 或 WeasyPrint 加 pango（PDF 渲染，二者皆无再退回系统浏览器命令行，仍不可用则不出 PDF）；中文字体（如 Noto Sans CJK / 文泉驿微米黑，缺失时 PDF 中文可能缺字或方框）；LibreOffice（旧版 `.doc` 转 `.docx` 后再解析，缺失时旧版 doc 跳过）；tesseract 与中文语言包（OCR 图片公告，缺失时图片无文本，打印提示并跳过）。

### 使用步骤

1. 把本目录作为一个 Skill 放进你的 Agent Skill 目录。
2. 把公告原文或链接交给 Agent（原文指公告 PDF/Word 原件或粘贴的公告正文，链接指公告页面 URL）。
3. Agent 会先询问你的身份（投标人还是招标人/代理机构），确认后按对应视角输出报告。

就这三步——指使用者侧的动作；Skill 内部另有七步分析流程（判定视角、识别形式与阶段、加载行业库、逐条筛查、法条核验、生成报告、机器自检），详见 [SKILL.md](SKILL.md) 的流程一节。

## 输出物

- **HTML 报告**：单文件、A4 可打印，样式与 logo 全内联；页脚为「工具维护方 / 数据来源 / 生成日期」，无报告编号。
- **使用须知（`references/terms.md`）**：随报告一并交付，写明输入边界、使用范围与责任；不写入报告正文。
- **PDF（可选）**：`render_pdf.py` 渲染并注入页码；`add_aigc_meta.py` 写入 AIGC 隐式标识（PDF Info + XMP）。宿主应通过 `--provider` 传入自身名称；未传入时标注「未指定宿主工具」；使用者也可手工指定。
- **机器自检结果**：`check_report.py` 的 ✅ / ⚠️ / ❌ 清单，交付前必须零 ❌。
- **法条时效清单**：`check_legal_status.py` 输出的「阻塞 / 待联网复核 / 可引用」三类结果。
- **预处理文本（`preprocess.py`）**：输出带 `=== 来源：<文件名> ===` 来源标记；逐文件容错（单个失败不影响其余）；可用 `-o` 落盘，不落盘则打印到标准输出。
- **PDF 渲染行为（`render_pdf.py`）**：三后端自动降级——Playwright / Chromium 优先，其次 WeasyPrint，最后系统浏览器命令行；注入页码、原子替换写出，并设页数与体积闸门；同名 PDF 会被覆盖。
- **AIGC 标识补写（`add_aigc_meta.py`）**：可独立作命令行工具使用；已有 PDF 的用户无需重新渲染，只补写标识即可。

## 脚本与参数

五个脚本均可用 `python3 scripts/<脚本名> ...` 直接调用，参数取自各脚本 `argparse` 定义。

| 脚本 | 用途 | 参数 |
| --- | --- | --- |
| `preprocess.py` | 公告附件预解析为归一化文本 | `files`（一个或多个输入文件，位置参数）；`-o` / `--output`（输出路径，默认不落盘） |
| `check_report.py` | 交付前机器自检 | `<input>`（待校验 HTML，位置参数，可选）；`--source`（指定待校验文件）；`--strict`（把 ⚠️ 警告升级为失败） |
| `render_pdf.py` | HTML → PDF 并注入页码 | `<input>`（输入 HTML，位置参数）；`<output>`（输出 PDF，可选）；`--provider`（AIGC 提供者）；`--creator`（AIGC 创建者） |
| `add_aigc_meta.py` | 为已有 PDF 写入 AIGC 隐式标识 | `<input>`（输入 PDF，位置参数）；`<output>`（输出 PDF，可选）；`--provider`；`--creator` |
| `check_legal_status.py` | 法条时效离线核验 | `--manifest`（清单路径）；`--today`（基准日期）；`--strict`（严格模式）；`--json`（JSON 输出） |

可复制示例：

```bash
python3 scripts/preprocess.py notice.pdf attachments.xlsx -o parsed.txt
python3 scripts/check_report.py samples/sample-report.html --strict
python3 scripts/render_pdf.py report.html report.pdf --provider "MyAgent" --creator "MyReport v1"
python3 scripts/add_aigc_meta.py report.pdf report-tagged.pdf --provider "MyAgent"
python3 scripts/check_legal_status.py --strict --json
```

`check_report.py` 的 `--source` 用于指定待校验文件、`--strict` 把 ⚠️ 警告升级为失败，适用于 Fork 后自检、CI 门禁与跨目录校验（待检报告不在当前目录时）。

默认值：位置参数 `output` 在 `render_pdf.py` / `add_aigc_meta.py` 省略时由脚本按输入名推导；`--provider` 省略时取 `AIGC_PROVIDER`，再省略则「未指定宿主工具」；`--creator` 省略时取 `AIGC_CREATOR`，再省略则「招标公告风险筛查 v1.3.1-opencode」。

### 环境变量

| 变量 | 默认值 | 作用 |
| --- | --- | --- |
| `AIGC_PROVIDER` | 未设置（兜底「未指定宿主工具」） | AIGC 标识主体，优先级低于 `--provider` |
| `AIGC_CREATOR` | 未设置（兜底「招标公告风险筛查 v1.3.1-opencode」） | AIGC 创建者，优先级低于 `--creator` |

## 示例

[投标人视角示例报告](samples/sample-report.html)：虚构项目样例，兼作自检夹具；`check_report.py` 的 102 项自检全部通过。打开即可查看单文件 HTML 的版式、标签语义与页脚字段。

## AIGC 隐式标识（宿主工具署名）

本 skill 不限定使用者类型，个人用户与企业用户均可使用。PDF 的 AIGC 标识主体（provider）由宿主通过 `--provider` 传入自身名称：这是自由文本，脚本不预设平台清单，任意非空名称按原值写入，不校验、不映射、不纠正；宿主未传入时标注「未指定宿主工具」，使用者也可自行手工指定。任何时候不会默认填写杭州源乎科技有限公司。provider 取值优先级：`--provider` > 环境变量 `AIGC_PROVIDER` > 兜底「未指定宿主工具」。creator 取值优先级：`--creator` > 环境变量 `AIGC_CREATOR` > 默认「招标公告风险筛查 v1.3.1-opencode」。

## 法条时效机制

- `references/legal-manifest.json` 是法源唯一登记处：每条含文号、版本、施行日、状态、核验日期、复核周期与备注；标准类多分部条目（如道路交通标志和标线）各分部施行日不同，按单行本执行、清单不写单一施行日。
- `scripts/check_legal_status.py` 离线核验并分三桶输出；复核周期按清单分布：90 天 10 条（默认），30 天 2 条（政府采购法、招标投标法，因修订草案在途），180 天 4 条，365 天 9 条。
- 每次正式分析前必须跑一次，并对本次实际引用的法源联网核验；只有 `.gov.cn` 来源才算已核实，草案（D 类）一律不得作为依据。
- 无网络时降级：以清单缓存状态为准，并在交付说明置顶披露「离线模式」。
- 标准引用必须带标准号、年份与分部号；已被替代的标准只用新标准，旧标准仅作历史沿革。
- 政策类、动态公告类信息（两票制、集采、产品公告、免税目录等）只作提示，不写入正式依据，也不进入 manifest。

## 自定义品牌（Fork 后必读）

Fork 后如需换成自己的品牌，按下面顺序替换，改完跑一遍自检：

1. `references/logo.svg`：替换为你的 logo，并同步替换 `references/template.html` 中内联的 SVG 块（两处必须一致）。
2. `references/template.html`：替换 `{{PB1}}`（默认「源招采 · AI报告」）与 `{{PB2}}` 产品徽章文案。
3. 页脚「工具维护方」：在 `references/template.html` 中替换为你的主体名称。替换后 `check_report.py` 仍可通过——校验只检查三项字段存在与格式，不绑定具体主体名称。
4. `SKILL.md` frontmatter：修改 `name` 与 `description`，并同步 README 标题与 CHANGELOG。
5. `scripts/add_aigc_meta.py`：默认 `--creator` 为 `招标公告风险筛查 v1.3.1-opencode`，可改为你的项目名；`--provider` 为自由文本，按你的运行环境自行传入。
6. `samples/sample-report.html` 中的品牌信息同步替换。
7. 跑 `python3 scripts/check_report.py samples/sample-report.html`，确认零 ❌。

默认 logo 与「源招采 · AI报告」徽章属维护方品牌；Fork 保留原品牌时请保留 [NOTICE](NOTICE)。

## 目录结构

```text
.
├── SKILL.md                    # 主指令：判定 / 硬性约束 / 法条核验 / 分析框架 / Workflow
├── README.md                   # 中文 README（本文件）
├── README_EN.md                # 英文 README
├── LICENSE                     # Apache License 2.0 全文
├── NOTICE                      # 著作权与归属声明
├── CHANGELOG.md
├── .gitignore
├── references/
│   ├── template.html           # A4 报告模板（占位符驱动）
│   ├── disclaimer.md           # 免责声明（按视角二选一）
│   ├── terms.md                # 使用须知
│   ├── legal-basis.md          # 法条依据库
│   ├── legal-manifest.json     # 法源时效清单（25 条）
│   ├── logo.svg                # 默认品牌 logo（内联至模板）
│   └── industry/               # 8 份行业判定库
├── scripts/
│   ├── preprocess.py           # 输入预解析（PDF/Word/Excel/图片/CSV/txt/md/json/html；旧版 doc 经 LibreOffice 转换；OCR 缺失时提示并跳过）
│   ├── check_report.py         # 交付前机器自检
│   ├── render_pdf.py           # HTML → PDF（含页码）
│   ├── add_aigc_meta.py        # PDF 写入 AIGC 隐式标识
│   └── check_legal_status.py   # 法条时效离线核验
└── samples/
    └── sample-report.html      # 虚构项目样例（投标人视角示例），兼作自检夹具
```

## 许可与品牌标识

- 代码、提示词、模板与判定规则均以 [Apache License 2.0](LICENSE) 授权；分发时请保留 [NOTICE](NOTICE)。
- 版权：Copyright 2026 杭州源乎科技有限公司 (Hangzhou Yuanhu Technology Co., Ltd.)。
- 公司名称为企业字号，并非注册商标。Apache-2.0 不授予公司名称、字号、logo 与产品标识的使用权。
- **免责**：本软件按现状提供，不构成法律、商务或投资意见，不构成投标决策建议，亦不构成任何担保；报告由 AI 生成，可能存在遗漏或偏差。维护方仅对代码与技术文档的技术实现负责，不对任何第三方使用本项目生成的 AIGC 内容的准确性、完整性、时效性、合法性及法律效力承担责任。使用前请核对原文并咨询专业人士。

## 贡献方式

- 欢迎 Issue 报告问题、PR 改进规则与模板；提交前请说明动机与影响面。
- 规则或模板改动必须跑 `python3 scripts/check_report.py samples/sample-report.html` 与 `python3 scripts/check_legal_status.py`，保持样例零 ❌。
- 新增法源须登记进 `references/legal-manifest.json`，写明文号、版本、施行日与核验日期。
- 不引入外部 CDN、外链字体或第三方图片，保持模板自包含；文本文件统一 LF。

## 更新日志

见 [CHANGELOG.md](CHANGELOG.md)。

如中英文版本存在歧义，以中文版本为准。

## 常见问题与故障排查

- **OCR 缺失**：图片公告无法提取文本时，`preprocess.py` 打印提示并跳过该图片，其余文件继续处理；安装 `pytesseract` 与系统 tesseract 及中文语言包后重试。
- **无 Playwright**：PDF 渲染自动退回 WeasyPrint，再退回系统浏览器命令行；三者皆不可用则不出 PDF，HTML 报告不受影响。
- **中文字体缺失**：PDF 中文出现缺字或方框时，安装 Noto Sans CJK 或文泉驿微米黑等中文字体。
- **PDF 空白页**：多为模板分页与打印边距设置不匹配；确认使用仓库自带 `template.html`，勿改动 `@page` 的 A4 16mm/14mm 边距与断页规则。
- **Excel 解析失败**：确认已装 `pandas` 与 `openpyxl`；`.xls` 旧格式需先另存为 `.xlsx`，缺失依赖时该文件被跳过并打印提示。

## 安全

如发现安全漏洞，请通过 [contact@yuanhutech.com](mailto:contact@yuanhutech.com) 报告，附复现步骤与影响范围，请勿在公开 Issue 中披露涉密或敏感信息。本工具不具备处理涉密信息的资质与能力，请勿提交涉密公告或附件。

## 维护者

本项目由杭州源乎科技有限公司维护。问题与建议可通过下方邮箱反馈，通常在收到后尽快回复；涉及规则或模板的改动请附动机与影响面。团队具体成员信息不在本仓库公开。

## 联系方式

本项目相关问题可通过以下邮箱联系：contact@yuanhutech.com