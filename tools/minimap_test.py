# tools/minimap_test.py
"""小地图验收：
  N1 默认显示、位置在右上角资源列表下面、比例正确   N2 N 键开关，隐藏后不占点击
  N3 点击/拖动小地图跳转视角（夹在地图内），不触发选择/建造等
  N4 敌人数显示（标题）、有敌人时绘制不崩   N5 底图缓存定期重建，不每帧重建
  N6 触屏「地图」按钮   N7 不影响模拟哈希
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
from core.state_hash import world_hash
from settings import TILE_SIZE
from ui import minimap as MM
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
f = pygame.font.Font(None, 16)
W, H = 1280, 720
def mk(seed=3):
    g = GameWorld(f, f, f, f, W, H, seed=seed); g.set_screen_size(W, H); g.animals.clear(); return g
def key(g, k): g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=""), W, H)
def down(g, p, b=1): g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=p, button=b), W, H)
def up(g, p, b=1): g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=p, button=b), W, H)
def move(g, p): g.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=p, rel=(0, 0), buttons=(1, 0, 0)), W, H)
surf = pygame.Surface((W, H))

g = mk(); g.draw(surf, 0.016); m = g.minimap; r = m.rect
check("N1 默认显示且有位置", m.visible and r.w == MM.MAP_PX_W and r.h > 0, tuple(r))
check("N1 比例与地图一致", abs(r.h / r.w - g.world.rows / g.world.cols) < 0.02, (r.w, r.h))
check("N1 在右上角（靠右、在屏幕内）", r.right <= g.ui_w and r.right >= g.ui_w - 20 and r.bottom < g.ui_h)

# N3 点击跳转
g = mk(); g.draw(surf, 0.016); m = g.minimap; r = m.rect
c = (int(r.x + r.w * 0.5), int(r.y + r.h * 0.5))
g.camera.x = g.camera.y = 0
down(g, c); up(g, c)
cx = g.camera.x + g.camera.vw / 2; cy = g.camera.y + g.camera.vh / 2
check("N3 点中心 → 视角中心约在地图中心", abs(cx - g.world.cols * TILE_SIZE / 2) < 40 and abs(cy - g.world.rows * TILE_SIZE / 2) < 40, (cx, cy))
corner = (r.x + 1, r.y + 1)
down(g, corner); up(g, corner)
check("N3 点左上角 → 视角夹在地图内 (0,0)", g.camera.x == 0 and g.camera.y == 0, (g.camera.x, g.camera.y))
down(g, c); move(g, (r.right - 2, r.bottom - 2)); up(g, (r.right - 2, r.bottom - 2))
check("N3 拖动 → 视角夹到右下", g.camera.x == g.camera.map_w - g.camera.vw and g.camera.y == g.camera.map_h - g.camera.vh, (g.camera.x, g.camera.y))
sel0 = [cc.selected for cc in g.colonists]; mode0 = g.mode
down(g, c); up(g, c)
check("N3 点击小地图不改变选择/模式", [cc.selected for cc in g.colonists] == sel0 and g.mode == mode0)
check("N3 小地图区域算界面（不穿透到地图）", g.is_mouse_in_ui(c))
check("N3 拖动结束后不再跟随", not m.dragging)

# N2 开关
key(g, pygame.K_n); g.draw(surf, 0.016)
check("N2 N 键隐藏", not g.minimap.visible and g.minimap.rect.w == 0)
check("N2 隐藏后不拦截点击", not g.is_mouse_in_ui(c))
key(g, pygame.K_n); g.draw(surf, 0.016)
check("N2 再按 N 显示", g.minimap.visible and g.minimap.rect.w > 0)

# N4 敌人
from entities.enemy import Enemy
g = mk(); cc = g.colonists[0]; ex, ey = cc.current_tile()
for i in range(3): g.enemies.append(Enemy(ex + 10 + i, ey + 5, g.WAVE_WEAPONS[0][0], ctx=g.ctx))
ok = True
try:
    g.draw(surf, 0.016)
except Exception as e:      # noqa: BLE001
    import traceback; traceback.print_exc(); ok = False
check(f"N4 有敌人（{len(g.enemies)}）时绘制不崩", ok and len(g.enemies) == 3)

# N5 缓存
g = mk(); g.draw(surf, 0.016); t0 = g.minimap._cache_tick; c0 = g.minimap._cache
for _ in range(10): g.draw(surf, 0.016)
check("N5 连续绘制不重建底图", g.minimap._cache is c0)
for _ in range(MM.REBUILD_TICKS + 5): g.sim_step()
g.draw(surf, 0.016)
check("N5 过了一段时间会重建", g.minimap._cache is not c0 and g.minimap._cache_tick > t0)

# N6 触屏
g = mk(); g.touch.enabled = True
check("N6 触屏有「地图」按钮", any(b[0] == "map" for b in __import__("core.touch", fromlist=["x"]).BUTTONS))

# N7 哈希
def scen(draw):
    g = mk(7)
    for i in range(600):
        g.sim_step()
        if draw and i % 60 == 0: g.draw(surf, 0.016)
    return world_hash(g)
check("N7 画不画小地图哈希都一样", scen(True) == scen(False))
print("FAILS:", FAILS)
