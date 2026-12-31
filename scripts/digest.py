"""Validate a digest, exclude previous papers, and write JSON or Markdown to stdout."""
import argparse
import html
import json
import re
import sys
import unicodedata
from datetime import datetime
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


def markdown(report):
    state = {"ok": "完了", "partial": "一部のみ確認", "unavailable": "検索不可"}[report["status"]]
    lines = ["# SDV Paper Digest", f"{report['start']} 〜 {report['end']}",
             f"{state} · 調査 {report['searched']} 件 · 選出 {len(report['papers'])} 件",
             clean(report["coverage"])]
    labels = dict(affiliations="所属", review="査読", background="背景", problem="課題",
                  method="手法", difference="先行研究との差", claims="著者の主張",
                  results="論文が報告した結果", evidence="確認範囲", limits="限界",
                  application="設計への応用案（AIの考察）", readers="想定読者", reasons="採点理由")
    for p in report["papers"]:
        lines += [f"## {clean(p['title_ja'])} · {p['score']}/100", clean(p["title"]),
                  clean(" / ".join(p["topics"])), clean(", ".join(p["authors"])),
                  clean(f"{p['published']} · {p['paper_id']} · 版 {p['version'] or '未確認'}"),
                  "<" + p["url"] + ">", "DOI " + clean(p["doi"] or "未確認"),
                  "\n".join("- " + clean(s) for s in p["summary"])]
        if p["github"]:
            lines.append("<" + p["github"] + ">")
        lines.extend(f"**{label}**　{clean(p[key])}" for key, label in labels.items())
        lines.append(" · ".join(f"{k} {v}" for k, v in p["scores"].items()))
        lines.append("### 関連研究")
        lines.extend(f"{clean(r['title'])} <{r['url']}>\n\n{clean(r['relation'])}" for r in p["related"])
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
