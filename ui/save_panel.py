# ui/save_panel.py
"""游戏菜单里的「存档 / 读档」页。纯界面（逻辑坐标）。

每个槽位一行：左边名称和信息，右边 [存档] [读档] 两个按钮。
handle_click 返回 "save:<槽>" / "load:<槽>" / "back" / None。
"""
import pygame

W = 600


class SavePanel:
    def __init__(self):
        self.rects = {}             # 名称 -> Rect
        self.slots = []             # [(slot, 名称, info 或 None)]，由使用方更新
        self.can_save = True        # 联机中不能存档
        self.msg = ""

    def handle_click(self, pos):
        for name, r in self.rects.items():
            if r.collidepoint(pos):
                if name == "back":
                    return "back"
                if name.startswith("save:") and not self.can_save:
                    return None
                return name
        return None

    def draw(self, surface, w, h, font, font_big):
        pw = min(W, w - 20)
        row_h = 54
        ph = 70 + len(self.slots) * (row_h + 8) + 96
        x, y = w // 2 - pw // 2, max(10, h // 2 - ph // 2)
        panel = pygame.Surface((pw, ph), pygame.SRCALPHA)
        panel.fill((20, 22, 28, 245))
        surface.blit(panel, (x, y))
        pygame.draw.rect(surface, (100, 160, 220), (x, y, pw, ph), 2, border_radius=8)
        t = font_big.render("存档 / 读档", True, (120, 180, 240))
        surface.blit(t, (x + pw // 2 - t.get_width() // 2, y + 18))
        self.rects = {}
        ry = y + 62
        bw = 64
        for slot, name, info in self.slots:
            r = pygame.Rect(x + 16, ry, pw - 32, row_h)
            pygame.draw.rect(surface, (40, 42, 50), r, border_radius=6)
            pygame.draw.rect(surface, (90, 95, 110), r, 1, border_radius=6)
            surface.blit(font.render(name, True, (235, 235, 240)), (r.x + 12, r.y + 7))
            if info is None:
                txt, col = "（空）", (120, 125, 140)
            else:
                txt, col = info["text"], ((170, 175, 190) if info["ok"] else (220, 130, 120))
            tw = pw - 32 - 2 * bw - 40
            while txt and font.size(txt)[0] > tw:           # 太长就截断，绝不跑出框
                txt = txt[:-2] + "…" if not txt.endswith("…") else txt[:-2] + "…"
                if len(txt) <= 2:
                    break
            surface.blit(font.render(txt, True, col), (r.x + 12, r.y + 29))
            for key, label, bx, on in (("save:" + slot, "存档", r.right - 2 * bw - 14, self.can_save and slot != "auto"),
                                       ("load:" + slot, "读档", r.right - bw - 8, info is not None and info["ok"])):
                br = pygame.Rect(bx, r.y + 9, bw, row_h - 18)
                if on:
                    self.rects[key] = br
                pygame.draw.rect(surface, (60, 90, 130) if on else (35, 36, 42), br, border_radius=5)
                pygame.draw.rect(surface, (150, 170, 200) if on else (70, 72, 82), br, 1, border_radius=5)
                lt = font.render(label, True, (235, 235, 240) if on else (100, 102, 112))
                surface.blit(lt, (br.centerx - lt.get_width() // 2, br.centery - lt.get_height() // 2))
            ry += row_h + 8
        msg = self.msg or ("联机中无法存档" if not self.can_save else "存档 = 种子 + 操作记录；读档会重新快进，大型存档需要等几秒")
        mt = font.render(msg, True, (130, 135, 150))
        if mt.get_width() > pw - 20:
            mt = font.render("读档会重新快进游戏，存档越大等待越久", True, (130, 135, 150))
        surface.blit(mt, (x + pw // 2 - mt.get_width() // 2, y + ph - 82))
        br = pygame.Rect(x + pw // 2 - 70, y + ph - 52, 140, 38)
        self.rects["back"] = br
        pygame.draw.rect(surface, (60, 80, 105), br, border_radius=6)
        pygame.draw.rect(surface, (120, 180, 240), br, 2, border_radius=6)
        bt = font.render("返回", True, (235, 235, 240))
        surface.blit(bt, (br.centerx - bt.get_width() // 2, br.centery - bt.get_height() // 2))
