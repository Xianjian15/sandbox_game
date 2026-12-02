# ui/farm_menu.py
"""农业栏（点工具栏「农业」后出现在底部，和建造栏一样）。

列出所有作物：已解锁的可以点选，没解锁的变灰并写出需要研究什么。
选好作物后在地图上拖一块区域就建成农田；选「擦除」再拖则清除农田。
"""
import pygame
from world.farm import CROPS

ERASE = "__erase__"


class FarmMenu:
    def __init__(self, font):
        self.font = font
        self.height = 96
        self.buttons = []           # (rect, crop_id 或 ERASE)

    def draw(self, surface, screen_w, screen_h, base_y, current_crop, erase, research):
        menu_y = base_y - self.height
        panel = pygame.Surface((screen_w, self.height), pygame.SRCALPHA)
        panel.fill((20, 25, 20, 230))
        surface.blit(panel, (0, menu_y))
        pygame.draw.line(surface, (100, 170, 100), (0, menu_y), (screen_w, menu_y), 2)

        self.buttons = []
        n = len(CROPS) + 1
        pitch = min(150, (screen_w - 16) // n)
        bw = max(70, pitch - 12)
        start_x = screen_w // 2 - (n * pitch) // 2
        names = {"agriculture": "基础农业", "herbal_medicine": "草药学"}
        try:
            from systems.research import TECHS
            for k, v in TECHS.items():
                names[k] = v.get("name", names.get(k, k))
        except Exception:
            pass
        items = list(CROPS.items()) + [(ERASE, None)]
        for i, (cid, crop) in enumerate(items):
            rect = pygame.Rect(start_x + i * pitch + (pitch - bw) // 2, menu_y + 8, bw, self.height - 16)
            self.buttons.append((rect, cid))
            if crop is None:
                active = erase
                ok = True
            else:
                ok = research.can_plant(cid)
                active = (cid == current_crop and not erase)
            bg = (60, 130, 70) if active else ((50, 55, 50) if ok else (30, 30, 30))
            pygame.draw.rect(surface, bg, rect)
            pygame.draw.rect(surface, (170, 200, 170) if ok else (90, 90, 90), rect, 2)
            cx = rect.centerx

            def put(text, col, y):
                s = self.font.render(text, True, col)
                surface.blit(s, (cx - s.get_width() // 2, rect.y + y))

            if crop is None:
                put("擦除", (255, 140, 120), 10)
                put("拖动清除农田", (200, 200, 200), 34)
                continue
            # 作物色块图标 + 名称
            pygame.draw.circle(surface, crop["color"] if ok else (80, 80, 80), (rect.x + 14, rect.y + 17), 7)
            put(crop["name"], (255, 255, 255) if ok else (120, 120, 120), 8)
            if ok:
                put(f"{int(crop['grow'])}秒 → {crop['amount']}", (220, 210, 120), 32)
                put(crop["desc"], (170, 190, 170), 54)
            else:
                put("未解锁", (210, 100, 100), 32)
                put("需: " + names.get(crop["need"], crop["need"]), (170, 130, 130), 54)

    def handle_click(self, pos, research):
        """返回 (命中, crop_id/ERASE 或 None)。命中未解锁作物返回 (True, None)（只吞掉点击）。"""
        for rect, cid in self.buttons:
            if rect.collidepoint(pos):
                if cid == ERASE or research.can_plant(cid):
                    return True, cid
                return True, None
        return False, None
