#!/usr/bin/env python3
"""把 output/raw_<domain>.txt 规范化成 output/topics_<domain>.json"""

import json
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).parent
STRIP_PREFIX = re.compile(r"^\s*(?:[-*•]|\d+[.、)]|\(\d+\))\s*")


def load_config():
    cfg = yaml.safe_load((HERE / "config.yaml").read_text(encoding="utf-8"))
    missing = [f for f in ("domain", "keywords") if not cfg.get(f)]
    if missing:
        sys.exit(f"config.yaml 缺少字段: {', '.join(missing)}")
    cfg.setdefault("k", 15)
    return cfg


def parse(raw: str):
    """返回 [(keyword, [point, ...]), ...]，保持文件里的出现顺序"""
    groups, current = [], None
    for lineno, line in enumerate(raw.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        if line.startswith("##"):
            current = (line.lstrip("#").strip(), [])
            groups.append(current)
            continue
        if current is None:
            sys.exit(f"第 {lineno} 行在任何 ## 关键词之前就出现了内容: {line}")
        current[1].append(STRIP_PREFIX.sub("", line))
    return groups


def check(groups, cfg):
    """返回错误列表，空列表表示通过"""
    errs = []
    want, got = cfg["keywords"], [kw for kw, _ in groups]

    for kw in want:
        if kw not in got:
            errs.append(f"缺少关键词: {kw}")
    for kw in got:
        if kw not in want:
            errs.append(f"多出关键词: {kw}（config.yaml 里没有）")
    if len(set(got)) != len(got):
        dup = {kw for kw in got if got.count(kw) > 1}
        errs.append(f"关键词重复出现: {'、'.join(dup)}")

    for kw, points in groups:
        if len(points) != cfg["k"]:
            errs.append(f"{kw}: {len(points)} 条，应为 {cfg['k']} 条")
        seen = set()
        for p in points:
            if p in seen:
                errs.append(f"{kw}: 重复的讨论点「{p}」")
            seen.add(p)
    return errs


def build(groups, cfg):
    order = {kw: i for i, kw in enumerate(cfg["keywords"])}
    groups = sorted(groups, key=lambda g: order.get(g[0], 1 << 30))
    return {
        "domain": cfg["domain"],
        "topics": [
            {
                "id": i,
                "keyword": kw,
                "opinion": "",
                "discussions": [
                    {"id": f"{i}-{j}", "point": p} for j, p in enumerate(points, 1)
                ],
            }
            for i, (kw, points) in enumerate(groups, 1)
        ],
    }


def main():
    cfg = load_config()
    domain = cfg["domain"]
    src = HERE / "output" / f"raw_{domain}.txt"
    if not src.exists():
        sys.exit(f"找不到 {src}，先让 agent 生成这个文件")

    groups = parse(src.read_text(encoding="utf-8"))
    errs = check(groups, cfg)
    if errs:
        print("规范化失败：", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        sys.exit(1)

    dst = HERE / "output" / f"topics_{domain}.json"
    dst.write_text(
        json.dumps(build(groups, cfg), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    total = sum(len(p) for _, p in groups)
    print(f"✓ {dst}")
    print(f"  {len(groups)} 个关键词，{total} 条讨论点")
    for kw, points in groups:
        print(f"    {kw:<8} {len(points)} 条")


if __name__ == "__main__":
    main()
