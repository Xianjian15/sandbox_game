# ui/trade_menu.py
"""贸易面板（Y 键 / 工具栏「贸易」）：商人在场时列出报价，点「交易」按钮成交。"""
import pygame
from core import commands as cmdlib
from systems.trade import name


class TradeMenu:
    ROW = 54

    def __init__(self, font):
        self.font = font
        self.panel_rect = pygame.Rect(0, 0, 0, 0)
        self.btns = []
        self.emit = None

    def draw(self, surface, screen_w, screen_h, g):
        tm = g.trade
        w = 620
        n = max(1, len(tm.offers))
        h = 120 + n * self.ROW + 30
        x, y = screen_w // 2 - w // 2, max(10, (screen_h - 60) // 2 - h // 2)
        self.panel_rect = pygame.Rect(x, y, w, h)
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        panel.fill((20, 20, 25, 240))
        surface.blit(panel, (x, y))
        pygame.draw.rect(surface, (230, 190, 110), (x, y, w, h), 2)
        surface.blit(self.font.render("流浪商队 (Y 关闭)", True, (250, 215, 130)), (x + 20, y + 15))
        self.btns = []
        if not tm.present:
            left = max(0, int(tm.timer / g.game_time.day_length_sec * 10) / 10)
            surface.blit(self.font.render(f"商队不在。预计 {left:.1f} 天内（上限）到访。", True, (170, 170, 170)), (x + 20, y + 60))
            self.panel_rect = pygame.Rect(x, y, w, 110)
            return
        days = tm.leave_in / g.game_time.day_length_sec
        surface.blit(self.font.render(f"商人还会停留约 {days:.1f} 天    已交易 {tm.trades} 次", True, (190, 190, 150)), (x + 20, y + 45))
        surface.blit(self.font.render("物资来自地面物品堆和柜子；换到的东西放在小人脚边。", True, (150, 150, 150)), (x + 20, y + 68))
        ty = y + 98
        for i, (give, ga, get, ra, stock) in enumerate(tm.offers):
            r = pygame.Rect(x + 20, ty, w - 40, self.ROW - 6)
            have = tm.have(g, give)
            ok = stock > 0 and have >= ga
            pygame.draw.rect(surface, (45, 45, 50), r, border_radius=4)
            pygame.draw.rect(surface, (100, 100, 110), r, 1, border_radius=4)
            col = (235, 235, 240) if ok else (150, 150, 150)
            surface.blit(self.font.render(f"{name(give)}×{ga}  →  {name(get)}×{ra}", True, col), (r.x + 10, r.y + 6))
            surface.blit(self.font.render(f"持有 {have}   剩余次数 {stock}", True, (170, 170, 140)), (r.x + 10, r.y + 26))
            b = pygame.Rect(r.right - 90, r.y + 8, 80, r.h - 16)
            pygame.draw.rect(surface, (70, 130, 80) if ok else (60, 60, 60), b, border_radius=4)
            t = self.font.render("交易", True, (240, 240, 240) if ok else (130, 130, 130))
            surface.blit(t, (b.centerx - t.get_width() // 2, b.centery - t.get_height() // 2))
            self.btns.append((b, i))
            ty += self.ROW

    def handle_click(self, pos):
        for b, i in self.btns:
            if b.collidepoint(pos):
                if self.emit:
                    self.emit(cmdlib.make("trade", idx=i))
                return True
        return self.panel_rect.collidepoint(pos)
