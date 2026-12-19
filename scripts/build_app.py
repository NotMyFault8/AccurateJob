"""生成 macOS 应用 AccurateJob.app：双击用独立窗口打开 AccurateJob，不经过浏览器。

    .venv/bin/python scripts/build_app.py             # 生成 dist/AccurateJob.app
    .venv/bin/python scripts/build_app.py --install   # 同时装到 ~/Applications（启动台、Spotlight 能找到）

应用本身很薄：只是一个启动脚本，指向这个项目目录和里面的 .venv，所以代码更新后不用重新生成。
项目目录搬了家才需要重新运行一次。需要 pywebview：.venv/bin/pip install -e ".[native]"。
日志写在 output/logs/app.log。退出应用会一起停掉界面启动的 Ollama。
"""
from __future__ import annotations

import argparse
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ICON_PNG = ROOT / "scripts" / "app" / "AccurateJob.png"
BUNDLE_ID = "local.accuratejob.desktop"
NAME = "AccurateJob"

LAUNCHER = """#!/bin/zsh
# AccurateJob 启动器（由 scripts/build_app.py 生成）
ROOT={root}
LOG="$ROOT/output/logs/app.log"
mkdir -p "$ROOT/output/logs"
if [[ ! -x "$ROOT/.venv/bin/accuratejob" ]] || ! "$ROOT/.venv/bin/python" -c "import webview" 2>/dev/null; then
  /usr/bin/osascript -e 'display alert "AccurateJob 无法启动" message "没有找到项目的 .venv 或 pywebview。在项目目录运行：.venv/bin/pip install -e \\".[native]\\"" as critical'
  exit 1
fi
cd "$ROOT" || exit 1
echo "---- $(date '+%Y-%m-%d %H:%M:%S') 启动" >> "$LOG"
exec "$ROOT/.venv/bin/accuratejob" ui --native --no-browser >> "$LOG" 2>&1
"""


def draw_icon(path: Path, size: int = 1024) -> None:
    """用 AppKit 画图标：蓝色渐变圆角方块 + 白色对勾（和界面左上角的标志一致）。"""
    from AppKit import (NSBezierPath, NSBitmapImageRep, NSColor, NSGradient, NSGraphicsContext,
                        NSImage, NSMakeRect, NSPNGFileType, NSShadow, NSMakeSize, NSLineCapStyleRound,
                        NSLineJoinStyleRound)
    image = NSImage.alloc().initWithSize_(NSMakeSize(size, size))
    image.lockFocus()
    NSGraphicsContext.currentContext().setShouldAntialias_(True)
    inset = size * 0.1                       # macOS 图标网格：四周留白
    rect = NSMakeRect(inset, inset * 1.15, size - 2 * inset, size - 2 * inset)
    radius = (size - 2 * inset) * 0.225
    shadow = NSShadow.alloc().init()
    shadow.setShadowColor_(NSColor.colorWithCalibratedWhite_alpha_(0, 0.28))
    shadow.setShadowBlurRadius_(size * 0.03)
    shadow.setShadowOffset_(NSMakeSize(0, -size * 0.012))
    shadow.set()
    body = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(rect, radius, radius)
    NSColor.colorWithCalibratedRed_green_blue_alpha_(0.18, 0.44, 0.93, 1).setFill()
    body.fill()
    NSShadow.alloc().init().set()
    top = NSColor.colorWithCalibratedRed_green_blue_alpha_(0.36, 0.62, 1.0, 1)
    bottom = NSColor.colorWithCalibratedRed_green_blue_alpha_(0.13, 0.33, 0.86, 1)
    NSGradient.alloc().initWithStartingColor_endingColor_(bottom, top).drawInBezierPath_angle_(body, 90)
    # 玻璃高光
    gloss = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
        NSMakeRect(rect.origin.x + size * 0.03, rect.origin.y + rect.size.height * 0.52,
                   rect.size.width - size * 0.06, rect.size.height * 0.45), radius * 0.85, radius * 0.85)
    NSGradient.alloc().initWithStartingColor_endingColor_(
        NSColor.colorWithCalibratedWhite_alpha_(1, 0.0), NSColor.colorWithCalibratedWhite_alpha_(1, 0.22)
    ).drawInBezierPath_angle_(gloss, 90)
    # 对勾
    x0, y0, w = rect.origin.x, rect.origin.y, rect.size.width
    check = NSBezierPath.bezierPath()
    check.moveToPoint_((x0 + w * 0.27, y0 + w * 0.50))
    check.lineToPoint_((x0 + w * 0.44, y0 + w * 0.33))
    check.lineToPoint_((x0 + w * 0.74, y0 + w * 0.68))
    check.setLineWidth_(w * 0.105)
    check.setLineCapStyle_(NSLineCapStyleRound)
    check.setLineJoinStyle_(NSLineJoinStyleRound)
    NSColor.whiteColor().setStroke()
    check.stroke()
    image.unlockFocus()
    rep = NSBitmapImageRep.imageRepWithData_(image.TIFFRepresentation())
    path.parent.mkdir(parents=True, exist_ok=True)
    rep.representationUsingType_properties_(NSPNGFileType, {}).writeToFile_atomically_(str(path), True)


