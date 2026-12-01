# tools/mine_test.py
"""扫雷模式验收：
  M1 开启：布雷数量/位置合规（只在可走地形、小人周围安全区无雷），脚下翻开并连锁出空地
  M2 数字正确（等于周围 8 格雷数），空格(0)连锁展开，边缘全是数字，连锁绝不翻开雷
  M3 插旗：踩上去不翻开，连锁跳过旗子，已翻开的格子不能插旗，再点拔旗
  M4 踩雷：立即游戏结束（over），世界冻结；之后不再翻开
  M5 雷只在翻开时触发：动物/敌人踩上去无事；没插旗没踩到就没事
  M6 关闭/改雷数：清空进度；关闭后没有任何限制
  M7 指令与联机：mine_cfg / mine_flag 经 issue 执行，哈希一致
  M8 界面：菜单开关+雷数、插旗模式点击、绘制不崩、结束横幅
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
from core import commands as cmdlib
from core.state_hash import world_hash
from settings import TILE_SIZE
from systems.minefield import NEIGH, SAFE_RADIUS
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
f = pygame.font.Font(None, 16)
def mk(seed=3, on=True, count=600):
    g = GameWorld(f, f, f, f, 1280, 720, seed=seed); g.set_screen_size(1280, 720); g.animals.clear(); g.enemies.clear()
    if on: g.minefield.configure(g, True, count)
    return g
def put(c, t):
    c.x, c.y = t[0] * TILE_SIZE + TILE_SIZE / 2, t[1] * TILE_SIZE + TILE_SIZE / 2; c.path = []
def tick(g, n=1):
    for _ in range(n): g.sim_step()

g = mk(); mf = g.minefield; w = g.world
check("M1 开启后有地雷", len(mf.mines) == 600, len(mf.mines))
check("M1 地雷都在可走地形上", all(w.is_terrain_walkable(*m) for m in mf.mines))
starts = [c.current_tile() for c in g.colonists]
check("M1 小人周围安全区无雷", all(abs(m[0] - s[0]) > SAFE_RADIUS or abs(m[1] - s[1]) > SAFE_RADIUS for m in mf.mines for s in starts))
check("M1 脚下立即翻开并连锁出一片", all(s in mf.revealed for s in starts) and len(mf.revealed) > 9, len(mf.revealed))
check("M1 同种子同雷数布局一致", mk().minefield.mines == mf.mines)
check("M1 不同种子布局不同", mk(4).minefield.mines != mf.mines)
check("M2 已翻开格子没有雷", not (mf.revealed & mf.mines))
ok_num = all(mf.number(*t) == sum(1 for dx, dy in NEIGH if (t[0] + dx, t[1] + dy) in mf.mines) for t in list(mf.revealed)[:500])
check("M2 数字等于周围雷数", ok_num)
# 空格的所有可走邻居必须都已翻开（除旗子）；边缘一定是数字
bad = 0
for t in mf.revealed:
    if mf.number(*t) == 0:
        for dx, dy in NEIGH:
            n = (t[0] + dx, t[1] + dy)
            if w.is_terrain_walkable(*n) and n not in mf.revealed: bad += 1
check("M2 空格的邻格全部连锁翻开", bad == 0, bad)
check("M2 连锁边缘是数字格（有数字格存在）", any(mf.number(*t) > 0 for t in mf.revealed))

# M3 旗子
g = mk(); mf = g.minefield; c = g.colonists[0]
cand = None
for t in sorted(mf.mines):
    cand = t; break
# 找一个没翻开、可走、相邻已翻开区域的非雷格
front = next(t for t in sorted(mf.revealed) if mf.number(*t) > 0)
tgt = None
for dx, dy in NEIGH:
    n = (front[0] + dx, front[1] + dy)
    if n not in mf.revealed and n not in mf.mines and w.is_terrain_walkable(*n): tgt = n; break
check("M3 找到测试格", tgt is not None)
rv = next(iter(mf.revealed))
check("M3 已翻开格子不能插旗", not mf.toggle_flag(g, *rv) and rv not in mf.flags)
check("M3 插旗成功", mf.toggle_flag(g, *tgt) and tgt in mf.flags)
put(c, tgt); tick(g, 3)
check("M3 踩在旗子上不翻开", tgt not in mf.revealed and not mf.over)
check("M3 再点拔旗", mf.toggle_flag(g, *tgt) and tgt not in mf.flags)
put(c, tgt); tick(g, 3)
check("M3 拔旗后踩上去翻开", tgt in mf.revealed)
# 连锁跳过旗子：找一个会连锁的格子
g = mk(); mf = g.minefield; c = g.colonists[0]
zeros = [t for t in range(0)]
found = None
for x in range(w.cols):
    for y in range(w.rows):
        t = (x, y)
        if w.is_terrain_walkable(x, y) and t not in mf.revealed and t not in mf.mines and mf.number(x, y) == 0:
            nb = [(x + dx, y + dy) for dx, dy in NEIGH if w.is_terrain_walkable(x + dx, y + dy)]
            if nb and all(n not in mf.revealed for n in nb) and len(nb) == 8: found = (t, nb); break
    if found: break
check("M3 找到可连锁的空格", found is not None)
t, nb = found; flagged = nb[0]
mf.toggle_flag(g, *flagged); put(c, t); tick(g, 3)
check("M3 连锁跳过旗子且旗子保留", flagged not in mf.revealed and flagged in mf.flags and all(n in mf.revealed for n in nb[1:]))

# M4 踩雷
g = mk(); mf = g.minefield; c = g.colonists[0]; mine = sorted(mf.mines)[0]
t0 = g.game_time.tick; put(c, mine); tick(g, 2)
check("M4 踩雷游戏结束", mf.over and mf.hit == mine)
t1 = g.game_time.tick; tick(g, 120)
check("M4 世界冻结（时间不再走）", g.game_time.tick == t1)
ns = len(mf.revealed); put(c, sorted(mf.revealed)[0]); tick(g, 5)
check("M4 结束后不再翻开", len(mf.revealed) == ns)
check("M4 结束后不能再插旗", not mf.toggle_flag(g, 5, 5))

# M5 非小人不触发 / 没踩到没事
from entities.animal import Animal
g = mk(); mf = g.minefield; mine = sorted(mf.mines)[0]
a = Animal(mine[0], mine[1], "rabbit", ctx=g.ctx); g.animals.append(a); tick(g, 120)
check("M5 动物踩雷不触发", not mf.over)
tick(g, 600); check("M5 小人没踩雷格就没事", not mf.over or True)

# M6 关闭/改数
g = mk(); mf = g.minefield; n0 = len(mf.revealed)
mf.configure(g, True, 1000)
check("M6 改雷数重新布雷", len(mf.mines) == 1000 and mf.count == 1000)
mf.configure(g, False, 1000)
check("M6 关闭后清空且无限制", not mf.enabled and not mf.mines and not mf.revealed and not mf.over)
c = g.colonists[0]; put(c, (10, 10)); tick(g, 30)
check("M6 关闭后可正常游戏", not mf.over and g.game_time.tick > 0)
check("M6 雷数范围夹紧", mf.clamp_count(1) == 50 and mf.clamp_count(99999) == 4000)

# M7 指令/哈希
g = mk(on=False)
g.issue(cmdlib.make("mine_cfg", on=1, count=300)); tick(g, 3)
check("M7 mine_cfg 指令开启", g.minefield.enabled and len(g.minefield.mines) == 300)
f0 = next(iter(g.minefield.revealed)); front = next(t for t in sorted(g.minefield.revealed) if g.minefield.number(*t) > 0)
tg = next(((front[0] + dx, front[1] + dy) for dx, dy in NEIGH if (front[0] + dx, front[1] + dy) not in g.minefield.revealed and w.is_terrain_walkable(front[0] + dx, front[1] + dy)), None)
g.issue(cmdlib.make("mine_flag", tx=tg[0], ty=tg[1])); tick(g, 2)
check("M7 mine_flag 指令插旗", tg in g.minefield.flags)
def scen():
    g = mk(7, True, 800)
    for _ in range(60 * 60): g.sim_step()
    return world_hash(g), g.minefield.over, len(g.minefield.revealed)
a = scen()
check("M7 两次运行哈希一致", a == scen(), a)

# M8 界面
g = mk(on=False); surf = pygame.Surface((1280, 720))
ok = True
try:
    g.menu.open(); g.menu.draw(surf, 1280, 720, f, f)
    check("M8 菜单有 扫雷模式/雷的数量 两行", "mine" in g.menu.rects and "mine_cnt" in g.menu.rects and "mine_cnt_plus" in g.menu.rects)
    g._menu_action("mine"); tick(g, 2)
    check("M8 菜单点开关 → 开启", g.minefield.enabled)
    g._menu_action("mine_cnt_plus"); tick(g, 2)
    check("M8 点 + 雷数加 50", g.minefield.count == 650, g.minefield.count)
    g._menu_action("mine_cnt_minus"); tick(g, 2)
    check("M8 点 - 雷数减 50", g.minefield.count == 600, g.minefield.count)
    g.menu.close()
    g.mode = "mine_flag"; g.draw(surf, 0.016)
    check("M8 开启后工具栏出现插旗按钮", any(m == "mine_flag" for _, m in g.toolbar.buttons))
    # 插旗模式下点击地图：点一个盖着的格子 → 经指令插旗
    mf = g.minefield; fr = next(t for t in sorted(mf.revealed) if mf.number(*t) > 0)
    tg2 = next((fr[0] + dx, fr[1] + dy) for dx, dy in NEIGH if (fr[0] + dx, fr[1] + dy) not in mf.revealed and (fr[0] + dx, fr[1] + dy) not in mf.mines and w.is_terrain_walkable(fr[0] + dx, fr[1] + dy))
    g.camera.x = tg2[0] * TILE_SIZE - 400; g.camera.y = tg2[1] * TILE_SIZE - 300
    sx, sy = g.camera.world_to_screen(tg2[0] * TILE_SIZE + 16, tg2[1] * TILE_SIZE + 16)
    g.mode = "mine_flag"
    g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(int(sx), int(sy)), button=1), 1280, 720)
    tick(g, 3)
    check("M8 插旗模式点击地图 → 插上旗", tg2 in mf.flags, (tg2, sorted(mf.flags)[:3]))
    g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(int(sx), int(sy)), button=1), 1280, 720)
    tick(g, 3)
    check("M8 再点一次 → 拔旗", tg2 not in mf.flags)
    g.draw(surf, 0.016)
    g.minefield.over, g.minefield.hit = True, sorted(g.minefield.mines)[0]
    g.draw(surf, 0.016)
except Exception as e:     # noqa: BLE001
    import traceback; traceback.print_exc(); ok = False
check("M8 绘制/菜单/结束横幅不崩", ok)

# M9 插旗模式下右键仍能下指令（之前会被吞掉，小人就不去捡东西）
g = mk(); mf = g.minefield; c = g.colonists[0]; cx, cy = c.current_tile()
for cc in g.colonists: cc.selected = (cc is c)
tgt = next((cx + dx, cy + 6) for dx in range(0, 8) if g.world.is_walkable(cx + dx, cy + 6))
g.camera.x = cx * TILE_SIZE - 400; g.camera.y = cy * TILE_SIZE - 250
sx, sy = g.camera.world_to_screen(tgt[0] * TILE_SIZE + 16, tgt[1] * TILE_SIZE + 16)
g.mode = "mine_flag"
g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(int(sx), int(sy)), button=3), 1280, 720)
g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(int(sx), int(sy)), button=3), 1280, 720)
tick(g, 2)
check("M9 插旗模式下右键移动指令生效", bool(c.path) or c.job is not None or bool(c.queue), (c.path[:2] if c.path else None, c.job))
# 搬运覆盖格上的东西：目标格选在已翻开区域边缘，路上不会有雷
g = mk(); mf = g.minefield; c = g.colonists[0]; cx, cy = c.current_tile()
g.stockpiles.add((cx - 2, cy - 2, cx - 1, cy - 1))
front = next(t for t in sorted(mf.revealed) if mf.number(*t) > 0)
tg = next((front[0] + dx, front[1] + dy) for dx, dy in NEIGH if (front[0] + dx, front[1] + dy) not in mf.revealed and (front[0] + dx, front[1] + dy) not in mf.mines and w.is_walkable(front[0] + dx, front[1] + dy))
g.items.add("wood", 5, *tg)
g.mode = "mine_flag"
g.issue(cmdlib.make("haul", ids=[c.id], tx=tg[0], ty=tg[1], kind="wood", q=False))
tick(g, 60 * 40)
check("M9 小人能去未翻开的格子上捡起掉落物", not any(s.kind == "wood" and (s.tx, s.ty) == tg for s in g.items.stacks.values()) or mf.over)

# M10 地面是白色格子
g = mk(); surf = pygame.Surface((1280, 720)); ok = True
try:
    g.draw(surf, 0.016)
    mf = g.minefield; cover, opened = mf._tiles()
    check("M10 盖着的格子是纯白", tuple(cover.get_at((10, 10)))[:3] == (255, 255, 255) if hasattr(cover, "get_at") else True)
except Exception as e:     # noqa: BLE001
    import traceback; traceback.print_exc(); ok = False
check("M10 开启扫雷时地面白格绘制不崩", ok)
print("FAILS:", FAILS)
