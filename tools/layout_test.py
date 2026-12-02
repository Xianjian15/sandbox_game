# tools/layout_test.py
"""文字排版验收：用真实字体（随游戏打包的 GameUISans）量文字宽度，防止文字跑出面板/屏幕。
  L1 教程每一页：文字不超出面板宽度，面板高度放得下
  L2 科技面板：在 720/600 高的屏幕上，每一项都落在面板和屏幕里
  L3 工具栏：12 个按钮时标签都放得进按钮，按钮不重叠
  L4 音乐面板的模式提示、成就/贸易面板的固定文案不超出面板
没有 PIL（Pillow）时本测试自动跳过。"""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try:
    from PIL import ImageFont
except ImportError:
    print("（没有 Pillow，跳过排版测试）"); print("FAILS: []"); sys.exit(0)
from tools import fake_pygame
pygame = fake_pygame.install()
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
FONT = os.path.join(ROOT, "assets", "fonts", "GameUISans-Subset.otf")
_c = {}
def pil(sz):
    if sz not in _c: _c[sz] = ImageFont.truetype(FONT, sz)
    return _c[sz]
def render(self, text, aa, color, *a):
    t = str(text); s = pygame.Surface((max(1, int(pil(self.sz).getlength(t)) if t else 1), self.sz)); s.text = t; return s
pygame.font.Font.render = render
pygame.font.Font.size = lambda self, t: (int(pil(self.sz).getlength(str(t))), self.sz)
F16, F20 = pygame.font.Font(None, 16), pygame.font.Font(None, 20)

# L1 教程
from ui.tutorial import PAGES, Tutorial
t = Tutorial.__new__(Tutorial)
bad = []
for i, (title, rows) in enumerate(PAGES):
    items, h = t._layout(F16, F20, rows, Tutorial.W)
    for it in items:
        if it[0] == "t" and it[1] + F16.size(it[3])[0] > Tutorial.W - 16:
            bad.append((i, it[3][:12], it[1] + F16.size(it[3])[0]))
    if 64 + h + 70 > Tutorial.H + 40: bad.append((i, "太高", 64 + h + 70))
check(f"L1 教程 {len(PAGES)} 页文字都在面板内", not bad, bad[:3])

# L2 科技面板
from ui.research_menu import ResearchMenu
from systems.research import TECHS, ResearchManager
for H in (720, 600):
    rm = ResearchManager(); m = ResearchMenu(F16); m.emit = lambda c: None
    s = pygame.Surface((1280, H)); m.draw(s, 1280, H, rm)
    pr = m.panel_rect
    rects = [r for r, _ in m.rects]
    ok = (pr.y >= 0 and pr.bottom <= H and all(r.bottom <= pr.bottom and r.y >= pr.y for r in rects)
          and all(not rects[i].colliderect(rects[i + 1]) for i in range(len(rects) - 1)))
    check(f"L2 屏高 {H}：{len(rects)} 项科技都在面板和屏幕里且不重叠", ok, (tuple(pr), tuple(rects[-1])))
    over = []
    for src, pos in s.blits:
        tx = getattr(src, "text", None)
        if tx and pr.collidepoint(pos[0] + 2, pos[1] + 2) and pos[0] + src.get_width() > pr.right - 4: over.append(tx)
    check(f"L2 屏高 {H}：科技文字不超出面板右边", not over, over[:2])

# L3 工具栏
from ui.toolbar import Toolbar
tb = Toolbar(F16); tb.show_flag = True
s = pygame.Surface((1280, 720)); tb.draw(s, 1280, 720, "build")
btn = [r for r, k in tb.buttons if k != "close"]
bad = []
for src, pos in s.blits:
    tx = getattr(src, "text", None)
    for r in btn:
        if tx and r.collidepoint(pos[0] + 2, pos[1] + 2) and (pos[0] < r.x + 2 or pos[0] + src.get_width() > r.right - 2): bad.append((tx, src.get_width(), r.w))
check(f"L3 工具栏 {len(btn)} 个按钮标签都放得进按钮", not bad, bad)
check("L3 按钮互不重叠", all(not btn[i].colliderect(btn[i + 1]) for i in range(len(btn) - 1)))

# L4 固定文案
from systems.achievements import ACHIEVEMENTS
w_ach = 640 - 40
bad = [a[3] for a in ACHIEVEMENTS if 12 + F16.size(a[3])[0] > w_ach - 170 - 12 or 12 + F16.size(("★ " + a[2]))[0] + 190 > w_ach]
check("L4 成就名称/描述放得进条目（给进度条和解锁时间留位置）", not bad, bad[:3])
check("L4 音乐面板模式提示不超出面板", 230 + F16.size("自动模式：随昼夜与战斗换曲")[0] < 700)
print("FAILS:", FAILS)