def make_icns(png: Path, out: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / f"{NAME}.iconset"
        iconset.mkdir()
        for base in (16, 32, 128, 256, 512):
            for scale in (1, 2):
                px = base * scale
                name = f"icon_{base}x{base}{'@2x' if scale == 2 else ''}.png"
                subprocess.run(["sips", "-z", str(px), str(px), str(png), "--out", str(iconset / name)],
                               check=True, capture_output=True)
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(out)], check=True)


def build(dest: Path) -> Path:
    if sys.platform != "darwin":
        raise SystemExit("AccurateJob.app 只能在 macOS 上生成")
    if not ICON_PNG.exists():
        draw_icon(ICON_PNG)
    app = dest / f"{NAME}.app"
    if app.exists():
        _check_ours(app)
        shutil.rmtree(app)
    macos, res = app / "Contents" / "MacOS", app / "Contents" / "Resources"
    macos.mkdir(parents=True)
    res.mkdir(parents=True)
    launcher = macos / NAME
    launcher.write_text(LAUNCHER.format(root=_shell_quote(str(ROOT))), encoding="utf-8")
    launcher.chmod(0o755)
    make_icns(ICON_PNG, res / f"{NAME}.icns")
    with (app / "Contents" / "Info.plist").open("wb") as f:
        plistlib.dump({
            "CFBundleName": "AccurateJob", "CFBundleDisplayName": "AccurateJob", "CFBundleIdentifier": BUNDLE_ID,
            "CFBundleExecutable": NAME, "CFBundleIconFile": NAME, "CFBundlePackageType": "APPL",
            "CFBundleShortVersionString": "1.0", "CFBundleVersion": "1", "LSMinimumSystemVersion": "12.0",
            "NSHighResolutionCapable": True, "LSApplicationCategoryType": "public.app-category.productivity",
            "AccurateJobProjectRoot": str(ROOT),
        }, f)
    return app


def _check_ours(app: Path) -> None:
    """只替换自己生成的 AccurateJob.app，别处同名的应用不碰。"""
    try:
        with (app / "Contents" / "Info.plist").open("rb") as f:
            if plistlib.load(f).get("CFBundleIdentifier") == BUNDLE_ID:
                return
    except (OSError, plistlib.InvalidFileException):
        pass
    raise SystemExit(f"{app} 已存在且不是这个脚本生成的，没有覆盖。请先手动处理。")


def _shell_quote(s: str) -> str:
    return "'" + s.replace("'", "'\\''") + "'"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--install", action="store_true", help="同时复制到 ~/Applications")
    args = ap.parse_args()
    app = build(ROOT / "dist")
    print(f"已生成 {app}")
    if args.install:
        target_dir = Path.home() / "Applications"
        target_dir.mkdir(exist_ok=True)
        target = target_dir / app.name
        if target.exists():
            _check_ours(target)
            shutil.rmtree(target)
        shutil.copytree(app, target, symlinks=True)
        subprocess.run(["touch", str(target)], check=False)          # 让 Finder 刷新图标
        print(f"已安装到 {target}（启动台、Spotlight 搜 “AccurateJob” 即可打开）")


if __name__ == "__main__":
    main()
