#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
preprocess.py — 招投标材料输入预解析

把用户提供的多格式附件**归一化**为带来源标记的可分析文本，供 skill 的
Step1 在分析前调用，弥补「无文本层材料（扫描件 / 图片）」「结构化表格
（Excel / CSV）」两类盲区。

能力：
  - PDF      ：优先提取文本层；文本层为空（扫描件）自动转 OCR
  - 图片      ：png / jpg / jpeg / bmp / tif / tiff → OCR
  - Excel    ：xlsx / xls → 按工作表逐行结构化文本（openpyxl / pandas）
  - CSV      ：按行结构化文本
  - Word     ：docx → 段落 + 表格文本（python-docx）；doc 标注需转换
  - 文本      ：txt / md / json / html / htm（去标签）直接读

OCR 依赖（pytesseract / paddleocr）做**可用性探测**，缺失时优雅降级：
  打印「需 OCR」提示并跳过，绝不阻断整体分析流程。

依赖（均为可选，缺库时软降级，不阻断整体流程）：
  表格：openpyxl（首选）/ pandas（CSV 与 Excel 兜底）
  PDF：pypdf，或系统 pdftotext
  Word：python-docx（docx）；.doc 另需 LibreOffice 或 pywin32，olefile 可做文本流兜底
  OCR：pytesseract + 系统 tesseract、paddleocr
  HTML：bs4（缺失时回退正则去标签）

用法：
  python preprocess.py <file1> [file2 ...] [-o out.txt]
  不传 -o 时结果打印到 stdout。
  单个文件解析失败不影响其余文件（逐文件容错）。

输出形态（归一化文本）：
  === 来源：<filename> ===
  <该文件提取的文本，或结构化行>

