# world/farm.py
"""农业（v0.22.0 重做）。

玩家点「农业」后在底部农业栏选一种作物，再在地图上拖出一块区域，就建成这种作物的农田：
  * 只有空地（草地 / 泥地、没有建筑、没被别的农田占用）的格子才会成为农田；
  * 空闲的小人会自动播种、等作物长熟后自动收割、收完再补种（见 systems/zones.py 的 _try_farm）；
  * 生长速度受季节和天气影响（见 systems/weather.py）。
作物数据都在 CROPS 里，加新作物只需要在这里加一项（再配上贴图 plant_<id>_0/1/2/ripe）。
"""
import pygame
from core import textures
from settings import TILE_SIZE

# id -> 名称 / 需要的研究 / 生长所需秒数（正常天气）/ 收获物品和数量 / 简介 / 备用颜色
CROPS = {
    "berry": {"name": "浆果", "need": "agriculture", "grow": 50.0, "item": "food", "amount": 3,
              "desc": "长得快，产量低", "color": (200, 60, 70)},
    "wheat": {"name": "小麦", "need": "agriculture", "grow": 100.0, "item": "food", "amount": 8,
              "desc": "长得慢，产量高", "color": (225, 190, 80)},
    "tree": {"name": "树木", "need": "agriculture", "grow": 200.0, "item": "wood", "amount": 6,
             "desc": "最慢，收获木材", "color": (50, 120, 50)},
    "medicine": {"name": "草药", "need": "herbal_medicine", "grow": 80.0, "item": "medicine", "amount": 2,
                 "desc": "收获草药，治病、造医疗床", "color": (100, 200, 150)},
}
SOW_WORK = 20.0              # 播种 / 收割所需工作量（与小人的 work_speed 相乘计时）
HARVEST_WORK = 20.0


def crop_of(plant_type):
    return CROPS.get(plant_type)


