#!/usr/bin/env python3
"""Generate a local HTML smoke-evidence report for Halo case folders."""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from urllib.parse import quote


FIELDS = (("profile", "配置"), ("minecraft", "Minecraft"), ("jar", "候选包"),
          ("sha256", "SHA-256"), ("shader", "光影"), ("mods", "模组"),
          ("shader_sha256", "光影 SHA-256"))
STATUSES = {"PASS", "FAIL", "REVIEW"}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def local_url(path: Path, root: Path) -> str:
    return quote(path.relative_to(root).as_posix(), safe="/._-()")


def collect(root: Path) -> list[dict]:
    cases = []
    for folder in sorted(root.iterdir(), key=lambda p: p.name.casefold()):
        config = folder / "case.json"
        if not folder.is_dir() or not config.is_file():
            continue
        try:
            data = json.loads(config.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                continue
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        shots = folder / "screenshots"
        beacon = sorted(shots.glob("*_beacon.png")) if shots.is_dir() else []
        player = sorted(shots.glob("*_player.png")) if shots.is_dir() else []
        status = str(data.get("result", "UNKNOWN")).upper()
        if not beacon or not player:
            status = "REVIEW" if status == "PASS" else status
        if status not in STATUSES:
            status = "UNKNOWN"
        cases.append({"name": folder.name, "data": data, "status": status,
                      "beacon": beacon[0] if beacon else None,
                      "player": player[0] if player else None})
    return cases


def render(root: Path, cases: list[dict]) -> str:
    headers = "".join(f'<th>{esc(label)}</th>' for _, label in FIELDS)
    cards = []
    for case in cases:
        d = case["data"]
        values = []
        for key, label in FIELDS:
            val = d.get(key, "—")
            if key == "mods" and isinstance(val, list):
                val = ", ".join(map(str, val)) or "—"
            if key == "shader" and val is None:
                val = "无"
            values.append(f'<td data-label="{esc(label)}">{esc(val if val not in (None, "") else "—")}</td>')
        status = case["status"]
        reason = str(d.get("reason", "—"))
        if status == 'REVIEW' and str(d.get('result', '')).upper() == 'PASS':
            reason = (reason + "；" if reason != "—" else "") + "截图缺失，不能判定通过"
        shots = []
        for title, key in (("信标截图", "beacon"), ("玩家截图", "player")):
            p = case[key]
            shots.append(f'<div class="shot"><b>{title}</b>' +
                         (f'<a href="{esc(local_url(p, root))}"><img src="{esc(local_url(p, root))}" alt="{esc(title)}"></a>' if p else '<div class="missing">缺失</div>') + '</div>')
        log = (case["name"] + "/run.log")
        log_link = f'<a href="{esc(quote(log, safe="/._-()"))}">run.log</a>' if (root / log).is_file() else '<span class="missing">run.log 缺失</span>'
        cards.append(f'<section class="case"><h2>{esc(case["name"])} <span class="{status.lower()}">{esc(status)}</span></h2>'
                     f'<table><thead><tr>{headers}</tr></thead><tbody><tr>{"".join(values)}</tr></tbody></table>'
                     f'<p><b>原因：</b>{esc(reason)}</p><p><b>日志：</b>{log_link}</p>'
                     f'<div class="shots">{"".join(shots)}</div></section>')
    body = "".join(cards) if cards else '<p>未找到有效测试用例。</p>'
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' \
        '<title>光环渲染验证</title><style>body{font:15px system-ui,sans-serif;margin:2rem;color:#202124}h1{font-size:1.7rem}.case{border:1px solid #ccd2d8;border-radius:8px;padding:1rem;margin:1rem 0;overflow:auto}h2{margin-top:0}.pass{color:#08752c}.fail{color:#b00020}.review,.unknown{color:#9a5700}table{border-collapse:collapse;width:100%;margin:1rem 0}th,td{border:1px solid #d8dde2;padding:.45rem;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#f3f5f7}.shots{display:flex;gap:1rem;flex-wrap:wrap}.shot{width:min(48%,480px)}img{display:block;max-width:100%;max-height:360px;object-fit:contain}.missing{color:#a33;font-style:italic}</style>' \
        f'<body><h1>光环渲染验证</h1><p>用例数：{len(cases)}；PASS 表示自动检查通过，光影色调、渐变和遮挡仍需看图确认。</p>{body}</body></html>'


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("用法：python tools/halo_report.py ROOT", file=sys.stderr)
        return 2
    root = Path(argv[1]).expanduser().resolve()
    if not root.is_dir():
        print(f"ROOT 不是目录：{root}", file=sys.stderr)
        return 2
    (root / "report.html").write_text(render(root, collect(root)), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
