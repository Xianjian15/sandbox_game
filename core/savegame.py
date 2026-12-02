# core/savegame.py
"""存档（v0.23.0）。

游戏是确定性模拟：同一个种子 + 同样的玩家指令序列，必然得到完全相同的世界。
所以存档只记录 种子 + 每条指令（带执行时的回合数），读档时重新"快进"一遍，不需要序列化整个世界。
  * 优点：存档很小（几十 KB）、不会漏存任何状态；
  * 代价：读档要把游戏时间重新模拟一遍（有进度条，约每秒 5000~10000 回合，视电脑而定）；
  * 版本限制：模拟规则变了（GAME_VERSION 不同）旧存档就无法再还原，会提示「版本不符」。
只支持单人游戏。文件：用户数据目录/saves/slot_<名>.json，写入用临时文件 + 替换，避免写一半断电损坏。
"""
import json
import os
import time

from core.app_paths import user_data_dir
from core.version import GAME_VERSION
from core.commands import COMMAND_TYPES

SLOTS = ("auto", "1", "2", "3")
SLOT_NAMES = {"auto": "自动存档", "1": "存档 1", "2": "存档 2", "3": "存档 3"}
FORMAT = 1
AUTOSAVE_TURNS = 3 * 60 * 60        # 约每 3 分钟（1 倍速）自动存一次


def save_dir():
    d = os.path.join(user_data_dir(), "saves")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        pass
    return d


def slot_path(slot):
    return os.path.join(save_dir(), f"slot_{slot}.json")


def snapshot(game):
    """把当前局面变成可存盘的字典（需要 game.cmd_log 从开局起一直在录制）。"""
    log = game.cmd_log or []
    day = game.game_time.day
    cam = getattr(game, "camera", None)
    return {
        "fmt": FORMAT,
        "version": GAME_VERSION,
        "seed": game.seed,
        "map_seed": game.map_seed,
        "turn": game.turn,
        "cmds": [[t, c] for t, c in log],
        "gender": getattr(game.colonists[0], "gender", "male") if game.colonists else "male",
        "cam": [float(getattr(cam, "x", 0.0)), float(getattr(cam, "y", 0.0))] if cam is not None else None,
        "saved_at": time.strftime("%Y-%m-%d %H:%M"),
        "info": {"day": day, "colonists": sum(1 for c in game.colonists if c.hp > 0)},
    }


def write(slot, data):
    """写存档。成功返回 True。"""
    path = slot_path(slot)
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, path)
        return True
    except (OSError, TypeError, ValueError):
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def read(slot):
    """读存档；文件不存在或损坏返回 None。"""
    try:
        with open(slot_path(slot), "r", encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict) or d.get("fmt") != FORMAT or not isinstance(d.get("cmds"), list) \
                or not isinstance(d.get("turn"), int) or not isinstance(d.get("seed"), int):
            return None
        return d
    except (OSError, ValueError):
        return None


def list_slots():
    """[(slot, 名称, 信息字典或 None)]。信息：text 显示文字，ok 是否能读（版本一致）。"""
    out = []
    for s in SLOTS:
        d = read(s)
        if d is None:
            out.append((s, SLOT_NAMES[s], None))
            continue
        ok = d.get("version") == GAME_VERSION
        inf = d.get("info") or {}
        text = f"第 {inf.get('day', '?')} 天 · 小人 {inf.get('colonists', '?')} · {d.get('saved_at', '')}"
        if not ok:
            text += f" · 版本不符 v{d.get('version')}"
        out.append((s, SLOT_NAMES[s], {"text": text, "ok": ok, "turn": d["turn"]}))
    return out


def delete(slot):
    try:
        os.remove(slot_path(slot))
    except OSError:
        pass


class Replayer:
    """把存档快进还原成世界。每帧调用 step(预算秒数)，done 为 True 即还原完成。"""

    def __init__(self, game, data):
        self.g = game
        self.target = int(data["turn"])
        self.cmds = [(int(t), c) for t, c in data["cmds"]]
        self.i = 0
        game.cmd_log = []                       # 重新录制，之后继续存档时历史不丢
        game.cmd_seq = max([c.get("s", 0) for _, c in self.cmds] + [0])
        self.done = False
        self.error = None

    @property
    def progress(self):
        return 1.0 if self.done else min(1.0, self.g.turn / max(1, self.target))

    def _run_due(self):
        g = self.g
        while self.i < len(self.cmds) and self.cmds[self.i][0] <= g.turn:
            c = self.cmds[self.i][1]
            if not isinstance(c, dict) or c.get("t") not in COMMAND_TYPES:
                raise ValueError(f"存档里有未知指令：{c!r}")
            g._execute(c)
            self.i += 1

    def step(self, budget=0.03):
        g = self.g
        end = time.perf_counter() + budget
        try:
            while not self.done:
                self._run_due()
                if g.turn >= self.target:
                    self.done = True
                    break
                g.sim_step()
                if g.turn % 64 == 0 and time.perf_counter() >= end:
                    break
        except Exception as ex:                 # noqa: BLE001  # 存档与当前版本不兼容等
            self.error = repr(ex)
            self.done = True
        return self.done
