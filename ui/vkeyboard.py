# ui/vkeyboard.py
"""屏幕键盘（智慧黑板模式用）：黑板上没有实体键盘时，也能输入房间名 / 用户名。

只有英文字母、数字和几个符号；中文请用系统自带输入法（黑板通常带手写 / 拼音面板，输入后照样进输入框）。
纯界面逻辑（逻辑坐标），点击返回动作：("char", c) / ("backspace",) / ("enter",) / ("hide",) / None。
"""
import pygame

ROWS = ["1234567890", "qwertyuiop", "asdfghjkl", "zxcvbnm-_."]
KEY_H = 54
GAP = 6


class VKeyboard:
    def __init__(self):
        self.visible = True
        self.shift = False
        self.rects = []                    # [(Rect, 动作元组, 显示文字)]

    def height(self):
        return (len(ROWS) + 1) * (KEY_H + GAP) + GAP + 6

    def layout(self, w, h):
        kw = max(40, min(86, (w - 40 - GAP * 9) // 10))
        total = self.height()
        top = h - total
        self.rects = []
        y = top + GAP + 6
        for row in ROWS:
            rw = len(row) * (kw + GAP) - GAP
            x = w // 2 - rw // 2
            for ch in row:
                c = ch.upper() if self.shift and ch.isalpha() else ch
                self.rects.append((pygame.Rect(x, y, kw, KEY_H), ("char", c), c))
                x += kw + GAP
            y += KEY_H + GAP
        # 最后一行：大写 / 空格 / 退格 / 确认 / 收起
        specs = [("大写", ("shift",), 1.5), ("空格", ("char", " "), 4.0), ("退格", ("backspace",), 1.7),
                 ("确认", ("enter",), 1.7), ("收起", ("hide",), 1.5)]
        unit = kw + GAP
        rw = int(sum(s[2] for s in specs) * unit) - GAP
        x = w // 2 - rw // 2
        for label, act, mult in specs:
            width = int(mult * unit) - GAP
            self.rects.append((pygame.Rect(x, y, width, KEY_H), act, label))
            x += width + GAP
        return pygame.Rect(0, top, w, total)

    def click(self, pos, w, h):
        if not self.visible:
            return None
        panel = self.layout(w, h)
        if not panel.collidepoint(pos):
            return None
        for r, act, _ in self.rects:
            if r.collidepoint(pos):
                if act[0] == "shift":
                    self.shift = not self.shift
                    return ("none",)
                if act[0] == "hide":
                    self.visible = False
                return act
        return ("none",)                    # 点在键盘空白处：吞掉，别点到后面的按钮

    def covers(self, pos, w, h):
        return self.visible and self.layout(w, h).collidepoint(pos)

    def draw(self, surface, w, h, font):
        if not self.visible:
            return
        panel = self.layout(w, h)
        bg = pygame.Surface(panel.size, pygame.SRCALPHA)
        bg.fill((18, 20, 28, 240))
        surface.blit(bg, panel.topleft)
        pygame.draw.line(surface, (100, 130, 180), (panel.x, panel.y), (panel.right, panel.y), 2)
        for r, act, label in self.rects:
            on = act[0] == "shift" and self.shift
            pygame.draw.rect(surface, (70, 110, 160) if on else (48, 52, 66), r, border_radius=7)
            pygame.draw.rect(surface, (130, 150, 190), r, 1, border_radius=7)
            t = font.render(label, True, (240, 240, 245))
            surface.blit(t, (r.centerx - t.get_width() // 2, r.centery - t.get_height() // 2))
