# systems/trade.py
"""流浪商队：每隔几天来一位商人，停留 STAY_DAYS 天；用物资换物资。
全部使用 g.rng（抽到访间隔/报价），状态进哈希；交易本身是指令（trade, idx）。"""
from world.items import ITEM_DEFS

STAY_DAYS = 1.5
# (付出物品, 数量, 换得物品, 数量)
OFFER_POOL = [
    ("leather", 6, "iron", 5),
    ("wool", 8, "iron", 6),
    ("feather", 10, "medicine", 4),
    ("meat", 12, "medicine", 3),
    ("wood", 30, "iron", 4),
    ("stone", 40, "iron", 5),
    ("iron", 12, "gun", 1),
    ("leather", 10, "meal_fine", 4),
    ("iron", 15, "longsword", 1),
    ("meal_simple", 6, "iron", 6),
    ("iron_ore", 20, "iron", 8),
    ("food", 20, "medicine", 3),
]
OFFERS_PER_VISIT = 4
STOCK_PER_OFFER = 3


def name(kind):
    return ITEM_DEFS.get(kind, {"name": kind})["name"]


class TradeManager:
    def __init__(self, day_len):
        self.day_len = day_len
        self.timer = day_len * 3.5          # 第一次到访
        self.leave_in = 0.0                 # >0 表示商人在场，剩余秒数
        self.offers = []                    # [[give, ga, get, ra, stock], ...]
        self.visits = 0
        self.trades = 0

    @property
    def present(self):
        return self.leave_in > 0

    def snapshot(self):
        return (round(self.timer, 3), round(self.leave_in, 3), tuple(tuple(o) for o in self.offers),
                self.visits, self.trades)

    def update(self, g, dt):
        if self.present:
            self.leave_in -= dt
            if self.leave_in <= 0:
                self.leave_in = 0.0
                self.offers = []
                self._say(g, "商队离开了，下次再来要过几天。")
            return
        self.timer -= dt
        if self.timer <= 0:
            self.timer = self.day_len * g.rng.uniform(4.0, 6.5)
            self.arrive(g)

    def arrive(self, g):
        picks = g.rng.sample(range(len(OFFER_POOL)), OFFERS_PER_VISIT)
        self.offers = [[*OFFER_POOL[i], STOCK_PER_OFFER] for i in sorted(picks)]
        self.leave_in = self.day_len * STAY_DAYS
        self.visits += 1
        self._say(g, "流浪商队到访！按 Y 打开贸易面板，用多余的物资换需要的东西。", (240, 210, 130))

    def _say(self, g, msg, col=(200, 200, 160)):
        if not getattr(g, "_booting", False):
            g.log.add(msg, col)

    # ---- 库存 ----
    @staticmethod
    def _holders(g, kind):
        """可用于支付的来源：地面物品堆 + 柜子。返回 [(类型, 对象)]。"""
        out = [("stack", s) for s in g.items.stacks.values() if s.kind == kind and s.amount > 0 and s.reserved_by is None]
        seen = set()
        for b in g.buildings.buildings.values():
            if id(b) in seen:
                continue
            seen.add(id(b))
            if b.kind in ("small_cabinet", "large_cabinet") and b.inventory.get(kind, 0) > 0:
                out.append(("cab", b))
        return out

    def have(self, g, kind):
        n = 0
        for t, o in self._holders(g, kind):
            n += o.amount if t == "stack" else o.inventory.get(kind, 0)
        return n

    def _pay(self, g, kind, amount):
        for t, o in self._holders(g, kind):
            if amount <= 0:
                break
            if t == "stack":
                take = min(amount, o.amount)
                o.amount -= take
                amount -= take
                if o.amount <= 0:
                    g.items.remove_stack(o.tx, o.ty, kind)
            else:
                take = min(amount, o.inventory.get(kind, 0))
                o.remove_item(kind, take)
                amount -= take
        return amount <= 0

    def trade(self, g, idx):
        if not self.present or not (0 <= idx < len(self.offers)):
            return False
        give, ga, get, ra, stock = self.offers[idx]
        if stock <= 0 or self.have(g, give) < ga:
            return False
        self._pay(g, give, ga)
        alive = [c for c in g.colonists if c.hp > 0]
        tx, ty = (alive[0].current_tile() if alive else (g.world.cols // 2, g.world.rows // 2))
        g.items.add(get, ra, tx, ty)
        self.offers[idx][4] -= 1
        self.trades += 1
        self._say(g, f"交易成功：{name(give)}×{ga} → {name(get)}×{ra}", (150, 220, 150))
        return True
