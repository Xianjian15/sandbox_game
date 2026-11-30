# tools/weather_test.py
"""v0.17.0 季节与天气：
  S1 季节随天数轮换  S2 冬天不下雨/夏天不下雪  S3 同种子同天气、不同种子有差异
  S4 作物生长受倍率影响（雨天快于晴天，冬天慢）  S5 哈希确定性  S6 画面绘制不崩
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
from systems import weather as W
from core.state_hash import world_hash
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
f = pygame.font.Font(None, 16)
def mk(seed=3):
    g = GameWorld(f, f, f, f, 1280, 720, seed=seed); g.set_screen_size(1280, 720); return g
D = W.SEASON_DAYS
check("S1 春夏秋冬轮换", [W.season_of(1 + i * D) for i in range(5)] == ["春", "夏", "秋", "冬", "春"])
kinds = {s: set() for s in W.SEASONS}
for seed in range(1, 6):
    for seg in range(400):
        for s in W.SEASONS: kinds[s].add(W.weather_at(seed, s, seg))
check("S2 冬天无雨无暴雨", not (kinds["冬"] & {"rain", "storm"}) and "snow" in kinds["冬"])
check("S2 其他季节无雪", all("snow" not in kinds[s] for s in ("春", "夏", "秋")))
a = [W.weather_at(3, "春", i) for i in range(60)]
check("S3 同种子可复现", a == [W.weather_at(3, "春", i) for i in range(60)])
check("S3 不同种子有差异", a != [W.weather_at(4, "春", i) for i in range(60)])
def grow(season_day, kind):
    g = mk(); g.animals.clear()
    g.game_time.tick = int((season_day - 1) * g.game_time.day_length_sec / (1 / 60)) if False else int((season_day - 1) * 120 * 60)
    fz = g.farms.add((20, 20, 21, 21), "wheat") if hasattr(g.farms, "add") else None
    fz = g.farms.farms[-1]
    for d in fz.plots.values(): d["planted"] = True; d["growth"] = 0.0
    g.weather.update(g); g.weather.kind = kind
    g.weather._seg = 10 ** 9           # 锁定天气不再变
    for _ in range(600): g.sim_step(); g.weather.kind = kind
    return list(fz.plots.values())[0]["growth"]
clear, rain, winter = grow(1, "clear"), grow(1, "rain"), grow(1 + 3 * D, "clear")
check(f"S4 雨天快于晴天（{rain:.3f} > {clear:.3f}）", rain > clear)
check(f"S4 冬天慢于春天（{winter:.3f} < {clear:.3f}）", winter < clear)
def scenario():
    g = mk(7); g.animals.clear()
    for _ in range(60 * 150): g.sim_step()
    return world_hash(g), g.weather.snapshot()
check("S5 两次运行哈希一致", scenario() == scenario())
ok = True
try:
    g = mk(); surf = pygame.Surface((1280, 720))
    for k in ("clear", "rain", "storm", "snow"):
        g.weather.kind = k; g._draw_weather(surf, 1280, 720)
except Exception as e:      # noqa: BLE001
    ok = False; print(e)
check("S6 四种天气都能绘制", ok)
print("FAILS:", FAILS)
