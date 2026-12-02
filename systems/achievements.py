# systems/achievements.py
"""成就系统（v0.21.0）。
成就只读取模拟状态来判定，解锁记录保存在本机（achievements.json，所有存档/所有局共用），
所以它既不参与状态哈希，也不影响联机同步；联机时各玩家各自解锁。
每个成就：(id, 分类, 名称, 描述, 条件函数 g -> 当前进度数值, 目标值)。进度 >= 目标 即解锁。"""
import json
import os
import time

from core import app_paths
from systems.research import TECHS
from systems.weather import SEASON_DAYS


def _count(g, kind):
    seen, n = set(), 0
    for b in g.buildings.buildings.values():
        if id(b) in seen:
            continue
        seen.add(id(b))
        if b.kind == kind:
            n += 1
    return n


def _buildings(g):
    return len({id(b) for b in g.buildings.buildings.values()})


def _total(g, kind):
    return g.get_totals().get(kind, 0)


def _flags_ok(g):
    mf = g.minefield
    return len(mf.flags & mf.mines) if mf.enabled else 0


def _mines_opened(g):
    mf = g.minefield
    return len(mf.revealed) if mf.enabled else 0


CATEGORIES = ("生存", "建设", "研究与任务", "狩猎与战斗", "贸易与天气", "扫雷")

# (id, 分类, 名称, 描述, 进度函数, 目标)
ACHIEVEMENTS = [
    ("day2", "生存", "活下来了", "存活到第 2 天", lambda g: g.game_time.day, 2),
    ("day7", "生存", "站稳脚跟", "存活到第 7 天", lambda g: g.game_time.day, 7),
    ("day30", "生存", "老殖民者", "存活到第 30 天", lambda g: g.game_time.day, 30),
    ("day100", "生存", "百日传奇", "存活到第 100 天", lambda g: g.game_time.day, 100),
    ("bed1", "建设", "有地方睡了", "建成 1 张床", lambda g: _count(g, "bed"), 1),
    ("build20", "建设", "小有规模", "累计拥有 20 个建筑", _buildings, 20),
    ("build100", "建设", "大兴土木", "累计拥有 100 个建筑", _buildings, 100),
    ("table1", "建设", "围桌而坐", "建成 1 张桌子", lambda g: _count(g, "table"), 1),
    ("art", "建设", "艺术之家", "建成 1 幅挂画和 1 盏灯笼",
     lambda g: min(1, _count(g, "painting")) + min(1, _count(g, "lantern")), 2),
    ("treat1", "生存", "妙手回春", "用草药治疗 1 次伤员或病人", lambda g: g.health.treated, 1),
    ("treat10", "生存", "杏林春暖", "累计治疗 10 次", lambda g: g.health.treated, 10),
    ("food100", "建设", "仓廪充实", "同时储存 100 份食物", lambda g: _total(g, "food"), 100),
    ("iron50", "建设", "钢铁之躯", "同时储存 50 个铁", lambda g: _total(g, "iron"), 50),
    ("res1", "研究与任务", "求知若渴", "完成 1 项研究", lambda g: len(g.research_mgr.completed), 1),
    ("res5", "研究与任务", "学者", "完成 5 项研究", lambda g: len(g.research_mgr.completed), 5),
    ("resall", "研究与任务", "全知全能", "完成全部研究", lambda g: len(g.research_mgr.completed), len(TECHS)),
    ("quest1", "研究与任务", "接了活", "完成 1 个任务", lambda g: g.quests.done, 1),
    ("quest10", "研究与任务", "劳模", "完成 10 个任务", lambda g: g.quests.done, 10),
    ("hunt1", "狩猎与战斗", "初次狩猎", "猎杀 1 只动物", lambda g: g.quests.animals_killed, 1),
    ("hunt30", "狩猎与战斗", "猎场常客", "累计猎杀 30 只动物", lambda g: g.quests.animals_killed, 30),
    ("kill1", "狩猎与战斗", "初战告捷", "击退 1 个入侵者", lambda g: g.quests.enemies_killed, 1),
    ("kill10", "狩猎与战斗", "守卫家园", "累计击退 10 个入侵者", lambda g: g.quests.enemies_killed, 10),
    ("kill50", "狩猎与战斗", "铜墙铁壁", "累计击退 50 个入侵者", lambda g: g.quests.enemies_killed, 50),
    ("trader1", "贸易与天气", "有客来访", "迎来第 1 支商队", lambda g: g.trade.visits, 1),
    ("trade1", "贸易与天气", "头一笔买卖", "完成 1 次交易", lambda g: g.trade.trades, 1),
    ("trade10", "贸易与天气", "精明商人", "累计完成 10 次交易", lambda g: g.trade.trades, 10),
    ("storm", "贸易与天气", "风雨同舟", "亲历一场暴雨", lambda g: 1 if g.weather.kind == "storm" else 0, 1),
    ("winter", "贸易与天气", "熬过寒冬", "度过一个完整的冬天（到第二年春天）",
     lambda g: g.game_time.day, 4 * SEASON_DAYS + 1),
    ("mine100", "扫雷", "扫雷新手", "扫雷模式下翻开 100 格", _mines_opened, 100),
    ("mine1000", "扫雷", "排雷专家", "扫雷模式下翻开 1000 格", _mines_opened, 1000),
    ("flag10", "扫雷", "旗手", "在雷上正确插旗 10 面", _flags_ok, 10),
]
BY_ID = {a[0]: a for a in ACHIEVEMENTS}


class Achievements:
    CHECK_EVERY = 30            # 每隔多少 tick 判定一次

    def __init__(self, path=None):
        self.path = path or app_paths.data_file("achievements.json")
        self.unlocked = {}                  # id -> 解锁时间字符串
        self.new_ids = []                   # 刚解锁、待提示的
        self._load()

    def _load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                d = json.load(f)
            u = d.get("unlocked", {})
            if isinstance(u, dict):
                self.unlocked = {k: str(v) for k, v in u.items() if k in BY_ID}
        except (OSError, ValueError):
            pass

    def _save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"unlocked": self.unlocked}, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def progress(self, g, aid):
        a = BY_ID[aid]
        try:
            cur = a[4](g)
        except Exception:                   # noqa: BLE001  判定函数出错不能影响游戏
            cur = 0
        return min(cur, a[5]), a[5]

    def update(self, g):
        got = False
        for a in ACHIEVEMENTS:
            if a[0] in self.unlocked:
                continue
            cur, tgt = self.progress(g, a[0])
            if cur >= tgt:
                self.unlocked[a[0]] = time.strftime("%Y-%m-%d %H:%M")
                self.new_ids.append(a[0])
                got = True
        if got:
            self._save()

    def pop_new(self):
        n, self.new_ids = self.new_ids, []
        return n

    def reset(self):
        self.unlocked = {}
        self.new_ids = []
        self._save()
