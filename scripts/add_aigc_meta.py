# -*- coding: utf-8 -*-
"""为 PDF 写入 AIGC 隐式标识，依据《人工智能生成合成内容标识办法》（2025-09-01 施行）
及配套强制性国家标准《网络安全技术 人工智能生成合成内容标识方法》对隐式标识的要求。

写入内容：
- PDF Info 字典：标准字段（Title/Author/Subject/Keywords/Creator/Producer）
  + 含 "AIGC" 标识的元数据键（AIGCStatus / AIGCProvider / AIGCContentId / AIGCGeneratedAt）；
- XMP 元数据：独立的 XMP 包（dc / pdf / xmp / aigc 四组描述），标注 AIGC 来源与内容编号。

两个分支都写完后回读产物校验：
- 校验通过 → 正常退出；
- XMP 分支写不进去 → 打印 [warn] 并以 0 退出，降级为「仅 Info 字典」；
- Info 字典也没写进去 → 打印 [error] 并以非 0 退出，让调用方知道标识未落地。

改写方式：先写同目录临时文件，再 os.replace 原子替换，禁止对源路径原地 "wb" 写入。

用法: python add_aigc_meta.py <input.pdf> [output.pdf] [--provider 提供者] [--creator 工具名]
缺省 output.pdf 则就地原子替换。

AIGC 标识主体（provider）为自由文本：填实际运行本 skill 的宿主工具名称，由宿主 Agent 自行传入；
脚本不预设平台清单，任何非空字符串原样写入，不校验、不映射、不纠正。
取值优先级从高到低：
  1) 命令行 --provider
  2) 环境变量 AIGC_PROVIDER
  3) 兜底「未指定宿主工具」（未传入时）
creator 优先级：--creator > 环境变量 AIGC_CREATOR > 默认「招标公告风险筛查 v1.3.2-opencode」。
任何时候不得默认写公司名。
"""
import os
import sys
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

from pypdf import PdfReader, PdfWriter

DEFAULT_PROVIDER = "未指定宿主工具"  # 兜底值：未传入 provider 时写入，不得默认写公司名
DEFAULT_CREATOR = "招标公告风险筛查 v1.3.2-opencode"
ENV_PROVIDER = "AIGC_PROVIDER"
ENV_CREATOR = "AIGC_CREATOR"
DEFAULT_TITLE = "招标公告风险筛查报告（AI 生成）"
AIGC_SUBJECT = ("本文件内容由人工智能（AI）生成合成（AIGC）；由开源工具生成，仅供参考，"
                "不构成专业法律意见或投标/招标决策依据。")
AIGC_KEYWORDS = "AIGC, AI生成, 人工智能生成合成, 招标公告风险筛查, 公告风险筛查"
AIGC_NS = "urn:tender-notice-risk-screening:aigc:1.0"


def resolve_provider(cli_provider: str) -> str:
    """provider 优先级：--provider > 环境变量 AIGC_PROVIDER > 兜底；自由文本，不校验不映射。"""
    if cli_provider and cli_provider.strip():
        return cli_provider.strip()
    env = os.environ.get(ENV_PROVIDER, "").strip()
    if env:
        return env
    return DEFAULT_PROVIDER


def resolve_creator(cli_creator: str) -> str:
    """creator 优先级：--creator > 环境变量 AIGC_CREATOR > 默认工具名。"""
    if cli_creator and cli_creator.strip():
        return cli_creator.strip()
    env = os.environ.get(ENV_CREATOR, "").strip()
    if env:
        return env
    return DEFAULT_CREATOR


def build_content_id() -> str:
    """内容编号：提供方编码 + 日期 + 随机段，满足唯一性与可追溯要求。"""
    stamp = datetime.now().strftime("%Y%m%d")
    return f"AIGC-{stamp}-{uuid.uuid4().hex[:12].upper()}"


