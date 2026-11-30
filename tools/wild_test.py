# tools/wild_test.py
"""v0.16.0 荒野与牧场 验收：
  W1 新动物数据   牛/猪/鹅/狼/熊 在物种表和刷新池里；掉落正确；狼和熊会反击，其余温顺
  W2 猎杀掉落     打死新动物 → 掉落肉/皮/羽毛；熊被激怒后会咬人、狼更快
  W3 兽群迁徙     迁徙事件可以刷出新物种（同种一群）
  W4 新家具       桌/挂画/灯笼/兽皮挂饰 有定义、能建成、挂画需纺织、灯笼需冶炼、都提高房间美观
  W5 贴图         新动物与家具都有贴图（含朝左翻转）
  W6 任务         新任务链「荒野猎手」存在，建兽皮挂饰能完成对应一步
  W7 确定性       同种子两次运行（含新物种）哈希一致
用法： python -m tools.wild_test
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
from entities.animal import Animal, SPECIES, SPAWN_POOL
from world.buildings import BUILDING_DEFS
from systems.quests import CHAINS
from core.state_hash import world_hash
from core import textures
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
f = pygame.font.Font(None, 16)
def mk(seed=3):
    g = GameWorld(f, f, f, f, 1280, 720, seed=seed); g.set_screen_size(1280, 720); g.animals.clear(); return g
def run(g, n):
    for _ in range(n): g.sim_step()
def stock(g, kind): return sum(s.amount for s in g.items.stacks.values() if s.kind == kind)

NEW = ("cow", "pig", "goose", "wolf", "bear")
# W1
check("W1 5 种新动物都在物种表", all(s in SPECIES for s in NEW))
check("W1 都在刷新池里", all(s in SPAWN_POOL for s in NEW))
check("W1 狼和熊会反击（bite>0），牛/猪/鹅温顺", SPECIES["wolf"]["bite"] > 0 and SPECIES["bear"]["bite"] > SPECIES["wolf"]["bite"]
      and all(SPECIES[s].get("bite", 0) == 0 for s in ("cow", "pig", "goose")))
check("W1 熊最耐打，肉最多", SPECIES["bear"]["hp"] == max(v["hp"] for v in SPECIES.values()) and SPECIES["bear"]["meat"] == max(v["meat"] for v in SPECIES.values()))
check("W1 狼比兔子以外的动物都快", SPECIES["wolf"]["speed"] >= max(v["speed"] for k, v in SPECIES.items() if k != "wolf") - 0.0)
# W2
g = mk(); c = g.colonists[0]; tx, ty = c.current_tile()
for sp, drops in (("cow", {"meat": 9, "leather": 4}), ("goose", {"meat": 3, "feather": 4}), ("bear", {"meat": 12, "leather": 6}), ("wolf", {"meat": 4, "leather": 3}), ("pig", {"meat": 6, "leather": 1})):
    g = mk(); c = g.colonists[0]; tx, ty = c.current_tile()
    pos = next((tx + dx, ty + dy) for dx, dy in ((3, 0), (0, 3), (-3, 0), (0, -3), (4, 1)) if g.world.is_walkable(tx + dx, ty + dy))
    a = Animal(*pos, sp, ctx=g.ctx); g.animals.append(a)
    c.rest = c.satiety = 100; c.hp = 10 ** 6
    c.enqueue_command({"type": "hunt", "animal": a})
    for _ in range(60 * 60):
        g.sim_step()
        if a.hp <= 0: break
    run(g, 5)
    got = {k: stock(g, k) for k in drops}
    check(f"W2 {sp} 被猎杀后掉落 {drops}", a.hp <= 0 and all(got[k] >= v for k, v in drops.items()), (a.hp, got))
g = mk(); c = g.colonists[0]; tx, ty = c.current_tile(); hp0 = c.hp
b = Animal(tx + 2, ty, "bear", ctx=g.ctx); g.animals.append(b)
b.take_damage(5, c); check("W2 熊被打后进入反击状态", b.revenge > 0)
run(g, 60 * 4)
check("W2 被激怒的熊会咬伤小人", c.hp < hp0 or c.hp <= 0, (hp0, c.hp))
g = mk(); c = g.colonists[0]; tx, ty = c.current_tile(); cow = Animal(tx + 2, ty, "cow", ctx=g.ctx); g.animals.append(cow)
cow.take_damage(5, c); check("W2 牛被打不会反击", cow.revenge == 0)
# W3
seen = set()
for seed in range(1, 40):
    g = mk(seed); g._spawn_herd()
    seen |= {a.species for a in g.animals}
check("W3 迁徙事件刷出过新物种", bool(seen & {"cow", "goose", "pig"}), seen)
# W4
for k in ("table", "painting", "lantern", "trophy"):
    check(f"W4 {k} 已定义", k in BUILDING_DEFS)
g = mk(); R = g.research_mgr
check("W4 挂画需要纺织", not R.is_unlocked("painting", "wood")); R.completed.add("tailoring"); check("W4 研究纺织后可建挂画", R.is_unlocked("painting", "wood"))
check("W4 灯笼需要冶炼", not R.is_unlocked("lantern", "iron")); R.completed.add("smelting"); check("W4 研究冶炼后可建灯笼", R.is_unlocked("lantern", "iron"))
check("W4 桌子/兽皮挂饰无需研究", R.is_unlocked("table", "wood") and R.is_unlocked("trophy", "wood"))
def tile_beauty(kind, mat):
    g = mk(); c = g.colonists[0]; cx, cy = c.current_tile(); x, y = cx + 6, cy + 6
    bp = g.buildings.add_blueprint(kind, mat, x, y); assert bp is not None, kind
    g.buildings.complete_blueprint(bp)
    return g.room_mgr._calc_beauty([(x, y)])
for k, m, mn in (("table", "wood", 40), ("painting", "wood", 160), ("lantern", "iron", 100), ("trophy", "wood", 220)):
    b = tile_beauty(k, m); check(f"W4 {k} 提高房间美观度（+{b}）", b >= mn, b)
# W5
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "textures")
miss = [n for n in [f"animal_{s}" for s in NEW] + ["bld_table_wood_0", "bld_painting_wood_0", "bld_lantern_iron_0", "bld_trophy_wood_0"] if not os.path.isfile(os.path.join(root, n + ".png"))]
check("W5 新贴图文件都存在", not miss, miss)
# 没贴图时的简化外形不崩
g = mk(); old = textures.ENABLED; textures.ENABLED = False
try:
    for s in NEW: g.animals.append(Animal(10, 10, s, ctx=g.ctx))
    surf = pygame.Surface((1280, 720))
    for a in g.animals: a.draw(surf, g.camera, f)
    ok = True
except Exception as e:                      # noqa: BLE001
    ok = False; print(e)
textures.ENABLED = old
check("W5 没有贴图时新动物也能画出来（简化外形）", ok)
# W6
names = [c[0] for c in CHAINS]
check("W6 任务链「荒野猎手」存在", "荒野猎手" in names, names)
ci = names.index("荒野猎手")
g = mk(); g.quests.chain_on[ci] = True; g.quests._chain_step(g, ci)
c = g.colonists[0]; cx, cy = c.current_tile()
g.items.add("leather", 12, cx, cy); run(g, 31)
check("W6 囤够皮革后进入「战利品」一步", g.quests.chain_next[ci] == 1 and any("战利品" in q["title"] for q in g.quests.active), [q["title"] for q in g.quests.active])
bp = g.buildings.add_blueprint("trophy", "wood", cx + 4, cy + 4); g.buildings.complete_blueprint(bp); run(g, 31)
check("W6 建成兽皮挂饰后推进到「雅趣」", g.quests.chain_next[ci] == 2, g.quests.chain_next)
# W7
def scenario():
    g = mk(7)
    for i, s in enumerate(NEW): g.animals.append(Animal(30 + i, 30, s, ctx=g.ctx))
    run(g, 60 * 20); return world_hash(g)
check("W7 含新物种的两次运行哈希一致", scenario() == scenario())
print("FAILS:", FAILS)
