"""Validate a digest, exclude previous papers, and write JSON or Markdown to stdout."""
import argparse
import html
import json
import re
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "schemas/report.schema.json").read_text("utf8"))
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=FormatChecker())


def keys(p):
    title = unicodedata.normalize("NFKC", p["title"]).casefold()
    title = "".join(c for c in title if c.isalnum())
    if not title:
        raise ValueError("Empty normalized title")
    ids = {p["paper_id"].lower(), "title:" + title}
    if p["doi"]:
        ids.add("doi:" + p["doi"].lower())
    return ids


def check(report):
    VALIDATOR.validate(report)
    start, end = (datetime.fromisoformat(report[k]) for k in ("start", "end"))
    if start > end or len(report["papers"]) > report["searched"]:
        raise ValueError("Invalid period or count")
    if report["status"] == "unavailable" and report["papers"]:
        raise ValueError("Cannot select papers without search results")
    for p in report["papers"]:
        if not start <= datetime.fromisoformat(p["published"]) <= end:
            raise ValueError("Outside publication window")
        if p["score"] != sum(p["scores"].values()):
            raise ValueError("Score mismatch")
        if p["paper_id"].startswith("doi:") and p["paper_id"] != "doi:" + (p["doi"] or "").lower():
            raise ValueError("DOI mismatch")
        if p["paper_id"].startswith("arxiv:") and p["version"] is None:
            raise ValueError("Missing arXiv revision")
        keys(p)


def select(report, history=(), limit=5):
    check(report)
    seen = set()
    for prior in history:
        check(prior)
        for paper in prior["papers"]:
            seen.update(keys(paper))
    selected = []
    def rank(p):
        return p["score"], p["scores"]["relevance"], p["scores"]["reliability"], p["version"] or 0

    for paper in sorted(report["papers"], key=rank, reverse=True):
        ids = keys(paper)
        if ids.isdisjoint(seen) and len(selected) < limit:
            selected.append(paper)
        seen.update(ids)
    return dict(report, papers=selected)


def clean(text):
    return re.sub(r"([\\*_\[\]()!#|~" + chr(96) + r"])", r"\\\1", html.escape(" ".join(text.split())))


def japan_time(value):
    return datetime.fromisoformat(value).astimezone(timezone(timedelta(hours=9))).isoformat()


def markdown(report):
    state = {"ok": "完了", "partial": "一部のみ確認", "unavailable": "検索不可"}[report["status"]]
    lines = ["# SDV Paper Digest", f"{japan_time(report['start'])} 〜 {japan_time(report['end'])}",
             f"{state} · 調査 {report['searched']} 件 · 選出 {len(report['papers'])} 件",
             clean(report["coverage"])]
    for p in report["papers"]:
        lines += [
            f"## {clean(p['title_ja'])} · {p['score']}/100",
            clean(p["title"]),
            clean("初回公開 " + japan_time(p["published"]) + " · " + " / ".join(p["topics"])),
            "### 1. どんなもの？",
            "\n".join("- " + clean(s) for s in p["summary"]),
            "**著者の主張**　" + clean(p["claims"]),
            "### 2. 先行研究と比べてどこがすごい？", clean(p["difference"]),
            "### 3. 技術や手法のキモはどこ？", clean(p["method"]),
            "### 4. どうやって有効だと検証した？", clean(p["results"]),
            "**確認範囲**　" + clean(p["evidence"]),
            "### 5. 議論はある？", clean(p["limits"]),
            "### 6. 次に読むべき論文は？",
        ]
        for ref in p["related"]:
            lines += [f"{clean(ref['title'])} <{ref['url']}>", clean(ref["relation"])]
        lines += [
            "### SDVへの応用案（AIの考察）", clean(p["application"]),
            "**想定読者**　" + clean(p["readers"]),
            "### 採点理由",
            " · ".join(f"{label} {p['scores'][key]}" for key, label in (
                ("novelty", "新規性"), ("utility", "実用性"), ("reliability", "信頼性"),
                ("impact", "影響度"), ("relevance", "関連性"))),
            clean(p["reasons"]),
            "### 論文情報・リンク",
            clean(", ".join(p["authors"])) + "（" + clean(p["affiliations"]) + "）",
            clean(f"{p['paper_id']} · 版 {p['version'] or '未確認'} · 査読 {p['review']}"),
            "DOI " + clean(p["doi"] or "未確認") + " · <" + p["url"] + ">",
        ]
        if p["github"]:
            lines.append("<" + p["github"] + ">")
    return "\n\n".join(lines)


def read(path):
    return json.loads(Path(path).read_text("utf-8-sig"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report")
    parser.add_argument("--history", action="append", default=[])
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("--limit must be positive")
    result = select(read(args.report), map(read, args.history), args.limit)
    sys.stdout.reconfigure(encoding="utf8")
    print(markdown(result) if args.markdown else json.dumps(result, ensure_ascii=False, indent=2))
