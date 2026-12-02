# systems/health.py
"""疾病与医疗（v0.24.0）。

此前的医疗是半成品：有"医生给伤员用草药"的动作，但没有任何代码会派小人去当医生。现在：
  * 疾病：流感（随机发病，冷天 / 下雨雪更容易）和伤口感染（流血的重伤员可能感染）。
    病人 sick（0~1 严重度）：移动和工作变慢、心情下降、精力消耗更快；睡觉时康复得快，不管也会慢慢好；
    严重（>0.5）的小人会自己去床上休息。
  * 治疗：空闲的小人会自动给"流血的伤员"和"病人"用 1 份草药（医疗床上的优先），立刻止血 / 治愈。
    没有草药就只能靠休息——研究「草药学」、种草药或从商队买。
全部用 g.rng（联机两端一致）和 tick 计数，没有墙上时钟。
"""
ILLNESS_NAMES = {"flu": "流感", "infection": "伤口感染"}
CHECK_EVERY = 600                 # tick：每 10 秒掷一次骰子
FLU_CHANCE = 0.004                # 每个健康小人每次检查的发病率（约每游戏日 4.7%）
BAD_WEATHER = {"rain": 1.5, "storm": 2.0, "snow": 2.5}
INFECT_CHANCE = 0.12              # 重伤流血的小人每次检查感染的概率
SLEEP_RECOVER = {"flu": 0.006, "infection": 0.004}     # 每秒（睡觉时）
IDLE_RECOVER = {"flu": 0.0008, "infection": 0.0004}    # 每秒（醒着）
SLOW = 0.4                        # 严重度 1.0 时移动/工作速度降低 40%


def recover_rate(illness, sleeping):
    return (SLEEP_RECOVER if sleeping else IDLE_RECOVER).get(illness, 0.0005)


class HealthSystem:
    def __init__(self):
        self.treated = 0          # 累计治疗次数（成就用，进哈希）
        self.cases = 0            # 累计发病次数

    def snapshot(self):
        return (self.treated, self.cases)

    def update(self, g):
        tick = g.game_time.tick
        if tick == 0 or tick % CHECK_EVERY != 0:
            return
        mult = BAD_WEATHER.get(g.weather.kind, 1.0)
        for c in g.colonists:                                  # 顺序固定；每个活着的小人都掷骰子（保证 rng 消耗一致）
            if c.hp <= 0:
                continue
            if c.sick > 0:
                continue
            if c.bleeding > 1.0 and c.hp < c.max_hp * 0.6:
                if g.rng.random() < INFECT_CHANCE:
                    self.infect(g, c, "infection", 0.7)
                    continue
            if g.rng.random() < FLU_CHANCE * mult:
                self.infect(g, c, "flu", 0.55)

    def infect(self, g, c, illness, severity):
        c.sick, c.illness = severity, illness
        self.cases += 1
        g.log.add(f"{c.name} 得了{ILLNESS_NAMES[illness]}（需要休息，或用草药治疗）", (230, 160, 120))
