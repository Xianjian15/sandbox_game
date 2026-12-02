# tools/board_test.py
"""v0.24.0 智慧黑板模式：
  B1 大屏自动缩放  B2 模式循环 / 保存  B3 只发鼠标信号的红外黑板：左键当手指（点选/长按/拖动/工具栏/框选）
  B4 抖动容错  B5 切换模式即时重算界面  B6 屏幕键盘  B7 各分辨率绘制不崩、工具栏不出屏
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
try:
    import pygame
    pygame.init(); pygame.display.set_mode((64, 64))
except ImportError:
    from tools import fake_pygame
    pygame = fake_pygame.install()
from world.game_world import GameWorld
from core import ui_scale as uis, touch as T
from ui.vkeyboard import VKeyboard
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
f = pygame.font.Font(None, 16)
W, H = 1920, 1080
def mk(w=W, h=H):
    g = GameWorld(f, f, f, f, w, h, seed=11); g.set_screen_size(w, h); g.animals.clear(); g.cmd_log = []
    now = [0]; g.touch.clock = lambda: now[0]; g._now = now
    return g
def mouse(g, kind, x, y, button=1, w=W, h=H):
    if kind == "down": e = pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(x, y), button=button)
    elif kind == "up": e = pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(x, y), button=button)
    else: e = pygame.event.Event(pygame.MOUSEMOTION, pos=(x, y), rel=(0, 0), buttons=(button == 1 and 1 or 0, 0, 0))
    return g.touch.handle_mouse(e, w, h)
def cmds(g): return [c["t"] for _, c in g.cmd_log] if g.cmd_log and isinstance(g.cmd_log[0], tuple) else [c["t"] for c in g.cmd_log]

# B1
check("B1 1280×720：界面 1.0", uis.compute_scale(1280, 720, 1.0, True) == 1.0)
check("B1 1920×1080 黑板：1.5 倍（界面逻辑尺寸 1280×720）", uis.compute_scale(1920, 1080, 1.0, True) == 1.5 and uis.logical_size(1920, 1080, 1.5) == (1280, 720))
check("B1 3840×2160 黑板：3.0 倍", uis.compute_scale(3840, 2160, 1.0, True) == 3.0)
check("B1 小于 1280×720 仍会缩小放得下", uis.compute_scale(1024, 576, 1.0, True) < 1.0)
check("B1 非黑板模式大屏不放大（原行为）", uis.compute_scale(1920, 1080, 1.0, False) == 1.0)
check("B1 偏好仍然叠加", uis.compute_scale(1920, 1080, 1.25, True) > 1.5)

# B2
g = mk(); saved = []; g.touch.on_change = saved.append
check("B2 初始电脑模式", g.touch.mode == "pc" and g.touch.mode_text == "电脑")
g.touch.toggle(); g.touch.toggle()
check("B2 电脑→触屏→黑板", g.touch.mode == "board" and g.touch.enabled and g.touch.board and saved == ["touch", "board"], saved)
g.touch.toggle()
check("B2 黑板→电脑，状态清理", g.touch.mode == "pc" and not g.touch.enabled and not g.touch.board and saved[-1] == "pc")
g.touch.set_mode("board", notify=False)
check("B2 黑板参数：更大按钮/更宽松判定", g.touch.btn > T.BTN and g.touch.move_slop > T.MOVE_SLOP and g.touch.long_press_ms > T.LONG_PRESS_MS)
g.touch.set_mode("nope", notify=False)
check("B2 非法模式名回到电脑", g.touch.mode == "pc")
g = mk(); g.touch.set_enabled(True, notify=False)
check("B2 旧接口 set_enabled 仍可用", g.touch.mode == "touch")

# B3
g = mk(); g.touch.set_mode("board", notify=False)
c = g.colonists[0]; sx, sy = g.camera.world_to_screen(c.x, c.y)
sx, sy = int(sx), int(sy)
check("B3 左键按下被当作手指（消费）", mouse(g, "down", sx, sy)); mouse(g, "up", sx, sy)
check("B3 轻点小人 = 选中", c.selected)
check("B3 右键/滚轮不消费，交给游戏", not mouse(g, "down", 500, 400, button=3) and not mouse(g, "up", 500, 400, button=3))
check("B3 没按键的鼠标移动不消费（悬停）", not g.touch.handle_mouse(pygame.event.Event(pygame.MOUSEMOTION, pos=(5, 5), rel=(0, 0), buttons=(0, 0, 0)), W, H))
gp = mk(); check("B3 非黑板模式不处理", not mouse(gp, "down", 100, 100))
# 长按 = 右键下指令
g = mk(); g.touch.set_mode("board", notify=False); c = g.colonists[0]
sx, sy = map(int, g.camera.world_to_screen(c.x, c.y)); mouse(g, "down", sx, sy); mouse(g, "up", sx, sy)
tx = ty = None
for dx, dy in ((150, 100), (-150, 100), (150, -100), (-150, -100), (200, 0), (-200, 0), (0, 150), (0, -150)):
    wx, wy = g.camera.screen_to_world(sx + dx, sy + dy)
    if g.world.is_walkable(int(wx // 32), int(wy // 32)) and not g.buildings.get_building_at(int(wx // 32), int(wy // 32)):
        tx, ty = sx + dx, sy + dy; break
mouse(g, "down", tx, ty); g._now[0] += 400; g.touch.update(W, H)
check("B3 400ms 还不算长按（黑板 600ms）", "move" not in cmds(g))
g._now[0] += 300; g.touch.update(W, H)
check("B3 超过 600ms 长按 → 下 move 指令", "move" in cmds(g), cmds(g))
n0 = len(cmds(g)); mouse(g, "up", tx, ty)
check("B3 抬手不再多发", len(cmds(g)) == n0)
# 拖动平移
g = mk(); g.touch.set_mode("board", notify=False); x0, y0 = g.camera.x, g.camera.y
mouse(g, "down", 900, 500); mouse(g, "move", 840, 470); mouse(g, "move", 760, 430); mouse(g, "up", 760, 430)
check("B3 拖动平移视角", abs(g.camera.x - x0) > 20 or abs(g.camera.y - y0) > 10, (g.camera.x - x0, g.camera.y - y0))
# 工具栏
g = mk(); g.touch.set_mode("board", notify=False); g.touch.layout(g.ui_h)
r = g.touch.rects["build"]; px, py = int(r.centerx * g.ui_scale), int(r.centery * g.ui_scale)
mouse(g, "down", px, py); mouse(g, "up", px, py)
check("B3 点工具栏「建造」→ 建造模式", g.mode == "build", g.mode)
# 框选/库存区拖框
g = mk(); g.touch.set_mode("board", notify=False); g.mode = "stockpile"
a = list(map(int, g.camera.world_to_screen(g.colonists[0].x, g.colonists[0].y)))
mouse(g, "down", *a); mouse(g, "move", a[0] + 60, a[1] + 40); mouse(g, "move", a[0] + 140, a[1] + 90); mouse(g, "up", a[0] + 140, a[1] + 90)
check("B3 库存区模式拖动：拖框建区", "stockpile_add" in cmds(g), cmds(g))

# B4
for mode, expect_drag in (("touch", True), ("board", False)):
    g = mk(); g.touch.set_mode(mode, notify=False); c = g.colonists[0]
    sx, sy = map(int, g.camera.world_to_screen(c.x, c.y))
    x0, y0 = g.camera.x, g.camera.y
    if mode == "board":
        mouse(g, "down", sx, sy); mouse(g, "move", sx + 12, sy + 8); mouse(g, "move", sx + 6, sy + 12); mouse(g, "up", sx + 6, sy + 12)
    else:
        for kind, fx, fy in (("down", sx, sy), ("move", sx + 12, sy + 8), ("move", sx + 6, sy + 12), ("up", sx + 6, sy + 12)):
            t = {"down": pygame.FINGERDOWN, "move": pygame.FINGERMOTION, "up": pygame.FINGERUP}[kind]
            g.touch.handle(pygame.event.Event(t, finger_id=1, x=fx / W, y=fy / H), W, H)
    # 触屏模式 12+8=20>14：算拖动 → 平移，小人没被选中；黑板 20<30：算轻点 → 选中
    check(f"B4 {mode} 模式 20px 抖动：{'算拖动' if expect_drag else '仍是轻点（选中小人）'}", (not c.selected) == expect_drag, (c.selected,))

# B5
g = mk(1920, 1080); check("B5 电脑模式 1080p 界面 1.0", g.ui_scale == 1.0)
g.touch.set_mode("board", notify=False)
check("B5 切到黑板立刻变 1.5 倍，逻辑尺寸 1280×720", g.ui_scale == 1.5 and (g.ui_w, g.ui_h) == (1280, 720), (g.ui_scale, g.ui_w, g.ui_h))
g.touch.set_mode("pc", notify=False)
check("B5 切回电脑恢复 1.0", g.ui_scale == 1.0 and (g.ui_w, g.ui_h) == (1920, 1080))

# B6
kb = VKeyboard(); out = []
panel = kb.layout(1280, 720)
check("B6 键盘在屏幕内", panel.bottom <= 720 and all(r.right <= 1280 and r.left >= 0 and r.bottom <= 720 for r, _, _ in kb.rects))
check("B6 全部按键互不重叠", all(not a[0].colliderect(b[0]) for i, a in enumerate(kb.rects) for b in kb.rects[i + 1:]))
def press(label):
    r = next(r for r, a, l in kb.rects if l == label)
    return kb.click(r.center, 1280, 720)
check("B6 点 'a' → char a", press("q") == ("char", "q"))
press("大写"); kb.layout(1280, 720); check("B6 大写后字母变大写", press("Q") == ("char", "Q") and kb.shift)
press("大写"); kb.layout(1280, 720)
check("B6 退格/确认", press("退格") == ("backspace",) and press("确认") == ("enter",))
check("B6 空格", press("空格") == ("char", " "))
check("B6 键盘空白处吞掉点击", kb.click((panel.x + 2, panel.y + 1), 1280, 720) is not None)
check("B6 键盘外的点击不处理", kb.click((10, 10), 1280, 720) is None)
press("收起")
check("B6 收起后不再吞点击、不覆盖", not kb.visible and kb.click((640, 700), 1280, 720) is None and not kb.covers((640, 700), 1280, 720))
kb.visible = True; kb.draw(pygame.Surface((1280, 720)), 1280, 720, f)
for w, h in ((640, 360), (800, 480)):
    k2 = VKeyboard(); p2 = k2.layout(w, h)
    check(f"B6 小窗口 {w}×{h} 键盘不出屏", all(r.right <= w and r.left >= 0 for r, _, _ in k2.rects), (p2,))

# B7
for w, h in ((1280, 720), (1366, 768), (1920, 1080), (2560, 1440), (3840, 2160), (1024, 600)):
    g = mk(w, h); g.touch.set_mode("board", notify=False)
    surf = pygame.Surface((w, h))
    try:
        g.draw(surf, 0.016); g.mode = "build"; g.draw(surf, 0.016); g.mode = "farm"; g.draw(surf, 0.016); g.mode = None
        g.menu.open(); g.draw(surf, 0.016); g.menu.close(); ok = True
    except Exception as ex:
        import traceback; traceback.print_exc(); ok = False
    g.touch.layout(g.ui_h)
    inside = all(r.right <= g.ui_w and r.bottom <= g.ui_h and r.left >= 0 for r in g.touch.rects.values())
    check(f"B7 {w}×{h} 黑板模式绘制不崩、工具栏按钮都在界面内", ok and inside, (g.ui_w, g.ui_h, ok, inside))
print("FAILS:", FAILS)
