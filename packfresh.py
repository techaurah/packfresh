#!/usr/bin/env python3
"""PackFresh: freshness and provenance receipts for agent knowledge packs.

Original TechAura code, standard library only, read-only. It audits a plain
folder of knowledge files before you pack or share them with an agent, so a
verified digest never quietly pins expired prices, ownerless claims, or a
secret that slipped into a note.
"""
import argparse, hashlib, json, re, sys
from datetime import date, timedelta
from pathlib import Path

EXTS = {".md", ".markdown", ".txt", ".json"}
META_KEYS = {
    "owner": ("owner", "maintainer", "author"),
    "review_by": ("review_by", "review-by", "expires", "expiry", "valid_until", "valid-until"),
    "source": ("source", "sources", "origin", "reference", "references"),
}
SECRET_RE = re.compile(r"(?i)\b(api[_-]?key|secret|password|passwd|token|private[_-]?key)\b\s*[:=]\s*\S+")
TODO_RE = re.compile(r"(?i)\b(TODO|FIXME|XXX|TBD)\b")
META_RE = re.compile(r"^\s*[-*]?\s*([A-Za-z][A-Za-z0-9_-]*)\s*:\s*(.+?)\s*$")

def parse_meta(text):
    meta = {}
    # frontmatter block if present, else first 40 lines of key: value
    lines = text.splitlines()
    region = lines[:40]
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end:
            region = lines[1:end]
    for line in region:
        m = META_RE.match(line)
        if not m:
            continue
        key, val = m.group(1).lower(), m.group(2).strip().strip('"').strip("'")
        for canon, aliases in META_KEYS.items():
            if key in aliases and canon not in meta:
                meta[canon] = val
    return meta

def parse_date(value):
    if not value:
        return None
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", value)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None

def title_of(text, fallback):
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end:
            lines = lines[end + 1:]
    for line in lines:
        line = line.strip()
        if line.startswith("# "):
            return line[2:].strip()
        if line:
            break
    return fallback

def audit(root, today=None, warn_days=30):
    root = Path(root)
    today = today or date.today()
    files, titles = [], {}
    paths = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in EXTS
                   and ".git" not in p.parts)
    for p in paths:
        raw = p.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        meta = parse_meta(text)
        review = parse_date(meta.get("review_by", ""))
        findings = []
        if not meta.get("owner"):
            findings.append("missing-owner")
        if not meta.get("source"):
            findings.append("missing-source")
        if meta.get("review_by") and review is None:
            findings.append("bad-review-date")
        elif review is None:
            findings.append("missing-review-date")
        elif review < today:
            findings.append("expired")
        elif review <= today + timedelta(days=warn_days):
            findings.append("expiring-soon")
        if SECRET_RE.search(text):
            findings.append("secret-like-line")
        if TODO_RE.search(text):
            findings.append("unfinished-marker")
        title = title_of(text, p.stem)
        key = re.sub(r"\W+", " ", title.lower()).strip()
        if key:
            titles.setdefault(key, []).append(p.relative_to(root).as_posix())
        files.append({
            "path": p.relative_to(root).as_posix(),
            "title": title,
            "owner": meta.get("owner"),
            "source": meta.get("source"),
            "review_by": review.isoformat() if review else meta.get("review_by"),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
            "findings": findings,
        })
    duplicates = {t: ps for t, ps in titles.items() if len(ps) > 1}
    for f in files:
        key = re.sub(r"\W+", " ", f["title"].lower()).strip()
        if key in duplicates:
            f["findings"].append("duplicate-title")
    counts = {}
    for f in files:
        for x in f["findings"]:
            counts[x] = counts.get(x, 0) + 1
    clean = sum(1 for f in files if not f["findings"])
    score = round(100 * clean / len(files)) if files else 100
    manifest = hashlib.sha256(
        "\n".join(f"{f['path']}:{f['sha256']}" for f in files).encode()).hexdigest()
    return {"root": str(root), "today": today.isoformat(), "files": files,
            "duplicates": duplicates, "counts": counts, "clean_files": clean,
            "total_files": len(files), "score": score, "manifest_sha256": manifest}

def main(argv=None):
    ap = argparse.ArgumentParser(description="Freshness and provenance receipts for agent knowledge packs.")
    ap.add_argument("path", nargs="?", default=".", help="folder of knowledge files")
    ap.add_argument("--json", action="store_true", help="print JSON receipt")
    ap.add_argument("--warn-days", type=int, default=30)
    ap.add_argument("--today", help="override today as YYYY-MM-DD, for tests and CI")
    ap.add_argument("--fail-on-expired", action="store_true", help="exit 1 if any file is expired or secret-like")
    ap.add_argument("--min-score", type=int, default=None, help="exit 1 if clean-file score is below this")
    ap.add_argument("--lang", choices=["en", "ur-roman"], default="en")
    a = ap.parse_args(argv)
    today = parse_date(a.today) if a.today else None
    if a.today and today is None:
        ap.error("--today must be YYYY-MM-DD")
    r = audit(a.path, today=today, warn_days=a.warn_days)
    if a.json:
        print(json.dumps(r, indent=2, sort_keys=True))
    elif a.lang == "ur-roman":
        c = r["counts"]
        print(f"PackFresh: {r['total_files']} files, score {r['score']}/100, "
              f"{c.get('expired',0)} expired, {c.get('expiring-soon',0)} jald expire, "
              f"{c.get('missing-owner',0)} baghair owner, {c.get('secret-like-line',0)} secret jaisi lines.")
        for f in r["files"]:
            if f["findings"]:
                print(f"  {f['path']}: {', '.join(f['findings'])}")
        print(f"  manifest sha256: {r['manifest_sha256']}")
    else:
        c = r["counts"]
        print(f"PackFresh: {r['total_files']} files, score {r['score']}/100, "
              f"{c.get('expired',0)} expired, {c.get('expiring-soon',0)} expiring soon, "
              f"{c.get('missing-owner',0)} missing owner, {c.get('secret-like-line',0)} secret-like lines.")
        for f in r["files"]:
            if f["findings"]:
                print(f"  {f['path']}: {', '.join(f['findings'])}")
        print(f"  manifest sha256: {r['manifest_sha256']}")
    bad = r["counts"].get("expired", 0) + r["counts"].get("secret-like-line", 0)
    if a.fail_on_expired and bad:
        return 1
    if a.min_score is not None and r["score"] < a.min_score:
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
