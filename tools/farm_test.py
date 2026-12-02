# tools/farm_test.py
"""v0.22.0 农业重做：
  F1 作物表与研究解锁  F2 划区只有空地成为农田（建筑/水/重叠被排除）  F3 擦除精确到格
  F4 小人自动播种→长熟→收割→补种  F5 农业栏点击/拖框（不弹窗，留在模式）  F6 哈希确定性
  F7 画面绘制不崩（含农业栏）  F8 旧存档式直接 add 仍可用
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("RW_DATA_DIR", tempfile.mkdtemp())
try:
    import pygame
    pygame.init(); pygame.display.set_mode((64, 64))
except ImportError:
    from tools import fake_pygame
    pygame = fake_pygame.install()
from world.game_world import GameWorld
from world.farm import CROPS
from core import commands as cmdlib
from core.state_hash import world_hash
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
f = pygame.font.Font(None, 16)
def mk(seed=5):
    g = GameWorld(f, f, f, f, 1280, 720, seed=seed); g.set_screen_size(1280, 720); return g
def free_rect(g, w, h):
    c = g.colonists[0]; cx, cy = c.current_tile()
    for dy in range(3, 30):
        for dx in range(-20, 20):
            ok = all(g.world.is_terrain_walkable(cx + dx + i, cy + dy + j) and not g.buildings.get_building_at(cx + dx + i, cy + dy + j)
                     for i in range(w) for j in range(h))
            if ok: return cx + dx, cy + dy
    raise RuntimeError("no space")

g = mk()
check("F1 四种作物", set(CROPS) == {"berry", "wheat", "tree", "medicine"})
check("F1 未研究时都不能种", not any(g.research_mgr.can_plant(k) for k in CROPS))
g.research_mgr.completed.add("agriculture")
check("F1 基础农业解锁 浆果/小麦/树木，草药仍锁", [g.research_mgr.can_plant(k) for k in ("berry", "wheat", "tree", "medicine")] == [True, True, True, False])
g.research_mgr.completed.add("herbal_medicine")
check("F1 草药学解锁草药", g.research_mgr.can_plant("medicine"))
check("F1 非法作物不能种", not g.research_mgr.can_plant("nope"))

x, y = free_rect(g, 6, 4)
g.issue(cmdlib.make("farm_add", x1=x, y1=y, x2=x + 5, y2=y + 3, plant="wheat")); g.sim_step()
check("F2 划区得到 24 格农田", g.farms.count_tiles() == 24 and len(g.farms.farms) == 1, g.farms.count_tiles())
g.issue(cmdlib.make("farm_add", x1=x + 3, y1=y, x2=x + 8, y2=y + 3, plant="berry")); g.sim_step()
check("F2 与已有农田重叠的格子不重复占用", g.farms.count_tiles() == 24 + 12 and len(g.farms.farms) == 2, g.farms.count_tiles())
g.issue(cmdlib.make("farm_add", x1=x, y1=y + 10, x2=x + 1, y2=y + 10, plant="medicine")); g.sim_step()
n_before = len(g.farms.farms)
g2 = mk(); g2.issue(cmdlib.make("farm_add", x1=3, y1=3, x2=4, y2=4, plant="berry")); g2.sim_step()
check("F2 没研究就下令：被拒绝", len(g2.farms.farms) == 0)
# 建筑格被排除
g3 = mk(); g3.research_mgr.completed.add("agriculture")
bx, by = free_rect(g3, 4, 2)
g3.buildings.add_blueprint("wall", "wood", bx + 1, by, 0)
g3.issue(cmdlib.make("farm_add", x1=bx, y1=by, x2=bx + 3, y2=by + 1, plant="berry")); g3.sim_step()
check("F2 有蓝图/建筑的格子不成为农田", not g3.farms.occupied(bx + 1, by) and g3.farms.count_tiles() == 7, g3.farms.count_tiles())

g.issue(cmdlib.make("farm_remove", x1=x, y1=y, x2=x + 1, y2=y + 1)); g.sim_step()
check("F3 擦除 2×2 精确移除 4 格", g.farms.count_tiles() == 36 - 4 and not g.farms.occupied(x, y) and g.farms.occupied(x + 2, y), g.farms.count_tiles())
g.issue(cmdlib.make("farm_remove", x1=x - 5, y1=y - 5, x2=x + 20, y2=y + 20)); g.sim_step()
check("F3 全擦光后农田对象被删除", g.farms.farms == [])

# F4 自动种植循环
g = mk(); g.research_mgr.completed.add("agriculture"); g.animals.clear(); g.enemies.clear()
for c in g.colonists: c.rest = 100; c.satiety = 100
x, y = free_rect(g, 3, 1)
g.issue(cmdlib.make("farm_add", x1=x, y1=y, x2=x + 2, y2=y, plant="berry")); g.sim_step()
fz = g.farms.farms[0]
food0 = sum(s.amount for s in g.items.items if s.kind == "food") if hasattr(g.items, "items") else 0
sowed = False; harvested = False
for i in range(60 * 60 * 6):
    for c in g.colonists:                    # 保持小人不饿不困，专注测试
        c.rest = max(c.rest, 90); c.satiety = max(c.satiety, 90)
    g.sim_step()
    if not sowed and any(d["planted"] for d in fz.plots.values()): sowed = True
    if g.farms.harvested >= 3: harvested = True; break
check("F4 小人自动播种", sowed)
check("F4 作物长熟后被自动收割（≥3次）", harvested, g.farms.harvested)
planted_again = any(d["planted"] for d in fz.plots.values()) or g.farms.harvested > 3
check("F4 收完会补种（循环继续）", planted_again)
check("F4 预约不残留（无人工作的格子 reserved_by 为空或属于忙碌者）",
      all(d["reserved_by"] is None or any(c.id == d["reserved_by"] for c in g.colonists) for d in fz.plots.values()))

# F5 UI
g = mk(); g.research_mgr.completed.add("agriculture")
g.mode = "farm"
check("F5 农业模式底部多出农业栏", g.get_bottom_ui_height() == g.toolbar.height + g.farm_menu.height)
surf = pygame.Surface((1280, 720)); g.draw(surf, 0.016)
btns = {cid: r for r, cid in g.farm_menu.buttons}
check("F5 农业栏列出所有作物 + 擦除", set(btns) == set(CROPS) | {"__erase__"}, sorted(btns))
def click(pos):
    for t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        g.handle_event(pygame.event.Event(t, pos=pos, button=1), 1280, 720)
click(btns["wheat"].center)
check("F5 点已解锁作物 → 选中", g.current_crop == "wheat" and not g.farm_erase, g.current_crop)
click(btns["medicine"].center)
check("F5 点未解锁作物 → 不改变选择", g.current_crop == "wheat")
click(btns["__erase__"].center)
check("F5 点擦除 → 擦除状态", g.farm_erase and g.current_crop is None)
click(btns["tree"].center)
check("F5 再选作物退出擦除", g.current_crop == "tree" and not g.farm_erase)
check("F5 不再有弹窗", g.pending_farm_rect is None)
g.mode = None; g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f, mod=0, unicode="f"), 1280, 720)
check("F5 按 F 进入农业模式且选择被清空", g.mode == "farm" and g.current_crop is None)

# F6 哈希
def run(seed):
    g = mk(seed); g.research_mgr.completed.add("agriculture"); g.animals.clear()
    x, y = free_rect(g, 3, 2)
    g.issue(cmdlib.make("farm_add", x1=x, y1=y, x2=x + 2, y2=y + 1, plant="berry"))
    for _ in range(1500): g.sim_step()
    return world_hash(g)
check("F6 同种子农田模拟哈希一致", run(7) == run(7))

# F7 绘制
g = mk(); g.research_mgr.completed.update(("agriculture", "herbal_medicine"))
x, y = free_rect(g, 4, 1)
for i, k in enumerate(CROPS):
    g.farms.add((x + i, y, x + i, y), k)
for fz in g.farms.farms:
    for d in fz.plots.values(): d["planted"] = True; d["growth"] = 1.0
g.mode = "farm"; g.current_crop = "wheat"
try:
    g.draw(pygame.Surface((1280, 720)), 0.016); ok = True
except Exception as ex:
    import traceback; traceback.print_exc(); ok = False
check("F7 各作物成熟画面不崩", ok)
check("F8 直接 add 仍可用", g.farms.count_tiles() == 4)
print("FAILS:", FAILS)
