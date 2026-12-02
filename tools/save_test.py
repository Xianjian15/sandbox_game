# tools/save_test.py
"""v0.23.0 存档（种子 + 指令序列，读档时快进还原）：
  V1 存档文件往返  V2 读档后世界哈希与存档时一致（含暂停期间下的指令）  V3 版本不符 / 文件损坏的处理
  V4 联机不能存档  V5 游戏菜单存档页：存档 / 读档 / 返回  V6 F5 快速存档与自动存档
  V7 读档后继续存档不丢历史  V8 主菜单读取存档页
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ["RW_DATA_DIR"] = tempfile.mkdtemp()
try:
    import pygame
    pygame.init(); pygame.display.set_mode((64, 64))
except ImportError:
    from tools import fake_pygame
    pygame = fake_pygame.install()
from world.game_world import GameWorld
from core import commands as cmdlib, savegame
from core.state_hash import world_hash
from core.version import GAME_VERSION
FAILS = []
def check(n, ok, info=""):
    print(("  ✓ " if ok else "  ✗ ") + n + (f"  {info}" if info and not ok else ""))
    if not ok: FAILS.append(n)
f = pygame.font.Font(None, 16)
def mk(seed=9, **kw):
    g = GameWorld(f, f, f, f, 1280, 720, seed=seed, **kw); g.set_screen_size(1280, 720); return g
def run_ticks(g, n):
    for _ in range(n): g.sim_step()
def play_scenario():
    g = mk(); g.animals.clear()
    g.research_mgr.completed.add("agriculture")
    c = g.colonists[0]; cx, cy = c.current_tile()
    g.issue(cmdlib.make("stockpile_add", x1=cx + 2, y1=cy + 2, x2=cx + 4, y2=cy + 3))
    g.issue(cmdlib.make("farm_add", x1=cx + 6, y1=cy + 2, x2=cx + 8, y2=cy + 3, plant="berry"))
    g.issue(cmdlib.make("zone_set", kind="harvest", on=1, x1=cx - 6, y1=cy - 6, x2=cx - 2, y2=cy - 2))
    run_ticks(g, 900)
    g.issue(cmdlib.make("speed", v=0))               # 暂停期间下的指令（回合数不前进）
    g.issue(cmdlib.make("build_area", kind="floor", mat="wood", rot=0, x1=cx, y1=cy + 5, x2=cx + 1, y2=cy + 5))
    g.issue(cmdlib.make("speed", v=2))
    run_ticks(g, 1500)
    g.issue(cmdlib.make("move", ids=[c.id], tx=cx + 1, ty=cy + 1, q=0))
    run_ticks(g, 600)
    return g

g = play_scenario()
h_live = world_hash(g)
check("V1 能存档", savegame.write("1", savegame.snapshot(g)) and os.path.exists(savegame.slot_path("1")))
d = savegame.read("1")
check("V1 读回的内容一致", d and d["turn"] == g.turn and d["seed"] == 9 and len(d["cmds"]) == len(g.cmd_log), d and (d["turn"], g.turn))
slots = {s: inf for s, _, inf in savegame.list_slots()}
check("V1 槽位列表：槽1有、其余空", slots["1"] and slots["1"]["ok"] and slots["2"] is None and slots["auto"] is None, slots)

g2 = mk(d["seed"], map_seed=d["map_seed"]); g2.animals.clear()
g2.research_mgr.completed.add("agriculture")      # 科技解锁来自研究；此处与原局一致（测试里是手工加的，真实游戏走研究指令）
rp = savegame.Replayer(g2, d)
n = 0
while not rp.step(0.01): n += 1
check("V2 快进完成且无错误", rp.done and rp.error is None, rp.error)
check("V2 回合数一致", g2.turn == g.turn, (g2.turn, g.turn))
check("V2 世界哈希与存档时一致", world_hash(g2) == h_live)
check("V2 进度条走到 100%", abs(rp.progress - 1.0) < 1e-9)
check("V2 重新录制了指令（可继续存档）", len(g2.cmd_log) == len(d["cmds"]))
run_ticks(g, 600); run_ticks(g2, 600)
check("V2 读档后继续玩，两边仍然一致", world_hash(g) == world_hash(g2))

# V3
import json
data = json.load(open(savegame.slot_path("1"), encoding="utf-8")); data["version"] = "0.0.1"
json.dump(data, open(savegame.slot_path("2"), "w", encoding="utf-8"))
sl = {s: inf for s, _, inf in savegame.list_slots()}
check("V3 版本不符：能列出但标记不可读", sl["2"] and not sl["2"]["ok"] and "版本不符" in sl["2"]["text"], sl["2"])
open(savegame.slot_path("3"), "w").write("{坏的json")
check("V3 损坏文件：读取返回 None 不崩", savegame.read("3") is None and dict((s, i) for s, _, i in savegame.list_slots())["3"] is None)
check("V3 缺字段也算损坏", (json.dump({"fmt": 1}, open(savegame.slot_path("3"), "w")), savegame.read("3"))[1] is None)
bad = dict(d); bad["cmds"] = [[0, {"t": "nope"}]]
rp = savegame.Replayer(mk(), bad); rp.step(1.0)
check("V3 指令不合法：快进报错但不抛异常", rp.done and rp.error is not None)
savegame.delete("2"); savegame.delete("3")

# V4
gm = mk(num_players=2)
check("V4 联机不能存档", not gm.can_save() and gm.save_game("2") is False and not os.path.exists(savegame.slot_path("2")))

# V5 菜单
g = play_scenario(); g.menu.open()
g._menu_action("saves")
check("V5 打开存档页", g.menu.page == "saves" and len(g.menu.save_panel.slots) == 4)
surf = pygame.Surface((1280, 720)); g.draw(surf, 0.016)
rects = dict(g.menu.save_panel.rects)
check("V5 存档页有 存档/读档/返回 按钮", "save:2" in rects and "load:1" in rects and "back" in rects and "save:auto" not in rects, sorted(rects))
def click(pos):
    for t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        g.handle_event(pygame.event.Event(t, pos=pos, button=1), 1280, 720)
click(rects["save:2"].center)
check("V5 点「存档」写入槽 2 并留在存档页", os.path.exists(savegame.slot_path("2")) and g.menu.page == "saves" and g.save_slot == "2")
g.draw(surf, 0.016)
check("V5 存档后槽 2 显示为可读", dict((s, i) for s, _, i in g.menu.save_panel.slots)["2"]["ok"])
click(g.menu.save_panel.rects["load:2"].center)
check("V5 点「读档」→ 请求 main 读槽 2 并关闭菜单", g.app_request == "load:2" and not g.menu.active, (g.app_request, g.menu.active))
g.app_request = None; g.menu.open(); g._menu_action("saves"); g.draw(surf, 0.016)
click(g.menu.save_panel.rects["back"].center)
check("V5 返回回到主菜单页", g.menu.page == "main")

# V6
g = mk(); g.animals.clear()
g.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_F5, mod=0, unicode=""), 1280, 720)
check("V6 F5 快速存档到当前槽", os.path.exists(savegame.slot_path("1")) and "已存档" in g.toast_text, g.toast_text)
savegame.delete("auto")
g.game_speed = 1.0; g.turn = 10799; g.autosave_turn = 0
g.tick_ui(0.016)
check("V6 不到 3 分钟不自动存", not os.path.exists(savegame.slot_path("auto")))
g.turn = 10800; g.tick_ui(0.016)
check("V6 满 3 分钟自动存档（静默）", os.path.exists(savegame.slot_path("auto")))
g.autosave_turn = 0; g.game_speed = 0.0; savegame.delete("auto"); g.tick_ui(0.016)
check("V6 暂停时不自动存", not os.path.exists(savegame.slot_path("auto")))

# V7
g = mk(d["seed"], map_seed=d["map_seed"]); g.animals.clear(); g.research_mgr.completed.add("agriculture")
rp = savegame.Replayer(g, d)
while not rp.step(0.05): pass
run_ticks(g, 300)
g.save_game("3", quiet=True)
d3 = savegame.read("3")
check("V7 读档后再存档：历史指令都在", d3 and len(d3["cmds"]) == len(d["cmds"]) and d3["turn"] == d["turn"] + 300)

# V8 主菜单
from ui.menu import MenuModel
m = MenuModel({"profile": __import__("core.profile", fromlist=["Profile"]).Profile()})
btn = [w for w in m.layout(1280, 720) if w.kind == "button"]
check("V8 主菜单有「读取存档」", any(w.text == "读取存档" for w in btn))
check("V8 主菜单按钮不超出 600 高的窗口", all(w.y + w.h <= 600 for w in m.layout(1280, 600) if w.kind == "button"), [ (w.text,w.y+w.h) for w in m.layout(1280,600) if w.kind=="button"])
m.do("load_screen")
rows = [w for w in m.layout(1280, 720) if w.kind == "row"]
check("V8 读取页 4 个槽位，只有可读的可点", len(rows) == 4 and any(r.enabled for r in rows) and not rows[0].enabled == (rows[0].right == "（空）") , [(r.text, r.enabled) for r in rows])
ok_row = next(r for r in rows if r.enabled)
m.do(ok_row.action, ok_row.data)
check("V8 点存档 → 结果带 load 槽名", m.result and m.result.get("mode") == "single" and m.result.get("load") == ok_row.data, m.result)
m2 = MenuModel({"profile": m.profile}); m2.do("load_screen"); m2.key("escape")
check("V8 Esc 回主菜单", m2.screen == "main")
print("FAILS:", FAILS)
