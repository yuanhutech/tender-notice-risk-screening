#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""招标公告风险筛查 · 报告交付前机器初筛

用法：python3 scripts/check_report.py <报告.html> [--source <skill 根目录>] [--strict]

覆盖 SKILL.md「交付前自查」中可机器判定的条目：占位符、五项契约结构与样式、
节序与节名、列宽与列名一致性、定长与上限、强调密度、结论容器、排他表 N=9、
行动清单、页脚三字段、logo 完整性等。
**机器初筛通过 ≠ 可交付**：仍需按 SKILL.md 逐项人工确认（判定内容、措辞、依据等）。
"""
import argparse, math, pathlib, re, sys

# 报告正文禁用词：内部工作用语、版式术语一律不出现在交付件里
BANNED = ['基础版', '公告层级', '条款级', '分析阶段',
          '口径说明', '本版', '节型', '五项契约', '自检', '核验口径', '已核事项基线', '字段固定', 'N=9',
          '试验版本', '试用版']

EXCLUSIVE_DIMS = ['资质门槛', '业绩门槛', '人员配置', '认证与奖项', '品牌指向',
                  '地域限制', '规模条件', '联合体条款', '付款与验收']

# 公告必披露项固定清单（招标人视角第 3 节）——主路 12 / 兼容路 10，顺序固定
DISCLOSE_MAIN = ['项目名称', '项目编号', '预算金额或最高限价', '采购方式', '采购需求概况',
                 '供应商资格条件', '获取采购文件的时间与方式', '投标截止时间',
                 '开标时间与地点', '采购人名称', '采购代理机构名称', '联系人及电话']
DISCLOSE_COMPAT = ['项目名称', '项目编号', '标的与数量', '交易方式与规则', '参与资格条件',
                   '保证金', '报价方式与时间', '成交与交付安排', '异议与联系渠道', '合同主要条款']

C = {
    'label': '开源版',
    'missing_term': '公告要素缺项',
    'missing_forbid': '缺件清单',
    'sections': {
        'bidder': ['公告基本信息', '资格条件速判', '废标雷区', '排他性条款检测',
                   '总体结论与建议', '行动清单与注意事项'],
        'tenderee': ['公告基本信息与要素缺项', '排他性条款检测', '公告信息完整性审查',
                     '程序与公示合规检查', '资格条件合理性审查', '改进建议',
                     '核对清单与注意事项'],
    },
    'exclusive_cols': ['序号', '风险类型', '条款摘要', '等级', '分析', '法条依据'],
    'exclusive_w': ['7%', '12%', '22%', '9%', '24%', '26%'],
    'exclusive_ban': ['位置', '质疑路径'],
    'conclusion_pos': {'bidder': 'before_table', 'tenderee': 'before_table'},
    'conclusion_sec': {'bidder': '总体结论与建议', 'tenderee': '改进建议'},
    'action_groups': {'bidder': ['获取文件前', '获取文件后', '递交与开标当日'],
                      'tenderee': ['发布前自查', '澄清答复时限', '质疑答复准备']},
    'has_exclusive': True,
}

ap = argparse.ArgumentParser()
ap.add_argument('report')
ap.add_argument('--source', default=str(pathlib.Path(__file__).resolve().parents[1]),
                help='skill 根目录（默认取脚本上一级），用于比对 template.html 内联 logo')
ap.add_argument('--strict', action='store_true', help='字数上限 / 强调密度超限时同样判 ❌（默认仅告警）')
a = ap.parse_args()

s = pathlib.Path(a.report).read_text(encoding='utf-8')
ok = fail = warn = 0


def chk(name, cond, detail=''):
    global ok, fail
    if cond:
        ok += 1
        print(f'  \u2705 {name}')
    else:
        fail += 1
        print(f'  \u274c {name}  {detail}')


def tip(name, detail=''):
    """纯提示：只打印，不计数。用于「建议性」版式偏好——--strict 下也不升级为 ❌。"""
    print(f'  \u2139\ufe0f  {name}  {detail}')


def note(name, cond, detail=''):
    """软守卫：默认仅提示，--strict 下升级为 ❌"""
    global ok, fail, warn
    if cond:
        ok += 1
        print(f'  \u2705 {name}')
    else:
        if a.strict:
            fail += 1
            print(f'  \u274c {name}  {detail}')
        else:
            warn += 1
            print(f'  \u26a0\ufe0f  {name}  {detail}')


def hint(name, cond, detail=''):
    """可读性提示：只出 ⚠️，不进 ❌；--strict 下也不升级（可读性属语义判断，误报率高）。"""
    global ok, warn
    if cond:
        ok += 1
        print(f'  \u2705 {name}')
    else:
        warn += 1
        print(f'  \u26a0\ufe0f  {name}  {detail}')


def strip_tags(x):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', x)).strip()


def nchars(x):
    """字数：去空白后的字符数（中文 1 字 = 1）"""
    return len(re.sub(r'\s+', '', strip_tags(x)))


def norm_law(name):
    """法名归一化：去空白并移除「中华人民共和国」前缀。"""
    return re.sub(r'\s+', '', name).replace('中华人民共和国', '')


def match_div(text, start):
    """给定 <div ...> 的起始下标，返回配对的 </div> 之后的下标"""
    depth, i = 0, start
    for m in re.finditer(r'<div\b|</div>', text[start:], re.I):
        depth += 1 if m.group(0).lower().startswith('<div') else -1
        if depth == 0:
            return start + m.end()
    return len(text)


def thead_cols(tbl):
    th = re.search(r'<thead>(.*?)</thead>', tbl, re.S)
    if not th:
        return []
    return [strip_tags(t) for t in re.findall(r'<th[^>]*>(.*?)</th>', th.group(1), re.S)]


def data_rows(tbl):
    tb = re.search(r'<tbody>(.*?)</tbody>', tbl, re.S)
    seg = tb.group(1) if tb else re.sub(r'<thead>.*?</thead>', '', tbl, flags=re.S)
    rows = []
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', seg, re.S):
        rows.append([re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)])
    return rows


i1 = s.find('<div class="redbox">')
i2 = s.find('<div class="disclaimer">')
body = s[i1:i2] if i1 >= 0 and i2 > i1 else s

# ---------- 结构与五项契约 ----------
print('== 结构 / 契约 ==')
chk('无残留占位符', '{{' not in s)
chk('第 1 节字段表为 class="kv"', '<table class="kv">' in s)
chk('第 1 节 kv 无表头行', not re.search(r'<table class="kv">\s*<thead', s))
_tbls = re.findall(r'<table class="([^"]*)">(.*?)</table>', body, re.S)
_no_hdr = [c for c, t in _tbls if c != 'kv' and '<thead' not in t]
chk('非 kv 表格均带标题行(<thead>)', not _no_hdr, str(_no_hdr))
chk('第 1 节 kv 列宽 26% / 74%',
    re.search(r'<table class="kv">\s*<colgroup><col style="width:26%"><col style="width:74%"></colgroup>', s) is not None)
# 招标代理机构 / 传真 / 邮箱为条件字段：材料载明才显示，未载明整行不出现、不写占位文字
COND_KEYS = ('招标代理机构', '采购代理机构', '传真', '邮箱')
COND_STUB = ('未载明', '未披露', '未提供', '未委托', '自行组织', '无代理')
_kv_m = re.search(r'<table class="kv">(.*?)</table>', s, re.S)
_kv_rows = re.findall(r'<tr>(.*?)</tr>', _kv_m.group(1), re.S) if _kv_m else []
_cond_bad = []
for _r in _kv_rows:
    _cells = re.findall(r'<td[^>]*>(.*?)</td>', _r, re.S)
    if len(_cells) < 2:
        continue
    _k = re.sub(r'<[^>]+>', '', _cells[0]).strip()
    _v = re.sub(r'<[^>]+>', '', _cells[1]).strip()
    if _k in COND_KEYS and (not _v or any(w in _v for w in COND_STUB)
                            or _v in ('—', '-', '/', '无')):
        _cond_bad.append((_k, _v))
chk('第 1 节条件字段（代理机构 / 传真 / 邮箱）未载明不出现占位行', not _cond_bad, str(_cond_bad))
chk('第 1 节不写「招标人自行组织」类推断', '自行组织' not in (_kv_m.group(1) if _kv_m else ''))
# 仅在正文（redbox → disclaimer 之间）判定：CSS 注释与元信息不属报告正文
chk(f'含「{C["missing_term"]}」且不得出现「{C["missing_forbid"]}」',
    (C['missing_term'] in body) and (C['missing_forbid'] not in body))
chk('含 已读文件清单', '已读文件清单' in s)
_i_read = body.find('已读文件清单')
_i_tbl = body.find('<table class="kv">')
_i_miss = body.find(C['missing_term'])
if _i_tbl > 0:
    chk('已读文件清单 在 table.kv 上方', _i_read > 0 and _i_read < _i_tbl)
    chk(f'「{C["missing_term"]}」在 table.kv 下方', _i_miss > _i_tbl)

# 输入边界：已读清单只许公告类材料（随附的招标文件不纳入分析）
_rd = re.search(r'已读文件清单[：:]\s*(.{0,600}?)</p>', body, re.S)
_rd_seg = re.split(r'另有|未纳入', _rd.group(1))[0] if _rd else ''
_rd_files = re.findall(r'《([^》]{4,120})》', _rd_seg)
_DOC_KW = ('招标文件', '评分办法', '评标办法', '需求书', '合同草案',
           '合同条款', '资格证明', '工程量清单', '技术规格', '技术需求')
_rd_bad = [x for x in _rd_files if any(k in x for k in _DOC_KW)]
chk('已读文件清单只列公告（随附招标文件不纳入分析）', not _rd_bad, str(_rd_bad[:3]))

_screen = re.findall(r'<table class="screen">(.*?)</table>', body, re.S)
_screen_no_cg = [i + 1 for i, t in enumerate(_screen) if '<colgroup>' not in t]
chk('筛查表( table.screen )均带 <colgroup> 显式列宽', not _screen_no_cg, str(_screen_no_cg))

# ---------- 节序与节名（视角自适应） ----------
print('== 节序 / 节名 ==')
CN_NUM = ['一', '二', '三', '四', '五', '六', '七', '八', '九', '十', '十一', '十二']

_titles = [strip_tags(t) for t in re.findall(r'<h2>(.*?)</h2>', body, re.S)]
# h2 内文为「中文序号+、+节名」→ 去序号后与契约节名比对
_names = [t.split('、', 1)[1] if '、' in t else t for t in _titles]
vp = None
for _k, _exp in C['sections'].items():
    if _names == _exp:
        vp = _k
        break
chk(f'节序与节名逐字一致（{C["label"]} · 节数 {len(_names)}）', vp is not None, str(_names))
_bad_fmt = [t for t in _titles if not re.match(r'^(十一|十二|[一二三四五六七八九十])、\S', t)]
chk('节标题格式为「中文序号+、+节名」', not _bad_fmt, str(_bad_fmt))
if _titles:
    seq = [t.split('、')[0] for t in _titles]
    want = CN_NUM[:len(_titles)]
    chk('中文序号连续且与节序对应', seq == want, f'{seq} vs {want}')

# ---------- 表格形态一致性 ----------
print('== 表格形态 ==')
_mis_cg = []
for _m in re.finditer(r'<table class="([^"]*)">(.*?)</table>', body, re.S):
    _t = _m.group(2)
    _cg = re.search(r'<colgroup>(.*?)</colgroup>', _t, re.S)
    if not _cg:
        continue
    _w = re.findall(r'width:\s*([\d.]+%)', _cg.group(1))
    _c = thead_cols(_t)
    if _c and len(_w) != len(_c):
        _mis_cg.append(f'{_m.group(1)}: {len(_w)}宽 vs {len(_c)}列')
chk('colgroup 列宽数 = 表头列数（所有表）', not _mis_cg, str(_mis_cg))

_over15 = []
for _i, _m in enumerate(re.finditer(r'<table class="(screen|action-plan)">(.*?)</table>', body, re.S)):
    _n = len(data_rows(_m.group(2)))
    if _n > 15:
        _over15.append(f'第{_i + 1}张{_m.group(1)}表 {_n} 行')
chk('单表数据行 ≤ 15 行', not _over15, str(_over15))

# ---------- 定长与上限 ----------
print('== 定长 / 上限 ==')


def limit_for(col):
    if '条款内容' in col:
        return 150, '条款内容列'
    # 法条依据列须容纳「法源全称 + 条号 + 原文引文」，引文不得压缩 → 上限单独放宽
    if col == '法条依据':
        return 110, '法条依据列'
    if col in ('依据', '核实依据') or col.endswith('依据'):
        return 80, '依据列'
    if '分析' in col or '说明' in col:
        return 120, '分析/说明列'
    return 0, ''


_over_len = []
for _m in re.finditer(r'<table class="[^"]*">(.*?)</table>', body, re.S):
    _t = _m.group(1)
    _cols = thead_cols(_t)
    if not _cols:
        continue
    for _r in re.finditer(r'<tr[^>]*>(.*?)</tr>', re.sub(r'<thead>.*?</thead>', '', _t, flags=re.S), re.S):
        _cells = re.findall(r'<td[^>]*>(.*?)</td>', _r.group(1), re.S)
        for _j, _cell in enumerate(_cells):
            if _j >= len(_cols):
                continue
            _lim, _lab = limit_for(_cols[_j])
            if not _lim:
                continue
            _n = nchars(_cell)
            if _n > _lim:
                _over_len.append(f'{_cols[_j]}({_lab}) {_n}>{_lim}')
note('单元格字数上限（分析/说明 ≤120 · 依据 ≤80 · 法条依据 ≤110 · 条款内容 ≤150）', not _over_len, str(_over_len[:6]))

_dense_cell = []
for _sec in re.split(r'(?=<h2>)', body):
    if not _sec.strip():
        continue
    # 单格计数：只计修辞性强调（<b> / .ul）；.badge 属结构化判定列，不计入。
    # 单节不设上限，由判据逐处把关。
    for _cell in re.findall(r'<td[^>]*>(.*?)</td>', _sec, re.S):
        _c = len(re.findall(r'<b>|class="ul"', _cell))
        if _c > 2:
            _dense_cell.append(strip_tags(_cell)[:30])
note('强调密度（单单元格 ≤2 处；badge 不计）', not _dense_cell,
     str(_dense_cell[:3]))
# 密度下限：上限防「满篇加粗」，下限防「通篇平铺」——两者都是不合格。
# 硬判用**定值下限 8 处**（刻意与节数解耦：挂节数会让长报告被迫凑数标注，
# 与「凑数比不标更坏」冲突）；单节是否达标只作提示，不硬判。
_n_sec = len(re.findall(r'<h2>', body))
_n_emph = len(re.findall(r'<b>|class="ul"', body))
chk(f'强调总量不少于 8 处（当前 {_n_sec} 节，防整份报告平铺）', _n_emph >= 8, f'实际 {_n_emph} 处')
_zero_sec = []
for _sec in re.split(r'(?=<h2>)', body):
    if not _sec.strip() or '<h2>' not in _sec:
        continue
    # 纯表格节（无段落、无 .key/.box/.redbox 承载处）无地方可标，豁免；
    # 有正文却不标 = 该节的判断全埋在表格里，读者扫不到
    if not re.search(r'<p[^>]*>|class="(?:key|box|redbox)"', _sec):
        continue
    if not re.search(r'<b>|class="ul"', _sec):
        _zero_sec.append(re.search(r'<h2>(.*?)</h2>', _sec).group(1)[:14])
note('单节至少 1 处强调（纯表格节豁免：无正文即无标注处）', not _zero_sec, str(_zero_sec[:5]))

_red_level = None
if i1 >= 0:
    _red_end = match_div(s, i1)
    _red = s[i1:_red_end]
    _lis = re.findall(r'<li[^>]*>(.*?)</li>', _red, re.S)
    chk('结论前置（.redbox）≤5 条', len(_lis) <= 5, str(len(_lis)))
    _long = [nchars(x) for x in _lis if nchars(x) > 80]
    note('结论前置每条 ≤80 字', not _long, str(_long))
    # 红框首段须为定档行（等级前缀 + badge + 句号），与结论段同款
    _pfx_r = '风险等级：' if vp == 'tenderee' else '门槛等级：'
    _p_first = re.search(r'<p[^>]*>(.*?)</p>', _red, re.S)
    _rv = re.match(
        r'\s*' + re.escape(_pfx_r) +
        r'<span class="badge b-(?:max|high|mid|low|none)">\s*(极高|高|中|低|无)\s*</span>。',
        _p_first.group(1)) if _p_first else None
    chk(f'结论前置红框以「{_pfx_r}」+ 等级标签 + 句号打头', bool(_rv),
        '未见定档段：' + (strip_tags(_p_first.group(1))[:40] if _p_first else '红框内无段落'))
    if _rv:
        _red_level = _rv.group(1)
    _n_red_badge = len(re.findall(r'class="badge', _red))
    chk('结论前置红框内 badge 只出现在定档段（≤1 处）', _n_red_badge <= 1,
        f'实际 {_n_red_badge} 处')
    # 关键命门标题须独立成行 / 块级，不得与定档段挤在同一行
    _km = list(re.finditer(r'【[^】]*关键命门[^】]*】', _red))
    chk('结论前置红框含且仅含 1 处【…关键命门…】标题', len(_km) == 1, f'实际 {len(_km)} 处')
    if len(_km) == 1:
        _km_m = _km[0]
        _pos = _km_m.end()
        _last_open = _last_close = None
        for _bo in re.finditer(r'<b\b[^>]*>', _red[:_km_m.start()]):
            _last_open = _bo
        for _bc in re.finditer(r'</b>', _red[:_km_m.start()]):
            _last_close = _bc
        if _last_open and (_last_close is None or _last_open.end() > _last_close.end()):
            _after_b = re.search(r'</b>', _red[_km_m.end():])
            if _after_b:
                _pos = _km_m.end() + _after_b.end()
        _rest = _red[_pos:]
        _skip = re.match(r'(?:\s|<!--.*?-->)*', _rest, re.S)
        _rest = _rest[_skip.end():] if _skip else _rest
        _BLK_BOUND = re.compile(
            r'^(?:<br\b[^>]*>|'
            r'<(?:p|div|ul|ol|table|h[1-6]|section|blockquote|pre|hr)\b[^>]*>|'
            r'</(?:p|div|ul|ol|table|h[1-6]|section|blockquote|pre)\s*>)',
            re.I)
        _km_ok = bool(_BLK_BOUND.match(_rest))
        _km_tail = strip_tags(_rest)[:30] if _rest else '（标题后无内容）'
        chk('结论前置关键命门标题独立成行 / 块级（标题后须换行或块级边界，不得同行接结论）',
            _km_ok, f'标题后直接出现：{_km_tail}')

# ---------- 内部用语零泄露 ----------
print('== 内部用语 ==')
hits = [t for t in BANNED if t in body]
chk('正文无内部用语 / 产品分级用语', not hits, str(hits))
chk('正文无「分析阶段与口径说明」块名', '分析阶段' not in body and '口径说明' not in body)
chk('正文无「量身定制」定性', '量身定制' not in body)

# ---------- 容器与强调 ----------
print('== 容器 / 强调 ==')
small_blocks = re.findall(r'<[^>]*class="small"[^>]*>(.*?)</(?:p|div)>', body, re.S)
bad_small = [strip_tags(b)[:40] for b in small_blocks
             if not any(lb in strip_tags(b) for lb in
                        ['已读文件清单', C['missing_term']])]
chk('小字(.small)仅用于「已读文件清单 / 缺项清单」辅助注释', not bad_small, str(bad_small)[:120])
chk('「最易忽略」用 .box 黄框承载（非 .key 蓝框、非小字）',
    not re.search(r'class="small">\s*最易忽略', s)
    and not re.search(r'<div class="key">(?:(?!</div>).)*?最易忽略', s, re.S))
chk('表前引导标签不得带「（主表）」冗余内部标注', '（主表）' not in s)
_sub_small = re.search(r'class="(sub|small)">\s*(已披露一票否决项|未披露项的风险分层)', s)
chk('表前引导标签用正文文字（非 .sub/.small 小字）', not _sub_small)
# 第 2 节名按视角从 C 取，不写死关键词：
# 招标人视角第 2 节是「排他性条款检测」，写死「资格条件」会错配到第 5 节「资格条件合理性审查」。
_sec2_name = C['sections'].get(vp, [None, None])[1] if vp else None
_sec2_pat = (r'<h2>[^<]*' + re.escape(_sec2_name) + r'[^<]*</h2>') if _sec2_name else None
_sec2_tag = (_sec2_name + '节') if _sec2_name else '第 2 节'
_sec2 = re.search(_sec2_pat + r'(.*?)(?=<h2>|</body>)', s, re.S) if _sec2_pat else None
chk(_sec2_tag + '表后补充提示用 .key 蓝框 / .box 黄框',
    bool(_sec2) and ('class="key"' in _sec2.group(1) or 'class="box"' in _sec2.group(1)),
    '未见 .key / .box 容器' + ('（节序未识别，无法定位第 2 节）' if not _sec2_pat else ''))

_concl_level = None
_concl = [m.start() for m in re.finditer(r'class="box conclusion"', body)]
chk('全文结论容器恰好 1 个', len(_concl) == 1, f'实际 {len(_concl)} 个')
if len(_concl) == 1 and vp:
    _secname = C['conclusion_sec'][vp]
    _h2 = re.search(r'<h2>[^<]*' + re.escape(_secname) + r'[^<]*</h2>', body)
    if _h2:
        _between = body[_h2.end():_concl[0]]
        _has_tbl = '<table' in _between
        if C['conclusion_pos'][vp] == 'before_table':
            chk(f'结论容器位置：{_secname} 节标题之后、主表之前', not _has_tbl, '结论段出现在表之后')
        else:
            chk(f'结论容器位置：{_secname} 主表之后、节末', _has_tbl, '结论段未置于主表之后')
    # _concl[0] 落在 class="box conclusion" 字面处（标签中段），须回退到 <div 起点再配对
    _dstart = body.rfind('<div', 0, _concl[0])
    _inner = body[_dstart if _dstart >= 0 else _concl[0]:match_div(
        body, _dstart if _dstart >= 0 else _concl[0])]
    chk('结论段为单一自然段（容器内无 <p> 分段）', _inner.count('<p>') + _inner.count('<p ') <= 1,
        str(_inner.count('<p>')))
    # 等级先行、结论随后：结论段首须是结论等级标签（高/中/低/无）
    _p1 = re.search(r'<p[^>]*>(.*?)</p>', _inner, re.S)
    _pfx = '风险等级：' if vp == 'tenderee' else '门槛等级：'
    _g = re.match(r'\s*' + re.escape(_pfx) +
                  r'<span class="badge b-(?:max|high|mid|low|none)">\s*(极高|高|中|低|无)\s*</span>。',
                  _p1.group(1) if _p1 else '')
    chk(f'结论段以「{_pfx}」+ 等级标签 + 句号开头（等级先行、结论随后）', bool(_g),
        '未以「' + _pfx + '」+ badge + 「。」打头：' + (_p1.group(1)[:44] if _p1 else '无段落'))
    if _g:
        _concl_level = _g.group(1)
    chk('结论段含未披露核实声明', '未披露内容需提供完整文件核实' in _inner)
    # 结论段是全篇最该被扫读的段落，通篇无加粗等于没有结论
    _concl_b = len(re.findall(r'<b>', _inner))
    chk('结论段至少 1 处 <b> 加粗（关键判断不得平铺）', _concl_b >= 1, f'实际 {_concl_b} 处')

# 红框定档须与结论段定档同档（两处不可各说各话）
chk('红框定档等级与结论段一致',
    _red_level is not None and _concl_level is not None and _red_level == _concl_level,
    f'红框 {_red_level} / 结论段 {_concl_level}'
    + ('（有等级未解析，不得视为一致）'
       if _red_level is None or _concl_level is None else ''))

chk('无 <em> / <i> 斜体', ('<em>' not in body) and ('<i>' not in body))
chk('正文不出现「阅读说明」', '阅读说明' not in body)
inline = re.findall(r'style="([^"]*)"', s)
chk('行内 style 仅 colgroup 列宽', all(x.startswith('width:') for x in inline),
    str([x for x in inline if not x.startswith('width:')][:3]))

style_block = re.search(r'<style[^>]*>(.*?)</style>', s, re.S)
css = style_block.group(1) if style_block else ''
center_rules = ['td.c1 { text-align:center; }', 'table.screen td:first-child', 'td:has(> .badge)', 'td.num']
miss_center = [r for r in center_rules if r not in css]
chk('居中 CSS 已注入（序号列 + 含 badge 列 + 数值列 .num）', not miss_center, str(miss_center))

_BADGE_TOK = {'极高', '高', '中', '低', '硬', '软', '无'}
_bare = []
for _m in re.finditer(r'<td>(.*?)</td>', body, re.S):
    _inner = strip_tags(_m.group(1))
    if _inner in _BADGE_TOK and 'class="badge' not in _m.group(1):
        _bare.append(_inner)
chk('分类等级标记(高/中/低/硬/软/无)须用 .badge 显著标注', not _bare, str(_bare))

# ---------- 标签色彩语义（一色一义） ----------
print('== 标签色彩语义 ==')
_TOK_CLS = {'极高': 'b-max', '高': 'b-high', '中': 'b-mid', '低': 'b-low', '硬': 'b-hard', '软': 'b-soft', '无': 'b-none',
            '合规': 'b-ok', '一致': 'b-ok', '关注': 'b-warn', '部分一致': 'b-warn',
            '不一致': 'b-bad', '不合规': 'b-bad',
            # 判定词色：答「这一行的判定结论」，与风险等级并列判定词使用。
            # 蓝只挂「硬」（不满足即一票否决）、青只挂「软」（可补正或仅影响评分）。
            '必须完全响应': 'b-fix', '值得正偏离': 'b-pos', '可负偏离': 'b-flex', '可不响应': 'b-na',
            '可让': 'b-pos', '有条件可让': 'b-cau', '不可让': 'b-fix',
            '硬门槛·不可补': 'b-neg', '硬门槛·可补强': 'b-cau',
            '可分包': 'b-flex', '形式性': 'b-na',
            '常规准备即可': 'b-neu'}
# 机会档：「可争取空间」一类「越大越好」的列不答危险性、走正向梯度，
# 其「高 / 中 / 低」与风险等级同名异义。全局扫描拿不到列名，故对机会档合法组合放行，
# 由下面「按列名取色」与「等级列走五档」两头夹住：机会档写错色会被列名校验抓住，
# 等级列借用机会档色会被五档校验抓住。
_QK_MAP = {'高': 'b-pos', '中': 'b-neu', '低': 'b-na'}
_bad_cls = []
for _m in re.finditer(r'<span class="badge (b-[a-z]+)">\s*([^<]*?)\s*</span>', body):
    _cls, _txt = _m.group(1), _m.group(2)
    if _QK_MAP.get(_txt) == _cls:
        continue          # 机会档合法组合，交由列名校验把关
    _want = _TOK_CLS.get(_txt)
    if _want and _cls != _want:
        _bad_cls.append(f'{_txt}→{_cls}(应 {_want})')
chk('标签色彩语义一致（极高=深红实心·低=绿·软=青·无=灰·硬=蓝·中=琥珀·高=红；判定词用实心系列；分类用 .b-fix/.b-pos/.b-flex/.b-neu/.b-cau/.b-neg/.b-na）',
    not _bad_cls, str(_bad_cls[:5]))

# ---------- 按列名取色的列 ----------
# 同名「高 / 中 / 低」在不同列里答的不是同一个问题：机会档答「空间多大」、
# 等级列答「后果多严重」。只看标签文字会互相误判，故按列名逐列校验。
_QK_COLS = {'可争取空间': _QK_MAP}
_LVL_OK = {'b-max', 'b-high', 'b-mid', 'b-low', 'b-none'}
_NAT_OK = {'b-hard', 'b-soft'}
_SEV_COLS = ('等级', '风险等级', '风险', '后果等级')
_colcls = []
for _m in re.finditer(r'<table class="[^"]*">(.*?)</table>', body, re.S):
    _t = _m.group(1)
    _cols = thead_cols(_t)
    if not _cols:
        continue
    _tb = re.search(r'<tbody>(.*?)</tbody>', _t, re.S)
    _seg = _tb.group(1) if _tb else re.sub(r'<thead>.*?</thead>', '', _t, flags=re.S)
    for _tr in re.findall(r'<tr[^>]*>(.*?)</tr>', _seg, re.S):
        _tds = re.findall(r'<td[^>]*>(.*?)</td>', _tr, re.S)
        for _i, _name in enumerate(_cols):
            if _i >= len(_tds):
                continue
            _mp = _QK_COLS.get(_name)
            _ok = _LVL_OK if _name in _SEV_COLS else (_NAT_OK if _name == '性质' else None)
            if not _mp and not _ok:
                continue
            for _bm in re.finditer(r'<span class="badge (b-[a-z]+)">\s*([^<]*?)\s*</span>', _tds[_i]):
                _c, _x = _bm.group(1), _bm.group(2)
                if _mp is not None:
                    if _mp.get(_x) != _c:
                        _colcls.append(f'{_name}列「{_x}」→{_c}（机会档应 {_mp.get(_x, "集外值")}）')
                elif _c not in _ok:
                    _colcls.append(f'{_name}列「{_x}」→{_c}（应 {"/".join(sorted(_ok))}）')
chk('按列名取色一致（机会档走 .b-pos/.b-neu/.b-na；等级 / 后果等级列走五档；性质列走硬 / 软）',
    not _colcls, str(_colcls[:5]))
_tier = re.findall(r'<span class="badge b-tier">\s*([^<]*?)\s*</span>', body)
chk('分类标签不得再用已弃用的 .b-tier（应按 .b-fix/.b-pos/.b-flex/.b-neu/.b-cau/.b-neg/.b-na 取色）',
    not _tier, str(_tier[:6]))

# ---------- 等级标签版式（独占格 / 列位 / 靠左偏好 / 数值列居中） ----------
print('== 等级标签版式 ==')
_LVL_CLS = ('b-max', 'b-high', 'b-mid', 'b-low', 'b-hard', 'b-soft')
_CELL_BADGE = re.compile(r'<span class="badge (b-[a-z]+)">\s*([^<]*?)\s*</span>')
_BADGE_ONLY = re.compile(r'^\s*(?:<span class="badge b-[a-z]+">[^<]*</span>\s*)+$')
_NUM_COLS = ('分值', '占比', '权重')
_LEVEL_NAMES = ('等级', '风险等级', '风险')
_LEVEL_SUGGEST = 3   # 序号列计第 0 列。等级列建议出现在第 1-3 列，超过只作提示，不判错

# 徽章列宽反算：table-layout:fixed 下 .badge 是 inline-block + nowrap，
# 列宽不足时既不换行也不截断，而是贴住单元格左内边距向右溢出、压过列分割线盖住邻列文字。
# 所需列宽 = 标签宽（11×字数 + badge 左右 padding 16 + 边框 2）+ 单元格左右 padding 18 + 右边框 1
_PAGE_PX = 688.0   # .page = 210mm 宽 − 左右各 14mm padding = 182mm ≈ 688px @96dpi
_TD_PAD = 19
_BADGE_PAD = 18


def _badge_px(txt):
    return sum(11.0 if ord(_c) > 0x2E80 else 6.2 for _c in txt)


_cell_shared, _colpos, _nonum, _lvlpos, _colsem, _narrow, _headcut, _vstack = [], [], [], [], [], [], [], []
for _m in re.finditer(r'<table class="([^"]*)">(.*?)</table>', body, re.S):
    _t = _m.group(2)
    _cols = thead_cols(_t)
    if not _cols:
        continue
    # ④ 等级列靠左偏好（建议项）：超过第 3 列只记提示，不进 chk
    _lv = next((_i for _i, _n in enumerate(_cols) if _n in _LEVEL_NAMES), None)
    if _lv is not None and _lv > _LEVEL_SUGGEST:
        _lvlpos.append(f'{_cols[_lv]}（第 {_lv} 列）')
    _tb = re.search(r'<tbody>(.*?)</tbody>', _t, re.S)
    _seg = _tb.group(1) if _tb else re.sub(r'<thead>.*?</thead>', '', _t, flags=re.S)
    _rows = [[(a, c) for a, c in re.findall(r'<td([^>]*)>(.*?)</td>', tr, re.S)]
             for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', _seg, re.S)]
    # ⑤ 表头与数据列语义一致：性质列只放硬/软，等级列只放高档位
    #    —— 换列时只改表头不改单元格，会得到「表头写等级、数据是硬/软」，
    #       此时 ② 列位判断仍成立、badge 仍独占，只有这条能抓住。
    for _i, _name in enumerate(_cols):
        if _name not in ('等级', '风险等级', '风险', '性质'):
            continue
        _allow = ('硬', '软') if _name == '性质' else ('极高', '高', '中', '低', '无')
        for _cells in _rows:
            if _i >= len(_cells):
                break
            _b = _CELL_BADGE.search(_cells[_i][1])
            if _b and _b.group(2) not in _allow:
                _colsem.append(f'{_name}列出现「{_b.group(2)}」')
                break
    # ① 标签独占单元格：等级 / 性质 badge 所在格不得再写说明文字
    for _cells in _rows:
        for _a, _c in _cells:
            _b = _CELL_BADGE.search(_c)
            if _b and _b.group(1) in _LVL_CLS:
                _rest = strip_tags(_CELL_BADGE.sub('', _c))
                if len(_rest) >= 4:
                    _cell_shared.append(f'{_b.group(2)}｜{_rest[:20]}')
    # ② 分类列列位 + ③ 数值列居中
    for _i, _name in enumerate(_cols):
        _vals = []
        for _cells in _rows:
            for _j, (_a, _c) in enumerate(_cells):
                if _j == _i:
                    _vals.append((_a, _c))
        if not _vals:
            continue
        _bo = sum(1 for _a, _c in _vals if _BADGE_ONLY.match(_c))
        if _bo >= 1 and _bo >= len(_vals) * 0.6:
            if _i == 0 or _i == len(_cols) - 1:
                _colpos.append(f'{_name}（第 {_i + 1}/{len(_cols)} 列）')
        if _name in _NUM_COLS:
            for _a, _c in _vals:
                if 'num' not in _a:
                    _nonum.append(f'{_name}：{strip_tags(_c)[:10]}')
    # ⑥ 徽章列宽够不够：按该列最长的实际标签反算，不看 colgroup 写得整不整齐
    _pcts = [float(x) for x in re.findall(r'<col[^>]*width:\s*([\d.]+)%', _t)]
    if len(_pcts) == len(_cols):
        for _i, _name in enumerate(_cols):
            _labs = []
            for _cells in _rows:
                if _i < len(_cells):
                    _b = _CELL_BADGE.search(_cells[_i][1])
                    if _b:
                        _labs.append(_b.group(2))
            if not _labs:
                continue
            _need = max(_badge_px(x) for x in _labs) + _BADGE_PAD
            _got = _pcts[_i] / 100.0 * _PAGE_PX - _TD_PAD
            if _got < _need - 0.5:
                _narrow.append(f'{_name} 列 {_pcts[_i]:g}%（可用 {_got:.0f}px）'
                               f'容不下「{max(_labs, key=_badge_px)}」（需 {_need:.0f}px）')
        # ⑦ 表头放得下：th 是 white-space:nowrap，列宽不够时表头不折行、直接溢出本列，
        #    压在邻列表头上；末列表头则越出表格右边界被截（如「截止时点」只剩「截止时」）。
        for _i, _name in enumerate(_cols):
            _hneed = _badge_px(_name) + _TD_PAD
            _hgot = _pcts[_i] / 100.0 * _PAGE_PX
            if _hgot < _hneed - 0.5:
                _headcut.append(f'{_name} 列 {_pcts[_i]:g}%（{_hgot:.0f}px）放不下表头（需 {_hneed:.0f}px）')
        # ⑧ 竖排堆字：列可用宽 <60px 时正文被迫一行 2–3 字，视觉上成竖条、
        #    行高被撑到 3–4 倍，一张 29 行的表能占三页。短文本列（时点 / 位置 / 名称）尤其容易踩。
        for _i, _name in enumerate(_cols):
            _av = _pcts[_i] / 100.0 * _PAGE_PX - _TD_PAD
            if not _av >= 60:
                for _cells in _rows:
                    if _i >= len(_cells):
                        continue
                    _txt = strip_tags(_cells[_i][1])
                    _lines = math.ceil(_badge_px(_txt) / _av) if _av > 0 else 99
                    if _lines >= 4:
                        _vstack.append(f'{_name} 列 {_pcts[_i]:g}%（可用 {_av:.0f}px）'
                                       f'「{_txt[:12]}」竖排 {_lines} 行')
                        break

chk('等级标签独占单元格（标签不得与说明文字同格）', not _cell_shared, str(_cell_shared[:4]))
chk('表头与数据列语义一致（性质=硬/软，等级=极高/高/中/低）', not _colsem, str(_colsem[:4]))
chk('等级 / 性质标签列不在首列或末列', not _colpos, str(_colpos[:4]))
chk('数值列（分值 / 占比 / 权重）套 class="num" 居中', not _nonum, str(_nonum[:4]))
chk('徽章列宽容得下标签（不压列线、不溢出邻列）', not _narrow, str(_narrow[:4]))
chk('表头列宽容得下表头文字（th 不折行，不够即溢出邻列 / 越出表右边界）', not _headcut, str(_headcut[:4]))
chk('窄列未把正文挤成竖排（每行至少 4 字）', not _vstack, str(_vstack[:4]))
if _lvlpos:
    tip('等级列可再靠左些（建议：序号计第 0 列，等级宜在第 1-3 列）',
        f'偏右 {len(_lvlpos)} 处：{_lvlpos[:4]}')

# ---------- 排他性表 ----------
if C['has_exclusive']:
    # ---------- 排他性表 ----------
    print('== 公告必披露项 ==')
    _sec3 = re.search(r'公告信息完整性审查</h2>(.*?)(?=<h2>|</body>)', s, re.S)
    if _sec3:
        _t3 = re.search(r'<table[^>]*>(.*?)</table>', _sec3.group(1), re.S)
        _r3 = data_rows(_t3.group(1)) if _t3 else []
        _compat3 = ('不属于政府采购' in s) or ('非政府采购' in s)
        _exp3 = DISCLOSE_COMPAT if _compat3 else DISCLOSE_MAIN
        _got3 = [r[0] for r in _r3 if r]
        # 真源已定：含等级列的审查表按等级降序输出，故此处只校验项名集合齐全，不约束行序
        hint(f'必披露项固定清单（{"兼容路 10 项" if _compat3 else "主路 12 项"}）——行数 {len(_exp3)}、项名齐全（按等级降序，顺序不固定）',
             sorted(_got3) == sorted(_exp3), str(_got3))

    print('== 排他性表 ==')
    sec4 = re.search(r'排他性(?:条款检测|与公平竞争审查)</h2>(.*?)(?=<h2>|</body>)', s, re.S)
    chk('排他性节含表格（输出物：表格）', bool(sec4) and '<table' in sec4.group(1), '该节未见 <table>')
    if sec4:
        h4 = sec4.group(1)
        if vp == 'tenderee':
            _ban = re.search(r'已核\s*9\s*项', h4) or ('已核事项基线' in h4)
            chk('排他性（招标人）：不显「已核 9 项」基线行（由 .key 两句引导句承接）', not _ban, '见已核基线行')
        else:
            _bm = re.search(r'已核\s*9\s*项｜([^<\n]*)', h4)
            _bitems = [x.strip() for x in _bm.group(1).split('、') if x.strip()] if _bm else []
            chk('排他性（投标人）：表前须出「已核 9 项」基线条', bool(_bm), '未见基线条')
            chk('排他性（投标人）：基线 9 项名逐字一致（N=9）', _bitems == EXCLUSIVE_DIMS, str(_bitems))
            _pb, _pk = h4.find('已核 9 项'), h4.find('class="key"')
            chk('排他性（投标人）：基线条位于 .key 蓝框之前', 0 <= _pb < _pk, f'基线 {_pb} / 蓝框 {_pk}')
            chk('排他性（投标人）：.key 不再出「以下对常见排他性风险维度逐项审查」套话',
                '以下对常见排他性风险维度逐项审查' not in h4, '套话未删')
        _tbl = re.search(r'<table class="screen">(.*?)</table>', h4, re.S)
        _cols = thead_cols(_tbl.group(1)) if _tbl else []
        chk(f'排他性表列名逐字一致（{" · ".join(C["exclusive_cols"])}）', _cols == C['exclusive_cols'], str(_cols))
        _banhit = [c for c in C['exclusive_ban'] if c in _cols]
        chk(f'排他性表不含被删列（{" / ".join(C["exclusive_ban"])}）', not _banhit, str(_banhit))
        if _tbl:
            _cg = re.search(r'<colgroup>(.*?)</colgroup>', _tbl.group(1), re.S)
            _w = re.findall(r'width:\s*([\d.]+%)', _cg.group(1)) if _cg else []
            chk(f'排他性表 colgroup 宽数 = {len(C["exclusive_cols"])}', len(_w) == len(C['exclusive_cols']),
                str(len(_w)))
        _rows = data_rows(_tbl.group(1)) if _tbl else []
        # 只认「风险类型」列里的维度名——此前在整节文本里找，表前的「已核 9 项｜…」基线行
        # 本身就把 9 个项名列全了，删掉表里任意一行也照样命中，守卫等于空转。
        _dcol = C['exclusive_cols'].index('风险类型') if _tbl else -1
        _dims_tbl = [r[_dcol].strip() for r in _rows if _dcol >= 0 and len(r) > _dcol]
        miss = [d for d in EXCLUSIVE_DIMS if d not in _dims_tbl]
        chk('排他性：9 维度逐行列出（N=9，禁止合并单行）', not miss, str(miss))
        chk('排他性：9 维度齐全且按等级降序（不缺项、不插行）',
            sorted(_dims_tbl) == sorted(EXCLUSIVE_DIMS), str(_dims_tbl))
        _lv_col = C['exclusive_cols'].index('等级') if _tbl else -1
        _rank = {'极高': 0, '高': 1, '中': 2, '低': 3, '无': 4}
        _levels = [_rank.get(r[_lv_col].strip(), 5) for r in _rows if _lv_col >= 0 and len(r) > _lv_col]
        chk('排他性：等级降序（首行即最高档）',
            _levels == sorted(_levels), str(_levels))
        # ---- 六列列宽 / 居中 / 摘要 / 法条依据 ----
        if _tbl and C.get('exclusive_w'):
            _cgw = re.search(r'<colgroup>(.*?)</colgroup>', _tbl.group(1), re.S)
            _gw = re.findall(r'width:\s*([\d.]+%)', _cgw.group(1)) if _cgw else []
            chk('排他性表列宽 = ' + ' / '.join(C['exclusive_w']), _gw == C['exclusive_w'], str(_gw))
        _ci = {k: C['exclusive_cols'].index(k) for k in ('风险类型', '条款摘要', '法条依据')}
        _full = [r for r in _rows if len(r) == len(C['exclusive_cols'])]
        # 风险类型列居中（td 带 .col-c）
        _raw_rows = re.findall(r'<tr\b[^>]*>(.*?)</tr>', _tbl.group(1), re.S) if _tbl else []
        _nocent = []
        for _rr in _raw_rows:
            _tds = re.findall(r'<td([^>]*)>(.*?)</td>', _rr, re.S)
            if len(_tds) != len(C['exclusive_cols']):
                continue
            _attrs, _cell = _tds[_ci['风险类型']]
            if 'col-c' not in _attrs:
                _nocent.append(strip_tags(_cell)[:12])
        chk('排他性表：风险类型列居中（td.class="col-c"）', not _nocent, str(_nocent[:3]))
        # 条款摘要：只摘原文、不掺评价、不罗列排除清单
        _EVAL = ['属形式性', '未超出', '不构成', '构成限制', '符合公平竞争', '无实质', '不具限制', '存在限制']
        _bad_sum, _long_sum, _list_sum = [], [], []
        for _r in _full:
            _t = strip_tags(_r[_ci['条款摘要']])
            if any(w in _t for w in _EVAL):
                _bad_sum.append(_t[:24])
            if len(_t) > 56:
                _long_sum.append((len(_t), _t[:20]))
            if re.match(r'^\s*(未设|未要求|未载明)', _t) and _t.count('、') >= 2:
                _list_sum.append(_t[:24])
        chk('排他性表：条款摘要不掺评价（评价归「分析」列）', not _bad_sum, str(_bad_sum[:3]))
        chk('排他性表：条款摘要 ≤56 字（正文 ≤50 字 + 6 字标点余量）', not _long_sum, str(_long_sum[:3]))
        chk('排他性表：未命中维度摘要不罗列「未要求 A、B、C」', not _list_sum, str(_list_sum[:3]))
        # 法条依据：法源 + 条号 + 原文引文，且只许引库内条文
        # 路径以 --source 指向的 skill 根目录为准，不依赖本脚本所在位置
        _lp = pathlib.Path(a.source) / 'references' / 'legal-basis.md'
        _CJK = '一二三四五六七八九十百千零两'
        _law_ok = set()
        _law_err = ''
        try:
            if not _lp.is_file():
                _law_err = f'未找到白名单文件 {_lp}'
            else:
                for _m in re.finditer(
                        r'^###\s*(?:[A-Z]|\d+)\s*[.．]\s*《([^》]+)》[^\n]*?第([%s]+)条' % _CJK,
                        _lp.read_text(encoding='utf-8'), re.M):
                    _law_ok.add((norm_law(_m.group(1)), _m.group(2)))
                if not _law_ok:
                    _law_err = '白名单解析为空（正则可能回归）'
                elif len(_law_ok) < 26:
                    _law_err = f'白名单仅解析出 {len(_law_ok)} 条，少于 26 条（正则可能回归）'
        except OSError as _e:
            _law_err = f'白名单读取失败：{_e}'
        chk('排他性：法条白名单可加载（references/legal-basis.md ≥26 条）',
            not _law_err, _law_err)
        _noquote, _nolaw, _offlib, _mix = [], [], [], []
        _MAINLAW = ('政府采购法', '招标投标法', '公平竞争审查规则', '招标投标管理办法')
        for _r in _full:
            _t = strip_tags(_r[_ci['法条依据']])
            if '无对应明文条款' in _t:
                continue
            _laws = re.findall(r'《([^》]+)》\s*第([%s]+)条' % _CJK, _t)
            _quotes = re.findall(r'[「『]([^」』]{8,})[」』]', _t)
            if not _laws:
                _nolaw.append(_t[:24])
            if not _quotes:
                _noquote.append(_t[:24])
            for _n, _a in _laws:
                _n2 = norm_law(_n)
                if _law_ok and (_n2, _a) not in _law_ok:
                    _offlib.append(f'{_n2}第{_a}条')
            _has_main = any(k in _t for k in _MAINLAW)
            _has_civil = '民法典' in _t
            if _has_main and _has_civil:
                _mix.append(_t[:24])
        chk('排他性表：法条依据列须给法源 + 条号（禁止只写「依据某某法」）', not _nolaw, str(_nolaw[:3]))
        chk('排他性表：法条依据列须含原文引文（加引号、≥8 字）', not _noquote, str(_noquote[:3]))
        chk('排他性表：只许引 legal-basis.md 库内条文（防臆造法条）', not _offlib, str(_offlib[:5]))
        chk('排他性表：同一行不得主路（政采/招投标）与兼容路（民法典）并列', not _mix, str(_mix[:3]))
        _lv = [r[C['exclusive_cols'].index('等级')] for r in _rows
               if len(r) == len(C['exclusive_cols'])]
        chk('排他性：数据行数 ≥1 且 ≤15', 1 <= len(_rows) <= 15, str(len(_rows)))
        if _lv and all(x == '无' for x in _lv):
            chk('排他性：零命中时仍逐维度单列 9 行（禁止合并单行）', len(_rows) == 9, str(len(_rows)))
        _key = re.search(r'<div class="key"[^>]*>(.*?)</div>', h4, re.S)
        _key_txt = strip_tags(_key.group(1)) if _key else ''
        chk('排他性：表前 .key 蓝框引导句存在', bool(_key), '未见 .key 蓝框')
        _MAIN_KEYS = ['7 个工作日', '10 日前', '15 个工作日']
        _compat = ('不属于政府采购' in _key_txt) or ('非政府采购' in _key_txt)
        if _compat:
            chk('排他性（兼容路）：须声明法定质疑投诉路径不适用', '不适用' in _key_txt, _key_txt[:80])
            if vp != 'tenderee':
                chk('排他性（兼容路·投标人）：须给书面异议路径与送达凭证',
                    ('书面' in _key_txt) and ('凭证' in _key_txt), _key_txt[:80])
                chk('排他性（兼容路·投标人）：须给争议解决依据（民法典或文件约定）',
                    ('民法典' in _key_txt) or ('约定' in _key_txt), _key_txt[:80])
            _leak = [k for k in _MAIN_KEYS if k in _key_txt]
            chk('排他性（兼容路）：不得罗列政采法定时限（写了客户会照着用）', not _leak, str(_leak))
        else:
            chk('排他性：引导句含救济口径（7 个工作日 / 10 日前 / 15 个工作日）',
                all(k in _key_txt for k in _MAIN_KEYS), _key_txt[:80])
    chk('排他性：禁止内部术语「已核事项基线」「N=9」流入客户报告',
        '已核事项基线' not in s and 'N=9' not in s, '报告出现内部术语')

# ---------- 基线与会话要点 ----------
print('== 基线 / 行动清单 ==')
aps = re.findall(r'<table class="action-plan">.*?</table>', s, re.S)
# 无命中时允许「单行替代 3 组」；除此之外必须是 3 组，0 组/2 组一律判未完成
_NO_HIT = '本次未发现需在递交前特别处置的事项' in s or '本次未发现需在发布前特别处置的事项' in s
chk('行动清单三组（无命中可单行替代）', len(aps) == 3 or (not aps and _NO_HIT), str(len(aps)))
if aps and vp:
    # 每组表前须有 <p> 组名（前 / 中 / 后 三段可辨），逐字比对组名关键词
    _heads = C['action_groups'][vp]
    _apos = [m.start() for m in re.finditer(r'<table class="action-plan">', s)]
    _missg = []
    for _i, _p in enumerate(_apos):
        _win = s[max(0, _p - 400):_p]
        _ps = re.findall(r'<(?:p|h3)>([^<]{0,80})</(?:p|h3)>', _win)
        if not any(_heads[min(_i, len(_heads) - 1)] in t for t in _ps):
            _missg.append(f'第{_i + 1}组缺「{_heads[min(_i, len(_heads) - 1)]}」')
    chk('行动清单每组表前有组名行（前 / 中 / 后 时间节点可辨）', not _missg, str(_missg))
    _noseq = []
    for _i, _p in enumerate(_apos):
        _win = s[max(0, _p - 400):_p]
        _seq = '①②③'[min(_i, 2)]
        if not any(t.startswith(_seq) for t in re.findall(r'<h3>([^<]*)</h3>', _win)):
            _noseq.append(f'第{_i + 1}组组名缺序号「{_seq}」')
    chk('行动清单组名以 ①②③ 序号打头（序号紧贴组名）', not _noseq, str(_noseq))
if aps:
    chk('每组五列表头逐字一致',
        all('<th>序号</th><th>时间节点</th><th>地点 / 渠道</th><th>做什么</th><th>不做什么</th>' in t for t in aps))
    _empty_cells = 0
    for _t in aps:
        _cols = thead_cols(_t)
        if _cols and '不做什么' in _cols:
            _ci = _cols.index('不做什么')
            for _r in re.finditer(r'<tr[^>]*>(.*?)</tr>', re.sub(r'<thead>.*?</thead>', '', _t, flags=re.S), re.S):
                _cs = re.findall(r'<td([^>]*)>(.*?)</td>', _r.group(1), re.S)
                if len(_cs) > _ci:
                    _attr, _body = _cs[_ci]
                    _txt = strip_tags(_body).strip()
                    if _txt in ('', '—', '——', '-', '无', '/'):
                        if not ('act-empty' in _attr and _txt == '——'):
                            _empty_cells += 1
    chk('空值列填 —— 并套 act-empty（仅在确无禁则时）', _empty_cells == 0,
        f'未合规空值格 {_empty_cells} 个')
    _counts = [len(data_rows(t)) for t in aps]
    chk('行动清单每组 1–4 条、合计 ≤12 条',
        all(1 <= n <= 4 for n in _counts) and sum(_counts) <= 12, str(_counts))

chk('正文无「标注说明」释义小字（标记不再另设释义段）', '标注说明' not in body)
# 注意事项可能有多处（各节提醒级黄框），位置守卫只关心末节那一处——用 rfind 取最后一个
_idx_notes = max(s.rfind('<h3>注意事项'), s.rfind('【注意事项】'))
chk('注意事项只用黄框承载且不与 h3 重复',
    '<h3>注意事项' not in s and '【注意事项】' in s,
    '不得输出独立 h3 或缺失【注意事项】黄框')
if '<table class="action-plan">' in s:
    _last_ap = s.rfind('<table class="action-plan">')
    chk('注意事项置于三组行动清单之后', _idx_notes > _last_ap,
        f'notes={_idx_notes}, last_action_table={_last_ap}')

# ---------- cover / 页脚 ----------
print('== 封面 / 页脚 ==')
chk('封面四值分列（无合并标签）',
    all(f'<b>{k}：</b>' in s for k in ['预算金额', '最高限价', '投标截止时间', '开标时间'])
    and s.count('{{') == 0, '占位符未渲染（模板装配失败）' if s.count('{{') else '')
chk('无「预算/最高限价」类合并标签', '预算/最高限价' not in s and '投标截止/开标' not in s)
_flat = strip_tags(s)
_foot = re.search(r'工具维护方：\s*(.+?)；\s*数据来源：\s*(.+?)；\s*生成日期：\s*(\d{4}-\d{2}-\d{2})。', _flat)
chk('页脚三项字段齐全（工具维护方 / 数据来源 / 生成日期）', _foot is not None,
    '未按「工具维护方：…；数据来源：…；生成日期：YYYY-MM-DD。」书写')
chk('页脚无旧字段残留（最近修订日 / 报告出具方 / 修订记录）',
    all(k not in _flat for k in ('最近修订日', '报告出具方', '修订记录')))

# ---------- logo（与模板自洽，不绑默认品牌尺寸） ----------
print('== logo 完整性 ==')
svg = re.search(r'<svg.*?</svg>', s, re.S)
chk('报告含内联 logo（<svg>…</svg>）', svg is not None, '未见 <svg> 块，封面 logo 为空')
if svg:
    svg = svg.group(0)
    chk('logo 非空（至少 1 个 <path>）', svg.count('<path') >= 1, str(svg.count('<path')))
    tpl_p = pathlib.Path(a.source) / 'references' / 'template.html'
    if tpl_p.exists():
        _tpl_svg = re.search(r'<svg.*?</svg>', tpl_p.read_text(encoding='utf-8'), re.S)
        if _tpl_svg is None:
            chk('logo 与模板内联块一致（自洽）', False, '模板中未见 <svg>...</svg>')
        else:
            t = _tpl_svg.group(0)
            chk('logo 与模板内联块一致（自洽）', svg == t,
                f'报告 {len(svg)} 字符 / 模板 {len(t)} 字符')
    else:
        note('logo 与模板比对（跳过）', True, f'未找到 {tpl_p}，本次未校验——不等于通过')
    # 默认品牌为 13 个 <path>；替换品牌后数量与长度必然不同，仅作提示、不阻断
    if svg.count('<path') != 13:
        tip('logo 非默认品牌形状（已替换？）', f"{svg.count('<path')} 个 <path>")

# ---------- 依据列来源与层级（第 20 条） ----------
print('== 依据写法提示 ==')
_btxt = strip_tags(body)
# 依据列：法规与文件出处是否分行标源、章节层级是否展开（第 20 条）
_src_weld = []
for _seg in re.findall(r'<td[^>]*>(.*?)</td>', body, re.S):
    _t = strip_tags(_seg)
    if '《' in _t and re.search(r'第[一二三四五六七八九十]+章', _t) and '法规：' not in _t:
        _src_weld.append(_t[:40])
_tight = re.findall(r'第[一二三四五六七八九十]+章[一二三四五六七八九十]+[、\d]', _btxt)
hint('依据已分行标源、章节层级已展开',
     not _src_weld and not _tight,
     f'法规与出处混焊 {_src_weld[:2]}；层级连写 {_tight[:3]}')

# ---------- 呈现层守卫（v1.3.1：节末结论 / 行序 / 最易忽略） ----------
print('== 呈现层 ==')

# 1) 审查型节须有节末结论（.key 蓝框）；概况 / 时间轴 / 清单 / 结论节豁免
_EXEMPT_SEC = ('概况', '基本信息', '时间节点', '行动清单', '核对清单', '结论')
_no_key = []
for _idx, _p in enumerate(re.split(r'(?=<h2>)', body)):
    _m = re.match(r'<h2>(.*?)</h2>', _p, re.S)
    if not _m or _idx == 1:  # 第 1 节（概况 / 基本信息）豁免
        continue
    _nm = strip_tags(_m.group(1))
    _nm = _nm.split('、', 1)[1] if '、' in _nm else _nm
    if any(_k in _nm for _k in _EXEMPT_SEC):
        continue
    if 'class="key"' not in _p and 'class="box"' not in _p:
        _no_key.append(_nm)
hint('审查型节均有节末落点（.key 蓝框 / .box 黄框）', not _no_key, str(_no_key))

# 2) 表格行序：有性质列 → 首行须为本表最高优先级组合；无性质列 → 等级非递增
_LV = {'b-max': 4, 'b-high': 3, 'b-mid': 2, 'b-low': 1, 'b-none': 0}
_NT = {'b-hard': 1, 'b-soft': 0}
_bad_order = []
_ti = 0
for _m in re.finditer(r'<table class="screen">(.*?)</table>', body, re.S):
    _ti += 1
    _t = _m.group(1)
    _cols = thead_cols(_t)
    if not any('等级' in _c for _c in _cols):
        continue
    _has_nt = any('性质' in _c for _c in _cols)
    _tb = re.search(r'<tbody>(.*?)</tbody>', _t, re.S)
    _seg = _tb.group(1) if _tb else re.sub(r'<thead>.*?</thead>', '', _t, flags=re.S)
    _keys = []
    for _tr in re.findall(r'<tr[^>]*>(.*?)</tr>', _seg, re.S):
        _lv = _nt = None
        for _cls in re.findall(r'class="badge (b-max|b-high|b-mid|b-low|b-none|b-hard|b-soft)"', _tr):
            if _cls in _LV and _lv is None:
                _lv = _LV[_cls]
            if _cls in _NT and _nt is None:
                _nt = _NT[_cls]
        if _lv is None:
            continue
        _keys.append((_nt if _nt is not None else 0, _lv))
    if not _keys:
        continue
    if _has_nt:
        _ok_order = _keys[0] == max(_keys)
    else:
        _ok_order = all(_keys[i][1] >= _keys[i + 1][1] for i in range(len(_keys) - 1))
    if not _ok_order:
        _bad_order.append(f'第{_ti}张表（{_cols[0]}）')
hint('审查表按「性质硬→软 / 等级高→低」排序（首行即最高优先级）',
     not _bad_order, str(_bad_order[:3]))

# 3) 最易忽略标记——表内行尾 .tag 方框 ↔ 表后 .box 黄框，须成对出现
_tag_marks = re.findall(r'<td[^>]*>((?:(?!</td>).)*?<span class="tag">★最易忽略</span>(?:(?!</td>).)*?)</td>', body, re.S)
_easy_box = re.search(r'<div class="box">\s*<b>【最易忽略[^】]*】</b>(?:(?!</div>).)*?</div>', body, re.S)
# 豁免：本视角确无最易忽略项时，表内无方框、表后无黄框，均属合规（宁缺勿滥）
if _tag_marks or _easy_box:
    chk('最易忽略表内方框与表后黄框成对出现', bool(_tag_marks) and bool(_easy_box),
        f'表内方框 {len(_tag_marks)} 处 / 黄框 {bool(_easy_box)}')
# 行首红字 .easy 为旧样式，硬禁
_bad_prefix = [m.group(1)[:24] for m in re.finditer(
    r'<td[^>]*>\s*<span class="easy">★最易忽略</span>', body)]
chk('表内「★最易忽略」不得放行首红字 .easy（须行尾 .tag 方框）', not _bad_prefix, str(_bad_prefix[:2]))
# 行尾位置：方框前须有主内容（<b>…</b>），不得空标
_bad_pos = [strip_tags(x)[:24] for x in _tag_marks
            if not re.search(r'</b>\s*<span class="tag">★最易忽略</span>', x)]
chk('「★最易忽略」方框跟在主内容之后（行尾）', not _bad_pos, str(_bad_pos[:2]))
# 表内标记项与表后黄框须逐项对应：编号项数一致（黄框用概括措辞，不逐字比对）
if _tag_marks and _easy_box:
    _box_txt = strip_tags(_easy_box.group(0))
    _n_bullets = len(re.findall(r'[①②③④⑤⑥]', _box_txt))
    hint('表内标记项与黄框编号逐项对应（项数一致）', _n_bullets == len(_tag_marks),
         f'表内 {len(_tag_marks)} 项 / 黄框编号 {_n_bullets} 个')
# 招标方视角不得套用投标方动作项作为最易忽略
if vp == 'tenderee' and _tag_marks:
    _bidder_terms = ['保证金递交', 'CA 解密', '解密窗口', '投标文件加密', '业绩合同扫描件',
                     '须同时提供合同扫描件', '签字盖章', '签章', '上传回执', '基本账户转账']
    _wrong = [strip_tags(re.sub(r'<[^>]+>', '', x))[:30] for x in _tag_marks
              if any(t in strip_tags(x) for t in _bidder_terms)]
    hint('招标方最易忽略未套用投标方动作项', not _wrong, str(_wrong[:2]))

_n_box = len(re.findall(r'<div class="box">\s*(?:<p>)?\s*<b>【', body))
hint('提醒级黄框数量合理（1–8 个）', 1 <= _n_box <= 8, f'命中 {_n_box} 个')

print(f'\n机器初筛（{C["label"]}）：✅ {ok} 项 / ❌ {fail} 项' + (f' / \u26a0\ufe0f {warn} 项告警' if warn else ''))
print('注意：机器初筛仅覆盖可机械判定的版式与字面项，内容判定仍须按 SKILL.md 逐项人工确认。')
sys.exit(1 if fail else 0)
