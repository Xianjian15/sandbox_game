# ui/achievement_menu.py
"""成就面板（J 键 / 工具栏「成就」）：按分类分页，每条显示名称、描述、进度条或解锁时间。"""
import pygame
from systems.achievements import ACHIEVEMENTS, CATEGORIES


class AchievementMenu:
    ROW = 58

    def __init__(self, font):
        self.font = font
        self.panel_rect = pygame.Rect(0, 0, 0, 0)
        self.tab = 0
        self.tab_rects = []

    def draw(self, surface, screen_w, screen_h, g):
        ach = g.achievements
        w = 640
        rows = max(sum(1 for a in ACHIEVEMENTS if a[1] == c) for c in CATEGORIES)
        h = 110 + rows * self.ROW + 20
        x, y = screen_w // 2 - w // 2, max(10, (screen_h - 60) // 2 - h // 2)
        self.panel_rect = pygame.Rect(x, y, w, h)
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        panel.fill((20, 20, 25, 242))
        surface.blit(panel, (x, y))
        pygame.draw.rect(surface, (230, 190, 110), (x, y, w, h), 2)
        total = len(ACHIEVEMENTS)
        surface.blit(self.font.render(f"成就  {len(ach.unlocked)}/{total}  (J 关闭)", True, (250, 215, 130)), (x + 20, y + 14))
        self.tab_rects = []
        tx = x + 20
        for i, c in enumerate(CATEGORIES):
            n_all = sum(1 for a in ACHIEVEMENTS if a[1] == c)
            n_got = sum(1 for a in ACHIEVEMENTS if a[1] == c and a[0] in ach.unlocked)
            t = self.font.render(f"{c} {n_got}/{n_all}", True, (240, 240, 240) if i == self.tab else (160, 160, 165))
            r = pygame.Rect(tx, y + 44, t.get_width() + 16, 28)
            pygame.draw.rect(surface, (70, 90, 110) if i == self.tab else (40, 40, 46), r, border_radius=5)
            surface.blit(t, (r.x + 8, r.y + 6))
            self.tab_rects.append((r, i))
            tx += r.w + 6
        ry = y + 84
        for a in [a for a in ACHIEVEMENTS if a[1] == CATEGORIES[self.tab]]:
            aid, _cat, name, desc = a[0], a[1], a[2], a[3]
            done = aid in ach.unlocked
            r = pygame.Rect(x + 20, ry, w - 40, self.ROW - 8)
            pygame.draw.rect(surface, (50, 60, 45) if done else (42, 42, 48), r, border_radius=5)
            pygame.draw.rect(surface, (150, 210, 120) if done else (90, 90, 100), r, 1, border_radius=5)
            surface.blit(self.font.render(("★ " if done else "☆ ") + name, True, (255, 230, 130) if done else (190, 190, 195)), (r.x + 12, r.y + 6))
            surface.blit(self.font.render(desc, True, (200, 200, 190) if done else (140, 140, 145)), (r.x + 12, r.y + 28))
            if done:
                s = self.font.render("解锁于 " + ach.unlocked[aid], True, (140, 190, 130))
                surface.blit(s, (r.right - s.get_width() - 12, r.y + 6))
            else:
                cur, tgt = ach.progress(g, aid)
                bw = 150
                bar = pygame.Rect(r.right - bw - 12, r.y + 10, bw, 10)
                pygame.draw.rect(surface, (30, 30, 34), bar)
                pygame.draw.rect(surface, (120, 170, 220), (bar.x, bar.y, int(bw * cur / max(1, tgt)), bar.h))
                s = self.font.render(f"{int(cur)}/{int(tgt)}", True, (170, 170, 175))
                surface.blit(s, (bar.right - s.get_width(), bar.y + 14))
            ry += self.ROW

    def handle_click(self, pos):
        for r, i in self.tab_rects:
            if r.collidepoint(pos):
                self.tab = i
                return True
        return self.panel_rect.collidepoint(pos)
