# systems/minefield.py
"""扫雷模式：整张地图是一块雷区。
  · 地雷布局由「种子 + 雷数」确定（不占用随机数流），联机双方一致；只放在地形可走的格子上，
    开启时小人周围 SAFE_RADIUS 格内保证无雷。
  · 小人踩到的格子按扫雷规则翻开：没雷则显示数字（周围 8 格的雷数）；数字 0 显示空白，并连锁翻开
    相邻格子，直到遇到有数字的格子（雷所在格永远不会被连锁翻开）。
  · 被插旗的格子，踩上去不会翻开，连锁翻开也会跳过它。
  · 踩到雷的瞬间游戏结束（世界冻结）。雷只在格子被翻开时才触发；动物和敌人踩上去不触发。
  · 开关、雷数通过指令 mine_cfg 修改，修改会重新布雷并清空进度；插旗通过指令 mine_flag（点一下切换）。
"""
import random
from collections import deque

SAFE_RADIUS = 3
MIN_COUNT, MAX_COUNT, STEP = 50, 4000, 50
DEFAULT_COUNT = 600
NEIGH = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


class Minefield:
    def __init__(self):
        self.enabled = False
        self.count = DEFAULT_COUNT
        self.mines = set()
        self.revealed = set()
        self.flags = set()
        self.over = False
        self.hit = None                 # 踩中的那颗雷
        self._num_cache = {}

    # ---------- 配置 ----------
    @staticmethod
    def clamp_count(n):
        n = int(n)
        return max(MIN_COUNT, min(MAX_COUNT, n))

    def configure(self, g, on, count):
        self.count = self.clamp_count(count)
        was_on = self.enabled
        self.enabled = bool(on)
        self.mines, self.revealed, self.flags = set(), set(), set()
        self.over, self.hit = False, None
        self._num_cache = {}
        if self.enabled:
            self._generate(g)
            self.update(g)              # 小人脚下的格子立刻翻开（周围保证安全，会连锁出一片空地）
            self._say(g, f"扫雷模式开启：{len(self.mines)} 颗地雷。小人踩到的格子会翻开，踩到雷就游戏结束！", (255, 220, 120))
        elif was_on:
            self._say(g, "扫雷模式已关闭。", (200, 200, 160))

    def _generate(self, g):
        w = g.world
        safe = set()
        for c in g.colonists:
            if c.hp <= 0:
                continue
            cx, cy = c.current_tile()
            for dx in range(-SAFE_RADIUS, SAFE_RADIUS + 1):
                for dy in range(-SAFE_RADIUS, SAFE_RADIUS + 1):
                    safe.add((cx + dx, cy + dy))
        cand = [(x, y) for x in range(w.cols) for y in range(w.rows)
                if w.is_terrain_walkable(x, y) and (x, y) not in safe]
        rng = random.Random(g.seed * 1000003 + self.count * 7919 + len(cand))
        n = min(self.count, len(cand))
        self.mines = set(rng.sample(cand, n))

    def _say(self, g, msg, col):
        if not getattr(g, "_booting", False) and getattr(g, "log", None) is not None:
            g.log.add(msg, col)

    # ---------- 查询 ----------
    def number(self, x, y):
        k = (x, y)
        v = self._num_cache.get(k)
        if v is None:
            v = sum(1 for dx, dy in NEIGH if (x + dx, y + dy) in self.mines)
            self._num_cache[k] = v
        return v

    def covered(self, g, x, y):
        """这格是否还盖着（只有地形可走的格子才属于雷区）。"""
        return (self.enabled and (x, y) not in self.revealed
                and 0 <= x < g.world.cols and 0 <= y < g.world.rows and g.world.is_terrain_walkable(x, y))

    # ---------- 插旗 ----------
    def toggle_flag(self, g, x, y):
        if not self.enabled or self.over or (x, y) in self.revealed:
            return False
        if not (0 <= x < g.world.cols and 0 <= y < g.world.rows and g.world.is_terrain_walkable(x, y)):
            return False
        if (x, y) in self.flags:
            self.flags.discard((x, y))
        else:
            self.flags.add((x, y))
        return True

    # ---------- 翻开 ----------
    def update(self, g):
        """每个 tick：小人脚下还盖着的格子（没插旗）就翻开。"""
        if not self.enabled or self.over:
            return
        for c in g.colonists:
            if c.hp <= 0 or self.over:
                continue
            t = c.current_tile()
            if t in self.revealed or t in self.flags:
                continue
            if not g.world.is_terrain_walkable(*t):
                continue
            self._reveal(g, t)

    def _reveal(self, g, t):
        if t in self.mines:
            self.over, self.hit = True, t
            self._say(g, "踩到地雷了！游戏结束。", (255, 80, 80))
            if hasattr(g, "sfx"):
                try:
                    g.sfx("meteor")
                except Exception:                                  # noqa: BLE001
                    pass
            return
        self.revealed.add(t)
        if self.number(*t) != 0:
            return
        q = deque([t])
        w = g.world
        while q:
            x, y = q.popleft()
            for dx, dy in NEIGH:
                n = (x + dx, y + dy)
                if n in self.revealed or n in self.flags or n in self.mines:
                    continue
                if not (0 <= n[0] < w.cols and 0 <= n[1] < w.rows) or not w.is_terrain_walkable(*n):
                    continue
                self.revealed.add(n)
                if self.number(*n) == 0:
                    q.append(n)

    # ---------- 同步校验 ----------
    def snapshot(self):
        import hashlib
        h = hashlib.sha256(repr((sorted(self.mines), sorted(self.revealed), sorted(self.flags))).encode()).hexdigest()[:16]
        return (self.enabled, self.count, self.over, self.hit, len(self.mines), len(self.revealed), len(self.flags), h)

    # ---------- 绘制（只影响画面）----------
    _COLORS = {1: (60, 90, 255), 2: (40, 150, 60), 3: (230, 50, 50), 4: (30, 30, 150),
               5: (150, 40, 40), 6: (30, 150, 150), 7: (30, 30, 30), 8: (120, 120, 120)}

    def draw(self, surface, camera, font, g):
        if not self.enabled:
            return
        import pygame
        from settings import TILE_SIZE
        x1, y1, x2, y2 = camera.view_tiles()
        w = g.world
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w.cols - 1, x2), min(w.rows - 1, y2)
        if not hasattr(self, "_cover"):
            self._cover = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
            self._cover.fill((120, 128, 120, 150))
            pygame.draw.rect(self._cover, (190, 198, 190, 220), (0, 0, TILE_SIZE, TILE_SIZE), 2)
            pygame.draw.rect(self._cover, (70, 76, 70, 220), (0, 0, TILE_SIZE, TILE_SIZE), 1)
            self._numcache = {}
        for ty in range(y1, y2 + 1):
            for tx in range(x1, x2 + 1):
                if not w.is_terrain_walkable(tx, ty):
                    continue
                sx, sy = camera.world_to_screen(tx * TILE_SIZE, ty * TILE_SIZE)
                t = (tx, ty)
                if t in self.revealed:
                    n = self.number(tx, ty)
                    if n:
                        img = self._numcache.get(n)
                        if img is None:
                            img = font.render(str(n), True, self._COLORS.get(n, (0, 0, 0)))
                            self._numcache[n] = img
                        surface.blit(img, (sx + TILE_SIZE // 2 - img.get_width() // 2,
                                           sy + TILE_SIZE // 2 - img.get_height() // 2))
                    continue
                if self.over and t in self.mines:
                    col = (255, 60, 60) if t == self.hit else (50, 50, 55)
                    pygame.draw.circle(surface, col, (int(sx + TILE_SIZE / 2), int(sy + TILE_SIZE / 2)), TILE_SIZE // 3)
                    pygame.draw.circle(surface, (230, 230, 230), (int(sx + TILE_SIZE / 2 - 3), int(sy + TILE_SIZE / 2 - 3)), 3)
                    continue
                surface.blit(self._cover, (sx, sy))
                if t in self.flags:
                    px, py = sx + TILE_SIZE // 2 - 2, sy + 6
                    pygame.draw.line(surface, (40, 40, 40), (px, py), (px, py + TILE_SIZE - 12), 2)
                    pygame.draw.polygon(surface, (230, 40, 40), [(px, py), (px + 11, py + 5), (px, py + 10)])
