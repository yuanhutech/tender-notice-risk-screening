#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
render_pdf.py — 招标公告风险筛查报告 HTML→PDF 跨平台渲染器（统一入口）

支持系统：Windows / Linux / macOS / HarmonyOS 沙箱（Linux 内核）。
统一保证：任何系统、任何可用后端生成的 PDF，正文排版一致（同一 A4 模板 + CSS @page），
页码一致（底部居中「第 N 页」，由本脚本统一注入，与后端无关）。

后端自动探测（首个可用者胜，渲染引擎决定正文排版）：
  1) Playwright (Chromium)   —— 各平台安装同版本 Chromium，渲染效果最一致，首选
  2) WeasyPrint              —— 纯 Python（需系统 pango/fontconfig），无浏览器依赖
  3) 系统浏览器无头 CLI       —— 自动定位 Edge / Chrome / Chromium（各平台路径内置）

三后端统一流程（保证一致性）：
  - 正文"裸渲染"：一律不传打印边距参数，沿用模板 CSS @page { size:A4; margin:16mm 14mm }
  - 页码 overlay：reportlab 在每页底部边距区中央绘制「第 N 页」（距底 8mm，落在 16mm
    底部边距内，不遮挡正文）；页码字体探测系统中文字体（雅黑/苹方/Noto CJK/文泉驿），
    找不到则降级纯数字页码 —— 与后端无关，跨平台视觉一致
  - 写文件一律"临时文件 + 原子替换"：页码注入写入独立输出文件，不改写正在读取的源 PDF
  - 交付闸门：产物经「页数 ≥1 且体积 >0」校验通过后才落盘；校验不过即中止报错，不产出文件
  - 渲染完成后调用 add_aigc_meta.py 注入 AIGC 隐式标识；该步失败不阻断交付，但会打印
    降级提示（不得对外宣称已标注）
  - 中文路径安全：全程在 ASCII 临时目录内渲染，最终 Move 回目标路径

用法:
  python render_pdf.py <input.html> [output.pdf] [--provider 提供者] [--creator 工具名]
  （--provider / --creator 透传给 add_aigc_meta.py；provider 为自由文本，填实际运行本 skill
   的宿主工具名称，未传入时兜底「未指定宿主工具」；creator 默认为项目名「招标公告风险筛查 v1.3.2-opencode」）

各平台首次准备（按需）:
  必装:   pip install pypdf reportlab
  后端1:  pip install playwright && playwright install chromium        （推荐，保一致）
  后端2:  pip install weasyprint                                        （Linux/macOS 常用）
  后端3:  免安装（自动找系统浏览器）；Linux/HarmonyOS 沙箱需系统装有浏览器，
          或安装中文字体后改用后端1/2
  中文字体（排版一致性关键，各平台建议统一安装 Noto Sans CJK SC）:
    Debian/Ubuntu: sudo apt install fonts-noto-cjk
    macOS:         brew install --cask font-noto-sans-cjk
    Windows:       系统自带微软雅黑（如需与 Linux 像素级一致可另装 Noto Sans CJK SC）
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PAGE_BOTTOM_MM = 8.0   # 页码距纸底边距离（mm），位于 16mm 底部边距内
PAGE_FONT_PT = 8.5
PAGE_GRAY = (0.533, 0.533, 0.533)


def log(msg):
    print(msg, flush=True)


def eprint(msg):
    print(msg, file=sys.stderr, flush=True)


def uri_of(path: Path) -> str:
    return path.resolve().as_uri()


# ---------------- 后端 1：Playwright (Chromium) ----------------
def render_playwright(html_path: Path, out_pdf: Path) -> None:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch(args=[
            "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
            "--no-first-run", "--no-default-browser-check",
        ])
        try:
            page = browser.new_page()
            page.goto(uri_of(html_path), wait_until="load", timeout=60000)
            page.wait_for_timeout(1500)  # 等字体/布局稳定
            page.emulate_media(media="print")  # 打印媒体查询生效，模板打印样式不被跳过
            # 不传 margin：沿用模板 CSS @page，与其余后端保持一致
            page.pdf(path=str(out_pdf), format="A4", print_background=True)
        finally:
            browser.close()


