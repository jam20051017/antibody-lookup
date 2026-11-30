# -*- coding: utf-8 -*-
"""抗体信息快速检索工具 · 启动入口

用法：
    python run.py                         启动本地检索界面（推荐，双击“启动工具.bat”同效）
    python run.py --cli PARD3 ZO-1        命令行直接检索并导出 Excel
    python run.py --cli --file 靶标.txt    从文本文件读取靶标（每行一个）
"""

import argparse
import os
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    _base = Path(sys.executable).resolve().parent
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(_base / "ms-playwright"))


def ensure_browser():
    """打包版：浏览器组件缺失时自动下载一次（轻量版首次运行会走这里）。

    直接用 playwright 包内的 node.exe + package/cli.js，并把工作目录切到该目录、
    只传相对路径 —— 否则解压到中文路径时 node 会因参数编码问题找不到模块。
    """
    if not getattr(sys, "frozen", False):
        return
    try:
        import playwright  # noqa: F401
    except Exception:  # noqa: BLE001
        return          # 精简版（如 Win7 版）不含浏览器组件，跳过
    root = Path(os.environ["PLAYWRIGHT_BROWSERS_PATH"])
    if root.exists() and any(root.glob("chromium*")):
        return

    print("首次运行：正在下载浏览器组件（约 110MB），请保持网络畅通、勿关闭窗口 ...", flush=True)
    try:
        import playwright
        driver_dir = Path(playwright.__file__).resolve().parent / "driver"
        node = driver_dir / "node.exe"
        if not node.exists():
            print(f"找不到浏览器驱动：{node}")
            return
    except Exception as e:  # noqa: BLE001
        print(f"无法定位浏览器驱动：{e}")
        return

    import subprocess
    for name, host in (("国内镜像", "https://npmmirror.com/mirrors/playwright"),
                       ("官方源", "https://cdn.playwright.dev")):
        print(f"  尝试{name} ...", flush=True)
        env = dict(os.environ)
        env["PLAYWRIGHT_BROWSERS_PATH"] = str(root)
        env["PLAYWRIGHT_DOWNLOAD_HOST"] = host
        try:
            r = subprocess.run([str(node), "package/cli.js", "install", "chromium", "--only-shell"],
                               cwd=str(driver_dir), env=env, timeout=900)
            if r.returncode == 0 and any(root.glob("chromium*")):
                print("  浏览器组件安装完成。", flush=True)
                print("", flush=True)
                return
        except Exception as e:  # noqa: BLE001
            print(f"  失败：{e}", flush=True)
    print("浏览器组件下载失败：建议改用“完整版”，或联网后重新双击本程序。", flush=True)
    print("", flush=True)


sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    # 控制台中文：不要强制 UTF-8，否则在 GBK 代码页的 cmd 窗口里会变成乱码。
    # 交给 Python 的 Windows 控制台 IO 处理，仅在无法编码的字符上做替换。
    sys.stdout.reconfigure(errors="replace", line_buffering=True)
    sys.stderr.reconfigure(errors="replace", line_buffering=True)
except Exception:  # noqa: BLE001
    pass

from app.config import MISSING, SITES, available_sites  # noqa: E402


def run_cli(targets, site_keys, out=None):
    from app.engine import Engine
    from app.excel_template import build_workbook
    from app import browser as browser_mod

    fixed = [s for s in SITES if s["key"] in site_keys]
    print(f"检索靶标（{len(targets)}）：{'、'.join(targets)}")
    print(f"检索站点（{len(fixed)}）：{'、'.join(s['label'] for s in fixed)}\n")

    def on_progress(p):
        print(f"  [{p['done']:>2}/{p['total']}] {p['current']:<28} "
              f"{p['record'].get('name') or MISSING}")

    eng = Engine(site_keys=site_keys)
    try:
        recs, logs = eng.run(targets, on_progress=on_progress)
    finally:
        browser_mod.shutdown()

    path = build_workbook(recs, logs, targets, out_path=out)
    ok = sum(1 for r in recs if r["status"] == "已检索")
    print(f"\n完成：{ok}/{len(recs)} 项检索到产品信息")
    print(f"Excel 已生成：{path}")
    return path


def main():
    ensure_browser()
    ap = argparse.ArgumentParser(description="抗体信息快速检索工具")
    ap.add_argument("--cli", action="store_true", help="命令行模式（不启动界面）")
    ap.add_argument("targets", nargs="*", help="靶标列表，如 PARD3 ZO-1")
    ap.add_argument("--file", help="从文本文件读取靶标（每行一个）")
    ap.add_argument("--sites", default="", help="限定站点，逗号分隔：ptg,aff,bioss,cst,thermo,abcam")
    ap.add_argument("--out", default=None, help="导出的 Excel 路径")
    ap.add_argument("--port", type=int, default=8765, help="界面端口（默认 8765）")
    ap.add_argument("--no-open", action="store_true", help="不自动打开浏览器")
    args = ap.parse_args()

    site_keys = ([s.strip() for s in args.sites.split(",") if s.strip()]
                 or [s["key"] for s in available_sites()])

    if args.cli or args.targets or args.file:
        targets = list(args.targets)
        if args.file:
            text = Path(args.file).read_text(encoding="utf-8")
            targets += [ln.strip() for ln in text.splitlines() if ln.strip()]
        if not targets:
            ap.error("请提供靶标，例如：python run.py --cli PARD3 ZO-1")
        run_cli(targets, site_keys, args.out)
        return

    from app.server import serve
    serve(port=args.port, open_browser=not args.no_open)


if __name__ == "__main__":
    main()
