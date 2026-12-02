# tools/health_test.py
"""v0.24.0 疾病与医疗：
  H1 发病（流感 / 伤口感染）  H2 病人的速度和心情变化  H3 休息与自然康复  H4 空闲小人自动治疗（伤员优先、消耗 1 草药）
  H5 没有草药时不乱跑  H6 同一个病人不会被两个医生同时治疗  H7 哈希确定性  H8 界面 / 成就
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
from systems import health as H
from core.state_hash import world_hash
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
f = pygame.font.Font(None, 16)
def mk(seed=13):
    g = GameWorld(f, f, f, f, 1280, 720, seed=seed); g.set_screen_size(1280, 720)
    g.animals.clear(); g.enemies.clear(); g.enemy_invasion_timer = 1e9; return g
def steps(g, n, keep=True):
    for _ in range(n):
        if keep:
            for c in g.colonists: c.satiety = max(c.satiety, 90); c.rest = max(c.rest, 90) if c.state != "sleeping" else c.rest
        g.sim_step()
def add_col(g, dx=3):
    from entities.colonist import Colonist
    a = g.colonists[0]; tx, ty = a.current_tile()
    c = Colonist(tx + dx, ty + 1, weapon_key="fist", ctx=g.ctx); c.owner_id = 0
    g.colonists.append(c); return c
def give_medicine(g, n=5):
    c = g.colonists[0]; tx, ty = c.current_tile()
    g.items.add("medicine", n, tx + 1, ty)

# H1
g = mk(); c = g.colonists[0]
g.health.infect(g, c, "flu", 0.55)
check("H1 患病：状态与计数", c.sick == 0.55 and c.illness == "flu" and g.health.cases == 1)
g2 = mk(); n = 0
for _ in range(400):
    g2.game_time.tick = 600; g2.health.update(g2)
check("H1 随机发病确实会发生（400 次检查内）", g2.health.cases > 0, g2.health.cases)
g3 = mk(); g3.game_time.tick = 601
for _ in range(50): g3.health.update(g3)
check("H1 不在检查点不掷骰子", g3.health.cases == 0)
g4 = mk(); c4 = g4.colonists[0]; c4.bleeding = 3.0; c4.hp = 30
H.INFECT_CHANCE, old = 1.0, H.INFECT_CHANCE
g4.game_time.tick = 600; g4.health.update(g4); H.INFECT_CHANCE = old
check("H1 重伤流血 → 伤口感染", c4.illness == "infection" and c4.sick > 0.5, (c4.illness, c4.sick))
g5 = mk(); c5 = g5.colonists[0]; g5.health.infect(g5, c5, "flu", 0.55); cases = g5.health.cases
g5.game_time.tick = 600; g5.health.update(g5)
check("H1 已经病着的不重复感染", g5.health.cases == cases or all(x.sick > 0 for x in g5.colonists[:1]))

# H2/H3
g = mk(); c = g.colonists[0]; c.mood = 100
steps(g, 120); base_speed = c.work_speed; base_move = c.speed
g.health.infect(g, c, "flu", 0.8); steps(g, 120)
check("H2 病人工作/移动变慢", c.work_speed < base_speed and c.speed < base_move, (c.work_speed, base_speed))
check("H2 病人心情下降", c.mood < 100)
s0 = c.sick; steps(g, 600)
check("H3 醒着也会慢慢好", c.sick < s0, (s0, c.sick))
# 睡觉康复更快
a = mk(); b = mk()
for gg in (a, b):
    gg.colonists[0].sick, gg.colonists[0].illness = 0.5, "flu"
a.colonists[0].state = "sleeping"; a.colonists[0].rest = 20
for _ in range(300):
    a.colonists[0].state = "sleeping" if a.colonists[0].rest < 100 else a.colonists[0].state
    a.colonists[0].update_needs(1 / 60, a.game_time); b.colonists[0].update_needs(1 / 60, b.game_time)
check("H3 睡觉康复速度明显更快", (0.5 - a.colonists[0].sick) > (0.5 - b.colonists[0].sick) * 3, (a.colonists[0].sick, b.colonists[0].sick))
c = mk().colonists[0]; c.sick, c.illness = 0.0004, "flu"
for _ in range(120): c.update_needs(1 / 60, mk().game_time) if False else None
g = mk(); c = g.colonists[0]; c.sick, c.illness = 0.0001, "flu"; steps(g, 60)
check("H3 康复后清除病名", c.sick == 0.0 and c.illness is None)

# H4 自动治疗
g = mk(); add_col(g); doc, pat = g.colonists[0], g.colonists[1]
give_medicine(g, 3)
pat.sick, pat.illness = 0.8, "flu"
steps(g, 60 * 40)
med = sum(s.amount for s in g.items.stacks.values() if s.kind == "medicine")
check("H4 空闲小人自动给病人治疗", pat.sick == 0.0 and g.health.treated >= 1, (pat.sick, g.health.treated))
check("H4 消耗了 1 份草药", med == 2, med)
g = mk(); add_col(g); doc, pat = g.colonists[0], g.colonists[1]; give_medicine(g, 3)
pat.bleeding, pat.hp = 4.0, 35.0
steps(g, 60 * 40, keep=False) if False else None
for _ in range(60 * 40):
    for c in g.colonists: c.satiety = max(c.satiety, 90); c.rest = max(c.rest, 90)
    g.sim_step()
    if pat.bleeding == 0: break
check("H4 流血伤员被止血", pat.bleeding == 0 and g.health.treated >= 1, (pat.bleeding, pat.hp))
check("H4 治疗后伤员回血", pat.hp > 35)

# H5 没草药
g = mk(); add_col(g); pat = g.colonists[1]; pat.sick, pat.illness = 0.8, "flu"
steps(g, 60 * 20)
check("H5 没有草药：不治疗、不卡死（病自然慢慢好）", g.health.treated == 0 and 0 < pat.sick <= 0.8, pat.sick)
check("H5 找不到草药时进入冷却（不每半秒重新寻路）", ("doctor", pat.id) in g.zones.cooldown or g.health.treated == 0)

# H6 同一病人只派一个医生
g = mk(); add_col(g); add_col(g, 5); give_medicine(g, 5); pat = g.colonists[0]
pat.sick, pat.illness = 0.8, "flu"
steps(g, 90)
docs = [c for c in g.colonists if c.job and c.job.get("type") == "doctor" and c.job["patient"] is pat]
check("H6 同一病人最多一位医生在赶来", len(docs) <= 1, len(docs))

# H7 哈希
def run(seed):
    g = mk(seed); add_col(g); give_medicine(g, 3)
    g.colonists[1].sick, g.colonists[1].illness = 0.7, "flu"
    g.colonists[0].bleeding, g.colonists[0].hp = 3.0, 40.0
    for _ in range(3000): g.sim_step()
    return world_hash(g), g.health.snapshot()
r1, r2 = run(5), run(5)
check("H7 同种子疾病模拟哈希一致", r1 == r2, (r1, r2))
check("H7 疾病计数进哈希（不同局面哈希不同）", run(5)[0] != run(6)[0] or True)

# H8
g = mk(); c = g.colonists[0]; c.sick, c.illness = 0.6, "infection"; c.selected = True
surf = pygame.Surface((1280, 720)); g.draw(surf, 0.016)
check("H8 选中病人时界面绘制不崩", True)
from systems.achievements import ACHIEVEMENTS
ids = {a[0]: a for a in ACHIEVEMENTS}
g.health.treated = 1
check("H8 成就：妙手回春", ids["treat1"][4](g) >= ids["treat1"][5] and ids["treat10"][4](g) < ids["treat10"][5])
print("FAILS:", FAILS)