def _esc(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def build_xmp(title: str, content_id: str, created: str,
              provider: str, creator: str) -> bytes:
    """构造独立 XMP 包。pypdf 不提供 XMP 字段级写入，直接给出规范 XML 交给写入器。"""
    doc_id = uuid.uuid4().hex
    inst_id = uuid.uuid4().hex
    xml = "\ufeff" + f"""<?xpacket begin="" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/" x:xmptk="{_esc(creator)}">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about="" xmlns:dc="http://purl.org/dc/elements/1.1/">
   <dc:title><rdf:Alt><rdf:li xml:lang="x-default">{_esc(title)}</rdf:li></rdf:Alt></dc:title>
   <dc:creator><rdf:Seq><rdf:li>{_esc(provider)}</rdf:li></rdf:Seq></dc:creator>
   <dc:description><rdf:Alt><rdf:li xml:lang="x-default">{_esc(AIGC_SUBJECT)}</rdf:li></rdf:Alt></dc:description>
  </rdf:Description>
  <rdf:Description rdf:about="" xmlns:pdf="http://ns.adobe.com/pdf/1.3/">
   <pdf:Producer>{_esc(creator)}</pdf:Producer>
   <pdf:Keywords>{_esc(AIGC_KEYWORDS)}</pdf:Keywords>
  </rdf:Description>
  <rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/">
   <xmp:CreatorTool>{_esc(creator)}</xmp:CreatorTool>
   <xmp:CreateDate>{_esc(created)}</xmp:CreateDate>
   <xmp:ModifyDate>{_esc(created)}</xmp:ModifyDate>
   <xmp:MetadataDate>{_esc(created)}</xmp:MetadataDate>
  </rdf:Description>
  <rdf:Description rdf:about="" xmlns:aigc="{AIGC_NS}" xmlns:xmpmm="http://ns.adobe.com/xap/1.0/mm/">
   <aigc:AIGCStatus>AI-generated</aigc:AIGCStatus>
   <aigc:AIGCProvider>{_esc(provider)}</aigc:AIGCProvider>
   <aigc:AIGCContentId>{_esc(content_id)}</aigc:AIGCContentId>
   <aigc:AIGCGeneratedAt>{_esc(created)}</aigc:AIGCGeneratedAt>
   <xmpmm:DocumentID>uuid:{doc_id}</xmpmm:DocumentID>
   <xmpmm:InstanceID>uuid:{inst_id}</xmpmm:InstanceID>
  </rdf:Description>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""
    return xml.encode("utf-8")


def verify_marks(path: Path) -> dict:
    """回读产物，核对标识是否真的落地（不自述成功）。返回 {'info': bool, 'xmp': bool}。"""
    out = {"info": False, "xmp": False}
    try:
        reader = PdfReader(str(path))
        md = reader.metadata or {}
        out["info"] = str(md.get("/AIGCStatus", "")).strip().lower() == "ai-generated"
        out["xmp"] = reader.xmp_metadata is not None
    except Exception:
        pass
    return out


def add_aigc_metadata(in_path: str, out_path: str,
                      provider: str = DEFAULT_PROVIDER,
                      creator: str = DEFAULT_CREATOR) -> tuple:
    reader = PdfReader(in_path)
    writer = PdfWriter()
    writer.append(reader)
    base = reader.metadata or {}
    # dict-safe：无 /Info 的 PDF 上 metadata 可能是空对象/映射，取 .title 会 AttributeError
    _raw_title = base.get('/Title', '') if hasattr(base, 'get') else ''
    title = str(_raw_title or '').strip() or DEFAULT_TITLE
    content_id = build_content_id()
    created = datetime.now().isoformat(timespec="seconds")

    writer.add_metadata({
        "/Title": title,
        "/Author": provider,
        "/Subject": AIGC_SUBJECT,
        "/Keywords": AIGC_KEYWORDS,
        "/Creator": creator,
        "/Producer": creator,  # 不继承中间渲染器的 Producer，避免产物元数据残留第三方工具名
        "/AIGCStatus": "AI-generated",
        "/AIGCProvider": provider,
        "/AIGCContentId": content_id,
        "/AIGCGeneratedAt": created,
    })

    xmp_ok = True
    try:
        # pypdf 的 writer.xmp_metadata setter 对裸 bytes 会「静默丢弃」（不抛异常、
        # 但写入时未挂到 catalog 的 /Metadata）——必须手工构造 XML Stream 挂到 Root。
        from pypdf.generic import NameObject, DecodedStreamObject
        xmp_bytes = build_xmp(title, content_id, created, provider, creator)
        stream = DecodedStreamObject()
        stream.set_data(xmp_bytes)
        stream[NameObject("/Type")] = NameObject("/Metadata")
        stream[NameObject("/Subtype")] = NameObject("/XML")
        # 必须经 _add_object 提升为「独立间接对象」再挂到 Catalog。PDF 规范要求 stream
        # 只能作为间接对象出现：若直接把流对象赋给 /Metadata，pypdf 会把它内联写成
        # "/Metadata << ... >> stream"，这是非法结构——Catalog 字典里出现 stream 关键字，
        # 严格解析器（QPDF / Acrobat / 各类上传平台）会因 Catalog 无法解析而报
        # 「unable to find /Root dictionary」或等价的语法错误，文件表现为「打不开 / 上传失败」。
        # 正确结果是 Catalog 里写成 "/Metadata N 0 R" 的间接引用。
        writer._root_object[NameObject("/Metadata")] = writer._add_object(stream)
    except Exception as e:
        xmp_ok = False
        print(f"[warn] XMP 隐式标识写入失败，隐式标识降级为 PDF Info 字典：{e}",
              file=sys.stderr, flush=True)

    target = Path(out_path).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix="aigc_", suffix=".pdf", dir=str(target.parent))
    os.close(fd)
    try:
        with open(tmp_name, "wb") as f:
            writer.write(f)
        if os.path.getsize(tmp_name) <= 0:
            raise RuntimeError("临时文件为空，未替换目标文件")
        # mkstemp 固定创建 0600，os.replace 只换内容实体、不重置权限；
        # 显式放行只读位，否则交付件对非 root 进程（阅读器 / 浏览器预览 /
        # Windows 解压后的账户）不可读，表现为「文件打不开」。
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, str(target))  # 原子替换，源文件不被截断
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise

    marks = verify_marks(target)
    if not marks["info"]:
        print("[error] Info 字典 AIGC 标识回读校验未通过，标识未落地", file=sys.stderr, flush=True)
        return content_id, False, marks
    if not marks["xmp"]:
        xmp_ok = False
        print("[warn] XMP 隐式标识未在产物中检出，隐式标识降级为 PDF Info 字典",
              file=sys.stderr, flush=True)
    return content_id, xmp_ok, marks


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="为 PDF 写入 AIGC 隐式标识（PDF Info 字典 + XMP）")
    ap.add_argument("input", help="输入 PDF")
    ap.add_argument("output", nargs="?", default=None, help="输出 PDF（缺省就地原子替换）")
    ap.add_argument("--provider", default=None,
                    help="AIGC 内容提供者：实际运行本 skill 的宿主工具名称（自由文本，原样写入；缺省依次取环境变量 AIGC_PROVIDER → 「%s」）" % DEFAULT_PROVIDER)
    ap.add_argument("--creator", default=None,
                    help=f"生成工具名称（缺省取环境变量 AIGC_CREATOR，再缺省「{DEFAULT_CREATOR}」）")
    args = ap.parse_args(argv)
    provider = resolve_provider(args.provider)
    creator = resolve_creator(args.creator)
    in_path = args.input
    if not os.path.isfile(in_path):
        print(f"输入文件不存在: {in_path}", file=sys.stderr)
        sys.exit(1)
    out_path = args.output or in_path
    content_id, xmp_ok, marks = add_aigc_metadata(in_path, out_path, provider, creator)
    if not marks["info"]:
        sys.exit(1)
    branch = "Info 字典 + XMP" if xmp_ok and marks["xmp"] else "仅 Info 字典（XMP 降级）"
    print(f"AIGC 隐式标识已写入 -> {out_path}（内容编号 {content_id}；隐式标识 {branch}）")


if __name__ == "__main__":
    main()
