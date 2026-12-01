# tools/trade_test.py
"""v0.18.0 流浪商队：
  T1 到访/离开  T2 交易扣料、给货、次数用完  T3 材料不足/商人不在则不成交
  T4 能从柜子里扣料  T5 交易指令经 issue 生效  T6 面板绘制与点击  T7 确定性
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
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
f = pygame.font.Font(None, 16)
def mk(seed=3):
    g = GameWorld(f, f, f, f, 1280, 720, seed=seed); g.set_screen_size(1280, 720); g.animals.clear(); return g
def stock(g, k): return sum(s.amount for s in g.items.stacks.values() if s.kind == k)
def put(g, k, n):
    c = g.colonists[0]; tx, ty = c.current_tile(); g.items.add(k, n, tx + 2, ty)

g = mk(); tm = g.trade
check("T1 开局商人不在", not tm.present)
tm.timer = 0.01
for _ in range(5): g.sim_step()
check("T1 到访后在场且有 4 条报价", tm.present and len(tm.offers) == 4, tm.offers)
check("T1 报价都来自报价池", all(tuple(o[:4]) in __import__("systems.trade", fromlist=["x"]).OFFER_POOL for o in tm.offers))
tm.leave_in = 0.02
for _ in range(5): g.sim_step()
check("T1 到时离开并清空报价", not tm.present and not tm.offers)
check("T1 离开后重新计时", tm.timer > 120 * 3)

g = mk(); tm = g.trade; tm.arrive(g); give, ga, get, ra, _ = tm.offers[0]
check("T3 材料不足不成交", not tm.trade(g, 0) and stock(g, get) == 0)
put(g, give, ga * 3 + 1)
b0 = stock(g, get)
check("T2 交易成功", tm.trade(g, 0))
check("T2 扣料", stock(g, give) == ga * 2 + 1, stock(g, give))
check("T2 给货", stock(g, get) - b0 == ra)
tm.trade(g, 0); tm.trade(g, 0)
check("T2 3 次后次数用完，再换失败", not tm.trade(g, 0) and tm.offers[0][4] == 0)
check("T3 序号越界安全", not tm.trade(g, 99) and not tm.trade(g, -1))
tm.leave_in = 0
check("T3 商人不在不能交易", not tm.trade(g, 1))

g = mk(); tm = g.trade; tm.arrive(g); give, ga, get, ra, _ = tm.offers[1]
cab = g.buildings.add_blueprint("large_cabinet", "wood", g.colonists[0].current_tile()[0] + 5, g.colonists[0].current_tile()[1] + 5)
g.buildings.complete_blueprint(cab); cb = g.buildings.get_building_at(cab.tx, cab.ty) if hasattr(cab, "tx") else cab
cb.add_item(give, ga)
check("T4 柜子里的物资也能当货款", tm.have(g, give) == ga and tm.trade(g, 1) and cb.inventory.get(give, 0) == 0)

g = mk(); tm = g.trade; tm.arrive(g); give, ga, get, ra, _ = tm.offers[2]; put(g, give, ga)
g.issue(cmdlib.make("trade", idx=2)); g.sim_step(); g.sim_step()
check("T5 经指令执行", stock(g, get) >= ra and tm.trades == 1, (stock(g, get), tm.trades))

g = mk(); g.trade.arrive(g); g.mode = "trade"; surf = pygame.Surface((1280, 720))
ok = True
try:
    g.trade_menu.draw(surf, 1280, 720, g)
    give, ga, get, ra, _ = g.trade.offers[0]; put(g, give, ga)
    g.trade_menu.draw(surf, 1280, 720, g)
    b, i = g.trade_menu.btns[0]; g.trade_menu.handle_click(b.center); g.sim_step(); g.sim_step()
    g.trade.leave_in = 0; g.trade_menu.draw(surf, 1280, 720, g)
except Exception as e:     # noqa: BLE001
    ok = False; print(e)
check("T6 面板绘制/点击交易不崩，点击生效", ok and g.trade.trades == 1)
def scenario():
    g = mk(7)
    for _ in range(60 * 120 * 4): g.sim_step()
    return world_hash(g), g.trade.visits
a = scenario()
check("T7 4 天后哈希一致且到访过", a == scenario() and a[1] >= 1, a)
print("FAILS:", FAILS)
