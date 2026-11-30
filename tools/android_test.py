# tools/android_test.py
"""安卓适配的离线检查（真正的 APK 必须在 GitHub 云端 / Linux 上用 buildozer 构建，这里只能验证配置和代码路径）：
  D1 环境识别   ANDROID_ARGUMENT / ANDROID_PRIVATE → is_android；存档目录落在应用私有目录
  D2 默认触屏   main.FORCE_TOUCH 在安卓环境下为真
  D3 打包配置   buildozer.spec 存在、版本号与 GAME_VERSION 一致、横屏全屏、有 INTERNET 权限、排除 tools、不排除 assets
  D4 云端脚本   .github/workflows/android.yml 存在，且 .gitignore 不会把 buildozer.spec 忽略
  D5 资源       素材扩展名都在 source.include_exts 里（否则 APK 里会缺图/缺声音）
  D6 字体       安卓系统字体路径在查找列表里；随包字体存在
用法： python -m tools.android_test
"""
import os, sys, re, importlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from core import app_paths as P
from core.version import GAME_VERSION

# D1
for k in ("ANDROID_ARGUMENT", "ANDROID_PRIVATE", "RW_DATA_DIR"): os.environ.pop(k, None)
check("D1 普通电脑上不是安卓", P.is_android() is False)
os.environ["ANDROID_ARGUMENT"] = "/data/app"; os.environ["ANDROID_PRIVATE"] = "/data/user/0/org.sandboxgame.sandboxgame/files"
check("D1 识别到安卓", P.is_android() is True)
check("D1 存档目录在应用私有目录里", P.user_data_dir(create=False).startswith("/data/user/0/org.sandboxgame.sandboxgame/files"), P.user_data_dir(create=False))
os.environ["RW_DATA_DIR"] = "/tmp/x"; check("D1 RW_DATA_DIR 仍可覆盖", P.user_data_dir(create=False) == "/tmp/x"); os.environ.pop("RW_DATA_DIR")

# D2 (用假 pygame 导入 main)
from tools import fake_pygame
fake_pygame.install()
sys.modules.pop("main", None)
import main
check("D2 安卓环境下默认触屏模式", main.FORCE_TOUCH is True)
for k in ("ANDROID_ARGUMENT", "ANDROID_PRIVATE"): os.environ.pop(k, None)
sys.modules.pop("main", None); import main as m2
check("D2 电脑上不强制触屏", m2.FORCE_TOUCH is False)

# D3
spec = open(os.path.join(ROOT, "buildozer.spec"), encoding="utf-8").read()
def val(k):
    m = re.search(rf"^{k}\s*=\s*(.*)$", spec, re.M); return m.group(1).strip() if m else None
check("D3 buildozer.spec 版本号与游戏一致", val("version") == GAME_VERSION, (val("version"), GAME_VERSION))
check("D3 横屏 + 全屏", val("orientation") == "landscape" and val("fullscreen") == "1")
check("D3 有 INTERNET 权限（局域网联机要用）", "INTERNET" in (val("android.permissions") or ""))
check("D3 依赖含 python3 和 pygame", "python3" in val("requirements") and "pygame" in val("requirements"))
check("D3 排除了 tools/dist/build 目录，没有排除 assets", all(d in val("source.exclude_dirs") for d in ("tools", "dist", "build")) and "assets" not in val("source.exclude_dirs"))
check("D3 图标存在", os.path.isfile(os.path.join(ROOT, "assets", "icon.png")))
check("D3 入口 main.py 在根目录", os.path.isfile(os.path.join(ROOT, "main.py")))

# D4
check("D4 云端安卓打包脚本存在", os.path.isfile(os.path.join(ROOT, ".github", "workflows", "android.yml")))
ign = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read().splitlines()
check("D4 .gitignore 不会吞掉 buildozer.spec（*.spec 之后有 !buildozer.spec）", "!buildozer.spec" in ign and ign.index("!buildozer.spec") > ign.index("*.spec"))

# D5
exts = set(val("source.include_exts").split(","))
need = set()
for d in ("assets", "core", "world", "ui", "entities", "systems", "net", "combat"):
    for dp, _, fs in os.walk(os.path.join(ROOT, d)):
        if "__pycache__" in dp or os.sep + "user" in dp: continue
        for fn in fs: need.add(fn.rsplit(".", 1)[-1].lower())
need |= {"py"}
check("D5 项目里用到的文件类型都会被打进 APK", need <= exts | {"md", "icns", "ico", "txt"}, need - exts)

# D6
from ui import fonts
check("D6 字体查找列表含安卓系统字体", "/system/fonts/NotoSansCJK-Regular.ttc" in fonts.SYSTEM_FILES)
check("D6 随包兜底字体存在", os.path.isfile(os.path.join(ROOT, *fonts.BUNDLED)))
print("FAILS:", FAILS)