class FarmZone:
    def __init__(self, rect_tiles, plant_type, valid=None):
        x1, y1, x2, y2 = rect_tiles
        self.x1, self.y1 = min(x1, x2), min(y1, y2)
        self.x2, self.y2 = max(x1, x2), max(y1, y2)
        self.plant_type = plant_type  # CROPS 里的作物 id
        # 记录每一格的生长度 (0.0 ~ 1.0)，以及是否已播种、被谁预约了
        self.plots = {}
        for ty in range(self.y1, self.y2 + 1):
            for tx in range(self.x1, self.x2 + 1):
                if valid is None or valid(tx, ty):
                    self.plots[(tx, ty)] = {"planted": False, "growth": 0.0, "reserved_by": None}

    def contains(self, tx, ty):
        return (tx, ty) in self.plots

    def tiles(self):
        return list(self.plots.keys())

    def update(self, dt):
        crop = CROPS.get(self.plant_type)
        speed = 1.0 / crop["grow"] if crop else 0.02
        for pos, data in self.plots.items():
            if data["planted"] and data["growth"] < 1.0:
                data["growth"] = min(1.0, data["growth"] + speed * dt)

    _OVERLAY = None

    def draw(self, surface, camera):
        vx1, vy1, vx2, vy2 = camera.view_tiles()      # 只画屏幕内的格子；底色贴图只建一次
        for tx, ty in self.tiles():
            if tx < vx1 or tx > vx2 or ty < vy1 or ty > vy2:
                continue
            sx, sy = camera.world_to_screen(tx * TILE_SIZE, ty * TILE_SIZE)
            rect = pygame.Rect(sx, sy, TILE_SIZE, TILE_SIZE)

            # 画底色
            if FarmZone._OVERLAY is None:
                FarmZone._OVERLAY = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
                FarmZone._OVERLAY.fill((80, 60, 30, 40))
            surface.blit(FarmZone._OVERLAY, (sx, sy))
            pygame.draw.rect(surface, (139, 90, 43), rect, 1)

            data = self.plots[(tx, ty)]
            if data["planted"]:
                growth = data["growth"]
                ptex = textures.get(f"plant_{self.plant_type}_ripe" if growth >= 1.0
                                    else f"plant_{self.plant_type}_{min(2, int(growth * 3))}")
                if ptex is not None:
                    surface.blit(ptex, (sx, sy))
                elif self.plant_type in ("berry", "wheat", "medicine"):
                    col = CROPS.get(self.plant_type, {}).get("color", (80, 180, 80))
                    if growth < 1.0:
                        pygame.draw.circle(surface, (80, 180, 80), (int(sx + TILE_SIZE / 2), int(sy + TILE_SIZE / 2)),
                                           int(TILE_SIZE / 4 * growth + 2))
                    else:
                        pygame.draw.circle(surface, (40, 120, 40), (int(sx + TILE_SIZE / 2), int(sy + TILE_SIZE / 2)),
                                           TILE_SIZE // 3)
                        pygame.draw.circle(surface, col, (int(sx + TILE_SIZE / 2), int(sy + TILE_SIZE / 2)),
                                           4)  # 成熟的标记点
                else:  # tree
                    if growth < 1.0:
                        pygame.draw.line(surface, (100, 70, 30), (sx + TILE_SIZE / 2, sy + TILE_SIZE),
                                         (sx + TILE_SIZE / 2, sy + TILE_SIZE - int(TILE_SIZE * growth)), 2)
                    else:
                        pygame.draw.circle(surface, (40, 100, 40), (int(sx + TILE_SIZE / 2), int(sy + TILE_SIZE / 2)),
                                           TILE_SIZE // 2 - 2)


class FarmManager:
    def __init__(self):
        self.farms = []
        self.harvested = 0                  # 累计收获次数（成就用，进哈希）

    def add(self, rect_tiles, plant_type):
        """直接按矩形建农田（不检查地形，测试 / 兼容用）。玩家操作走 add_area。"""
        farm = FarmZone(rect_tiles, plant_type)
        self.farms.append(farm)
        return farm

    def occupied(self, tx, ty):
        return any((tx, ty) in f.plots for f in self.farms)

    def add_area(self, g, rect_tiles, plant_type):
        """在矩形内建农田：只有空地（草/泥、没建筑、没被别的农田占用）才成为农田格。返回农田，没有可用格子返回 None。"""
        w = g.world

        def valid(tx, ty):
            if not (0 <= tx < w.cols and 0 <= ty < w.rows):
                return False
            if not w.is_terrain_walkable(tx, ty) or g.buildings.get_building_at(tx, ty) \
                    or g.buildings.get_blueprints_at(tx, ty):
                return False
            return not self.occupied(tx, ty)

        farm = FarmZone(rect_tiles, plant_type, valid)
        if not farm.plots:
            return None
        self.farms.append(farm)
        return farm

    def find_farm_for(self, tx, ty):
        for f in self.farms:
            if f.contains(tx, ty):
                return f
        return None

    growth_mult = 1.0           # 季节/天气倍率，由 GameWorld 每 tick 设置

    def update(self, dt):
        for f in self.farms:
            f.update(dt * self.growth_mult)

    def draw(self, surface, camera):
        for f in self.farms:
            f.draw(surface, camera)

    def remove_tiles(self, tx1, ty1, tx2, ty2):
        """擦掉矩形内的农田格（其余格子保留；整块农田被擦光就删掉）。"""
        keep = []
        for f in self.farms:
            for pos in [p for p in f.plots if tx1 <= p[0] <= tx2 and ty1 <= p[1] <= ty2]:
                del f.plots[pos]
            if f.plots:
                xs = [p[0] for p in f.plots]
                ys = [p[1] for p in f.plots]
                f.x1, f.x2, f.y1, f.y2 = min(xs), max(xs), min(ys), max(ys)
                keep.append(f)
        self.farms = keep

    def count_tiles(self):
        return sum(len(f.plots) for f in self.farms)
