"""Check a native loader, dispatch or render components without installing the mod or recording release evidence."""
from datetime import datetime
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import zipfile

import fml_render
import fml_smoke as smoke
import halo
import halo_isolated
from halo_report import esc


def configure(parser):
    halo.selection(parser)
    parser.add_argument("--plan", action="store_true", help="list profiles without launching or building")
    parser.add_argument("--instance", type=Path, action="append", default=[], metavar="DIR",
                        help="trusted installed client (repeatable); match by exact profile ID")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--vanilla", action="store_true", help="test the loader and vanilla scene only")
    mode.add_argument("--render", choices=fml_render.MODES,
                      help="exercise isolated rendering components, not the mod, UI or a release candidate")
    smoke.isolated_options(parser)


def plan(args, targets):
    explicit = bool(args.targets)
    names = halo.selected_names(args, targets)
    roots = list(dict.fromkeys(path.resolve() for path in args.instance))
    tasks = []
    problems = []
    for name in names:
        target = targets[name]
        if not smoke.preflight_supported(target):
            if explicit:
                problems.append(f"{name}: not a preflight target; use verify")
            continue
        profile = smoke.profile_id(target)
        matches = [p for p in roots if (p / "versions" / profile / (profile + ".json")).is_file()]
        if len(matches) > 1:
            problems.append(f"{name}: more than one instance provides {profile}")
        elif not matches and (roots or not args.plan):
            problems.append(f"{name}: missing installed profile {profile}")
        dispatch = not args.vanilla and not args.render and smoke.supports_pass_check(target)
        tasks.append((name, profile, matches[0] if matches else None, dispatch))
    if problems:
        raise ValueError("\n".join(problems))
    return tasks


def checks(target, dispatch, render=None):
    if render:
        return "光环渲染组件 · " + ("信标缓存" if render == "cached" else "直接绘制")
    if not dispatch:
        return "原版场景"
    stage = target["levelStage"]
    extra = (" + 渲染器注册" if stage in smoke.EVENT_STAGES
             else {"queued": " + 区块过滤", "modern": " + 纹理读取"}.get(stage, ""))
    return "原版场景 + 每帧提交" + extra


def report(root, rows):
    # Deliberately separate from the matrix, status and release evidence directories/schema.
    (root / "summary.json").write_text(json.dumps(
        dict(scope="preflight", results=rows), ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    render = any(row.get("render") for row in rows)
    notice = ("仅加载本地成品中的渲染组件，未安装完整 Halo 或 KotlinMCUI。不是用户安装、配置页或发布验收结果。"
              if render else "未安装 Halo 和 KotlinMCUI。下方是原版场景，不是光环、配置页或发布验收结果。")
    page = ['<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>Halo · 原生预检</title>',
            '<style>body{font:16px/1.6 system-ui;max-width:1080px;margin:auto;padding:1rem;color:#18314c}'
            'img{width:48%;margin-right:1%}section{border-top:1px solid #ccd7df}b{color:#00674b}'
            '.FAIL{color:#ad2315}.PENDING,.RUNNING{color:#6b6074}code{overflow-wrap:anywhere}</style><h1>原生客户端预检</h1>',
            f'<p>{notice}</p>']
    passed = sum(row["result"] == "PASS" for row in rows)
    failed = sum(row["result"] == "FAIL" for row in rows)
    page.append(f'<p>共 {len(rows)} 个目标 · 通过 {passed} · 失败 {failed} · 未完成 {len(rows)-passed-failed}</p>')
    for row in rows:
        name, status = row["target"], row["result"]
        folder = root / name
        page.append(f'<section><h2>{esc(name)} · <b class="{status}">{status}</b></h2>'
                    f'<p>{esc(row["profile"])} · Java {row["java"]} · {esc(row["checks"])}</p>')
        if row.get("source_sha256"):
            page.append(f'<p>来源 jar SHA-256：<code>{esc(row["source_sha256"])}</code></p>')
        if row.get("error"):
            page.append(f'<p><code>{esc(row["error"])}</code></p>')
        for file in ("javac.log", "run.log"):
            if (folder / file).is_file():
                page.append(f'<a href="{esc(name)}/{file}">{file}</a> ')
        page.append("<p>")
        for file, label in (("beacon", "信标"), ("player", "第三人称")):
            image = f"{name}/screenshots/{file}.png"
            if (root / image).is_file():
                page.append(f'<a href="{esc(image)}"><img loading="lazy" alt="{label}" src="{esc(image)}"></a>')
        page.append("</p></section>")
    (root / "report.html").write_text("\n".join(page) + "\n</html>\n", encoding="utf8")


def run(args, targets):
    tasks = plan(args, targets)
    if not tasks:
        print("No affected native preflight targets")
        return 0
    for name, profile, _, dispatch in tasks:
        print(name, profile, checks(targets[name], dispatch, args.render), sep="\t")
    if args.plan:
        return 0
    root = smoke.WORK / "preflight" / "batches" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    root.mkdir(parents=True)
    print(root, flush=True)
    rows = [dict(target=name, profile=profile, java=halo_isolated.game_java(targets[name]["minecraft"]),
                 checks=checks(targets[name], dispatch, args.render), dispatch=dispatch,
                 render=args.render, result="PENDING")
            for name, profile, _, dispatch in tasks]
    for row, (name, _, instance, dispatch) in zip(rows, tasks):
        row["result"] = "RUNNING"
        report(root, rows)
        options = SimpleNamespace(target=name, mode="preflight", check_pass=dispatch, instance=instance, mod=[],
                                  candidate=None, sha=None, pack=None, cache=args.cache, offline=args.offline,
                                  wsl_distro=args.wsl_distro, linux_root=args.linux_root)
        try:
            if args.render:
                row["source_sha256"] = smoke.preflight(root / name, options, targets[name], render=args.render)
            else:
                smoke.preflight(root / name, options, targets[name])
            row["result"] = "PASS"
        except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
            row["result"] = "FAIL"
            row["error"] = str(exc)
            print("FAIL", name, exc, flush=True)
    report(root, rows)
    failed = [r["target"] for r in rows if r["result"] != "PASS"]
    print(f"Preflight: {len(tasks)-len(failed)}/{len(tasks)} passed; no full mod or UI")
    print(root / "report.html")
    return int(bool(failed))
