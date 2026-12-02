# ui/minimap.py
"""小地图（N 键 / 触屏「地图」按钮 开关）：右上角、资源列表下面。
  · 底图：地形 + 建筑（每隔约 2 秒重画一次缓存）
  · 动态点：小人（各玩家颜色）、敌人（红色，闪烁，带光圈）、动物（黄色小点）
  · 白框是当前视野；左键点击/拖动小地图可以把视角移过去
只读取模拟状态、只影响画面，不进哈希。"""
import pygame
from settings import TILE_SIZE
from world.world import T_GRASS, T_DIRT, T_ROCK, T_WATER, T_TREE, T_BERRY, T_IRON_ROCK, T_METEOR

TERRAIN_COL = {T_GRASS: (70, 120, 60), T_DIRT: (120, 95, 65), T_ROCK: (130, 130, 135), T_WATER: (50, 100, 180),
               T_TREE: (35, 80, 40), T_BERRY: (150, 70, 110), T_IRON_ROCK: (150, 160, 175), T_METEOR: (130, 80, 170)}
BUILDING_COL = (235, 200, 120)
MAP_PX_W = 200                       # 小地图宽度（逻辑像素）
REBUILD_TICKS = 120


class Minimap:
    def __init__(self, font):
        self.font = font
        self.visible = True
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.dragging = False
        self._cache = None
        self._cache_tick = -10 ** 9
        self._cache_key = None

    # ---------- 布局 ----------
    def layout(self, g, screen_w, y_top):
        cols, rows = g.world.cols, g.world.rows
        w = MAP_PX_W
        h = max(40, int(w * rows / cols))
        self.rect = pygame.Rect(screen_w - w - 10, y_top + 20, w, h)       # 上面留一行标题
        return self.rect

    # ---------- 底图缓存 ----------
    def _rebuild(self, g):
        cols, rows = g.world.cols, g.world.rows
        base = pygame.Surface((cols, rows))
        tiles = g.world.tiles
        for y in range(rows):
            row = tiles[y]
            for x in range(cols):
                base.set_at((x, y), TERRAIN_COL.get(row[x], (60, 60, 60)))
        for (x, y, _layer) in list(g.buildings.buildings.keys()):
            if 0 <= x < cols and 0 <= y < rows:
                base.set_at((x, y), BUILDING_COL)
        self._cache = pygame.transform.scale(base, (self.rect.w, self.rect.h))
        self._cache_tick = g.game_time.tick
        self._cache_key = (self.rect.w, self.rect.h)

    # ---------- 绘制 ----------
    def draw(self, surface, g, y_top):
        if not self.visible:
            self.rect = pygame.Rect(0, 0, 0, 0)
            return
        sw = surface.get_width()
        r = self.layout(g, sw, y_top)
        if (self._cache is None or self._cache_key != (r.w, r.h)
                or abs(g.game_time.tick - self._cache_tick) >= REBUILD_TICKS):
            self._rebuild(g)
        n_en = len(g.enemies)
        title = self.font.render(f"小地图 (N)  敌人 {n_en}", True, (255, 120, 120) if n_en else (210, 210, 210))
        surface.blit(title, (r.x, r.y - 18))
        pygame.draw.rect(surface, (15, 15, 20), r.inflate(6, 6))
        surface.blit(self._cache, r.topleft)
        sx = r.w / (g.world.cols * TILE_SIZE)
        sy = r.h / (g.world.rows * TILE_SIZE)

        def pt(e):
            return r.x + int(e.x * sx), r.y + int(e.y * sy)

        for a in g.animals:
            px, py = pt(a)
            pygame.draw.rect(surface, (235, 215, 90), (px, py, 2, 2))
        colors = getattr(g, "OWNER_COLORS", ((90, 255, 120),))
        for c in g.colonists:
            if c.hp <= 0:
                continue
            px, py = pt(c)
            pygame.draw.rect(surface, colors[c.owner_id % len(colors)], (px - 1, py - 1, 4, 4))
            pygame.draw.rect(surface, (0, 0, 0), (px - 1, py - 1, 4, 4), 1)
        blink = (pygame.time.get_ticks() // 350) % 2 == 0
        for e in g.enemies:
            px, py = pt(e)
            pygame.draw.rect(surface, (255, 40, 40), (px - 2, py - 2, 5, 5))
            if blink:
                pygame.draw.circle(surface, (255, 120, 120), (px, py), 6, 1)
        cam = g.camera
        vx = r.x + int(cam.x * sx)
        vy = r.y + int(cam.y * sy)
        vw = max(4, int(cam.vw * sx))
        vh = max(4, int(cam.vh * sy))
        pygame.draw.rect(surface, (255, 255, 255), (vx, vy, vw, vh), 1)
        pygame.draw.rect(surface, (200, 200, 210), r.inflate(6, 6), 1)

    # ---------- 交互 ----------
    def jump(self, g, lpos):
        """把视角中心移到小地图上点的位置。"""
        r = self.rect
        fx = min(max((lpos[0] - r.x) / max(1, r.w), 0.0), 1.0)
        fy = min(max((lpos[1] - r.y) / max(1, r.h), 0.0), 1.0)
        wx, wy = fx * g.world.cols * TILE_SIZE, fy * g.world.rows * TILE_SIZE
        g.camera.x, g.camera.y = wx - g.camera.vw / 2, wy - g.camera.vh / 2
        g.camera.move_by(0, 0)                  # 夹到地图范围内

    def handle_event(self, event, g, lpos):
        """返回 True 表示事件被小地图吃掉。lpos 是界面逻辑坐标。"""
        if not self.visible or self.rect.w == 0:
            return False
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.inflate(6, 6).collidepoint(lpos):
            self.dragging = True
            self.jump(g, lpos)
            return True
        if event.type == pygame.MOUSEMOTION and self.dragging:
            self.jump(g, lpos)
            return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.dragging:
            self.dragging = False
            return True
        return False
