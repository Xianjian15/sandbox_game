# systems/weather.py
"""季节与天气。完全由「整数 tick + 种子」推算，不占用随机数流，也不需要存档状态。
  · 一年 4 季，每季 SEASON_DAYS 天：春 夏 秋 冬
  · 天气每半天（一个时段）抽一次：晴 / 雨 / 暴雨 / 雪（雪只在冬天，暴雨只在春夏秋）
  · 影响：作物生长速度（春 ×1.2、夏 ×1.0、秋 ×0.9、冬 ×0.35；雨 ×1.4、暴雨 ×1.2、雪 ×0.5 再相乘）
"""
import random

SEASON_DAYS = 6
SEASONS = ("春", "夏", "秋", "冬")
SEASON_GROWTH = {"春": 1.2, "夏": 1.0, "秋": 0.9, "冬": 0.35}
WEATHER_NAMES = {"clear": "晴", "rain": "雨", "storm": "暴雨", "snow": "雪"}
WEATHER_GROWTH = {"clear": 1.0, "rain": 1.4, "storm": 1.2, "snow": 0.5}
# 每季各天气的权重
_WEIGHTS = {
    "春": (("clear", 5), ("rain", 4), ("storm", 1)),
    "夏": (("clear", 6), ("rain", 2), ("storm", 2)),
    "秋": (("clear", 5), ("rain", 4), ("storm", 1)),
    "冬": (("clear", 6), ("snow", 4)),
}


def season_of(day):
    return SEASONS[((day - 1) // SEASON_DAYS) % 4]


def segment_of(g):
    """半天为一个时段：返回整数时段号。"""
    half = g.game_time.day_length_sec / 2
    return int(g.game_time.elapsed // half)


def weather_at(seed, season, segment):
    r = random.Random(seed * 1000003 + segment * 7919 + 17)
    kinds = _WEIGHTS[season]
    x = r.uniform(0, sum(w for _, w in kinds))
    for k, w in kinds:
        x -= w
        if x <= 0:
            return k
    return kinds[0][0]


class Weather:
    def __init__(self, seed):
        self.seed = seed
        self.season = "春"
        self.kind = "clear"
        self._seg = -1
        self.announce = None       # 刚变天时由 game_world 取走并提示

    def update(self, g):
        seg = segment_of(g)
        if seg == self._seg:
            return
        self._seg = seg
        self.season = season_of(g.game_time.day)
        new = weather_at(self.seed, self.season, seg)
        if new != self.kind:
            self.kind = new
            self.announce = new

    def growth_mult(self):
        return SEASON_GROWTH[self.season] * WEATHER_GROWTH[self.kind]

    def label(self):
        return f"{self.season}·{WEATHER_NAMES[self.kind]}"

    def snapshot(self):
        return (self.season, self.kind, self._seg)