来源标记是后续「材料缺件 / 文件清单 / 交叉比对」的唯一可靠锚点，
调用方须原样保留、不得丢弃。
"""

import argparse
import re
import subprocess
import sys
import traceback
from pathlib import Path


# --------------------------------------------------------------------------
# 依赖探测（惰性，避免无谓 import 失败）
# --------------------------------------------------------------------------
def _have(modname: str) -> bool:
    try:
        __import__(modname)
        return True
    except Exception:
        return False


OCR_ENGINE = None  # 在 main 里探测填充：'pytesseract' | 'paddleocr' | None


def _detect_ocr():
    """探测可用 OCR 引擎，返回引擎名或 None。"""
    # 优先 pytesseract（轻量、依赖系统 tesseract）
    if _have("pytesseract"):
        try:
            import shutil
            if shutil.which("tesseract"):
                return "pytesseract"
        except Exception:
            pass
    # 兜底 paddleocr（自带模型，较重）
    if _have("paddleocr"):
        return "paddleocr"
    return None


def ocr_image(path: Path) -> str:
    """对图片做 OCR，返回识别文本；引擎不可用返回空串（由调用方标注）。"""
    if OCR_ENGINE == "pytesseract":
        try:
            import pytesseract
            from PIL import Image
            img = Image.open(str(path))
            # 中文 + 英文；按需可扩展语言包
            return pytesseract.image_to_string(img, lang="chi_sim+eng")
        except Exception as e:
            sys.stderr.write(f"[warn] pytesseract OCR 失败 {path.name}: {e}\n")
            return ""
    if OCR_ENGINE == "paddleocr":
        try:
            from paddleocr import PaddleOCR
            # PaddleOCR 2.x/3.x 参数与返回结构不同：2.x 用 show_log + [box, (text, score)]，
            # 3.x 移除了 show_log 且 predict() 返回 dict。此处按 2.x 调用，构造参数失败时
            # 降级重试 3.x，并对两种结果结构都做解析，避免旧 API 静默返回空串。
            try:
                ocr = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
            except (TypeError, ValueError):
                ocr = PaddleOCR(use_angle_cls=True, lang="ch")
            res = ocr(str(path))
            if isinstance(res, dict):
                res = res.get('rec_texts') or res.get('result') or []
            lines = []
            for block in (res or []):
                if not block:
                    continue
                for line in block:
                    if isinstance(line, str):
                        if line.strip():
                            lines.append(line.strip())
                        continue
                    if len(line) >= 2 and isinstance(line[1], (list, tuple)):
                        txt = line[1][0] if line[1] else ""
                        if txt:
                            lines.append(txt)
            return "\n".join(lines)
        except Exception as e:
            sys.stderr.write(f"[warn] paddleocr OCR 失败 {path.name}: {e}\n")
            return ""
    return ""


# --------------------------------------------------------------------------
# 各格式解析
# --------------------------------------------------------------------------
IMG_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}
DOC_EXT = {".docx"}
OLDER_DOC_EXT = {".doc"}
XLS_EXT = {".xlsx", ".xls"}
CSV_EXT = {".csv"}
PDF_EXT = {".pdf"}
TXT_EXT = {".txt", ".md", ".json", ".text", ".html", ".htm"}


def _marker(name: str) -> str:
    return f"\n=== 来源：{name} ===\n"


def _strip_html(html: str) -> str:
    # 极简去标签（避免引入 bs4 硬依赖；bs4 在沙箱已预装，优先用）
    try:
        from bs4 import BeautifulSoup
        return BeautifulSoup(html, "html.parser").get_text("\n")
    except Exception:
        return re.sub(r"<[^>]+>", "", html)


def parse_pdf(path: Path) -> str:
    """提取 PDF 文本层；空则尝试 OCR 图片页。"""
    text = ""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        pages = []
        for i, pg in enumerate(reader.pages, 1):
            t = pg.extract_text() or ""
            pages.append(t)
        text = "\n".join(pages)
    except Exception as e:
        sys.stderr.write(f"[warn] pypdf 提取失败 {path.name}: {e}\n")
        # 退而求其次用 pdftotext CLI
        try:
            r = subprocess.run(
                ["pdftotext", "-layout", str(path), "-"],
                capture_output=True, text=True, timeout=60,
            )
            if r.returncode == 0:
                text = r.stdout
        except Exception:
            pass

    # 文本层为空（扫描件）→ OCR 逐页转图
    if not text.strip() and OCR_ENGINE:
        sys.stderr.write(f"[info] {path.name} 文本层为空，尝试 OCR\n")
        try:
            from pdf2image import convert_from_path
            imgs = convert_from_path(str(path), dpi=200)
            text = "\n".join(_ocr_pil(im) for im in imgs)
        except Exception as e:
            sys.stderr.write(f"[warn] PDF OCR 失败 {path.name}: {e}\n")
            text = ""
    if not text.strip():
        text = "（该 PDF 文本层为空且当前环境未启用 OCR，无法提取正文；如为扫描件请确认 OCR 引擎已安装）"
    return text


def _ocr_pil(im) -> str:
    """对 PIL 图片对象直接 OCR（绕过文件系统）。"""
    if OCR_ENGINE == "pytesseract":
        try:
            import pytesseract
            return pytesseract.image_to_string(im, lang="chi_sim+eng")
        except Exception:
            return ""
    if OCR_ENGINE == "paddleocr":
        import shutil, tempfile
        tmpdir = Path(tempfile.mkdtemp())
        try:
            tmp = tmpdir / "_ocr.png"
            im.save(str(tmp))
            return ocr_image(tmp)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
    return ""


def parse_image(path: Path) -> str:
    if not OCR_ENGINE:
        return "（该图片需 OCR，当前环境未安装 OCR 引擎，无法识别文字）"
    txt = ocr_image(path)
    return txt.strip() or "（OCR 未识别到文字）"


def parse_excel(path: Path) -> str:
    """Excel → 按工作表的结构化文本。"""
    out = []
    try:
        import openpyxl
        wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
        for ws in wb.worksheets:
            out.append(f"（Excel·工作表：{ws.title}）")
            rows = []
            for row in ws.iter_rows(values_only=True):
                cells = ["" if c is None else str(c) for c in row]
                if any(cells):
                    rows.append(" | ".join(cells))
            out.append("\n".join(rows[:2000]))  # 单表上限防爆
            if ws.max_row and ws.max_row > 2000:
                out.append(f"（该表共 {ws.max_row} 行，仅提取前 2000 行）")
        return "\n".join(out)
    except Exception as e:
        sys.stderr.write(f"[warn] openpyxl 解析失败 {path.name}: {e}\n")
        # 兜底 pandas
        try:
            import pandas as pd
            out = []
            for sheet, df in pd.read_excel(str(path), sheet_name=None).items():
                out.append(f"（Excel·工作表：{sheet}）")
                out.append(df.to_string(index=False))
            return "\n".join(out)
        except Exception as e2:
            return f"（Excel 解析失败：{e2}）"


def parse_csv(path: Path) -> str:
    try:
        import pandas as pd
        df = pd.read_csv(str(path))
        return df.to_string(index=False)
    except Exception as e:
        # 退而求其次按行读
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            return f"（CSV 解析失败：{e}）"


def parse_docx(path: Path) -> str:
    if not _have("docx"):
        return "（docx 需 python-docx，当前未安装；请转换为 PDF 后重试）"
    try:
        from docx import Document
        doc = Document(str(path))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for ti, table in enumerate(doc.tables, 1):
            parts.append(f"（Word·表格{ti}）")
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells]
                parts.append(" | ".join(cells))
        return "\n".join(parts)
    except Exception as e:
        return f"（docx 解析失败：{e}）"


def _convert_old_doc(path: Path) -> str:
    """把 .doc(Word 97-2003, OLE2) 转成临时 .docx 并解析，返回文本；失败返回空串。

    依次尝试：LibreOffice → Windows Word COM。任一成功即返回；临时目录在 finally 中清理。
    """
    import shutil
    import tempfile

    tmpdir = Path(tempfile.mkdtemp(prefix="prep_doc_"))
    try:
        out = None
        # 1) LibreOffice
        for exe in ("soffice", "libreoffice"):
            if shutil.which(exe):
                try:
                    subprocess.run(
                        [exe, "--headless", "--convert-to", "docx",
                         "--outdir", str(tmpdir), str(path)],
                        capture_output=True, timeout=180, check=False)
                    cand = tmpdir / (path.stem + ".docx")
                    if cand.exists() and cand.stat().st_size > 1024:
                        out = cand
                        break
                except Exception:
                    pass
        # 2) Windows Word COM
        if out is None and sys.platform == "win32":
            try:
                import win32com.client as win32  # type: ignore
                cand = tmpdir / (path.stem + ".docx")
                app = win32.DispatchEx("Word.Application")
                app.Visible = False
                try:
                    d = app.Documents.Open(str(path.resolve()), ReadOnly=True,
                                           AddToRecentFiles=False)
                    d.SaveAs2(str(cand), FileFormat=16)   # 16 = wdFormatDocumentDefault(.docx)
                    d.Close(False)
                finally:
                    app.Quit()
                if cand.exists() and cand.stat().st_size > 1024:
                    out = cand
            except Exception:
                pass
        if out is None:
            return ""
        txt = parse_docx(out)
        return txt if txt and not txt.startswith("（docx ") else ""
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


def _ole_doc_text(path: Path) -> str:
    """OLE 文本流粗提取（零外部依赖，仅需 olefile）。

    Word 97-2003 的正文以 UTF-16LE 存于 WordDocument 流，按「长中文/ASCII 连续片段」
    抓取可恢复绝大部分可读内容。**可能乱序或遗漏**，故显式标注需人工抽查。
    """
    try:
        import olefile
    except ImportError:
        return ""
    try:
        ole = olefile.OleFileIO(str(path))
        if not ole.exists("WordDocument"):
            return ""
        data = ole.openstream("WordDocument").read()
        ole.close()
    except Exception:
        return ""
    text = data.decode("utf-16-le", errors="ignore")
    runs = re.findall(
        r"[\u4e00-\u9fa5，。、；：！？（）《》【】“”‘’%0-9A-Za-z．\.\-—·/]{20,}", text)
    body = "\n".join(runs)
    if len(body) < 500:
        return ""
    return ("（旧版 .doc 无结构化解析器，以下为文本流粗提取结果："
            "段落顺序可能与原文不一致、表格可能错位，关键条款须回原文核对）\n" + body)


def parse_old_doc(path: Path) -> str:
    """.doc（Word 97-2003）解析：转换优先，文本流粗提取兜底。"""
    converted = _convert_old_doc(path)
    if converted:
        return converted
    rough = _ole_doc_text(path)
    if rough:
        return rough
    return ("（.doc 为旧格式且转换失败：请另存为 .docx 或 PDF 后重试；"
            "或安装 LibreOffice / python-docx + pywin32 以启用自动转换）")


def parse_text(path: Path) -> str:
    try:
        raw = path.read_text(encoding="utf-8", errors="ignore")
        if path.suffix.lower() in (".html", ".htm"):
            return _strip_html(raw)
        return raw
    except Exception as e:
        return f"（文本读取失败：{e}）"


def parse_file(path: Path) -> str:
    ext = path.suffix.lower()
    try:
        if ext in PDF_EXT:
            return parse_pdf(path)
        if ext in IMG_EXT:
            return parse_image(path)
        if ext in XLS_EXT:
            return parse_excel(path)
        if ext in CSV_EXT:
            return parse_csv(path)
        if ext in DOC_EXT:
            return parse_docx(path)
        if ext in OLDER_DOC_EXT:
            return parse_old_doc(path)
        if ext in TXT_EXT:
            return parse_text(path)
        # 未知扩展名：按文本尝试，失败标注
        return parse_text(path) + f"\n（未知扩展名 {ext}，按文本处理）"
    except Exception as e:
        sys.stderr.write(f"[error] 解析 {path.name} 异常: {e}\n")
        traceback.print_exc()
        return f"（解析异常：{e}）"


# --------------------------------------------------------------------------
# 主流程
# --------------------------------------------------------------------------
def main():
    global OCR_ENGINE
    ap = argparse.ArgumentParser(description="招投标材料输入预解析")
    ap.add_argument("files", nargs="+", help="待解析的文件路径")
    ap.add_argument("-o", "--output", help="输出文件（默认 stdout）")
    args = ap.parse_args()

    OCR_ENGINE = _detect_ocr()
    if not OCR_ENGINE:
        sys.stderr.write(
            "[info] 未检测到 OCR 引擎（pytesseract/paddleocr）；"
            "扫描件与图片将标注「需 OCR」并跳过文字提取。\n"
        )

    blocks = []
    for f in args.files:
        p = Path(f)
        if not p.is_file():
            sys.stderr.write(f"[warn] 文件不存在，跳过：{f}\n")
            continue
        sys.stderr.write(f"[info] 解析：{p.name}\n")
        body = parse_file(p)
        blocks.append(_marker(p.name) + body)

    result = "\n".join(blocks).strip() + "\n"

    if args.output:
        _out = Path(args.output)
        try:
            _out.parent.mkdir(parents=True, exist_ok=True)
            _out.write_text(result, encoding="utf-8")
        except OSError as e:
            print(f"[error] 写出失败 {_out}: {e}", file=sys.stderr)
            return 2
        print(f"已写出 {len(blocks)} 个来源，共 {len(result)} 字符 → {_out}",
              file=sys.stderr)
    else:
        sys.stdout.write(result)


if __name__ == "__main__":
    main()
