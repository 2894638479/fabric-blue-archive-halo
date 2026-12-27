#!/usr/bin/env python3
"""Generate a local HTML smoke-evidence report for Halo case folders."""
from __future__ import annotations

import hashlib
import html
import fml
import json
import sys
from pathlib import Path
from urllib.parse import quote


FIELDS = (("profile", "配置"), ("minecraft", "Minecraft"), ("loader", "加载器版本"), ("runtime", "测试环境"), ("jar", "被测包"),
          ("sha256", "SHA-256"), ("shader", "光影"), ("mods", "模组"),
          ("shader_sha256", "光影 SHA-256"))
STATUSES = {"PASS", "FAIL", "REVIEW", "BLOCKED"}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def local_url(path: Path, root: Path) -> str:
    return quote(path.relative_to(root).as_posix(), safe="/._-()")


def shader_evidence(folder: Path, data: dict, backdrop: Path) -> bool:
    """Recheck the staged Fabric pack, not a similarly named file outside this case."""
    name = data.get("shader")
    if (not isinstance(name, str) or not name.lower().endswith(".zip")
            or any(c in name for c in "/\\:") or not data.get("shader_sha256")):
        return False
    try:
        if str(data.get("minecraft", "")).startswith("1.") and not (backdrop.is_file() and backdrop.stat().st_size):
            return False
        path = folder / "shaderpacks" / name
        if not path.is_file() or path.resolve().parent != folder.resolve() / "shaderpacks":
            return False
        with path.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == data["shader_sha256"]
    except (OSError, ValueError, RuntimeError):
        return False


def collect(root: Path, *, matrix=False) -> list[dict]:
    cases = []
    folders = (p for prefix in ("fabric", "forge", "neoforge")
               for p in root.glob(f"{prefix}-*/*")) if matrix else root.iterdir()
    for folder in sorted(folders, key=lambda p: p.as_posix().casefold()):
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
        native = data.get("scope") == "fml"
        pattern = "" if native else "*_"
        beacon = sorted(shots.glob(pattern + "beacon.png")) if shots.is_dir() else []
        player = sorted(shots.glob(pattern + "player.png")) if shots.is_dir() else []
        status = str(data.get("result", "UNKNOWN")).upper()
        ui = shots / "ui.png"
        backdrop = shots / "0002_backdrop.png"
        ui_only = data.get("scope") == "ui" and data.get("profile") in ("menu", "full")
        if ((not ui_only and (len(beacon) != 1 or len(player) != 1
                             or not beacon[0].stat().st_size or not player[0].stat().st_size))
                or (ui_only and not (folder / "run.log").is_file())
                or (data.get("profile") == "full" and (not ui.is_file() or not ui.stat().st_size))):
            status = "REVIEW" if status == "PASS" else status
        if not native and status == "PASS" and data.get("profile") == "shader":
            if not shader_evidence(folder, data, backdrop):
                status = "REVIEW"
        if native and status == "PASS":
            try:
                proof = fml.proof(folder, data["mode"], data.get("shader"))
                installed = {p[5:] for p in proof if p.startswith("mods/")}
                if (proof != data["proof"] or proof["mods/" + data["jar"]] != data["sha256"]
                        or installed != {data["jar"], "halo-probe.jar", *data["mods"]}
                        or fml.MODES[data["mode"]] != data["profile"]
                        or (data.get("shader") and proof["shaderpacks/" + data["shader"]] != data["shader_sha256"])):
                    status = "REVIEW"
            except (KeyError, OSError, TypeError, ValueError):
                status = "REVIEW"
        if status not in STATUSES:
            status = "UNKNOWN"
        cases.append({"name": folder.relative_to(root).as_posix(), "data": data, "ui_only": ui_only, "status": status,
                      "backdrop": backdrop if backdrop.is_file() else None,
                      "beacon": beacon[0] if beacon else None,
                      "player": player[0] if player else None, "ui": ui if ui.is_file() else None})
    return cases


def matrix_table(cases):
    if not any("/" in case["name"] for case in cases):
        return ""
    columns = {"bare": "Headless", "direct": "Headless（关闭信标缓存）", "menu": "Headless + Mod Menu", "full": "完整 UI",
               "iris-off": "Iris / Oculus 关闭光影", "shader": "开启光影"}
    rows = {}
    for number, case in enumerate(cases):
        data = case["data"]
        key = str(data.get("profile", ""))
        if key == "vanilla":
            key = "bare"
        if key not in columns:
            continue
        group = rows.setdefault(case["name"].split("/")[0], {})
        status = case["status"]
        label = (str(data.get("shader")) + " · " if data.get("shader") else "") + status
        group.setdefault(key, []).append(
            f'<a class="{status.lower()}" href="#case-{number}">{esc(label)}</a>')
    head = "<th>目标</th>" + "".join(f"<th>{label}</th>" for label in columns.values())
    body = []
    for mc, group in rows.items():
        cells = "".join("<td>" + "<br>".join(group.get(key, ["—"])) + "</td>" for key in columns)
        body.append(f"<tr><th>{esc(mc)}</th>{cells}</tr>")
    return ('<div class="overview"><table><thead><tr>' + head + '</tr></thead><tbody>'
            + "".join(body) + '</tbody></table></div>'
            '<p>点击结果跳转至证据。— 表示暂无用例。26.x 的菜单和完整 UI 单独验证入口，不代表游戏内渲染结果。</p>')


