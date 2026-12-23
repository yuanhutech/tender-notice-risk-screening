#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""法条时效核验（离线）

读取 references/legal-manifest.json，按「verified_at + review_interval_days」计算下次复核日，
输出现行可引用 / 待联网复核 / 阻塞三类清单。本脚本不联网、不改写 manifest。

用法：
  python3 scripts/check_legal_status.py [--manifest 路径] [--today YYYY-MM-DD] [--strict] [--json]

判定口径：
  · 阻塞项：status 不是 A，或 repealed_date 非空——不得作为依据；
  · 待联网复核：pending_draft 为真，或核验日期缺失 / 已过下次复核日——必须联网核验；
  · 可引用：其余条目。

退出码：0 正常（默认模式下无阻塞项；仅有待复核项时仍为 0 并告警）；
        1 默认模式下存在阻塞项，或 --strict 下存在阻塞项 / 待复核项；
        2 参数或读取错误。
"""
import argparse
import json
import sys
from datetime import date, timedelta
from pathlib import Path

DEFAULT_MANIFEST = (Path(__file__).resolve().parents[1]
                    / "references" / "legal-manifest.json")
DEFAULT_INTERVAL = 90
OK_STATUS = "A"


def parse_date(value):
    """解析 ISO 日期；空值或格式非法返回 None。"""
    if value in (None, ""):
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def classify(entry, today, default_interval):
    """返回单条清单项的判定结果。"""
    status = str(entry.get("status") or "").strip().upper()
    verified = parse_date(entry.get("verified_at"))
    repealed_date = str(entry.get("repealed_date") or "").strip()
    try:
        interval = int(entry.get("review_interval_days", default_interval))
    except (TypeError, ValueError):
        interval = default_interval
    next_review = verified + timedelta(days=interval) if verified else None
    pending = bool(entry.get("pending_draft"))
    notes = str(entry.get("notes") or "").strip()

    reasons = []
    if repealed_date:
        bucket = "block"
        reasons.append(f"已废止（{repealed_date}），不得作为依据")
        if notes:
            reasons.append(notes)
    elif status != OK_STATUS:
        bucket = "block"
        reasons.append(f"status={status or '未标注'}，不得作为依据")
        if notes:
            reasons.append(notes)
    else:
        bucket = "ok"
        if pending:
            bucket = "review"
            reasons.append("修订草案征求意见中（pending_draft），必须联网核验")
        if verified is None:
            bucket = "review"
            reasons.append("verified_at 缺失或格式非法，无法确认时效")
        elif next_review is not None and today > next_review:
            bucket = "review"
            reasons.append(f"已过下次复核日 {next_review.isoformat()}，必须联网核验")

    return {
        "id": entry.get("id", ""),
        "name": entry.get("name", ""),
        "version_label": entry.get("version_label", ""),
        "status": status or "未标注",
        "next_review": next_review.isoformat() if next_review else None,
        "needs_online": bucket != "ok",
        "reason": "；".join(reasons),
        "bucket": bucket,
    }


def load_manifest(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    entries = raw.get("sources")
    if not isinstance(entries, list) or not entries:
        raise ValueError("manifest 中未见非空的 sources 列表")
    default_interval = int(raw.get("review_interval_days_default", DEFAULT_INTERVAL))
    return raw, entries, default_interval


def print_text(path, raw, items, today):
    buckets = {"block": [], "review": [], "ok": []}
    for item in items:
        buckets[item["bucket"]].append(item)
    label = f"（v{raw.get('schema_version', 1)} · 更新 {raw.get('updated_at', '未标注')} · 共 {len(items)} 条）"
    print(f"== 法条时效核验（基准日 {today.isoformat()}）==")
    print(f"manifest：{path}{label}")

    print(f"\n[⛔ 阻塞项] {len(buckets['block'])} 条（不得作为依据）")
    for item in buckets["block"]:
        print(f"  · {item['name']}{('（' + item['version_label'] + '）') if item['version_label'] else ''}"
              f" — {item['reason']}")

    print(f"\n[⚠️ 待联网复核] {len(buckets['review'])} 条（引用前必须联网核验）")
    for item in buckets["review"]:
        nxt = item["next_review"] or "未计算"
        print(f"  · {item['name']}{('（' + item['version_label'] + '）') if item['version_label'] else ''}"
              f" — 下次复核 {nxt} — {item['reason']}")

    print(f"\n[✅ 可引用] {len(buckets['ok'])} 条")
    for item in buckets["ok"]:
        print(f"  · {item['name']} — 下次复核 {item['next_review'] or '未计算'}")

    print("\n提示：阻塞项一律不得作为依据；待联网复核项须核验通过后方可引用；"
          "离线时以 manifest 缓存状态为准，并在交付说明中披露。")


def main():
    ap = argparse.ArgumentParser(
        description="法条时效核验（离线）：读取 legal-manifest.json，列出阻塞 / 待复核 / 可引用三类清单")
    ap.add_argument("--manifest", default=str(DEFAULT_MANIFEST),
                    help="manifest 路径（默认 references/legal-manifest.json）")
    ap.add_argument("--today", default=None,
                    help="基准日期 YYYY-MM-DD（默认取本机今天，便于测试）")
    ap.add_argument("--strict", action="store_true",
                    help="存在阻塞项或待复核项时以非零退出")
    ap.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    args = ap.parse_args()

    path = Path(args.manifest).expanduser().resolve()
    if not path.is_file():
        print(f"[error] 未找到 manifest：{path}", file=sys.stderr)
        return 2
    today = parse_date(args.today) if args.today else date.today()
    if today is None:
        print(f"[error] --today 需为 YYYY-MM-DD：{args.today}", file=sys.stderr)
        return 2
    try:
        raw, entries, default_interval = load_manifest(path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"[error] manifest 读取失败：{exc}", file=sys.stderr)
        return 2

    items = [classify(entry, today, default_interval) for entry in entries]
    counts = {
        "block": sum(1 for i in items if i["bucket"] == "block"),
        "review": sum(1 for i in items if i["bucket"] == "review"),
        "ok": sum(1 for i in items if i["bucket"] == "ok"),
        "total": len(items),
    }

    if args.json:
        print(json.dumps({
            "today": today.isoformat(),
            "manifest": str(path),
            "counts": counts,
            "items": items,
        }, ensure_ascii=False, indent=2))
    else:
        print_text(path, raw, items, today)

    if counts["block"]:
        return 1
    if counts["review"]:
        if args.strict:
            return 1
        print(f"[warn] 存在 {counts['review']} 条待联网复核项（默认模式返回 0；--strict 下非零退出）",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())