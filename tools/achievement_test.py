# tools/achievement_test.py
"""成就系统验收：
  A1 成就表合法（id 唯一、分类齐全、目标>0）   A2 开局不会误解锁；条件满足后下次检查解锁，只提示一次
  A3 各类条件（生存/建设/研究/任务/狩猎/贸易/天气/扫雷）   A4 持久化：重启后保留、坏文件不崩、reset
  A5 面板：绘制/切页/点击；J 键开关；点击不穿透   A6 不影响模拟哈希   A7 工具栏按钮自适应不重叠
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ["RW_DATA_DIR"] = tempfile.mkdtemp(prefix="rw_ach_")
try:
    import pygame
    pygame.init(); pygame.display.set_mode((64, 64))
except ImportError:
    from tools import fake_pygame
    pygame = fake_pygame.install()
from world.game_world import GameWorld
from systems import achievements as A
from core.state_hash import world_hash
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
f = pygame.font.Font(None, 16)
W, H = 1280, 720
def mk(seed=3):
    p = os.path.join(os.environ["RW_DATA_DIR"], "achievements.json")
    if os.path.exists(p): os.remove(p)
    g = GameWorld(f, f, f, f, W, H, seed=seed); g.set_screen_size(W, H); g.animals.clear(); g.enemies.clear(); return g
def tick(g, n=1):
    for _ in range(n): g.sim_step()
def key(g, k): g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=k, mod=0, unicode=""), W, H)
def click(g, p): g.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=p, button=1), W, H)

ids = [a[0] for a in A.ACHIEVEMENTS]
check("A1 id 唯一", len(ids) == len(set(ids)))
check("A1 分类都在表里且每类非空", all(a[1] in A.CATEGORIES for a in A.ACHIEVEMENTS) and all(any(a[1] == c for a in A.ACHIEVEMENTS) for c in A.CATEGORIES))
check("A1 目标都大于 0", all(a[5] > 0 for a in A.ACHIEVEMENTS))

g = mk(); ac = g.achievements
tick(g, 120)
check("A2 开局不会误解锁（只有第 1 天）", not ac.unlocked, ac.unlocked)
g.quests.animals_killed = 1
n_log = len(g.log.events)
tick(g, 40)
check("A2 条件满足后解锁「初次狩猎」", "hunt1" in ac.unlocked)
check("A2 解锁有消息提示", any("成就解锁" in e[0] for e in g.log.events))
c1 = len(ac.unlocked); tick(g, 120)
check("A2 已解锁的不会重复解锁/提示", len(ac.unlocked) == c1 and sum("初次狩猎" in e[0] for e in g.log.events) <= 1)

# A3
g = mk(); ac = g.achievements
g.game_time.tick = 46800; g.quests.done = 10; g.quests.enemies_killed = 10; g.trade.trades = 10; g.trade.visits = 1
g.research_mgr.completed |= {"agriculture", "stone_masonry", "smelting", "tailoring", "crafting"}
c = g.colonists[0]; cx, cy = c.current_tile()
for k, (dx, dy) in (("bed", (3, 3)), ("table", (5, 3)), ("painting", (7, 3)), ("lantern", (9, 3))):
    bp = g.buildings.add_blueprint(k, "iron" if k == "lantern" else "wood", cx + dx, cy + dy); g.buildings.complete_blueprint(bp)
g.items.add("food", 100, cx, cy + 1)
tick(g, 40)
want = {"day2", "day7", "quest1", "quest10", "kill1", "kill10", "trader1", "trade1", "trade10", "res1", "res5", "bed1", "table1", "art", "food100"}
check("A3 一批条件同时满足都解锁", want <= set(ac.unlocked), sorted(want - set(ac.unlocked)))
check("A3 没满足的不解锁", not ({"day30", "resall", "kill50", "mine100", "winter"} & set(ac.unlocked)), sorted({"day30", "resall", "kill50", "mine100", "winter"} & set(ac.unlocked)))
g.weather.kind = "storm"; g.weather._seg = 10 ** 9; tick(g, 31)
check("A3 暴雨成就", "storm" in ac.unlocked)
g.minefield.configure(g, True, 300); tick(g, 31)
check("A3 扫雷成就进度来自翻开格数", ac.progress(g, "mine100")[0] == min(100, len(g.minefield.revealed)))
for t in sorted(g.minefield.mines)[:10]: g.minefield.flags.add(t)
tick(g, 31)
check("A3 在雷上插旗成就", "flag10" in ac.unlocked)
check("A3 进度函数：未开扫雷时为 0", mk().achievements.progress(mk(), "mine100")[0] == 0)

# A4 持久化
g = mk(); g.achievements.unlocked["day2"] = "2026-01-01 00:00"; g.achievements._save()
a2 = A.Achievements()
check("A4 重新读取保留解锁", "day2" in a2.unlocked and a2.unlocked["day2"] == "2026-01-01 00:00")
open(a2.path, "w").write("{坏掉的json")
check("A4 坏文件不崩", A.Achievements().unlocked == {})
open(a2.path, "w").write('{"unlocked": {"不存在的id": "x", "day7": "t"}}')
check("A4 未知 id 被忽略", A.Achievements().unlocked == {"day7": "t"})
a2.reset(); check("A4 reset 清空并写盘", A.Achievements().unlocked == {})

# A5 面板
g = mk(); surf = pygame.Surface((W, H)); g.draw(surf, 0.016)
key(g, pygame.K_j); check("A5 J 打开面板", g.mode == "achievements")
ok = True
try:
    g.draw(surf, 0.016)
    check("A5 有 6 个分页标签", len(g.achievement_menu.tab_rects) == 6)
    r, i = g.achievement_menu.tab_rects[3]
    click(g, r.center); g.draw(surf, 0.016)
    check("A5 点标签切页", g.achievement_menu.tab == 3)
    g.achievements.unlocked["kill1"] = "2026-01-01 00:00"; g.draw(surf, 0.016)
except Exception as e:      # noqa: BLE001
    import traceback; traceback.print_exc(); ok = False
check("A5 面板绘制不崩", ok)
check("A5 面板区域算界面", g.is_mouse_in_ui(g.achievement_menu.panel_rect.center) if hasattr(g, "is_mouse_in_ui") else True)
key(g, pygame.K_j); check("A5 再按 J 关闭", g.mode is None)

# A6 哈希
def scen(draw):
    g = mk(7)
    for i in range(600):
        g.sim_step()
        if draw and i % 120 == 0: g.draw(surf, 0.016)
    return world_hash(g)
check("A6 成就不影响哈希", scen(True) == scen(False))

# A7 工具栏
g = mk(); g.minefield.configure(g, True, 100); g.mode = "build"
for sw in (1280, 1024, 800):
    g.toolbar.buttons.clear(); g.toolbar.draw(surf, sw, 720, "build")
    rs = [r for r, k in g.toolbar.buttons if k != "close"]; close = [r for r, k in g.toolbar.buttons if k == "close"][0]
    ok_o = all(not rs[i].colliderect(rs[i + 1]) for i in range(len(rs) - 1)) and all(not r.colliderect(close) for r in rs) and max(r.right for r in rs) <= sw
    check(f"A7 屏宽 {sw} 时 {len(rs)} 个按钮不重叠且在屏内", ok_o, [tuple(r) for r in rs][-2:])
print("FAILS:", FAILS)