def render(root: Path, cases: list[dict]) -> str:
    cards = []
    for number, case in enumerate(cases):
        d = case["data"]
        values = []
        for key, label in FIELDS:
            if key in ("loader", "runtime", "shader_sha256") and not d.get(key):
                continue
            val = d.get(key, "—")
            if key == "mods" and isinstance(val, list):
                val = ", ".join(map(str, val)) or "—"
            if key == "shader" and val is None:
                val = "无"
            values.append(f'<dt>{esc(label)}</dt><dd>{esc(val if val not in (None, "") else "—")}</dd>')
        status = case["status"]
        reason = str(d.get("reason", "—"))
        if status == 'REVIEW' and str(d.get('result', '')).upper() == 'PASS':
            reason = (reason + "；" if reason != "—" else "") + "截图缺失、重复，或日志、光影包和安装文件未通过校验，不能判定通过"
        shots = []
        images = [("信标截图", "beacon"), ("玩家截图", "player"),
                  ("灰色背景对照（不参与判定）", "backdrop"), ("配置页", "ui")]
        if d.get("scope") == "fml" and d.get("mode") == "edit":
            images.extend(zip(("KotlinMCUI 列表", "修改前", "修改后", "预览"), fml.EDIT_SHOTS))
        for title, key in images:
            if key == "backdrop" and not case.get(key):
                continue
            if key != "ui" and case.get("ui_only"):
                continue
            if key == "ui" and d.get("profile") != "full":
                continue
            p = case.get(key)
            if key in fml.EDIT_SHOTS:
                path = root / case["name"] / "screenshots" / (key + ".png")
                p = path if path.is_file() else None
            shots.append(f'<div class="shot"><b>{title}</b>' +
                         (f'<a href="{esc(local_url(p, root))}"><img src="{esc(local_url(p, root))}" alt="{esc(title)}"></a>' if p else '<div class="missing">缺失</div>') + '</div>')
        log = case["name"] + "/run.log"
        log_link = f'<a href="{esc(quote(log, safe="/._-()"))}">run.log</a>' if (root / log).is_file() else '<span class="missing">run.log 缺失</span>'
        if status == "BLOCKED":
            shots = []
            log_link = "未启动客户端"
        title = d.get("shader") or d.get("profile") or case["name"]
        if d.get("scope") == "fml":
            title = str(d.get("loader")) + " · " + str(d.get("shader") or d.get("mode"))
        if case.get("ui_only"):
            title += " · 仅配置入口"
        cards.append(f'<section class="case" id="case-{number}"><h2>{esc(d.get("minecraft", ""))} · {esc(title)} <span class="{status.lower()}">{esc(status)}</span></h2>'
                     f'<p>{esc(reason)} · {log_link}</p>'
                     f'<div class="shots">{"".join(shots)}</div>'
                     f'<details><summary>文件与校验信息</summary><dl>{"".join(values)}</dl></details></section>')
    counts = " · ".join(f"{s} {sum(c['status'] == s for c in cases)}"
                        for s in ("PASS", "REVIEW", "FAIL", "BLOCKED", "UNKNOWN"))
    body = "".join(cards) if cards else '<p>未找到有效测试用例。</p>'
    return f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>光环渲染验证</title>
<style>
body{{font:15px system-ui,sans-serif;margin:2rem auto;padding:0 1em;max-width:1360px;background:#f2f5f8;color:#182838}}
.case{{border:1px solid #ccd2d8;border-radius:12px;padding:1rem;margin:1rem 0;background:white}}
h2{{font-size:1.12rem;margin:0}}.pass{{color:#08752c}}.fail{{color:#b00020}}
.review,.unknown,.blocked{{color:#995000}}a{{color:#0d548a}}details{{margin-top:1em}}
.overview{{overflow:auto}}table{{border-collapse:collapse;background:white;width:100%}}
th,td{{border:1px solid #ccd2d8;padding:.65rem;text-align:left}}.case:target{{border-color:#0d548a}}
dl{{display:grid;grid-template-columns:auto 1fr;row-gap:.6em}}dd{{overflow-wrap:anywhere}}
.shots{{display:grid;grid-template-columns:repeat(2,1fr);gap:1rem}}
@media(max-width:720px){{.shots{{grid-template-columns:1fr}}}}
img{{display:block;width:100%;margin-top:.45em;border-radius:6px}}.missing{{color:#a33}}
</style><body><h1>光环渲染验证</h1>
<p>用例数：{len(cases)}。{counts}</p><p>PASS 表示自动检查通过；请点开原图复核渐变、色调和遮挡。BLOCKED 表示未运行。</p>
{matrix_table(cases)}
{body}</body></html>"""


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("用法：python tools/halo_report.py ROOT", file=sys.stderr)
        return 2
    root = Path(argv[1]).expanduser().resolve()
    if not root.is_dir():
        print(f"ROOT 不是目录：{root}", file=sys.stderr)
        return 2
    (root / "report.html").write_text(render(root, collect(root, matrix=any(root.glob("fabric-*/*/case.json")))), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