# ---------------- 后端 2：WeasyPrint ----------------
def render_weasyprint(html_path: Path, out_pdf: Path) -> None:
    from weasyprint import HTML
    HTML(filename=str(html_path)).write_pdf(str(out_pdf))


# ---------------- 后端 3：系统浏览器无头 CLI ----------------
def find_browser():
    """定位系统浏览器。不依赖环境变量：部分 shell / 沙箱不传递 PROGRAMFILES 一类变量，
    因此"环境变量推导"与"内置绝对路径"两路并行探测，任一命中即可。"""
    if sys.platform == "win32":
        cands = []
        # 路 1：环境变量推导（变量缺失时自动跳过）
        for env in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
            root = os.environ.get(env)
            if not root:
                continue
            for rel in (r"Microsoft\Edge\Application\msedge.exe",
                        r"Google\Chrome\Application\chrome.exe",
                        r"Chromium\Application\chrome.exe"):
                cands.append(Path(root) / rel)
        # 路 2：内置绝对路径（覆盖环境变量缺失或被改写的情况）
        for root in (r"C:\Program Files (x86)", r"C:\Program Files"):
            for rel in (r"Microsoft\Edge\Application\msedge.exe",
                        r"Google\Chrome\Application\chrome.exe",
                        r"Chromium\Application\chrome.exe"):
                cands.append(Path(root) / rel)
        for c in cands:
            if c.is_file():
                return str(c)
        # 路 3：PATH 兜底
        for name in ("msedge", "chrome", "chromium"):
            p = shutil.which(name)
            if p:
                return p
        return None
    if sys.platform == "darwin":
        cands = [
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
            Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
            Path.home() / "Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        ]
        for c in cands:
            if c.is_file():
                return str(c)
        for name in ("google-chrome", "chromium", "chrome", "microsoft-edge"):
            p = shutil.which(name)
            if p:
                return p
        return None
    # linux / harmonyos(linux 内核)
    for name in ("chromium", "chromium-browser", "google-chrome",
                 "google-chrome-stable", "microsoft-edge",
                 "microsoft-edge-stable", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    return None


def render_cli(html_path: Path, out_pdf: Path) -> None:
    browser = find_browser()
    if not browser:
        raise RuntimeError("未找到系统浏览器（Edge/Chrome/Chromium）")
    udir = Path(tempfile.mkdtemp(prefix="tbp_ud_"))
    try:
        proc = subprocess.run(
            [browser, "--headless=new", "--disable-gpu",
             "--no-first-run", "--no-default-browser-check",
             "--no-pdf-header-footer",
             "--virtual-time-budget=5000",  # 等异步字体/布局稳定，降低偶发空白页
             "--user-data-dir=" + str(udir),
             "--print-to-pdf=" + str(out_pdf),
             uri_of(html_path)],
            capture_output=True, text=True, timeout=120,
        )
        for _ in range(40):  # 轮询等落盘（新无头模式偶尔稍晚写入）
            if out_pdf.is_file() and out_pdf.stat().st_size > 0:
                return
            time.sleep(0.3)
        tail = (proc.stderr or "")[-500:]
        raise RuntimeError("浏览器退出但未生成 PDF" + ((": " + tail) if tail else ""))
    finally:
        shutil.rmtree(udir, ignore_errors=True)


# ---------------- 页码 overlay ----------------
def load_cjk_font():
    """注册 reportlab 中文字体，返回字体名；找不到返回 None（降级纯数字页码）。

    优先用 reportlab 内置 Adobe CJK CID 字体（STSong-Light）——它随 reportlab 分发、
    不依赖外部字体文件，且支持中文；可解决 Linux 上 NotoSansCJK 为 PostScript
    outlines (CFF/OTF)、reportlab TTFont 不支持导致的「有字体却注册失败」问题。
    内置 CID 不可用时，再回退到系统 TTF/TTC 文件探测。
    """
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    # 1) 内置 Adobe CJK CID 字体（跨平台、零依赖，首选）
    try:
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        return "STSong-Light"
    except Exception as e:
        sys.stderr.write("[info] 内置 CID 中文字体不可用（%s），回退系统字体探测\n" % e)
    # 2) 系统字体文件探测
    if sys.platform == "win32":
        cands = [
            ("C:/Windows/Fonts/msyh.ttc", 0),
            ("C:/Windows/Fonts/msyh.ttf", None),
            ("C:/Windows/Fonts/simhei.ttf", None),
            ("C:/Windows/Fonts/simsun.ttc", 0),
        ]
    elif sys.platform == "darwin":
        cands = [
            ("/System/Library/Fonts/PingFang.ttc", 0),
            ("/System/Library/Fonts/STHeiti Light.ttc", 0),
            ("/System/Library/Fonts/Supplemental/Songti.ttc", 0),
        ]
    else:  # linux / harmonyos
        cands = [
            ("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc", 0),
            ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
            ("/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf", None),
            ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
            ("/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc", 0),
            ("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf", None),
        ]
    for path, idx in cands:
        if not Path(path).is_file():
            continue
        try:
            if idx is not None:
                pdfmetrics.registerFont(TTFont("CJK", path, subfontIndex=idx))
            else:
                pdfmetrics.registerFont(TTFont("CJK", path))
            return "CJK"
        except Exception as e:
            # 不再静默吞异常：打印诊断，便于定位「字体存在却注册失败」
            sys.stderr.write("[info] 字体注册失败，跳过 %s：%s\n" % (path, e))
            continue
    return None


def overlay_page_numbers(src_pdf: Path, out_pdf: Path, font_name) -> None:
    """读取 src_pdf，在每页底部边距区中央绘制「第 N 页」，另存为 out_pdf。

    **不改写源文件**：结果先写临时文件，再 os.replace 原子替换到 out_pdf；
    src_pdf 全程只读，避免"写回自己正在读取的路径"导致内容流/字体流截断。

    注意：reportlab 对多页共享的子集字体存在跨页映射 bug（第 2 页起中文可能变成方块），
    因此每页页码单独生成一个单页 PDF，再逐页 merge，确保每页都是独立完整的字体子集。
    """
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas
    from reportlab.lib.units import mm
    reader = PdfReader(str(src_pdf))
    n = len(reader.pages)
    work = Path(tempfile.mkdtemp(prefix="tbp_ov_"))
    try:
        ov_files = []
        for i in range(1, n + 1):
            ov_file = work / f"p{i}.pdf"
            c = canvas.Canvas(str(ov_file), pagesize=(210 * mm, 297 * mm))
            c.setFont(font_name if font_name else "Helvetica", PAGE_FONT_PT)
            c.setFillColorRGB(*PAGE_GRAY)
            text = f"第 {i} 页" if font_name else str(i)
            c.drawCentredString(210 * mm / 2, PAGE_BOTTOM_MM * mm, text)
            c.save()
            ov_files.append(ov_file)

        writer = PdfWriter()
        for i in range(n):
            page = reader.pages[i]
            ov_page = PdfReader(str(ov_files[i])).pages[0]
            page.merge_page(ov_page)
            writer.add_page(page)
        tmp_out = work / "numbered.pdf"
        with open(tmp_out, "wb") as f:
            writer.write(f)
        os.replace(str(tmp_out), str(out_pdf))
    finally:
        shutil.rmtree(work, ignore_errors=True)


def verify_pdf(path: Path):
    """交付闸门：校验页数 ≥1 且体积 >0，返回 (页数, 字节数)；不合格抛异常。"""
    from pypdf import PdfReader
    pages = len(PdfReader(str(path)).pages)
    size = path.stat().st_size if path.is_file() else 0
    if pages < 1 or size <= 0:
        raise RuntimeError(f"产物校验未通过（页数={pages}，体积={size} 字节）")
    return pages, size


def is_usable_pdf(path: Path) -> bool:
    """判断某后端产物是否为可用 PDF：存在、体积 >0、文件头 %PDF- 且页数 ≥1。"""
    try:
        if not path.is_file() or path.stat().st_size <= 0:
            return False
        with open(path, "rb") as fh:
            if fh.read(5) != b"%PDF-":
                return False
        pages, _size = verify_pdf(path)
        return pages >= 1
    except Exception:
        return False


def check_aigc_marked(path: Path) -> bool:
    """回读产物，确认 AIGC 隐式标识真的落在元数据里（不采信脚本的自述成功）。

    双通道检查：Info 字典 /AIGCStatus 必须为 ai-generated；XMP 包可选
    （缺失时由调用方按「Info 字典 + XMP」/「仅 Info 字典」分别如实打印）。
    """
    from pypdf import PdfReader
    try:
        rd = PdfReader(str(path))
        md = rd.metadata or {}
        return str(md.get("/AIGCStatus", "")).strip().lower() == "ai-generated"
    except Exception:
        return False


def check_aigc_xmp(path: Path) -> bool:
    """回读产物，确认 XMP 包是否落地（用于如实区分「双通道」/「仅 Info 字典」）。"""
    from pypdf import PdfReader
    try:
        return PdfReader(str(path)).xmp_metadata is not None
    except Exception:
        return False


# ---------------- 主流程 ----------------
INSTALL_HINT = """
修复指引（按系统选择）：
  必装（页码/AIGC 元数据需要）:
    pip install pypdf reportlab
  后端1 Playwright（推荐，排版最一致）:
    pip install playwright && playwright install chromium
  后端2 WeasyPrint（无浏览器依赖）:
    Linux:  sudo apt install libpango-1.0-0 libpangocairo-1.0-0 && pip install weasyprint
    macOS:  brew install pango && pip install weasyprint
  后端3 系统浏览器无头 CLI: 免安装，但需系统装有 Edge/Chrome/Chromium
  中文字体（Linux/HarmonyOS 沙箱必装，否则正文与页码中文会显示为方块）:
    Debian/Ubuntu: sudo apt install fonts-noto-cjk
    Fedora/RHEL:   sudo dnf install google-noto-sans-cjk-fonts
    macOS:         brew install --cask font-noto-sans-cjk
"""


def main():
    ap = argparse.ArgumentParser(description="HTML 报告转 PDF（含页码与 AIGC 隐式标识）")
    ap.add_argument("input", nargs="?", default=None, help="输入 HTML")
    ap.add_argument("output", nargs="?", default=None, help="输出 PDF（缺省与输入同名）")
    ap.add_argument("--provider", default=None,
                    help="AIGC 内容提供者：实际运行本 skill 的宿主工具名称（自由文本，透传给 add_aigc_meta.py）")
    ap.add_argument("--creator", default=None,
                    help="生成工具名称（透传给 add_aigc_meta.py）")
    args = ap.parse_args()
    if not args.input:
        eprint("用法: python render_pdf.py <input.html> [output.pdf] [--provider 提供者] [--creator 工具名]")
        return 2
    html_path = Path(args.input).resolve()
    if not html_path.is_file():
        eprint(f"输入文件不存在: {html_path}")
        return 1
    out_pdf = (Path(args.output).resolve() if args.output
               else html_path.with_suffix(".pdf"))
    out_pdf.parent.mkdir(parents=True, exist_ok=True)

    work = Path(tempfile.mkdtemp(prefix="tbp_"))
    try:
        tmp_html = work / "report.html"
        shutil.copy2(html_path, tmp_html)
        tmp_pdf = work / "out.pdf"

        backends, errors, degraded = [], [], []

        def _discard(path: Path) -> None:
            try:
                if path.exists():
                    path.unlink()
            except OSError:
                pass

        for _label, _err_label, _renderer in (
            ("Playwright(Chromium)", "Playwright", render_playwright),
            ("WeasyPrint", "WeasyPrint", render_weasyprint),
            ("系统浏览器无头 CLI", "浏览器 CLI", render_cli),
        ):
            _discard(tmp_pdf)
            try:
                _renderer(tmp_html, tmp_pdf)
            except Exception as e:
                errors.append(f"{_err_label}: {e}")
                _discard(tmp_pdf)
                continue
            if is_usable_pdf(tmp_pdf):
                backends.append(_label)
                break
            errors.append(f"{_err_label}: 产物不是可用 PDF")
            _discard(tmp_pdf)

        if not is_usable_pdf(tmp_pdf):
            eprint("PDF 渲染失败：全部后端不可用")
            for e in errors:
                eprint("  - " + str(e)[:300])
            eprint(INSTALL_HINT)
            return 1

        # 页码注入：写独立输出文件，源 PDF 只读；失败即中止，不产出未校验产物
        numbered_pdf = work / "out_numbered.pdf"
        try:
            font = load_cjk_font()
            overlay_page_numbers(tmp_pdf, numbered_pdf, font)
            if not font:
                degraded.append("系统中文字体缺失，页码降级为纯数字")
            log("页码已注入（居中「第 N 页」" + ("" if font else "，无中文字体已降级纯数字") + "）")
        except Exception as e:
            eprint(f"页码注入失败，已中止交付（不产出未经校验的 PDF）: {e}")
            return 1
        if not numbered_pdf.is_file() or numbered_pdf.stat().st_size <= 0:
            eprint("页码注入未产出有效文件，已中止交付。")
            return 1
        tmp_pdf = numbered_pdf

        # AIGC 隐式标识：脚本内部走"临时文件 + 原子替换"，写完回读校验；
        # 子进程的 stderr 不再丢弃（降级警告必须浮出到调用方），标识未落地则明确降级
        try:
            meta = Path(__file__).resolve().parent / "add_aigc_meta.py"
            cmd = [sys.executable, str(meta), str(tmp_pdf)]
            if args.provider is not None:
                cmd += ["--provider", args.provider]
            if args.creator is not None:
                cmd += ["--creator", args.creator]
            proc = subprocess.run(cmd,
                                  capture_output=True, text=True, timeout=60,
                                  encoding='utf-8', errors='replace')
            warns = [ln.strip() for ln in (proc.stderr or "").splitlines()
                     if ln.strip() and ("[warn]" in ln or "[error]" in ln)]
            for ln in warns:
                eprint(ln)
            if proc.returncode != 0:
                raise RuntimeError("；".join(warns)[-300:] or f"退出码 {proc.returncode}")
            if check_aigc_marked(tmp_pdf):
                xmp_here = check_aigc_xmp(tmp_pdf)
                branch = "Info 字典 + XMP" if (xmp_here and not warns) else "仅 Info 字典（XMP 降级）"
                log("AIGC 隐式标识已写入（" + branch + "）")
            else:
                degraded.append("AIGC 隐式标识未在产物元数据中检出")
                eprint("AIGC 隐式标识未在产物元数据中检出（已降级，请勿对外宣称已标注）")
            for ln in warns:
                degraded.append(ln[:200])
        except Exception as e:
            degraded.append("AIGC 隐式标识注入失败，PDF 元数据未含 AIGC 标识")
            eprint(f"AIGC 隐式标识注入失败（已降级，请勿对外宣称已标注）: {e}")

        # 交付闸门：页数 ≥1 且体积 >0，通过后才移动文件
        try:
            pages, size = verify_pdf(tmp_pdf)
        except Exception as e:
            eprint(f"产物校验未通过，已中止交付（不移动文件）: {e}")
            return 1

        if out_pdf.exists():
            log(f"输出路径已有同名文件，将被覆盖: {out_pdf}")
        shutil.move(str(tmp_pdf), str(out_pdf))

        log(f"PDF 已生成: {out_pdf}  [后端: {'、'.join(backends)}；共 {pages} 页；{size} 字节]")
        for d in degraded:
            log(f"降级提示: {d}")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
