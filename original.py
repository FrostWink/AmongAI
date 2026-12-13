import pygame as pyg
import os
import sys
import heapq
import random
import math
from datetime import datetime

version = "prealpha-01"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
WINDOW_W, WINDOW_H = 1920, 1080

screen = None

# ═══════════════════════════════════════════════════════════════
# 🎨 MAIN MENU (stars, ejected crewmates, and the start prompt)
# ═══════════════════════════════════════════════════════════════

class Star:
    def __init__(self, start_x=None):
        self.x = start_x if start_x is not None else random.randint(WINDOW_W, WINDOW_W + 300)
        self.y = random.randint(0, WINDOW_H)
        self.size = random.randint(1, 3)
        self.speed = random.uniform(0.5, 2.5)
        self.brightness = random.randint(100, 255)
    def update(self):
        self.x -= self.speed
    def draw(self, s):
        pyg.draw.circle(s, (self.brightness,) * 3, (int(self.x), int(self.y)), self.size)
    def is_offscreen(self):
        return self.x < -10


class EjectedCrewmate:
    COLORS = ["banana", "black", "blue", "brown", "coral", "cyan", "gray",
              "green", "lime", "maroon", "orange", "pink", "purple",
              "red", "tan", "white", "yellow"]

    def __init__(self, used_colors=None):
        avail = self.COLORS.copy()
        if used_colors:
            for c in used_colors:
                if c in avail and len(avail) > 1:
                    avail.remove(c)
        self.color = random.choice(avail)
        self.flipped = random.choice([True, False])
        self.is_big = random.choice([True, False])
        self.original_image = None

        # Movement properties must exist even when the sprite asset is missing
        # or cannot be loaded (which can happen in packaged builds).
        if self.is_big:
            h = random.randint(150, 250)
            self.speed = random.uniform(1.5, 3.0)
            self.y = random.randint(200, 800)
        else:
            h = random.randint(50, 100)
            self.speed = random.uniform(0.3, 1.0)
            self.y = random.randint(50, WINDOW_H - 50)

        path = os.path.join(BASE_DIR, "core", "amongusassets", "characters",
                            "events", f"{self.color}_ejected.png")
        if os.path.exists(path):
            try:
                img = pyg.image.load(path)
                ow, oh = img.get_size()
                w = int(ow * h / oh)
                self.original_image = pyg.transform.scale(img, (w, h))
                if self.flipped:
                    self.original_image = pyg.transform.flip(self.original_image, True, False)
            except Exception:
                pass
        self.x = random.randint(WINDOW_W, WINDOW_W + 400)
        self.rotation = 0
        self.rotation_speed = random.uniform(-3, 3) or 1.0

    def update(self):
        self.x -= self.speed
        self.rotation += self.rotation_speed

    def draw(self, s):
        if self.original_image:
            r = pyg.transform.rotate(self.original_image, self.rotation)
            s.blit(r, r.get_rect(center=(int(self.x), int(self.y))).topleft)

    def is_offscreen(self):
        return self.x < -300




# ═══════════════════════════════════════════════════════════════
# 🔨 HAMMER — built-in map editor
# ═══════════════════════════════════════════════════════════════

import json

HAMMER_MAPS = ["TheSkeld.map", "MiraHQ.map", "Polus.map", "Airship.map", "Fingle.map"]
HAMMER_MAP_DIR = os.path.join(BASE_DIR, "maps")
HAMMER_OBJECTS = {
    "wall": "Wall",
    "sabotage": "Sabotage",
    "vent": "Vent",
    "task": "Task",
    "door": "Door",
    "event": "Event",
}
HAMMER_COLORS = {
    "Gray": [120, 120, 120],
    "Red": [190, 55, 55],
    "Blue": [55, 100, 190],
    "Green": [55, 155, 85],
    "Yellow": [210, 180, 55],
    "White": [220, 220, 220],
}
HAMMER_EVENT_TYPES = ["Emergency Meeting Button", "Camera Block", "Monitor Block"]


def hammer_default_object(kind, x, y):
    obj = {
        "id": f"{kind}_{random.randint(100000, 999999)}",
        "type": kind, "x": int(x), "y": int(y)
    }
    if kind == "wall":
        obj.update({"transparency": 0.0, "collision": True, "color": HAMMER_COLORS["Gray"]})
    elif kind == "vent":
        obj.update({"links": []})
    elif kind == "task":
        obj.update({"for_all": True, "duration": "3s", "activation_task": ""})
    elif kind == "door":
        obj.update({"open_time": 1, "room_name": "Room"})
    elif kind == "event":
        obj.update({"event_type": HAMMER_EVENT_TYPES[0]})
    return obj


def hammer_load_map(filename):
    os.makedirs(HAMMER_MAP_DIR, exist_ok=True)
    path = os.path.join(HAMMER_MAP_DIR, filename)
    if not os.path.exists(path):
        data = {"format": "AmongAI Hammer Map", "version": 1, "name": filename[:-4], "objects": []}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        return data
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict) or not isinstance(data.get("objects"), list):
            raise ValueError("Invalid map structure")
        data.setdefault("name", filename[:-4])
        data.setdefault("format", "AmongAI Hammer Map")
        data.setdefault("version", 1)
        return data
    except Exception as exc:
        print(f"[Hammer] Failed to open {filename}: {exc}")
        return {"format": "AmongAI Hammer Map", "version": 1, "name": filename[:-4], "objects": []}


class HammerEditor:
    def __init__(self, target_screen):
        self.screen = target_screen
        self.clock = pyg.time.Clock()
        self.font = pyg.font.Font(None, 25)
        self.small = pyg.font.Font(None, 19)
        self.big = pyg.font.Font(None, 34)
        self.running = True
        self.map_index = 0
        self.map_data = hammer_load_map(HAMMER_MAPS[self.map_index])
        self.objects = self.map_data["objects"]
        self.selected = None
        self.active_tool = None
        self.drag_object = None
        self.drag_offset = (0, 0)
        self.drag_palette = None
        self.vent_link_mode = False
        self.text_edit = None
        self.text_buffer = ""
        self.notice = "Map loaded"
        self.notice_timer = 3.0
        self.grid_size = 42
        self.pan_x = 0
        self.pan_y = 0
        self.pan_start = None
        self.palette_items = list(HAMMER_OBJECTS.keys())
        os.makedirs(HAMMER_MAP_DIR, exist_ok=True)
        for filename in HAMMER_MAPS:
            hammer_load_map(filename)

    def save(self):
        self.map_data["objects"] = self.objects
        self.map_data["name"] = HAMMER_MAPS[self.map_index][:-4]
        path = os.path.join(HAMMER_MAP_DIR, HAMMER_MAPS[self.map_index])
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.map_data, f, ensure_ascii=False, indent=4)
            self.notice = f"Saved: {HAMMER_MAPS[self.map_index]}"
        except Exception as exc:
            self.notice = f"Save error: {exc}"
        self.notice_timer = 3.0

    def set_notice(self, message):
        self.notice = message
        self.notice_timer = 2.5

    def selected_object(self):
        if self.selected is None:
            return None
        return next((o for o in self.objects if o.get("id") == self.selected), None)

    def canvas_rect(self):
        return pyg.Rect(280, 70, WINDOW_W - 640, WINDOW_H - 110)

    def cell_to_screen(self, x, y):
        r = self.canvas_rect()
        return (r.centerx + (x * self.grid_size) + self.pan_x,
                r.centery + (y * self.grid_size) + self.pan_y)

    def screen_to_cell(self, pos):
        r = self.canvas_rect()
        x = round((pos[0] - r.centerx - self.pan_x) / self.grid_size)
        y = round((pos[1] - r.centery - self.pan_y) / self.grid_size)
        return x, y

    def object_at(self, pos):
        for obj in reversed(self.objects):
            sx, sy = self.cell_to_screen(obj.get("x", 0), obj.get("y", 0))
            rect = pyg.Rect(sx - self.grid_size // 2, sy - self.grid_size // 2,
                            self.grid_size, self.grid_size)
            if rect.collidepoint(pos):
                return obj
        return None

    def add_object(self, kind, cell):
        if kind == "sabotage":
            self.set_notice("Sabotage blocks are not available yet")
            return
        if kind == "event":
            # Only the Emergency Meeting Button is currently available.
            pass
        obj = hammer_default_object(kind, cell[0], cell[1])
        self.objects.append(obj)
        self.selected = obj["id"]
        self.active_tool = None
        self.set_notice(f"Added: {HAMMER_OBJECTS[kind]}")

    def switch_map(self, index):
        self.save()
        self.map_index = index
        self.map_data = hammer_load_map(HAMMER_MAPS[index])
        self.objects = self.map_data["objects"]
        self.selected = None
        self.active_tool = None
        self.set_notice(f"Opened {HAMMER_MAPS[index]}")

    def draw_button(self, rect, label, selected=False, disabled=False, small=False):
        bg = (62, 78, 95) if selected else (48, 52, 60)
        if disabled:
            bg = (35, 37, 41)
        pyg.draw.rect(self.screen, bg, rect, border_radius=5)
        pyg.draw.rect(self.screen, (95, 105, 118), rect, 1, border_radius=5)
        color = (115, 118, 123) if disabled else (235, 238, 242)
        font = self.small if small else self.font
        txt = font.render(label, True, color)
        self.screen.blit(txt, (rect.x + 9, rect.centery - txt.get_height() // 2))

    def draw(self):
        self.screen.fill((27, 30, 36))
        # Top toolbar
        pyg.draw.rect(self.screen, (38, 43, 51), (0, 0, WINDOW_W, 58))
        self.screen.blit(self.big.render("HAMMER", True, (230, 185, 75)), (18, 12))
        self.screen.blit(self.font.render(HAMMER_MAPS[self.map_index], True, (235, 235, 235)), (190, 18))
        self.draw_button(pyg.Rect(WINDOW_W - 250, 10, 105, 38), "Save")
        self.draw_button(pyg.Rect(WINDOW_W - 130, 10, 110, 38), "Exit")

        # Main workspace
        cr = self.canvas_rect()
        pyg.draw.rect(self.screen, (35, 39, 46), cr)
        pyg.draw.rect(self.screen, (80, 88, 99), cr, 1)
        self.screen.set_clip(cr)
        step = self.grid_size
        ox, oy = self.cell_to_screen(0, 0)
        start_x = cr.left + ((ox - cr.left) % step)
        start_y = cr.top + ((oy - cr.top) % step)
        for x in range(int(start_x), cr.right, step):
            pyg.draw.line(self.screen, (57, 63, 72), (x, cr.top), (x, cr.bottom))
        for y in range(int(start_y), cr.bottom, step):
            pyg.draw.line(self.screen, (57, 63, 72), (cr.left, y), (cr.right, y))
        pyg.draw.line(self.screen, (120, 125, 135), (ox, cr.top), (ox, cr.bottom), 2)
        pyg.draw.line(self.screen, (120, 125, 135), (cr.left, oy), (cr.right, oy), 2)

        for obj in self.objects:
            sx, sy = self.cell_to_screen(obj.get("x", 0), obj.get("y", 0))
            rect = pyg.Rect(sx - step // 2 + 2, sy - step // 2 + 2, step - 4, step - 4)
            kind = obj.get("type", "wall")
            if kind == "wall":
                color = tuple(obj.get("color", [120, 120, 120]))
                alpha = int(255 * (1.0 - float(obj.get("transparency", 0))))
                tile = pyg.Surface((rect.w, rect.h), pyg.SRCALPHA)
                tile.fill((*color, alpha))
                self.screen.blit(tile, rect)
                if obj.get("collision", True):
                    pyg.draw.rect(self.screen, (235, 235, 235), rect, 2)
            elif kind == "vent":
                pyg.draw.ellipse(self.screen, (70, 150, 190), rect)
                pyg.draw.ellipse(self.screen, (15, 35, 45), rect, 3)
            elif kind == "task":
                pyg.draw.rect(self.screen, (220, 185, 55), rect, border_radius=5)
                pyg.draw.line(self.screen, (55, 45, 15), rect.topleft, rect.bottomright, 3)
            elif kind == "door":
                pyg.draw.rect(self.screen, (150, 105, 65), rect)
                pyg.draw.line(self.screen, (55, 35, 20), rect.midtop, rect.midbottom, 3)
            elif kind == "event":
                pyg.draw.circle(self.screen, (195, 65, 65), rect.center, rect.w // 2)
                pyg.draw.circle(self.screen, (255, 230, 230), rect.center, rect.w // 2, 2)
                self.screen.blit(self.small.render("!", True, (255, 255, 255)),
                                 (rect.centerx - 3, rect.centery - 7))
            elif kind == "sabotage":
                pyg.draw.rect(self.screen, (125, 45, 45), rect)
            if obj.get("id") == self.selected:
                pyg.draw.rect(self.screen, (255, 220, 80), rect.inflate(6, 6), 3)
            if self.vent_link_mode and kind == "vent":
                pyg.draw.rect(self.screen, (80, 230, 230), rect.inflate(8, 8), 2)
        self.screen.set_clip(None)

        # Left panel: object explorer and palette
        pyg.draw.rect(self.screen, (39, 44, 52), (0, 58, 265, WINDOW_H - 58))
        self.screen.blit(self.font.render("OBJECTS", True, (220, 220, 220)), (16, 76))
        for i, filename in enumerate(HAMMER_MAPS):
            self.draw_button(pyg.Rect(12, 108 + i * 43, 240, 36),
                             filename, selected=i == self.map_index, small=True)
        self.screen.blit(self.font.render("PALETTE", True, (220, 220, 220)), (16, 350))
        for i, kind in enumerate(self.palette_items):
            disabled = kind == "sabotage"
            self.draw_button(pyg.Rect(12, 382 + i * 48, 240, 40),
                             HAMMER_OBJECTS[kind], selected=self.active_tool == kind,
                             disabled=disabled)

        # Right panel: properties
        rx = WINDOW_W - 340
        pyg.draw.rect(self.screen, (39, 44, 52), (WINDOW_W - 360, 58, 360, WINDOW_H - 58))
        self.screen.blit(self.font.render("PROPERTIES", True, (220, 220, 220)), (rx + 18, 76))
        obj = self.selected_object()
        if not obj:
            self.screen.blit(self.small.render("Select an object on the map", True, (155, 160, 168)),
                             (rx + 18, 118))
        else:
            kind = obj.get("type")
            self.screen.blit(self.font.render(HAMMER_OBJECTS.get(kind, kind), True,
                                               (230, 190, 90)), (rx + 18, 112))
            self.screen.blit(self.small.render(f"Coordinates: {obj.get('x')}, {obj.get('y')}",
                                               True, (175, 180, 188)), (rx + 18, 145))
            y = 185
            if kind == "wall":
                self.draw_button(pyg.Rect(rx + 15, y, 310, 38),
                                 f"Opacity: {int(obj.get('transparency', 0)*100)}%")
                y += 48
                self.draw_button(pyg.Rect(rx + 15, y, 310, 38),
                                 f"Collision: {'On' if obj.get('collision', True) else 'Off'}")
                y += 48
                col = obj.get("color", [120, 120, 120])
                cname = next((n for n, v in HAMMER_COLORS.items() if v == col), "Custom")
                self.draw_button(pyg.Rect(rx + 15, y, 310, 38), f"Color: {cname}")
            elif kind == "vent":
                self.draw_button(pyg.Rect(rx + 15, y, 310, 38), "+ Add link")
                y += 48
                links = obj.get("links", [])
                self.screen.blit(self.small.render("Links: " + (", ".join(links) if links else "none"),
                                                   True, (185, 190, 198)), (rx + 18, y))
                if self.vent_link_mode:
                    self.screen.blit(self.small.render("Click another vent",
                                                       True, (80, 220, 220)), (rx + 18, y + 25))
            elif kind == "task":
                self.draw_button(pyg.Rect(rx + 15, y, 310, 38),
                                 f"For everyone: {'Yes' if obj.get('for_all', True) else 'No'}")
                y += 48
                self.draw_button(pyg.Rect(rx + 15, y, 310, 38),
                                 f"Task duration: {obj.get('duration', '3s')}")
                y += 48
                self.draw_button(pyg.Rect(rx + 15, y, 310, 38),
                                 "Activation: " + (obj.get("activation_task") or "Always"))
                y += 45
                self.screen.blit(self.small.render("Click to select another task",
                                                   True, (150, 155, 165)), (rx + 18, y))
            elif kind == "door":
                self.screen.blit(self.small.render("Opening time", True, (190, 195, 202)),
                                 (rx + 18, y))
                y += 25
                self.draw_button(pyg.Rect(rx + 15, y, 310, 38),
                                 f"{obj.get('open_time', 1)}s (click to change)")
                y += 52
                self.draw_button(pyg.Rect(rx + 15, y, 310, 38),
                                 "Room: " + obj.get("room_name", "Room"))
            elif kind == "event":
                self.draw_button(pyg.Rect(rx + 15, y, 310, 38),
                                 "Type: " + obj.get("event_type", HAMMER_EVENT_TYPES[0]),
                                 disabled=obj.get("event_type") != HAMMER_EVENT_TYPES[0])
                y += 50
                self.screen.blit(self.small.render("Camera and monitor blocks are not available yet",
                                                   True, (135, 140, 148)), (rx + 18, y))
            self.draw_button(pyg.Rect(rx + 15, WINDOW_H - 105, 145, 38), "Duplicate")
            self.draw_button(pyg.Rect(rx + 180, WINDOW_H - 105, 145, 38), "Delete")

        if self.notice_timer > 0:
            msg = self.small.render(self.notice, True, (245, 215, 120))
            self.screen.blit(msg, (285, WINDOW_H - 28))
        help_text = self.small.render("LMB: select/place | Drag: move | Wheel: zoom | Middle mouse: pan | ESC: exit",
                                      True, (145, 150, 158))
        self.screen.blit(help_text, (285, 38))
        pyg.display.flip()

    def handle_property_click(self, pos):
        obj = self.selected_object()
        if not obj:
            return
        rx = WINDOW_W - 340
        y = pos[1]
        kind = obj.get("type")
        if kind == "wall":
            if 185 <= y < 223:
                vals = [0.0, 0.25, 0.5, 0.75, 1.0]
                cur = float(obj.get("transparency", 0))
                obj["transparency"] = vals[(vals.index(cur) + 1) % len(vals)] if cur in vals else 0.25
            elif 233 <= y < 271:
                obj["collision"] = not obj.get("collision", True)
            elif 281 <= y < 319:
                names = list(HAMMER_COLORS)
                cur = next((n for n, v in HAMMER_COLORS.items() if v == obj.get("color")), names[0])
                obj["color"] = HAMMER_COLORS[names[(names.index(cur) + 1) % len(names)]][:]
        elif kind == "vent" and 185 <= y < 223:
            self.vent_link_mode = True
            self.set_notice("Select another vent on the map")
        elif kind == "task":
            if 185 <= y < 223:
                obj["for_all"] = not obj.get("for_all", True)
            elif 233 <= y < 271:
                vals = ["3s", "8s", "15s"]
                cur = obj.get("duration", "3s")
                obj["duration"] = vals[(vals.index(cur) + 1) % len(vals)] if cur in vals else "3s"
            elif 281 <= y < 319:
                task_objs = [o for o in self.objects if o.get("type") == "task" and o is not obj]
                options = [""] + [o["id"] for o in task_objs]
                cur = obj.get("activation_task", "")
                obj["activation_task"] = options[(options.index(cur) + 1) % len(options)] if cur in options else ""
        elif kind == "door":
            if 210 <= y < 248:
                obj["open_time"] = int(obj.get("open_time", 1)) % 10 + 1
            elif 262 <= y < 300:
                self.text_edit = "room_name"
                self.text_buffer = obj.get("room_name", "")
        elif kind == "event" and 185 <= y < 223:
            self.set_notice("Only the Emergency Meeting Button is currently available")

    def run(self):
        while self.running:
            dt = self.clock.tick(60) / 1000.0
            self.notice_timer = max(0.0, self.notice_timer - dt)
            for event in pyg.event.get():
                if event.type == pyg.QUIT:
                    self.save()
                    return
                if event.type == pyg.KEYDOWN:
                    if self.text_edit:
                        if event.key == pyg.K_RETURN:
                            obj = self.selected_object()
                            if obj:
                                obj[self.text_edit] = self.text_buffer or "Room"
                            self.text_edit = None
                        elif event.key == pyg.K_ESCAPE:
                            self.text_edit = None
                        elif event.key == pyg.K_BACKSPACE:
                            self.text_buffer = self.text_buffer[:-1]
                        elif event.unicode and event.unicode.isprintable():
                            self.text_buffer += event.unicode
                        continue
                    if event.key == pyg.K_ESCAPE:
                        self.save()
                        self.running = False
                    elif event.key == pyg.K_s and (pyg.key.get_mods() & pyg.KMOD_CTRL):
                        self.save()
                    elif event.key == pyg.K_DELETE:
                        obj = self.selected_object()
                        if obj:
                            self.objects.remove(obj)
                            self.selected = None
                    elif event.key == pyg.K_g:
                        self.grid_size = max(20, min(80, self.grid_size + 4))
                if event.type == pyg.MOUSEBUTTONDOWN:
                    pos = event.pos
                    if event.button == 1:
                        if pos[1] < 58:
                            if WINDOW_W - 250 <= pos[0] <= WINDOW_W - 145:
                                self.save()
                            elif pos[0] >= WINDOW_W - 130:
                                self.save()
                                self.running = False
                            continue
                        if pos[0] < 265:
                            if 108 <= pos[1] < 108 + len(HAMMER_MAPS) * 43:
                                idx = (pos[1] - 108) // 43
                                if 0 <= idx < len(HAMMER_MAPS):
                                    self.switch_map(idx)
                            elif 382 <= pos[1] < 382 + len(self.palette_items) * 48:
                                idx = (pos[1] - 382) // 48
                                if 0 <= idx < len(self.palette_items):
                                    kind = self.palette_items[idx]
                                    if kind == "sabotage":
                                        self.set_notice("Sabotage blocks are not available yet")
                                    else:
                                        self.active_tool = kind
                                        self.drag_palette = kind
                                        self.set_notice(f"Selected: {HAMMER_OBJECTS[kind]}. Click the grid or drag to place")
                            continue
                        if pos[0] >= WINDOW_W - 360:
                            obj = self.selected_object()
                            if obj and pos[1] >= WINDOW_H - 115:
                                if pos[0] < WINDOW_W - 180:
                                    clone = dict(obj)
                                    clone["id"] = f"{obj['type']}_{random.randint(100000,999999)}"
                                    clone["x"] = obj.get("x", 0) + 1
                                    clone["y"] = obj.get("y", 0)
                                    clone["links"] = list(obj.get("links", []))
                                    self.objects.append(clone)
                                    self.selected = clone["id"]
                                else:
                                    self.objects.remove(obj)
                                    self.selected = None
                                continue
                            self.handle_property_click(pos)
                            continue
                        if self.canvas_rect().collidepoint(pos):
                            cell = self.screen_to_cell(pos)
                            if self.vent_link_mode:
                                target = self.object_at(pos)
                                current = self.selected_object()
                                if target and target.get("type") == "vent" and current and target is not current:
                                    current.setdefault("links", [])
                                    target.setdefault("links", [])
                                    if target["id"] not in current["links"]:
                                        current["links"].append(target["id"])
                                    if current["id"] not in target["links"]:
                                        target["links"].append(current["id"])
                                    self.set_notice("Vents linked")
                                else:
                                    self.set_notice("You must select a different vent")
                                self.vent_link_mode = False
                            elif self.active_tool:
                                self.add_object(self.active_tool, cell)
                            else:
                                obj = self.object_at(pos)
                                if obj:
                                    self.selected = obj["id"]
                                    self.drag_object = obj
                                    self.drag_offset = (obj.get("x", 0) - cell[0],
                                                        obj.get("y", 0) - cell[1])
                                else:
                                    self.selected = None
                    elif event.button == 2:
                        self.pan_start = (pos, self.pan_x, self.pan_y)
                    elif event.button == 3:
                        if self.canvas_rect().collidepoint(pos):
                            obj = self.object_at(pos)
                            if obj:
                                self.selected = obj["id"]
                                self.set_notice(f"{HAMMER_OBJECTS.get(obj.get('type'), 'Object')}: {obj['id']}")
                    elif event.button == 4:
                        self.grid_size = min(80, self.grid_size + 3)
                    elif event.button == 5:
                        self.grid_size = max(20, self.grid_size - 3)
                if event.type == pyg.MOUSEMOTION:
                    if self.drag_object:
                        cell = self.screen_to_cell(event.pos)
                        self.drag_object["x"] = cell[0] + self.drag_offset[0]
                        self.drag_object["y"] = cell[1] + self.drag_offset[1]
                    if self.pan_start:
                        start, px, py = self.pan_start
                        self.pan_x = px + event.pos[0] - start[0]
                        self.pan_y = py + event.pos[1] - start[1]
                if event.type == pyg.MOUSEBUTTONUP:
                    if event.button == 1:
                        if self.drag_palette and self.canvas_rect().collidepoint(event.pos):
                            self.add_object(self.drag_palette, self.screen_to_cell(event.pos))
                        self.drag_palette = None
                        self.drag_object = None
                    elif event.button == 2:
                        self.pan_start = None
            self.draw()


def run_hammer(target_screen):
    HammerEditor(target_screen).run()
    return "Hammer closed"


def execute_console_command(cmd_str, stars, crewmates, max_stars):
    parts = cmd_str.lower().split()
    if not parts:
        return ""
    cmd = parts[0]
    if cmd == "help":
        return "Available: help, stars, crewmates, clear, clear_crew, version, date, hammer, exit"
    if cmd == "stars":
        return f"Stars: {len(stars)}/{max_stars}"
    if cmd in ("crewmates", "colors"):
        if not crewmates:
            return "No crewmates"
        return f"Crewmates: {len(crewmates)} | " + ", ".join(c.color for c in crewmates)
    if cmd == "clear":
        n = len(stars); stars.clear(); return f"Cleared {n} stars"
    if cmd == "clear_crew":
        n = len(crewmates); crewmates.clear(); return f"Cleared {n} crewmates"
    if cmd == "version":
        return f"Among AI {version}"
    if cmd == "date":
        return datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    if cmd == "hammer":
        return "__OPEN_HAMMER__"
    if cmd == "exit":
        pyg.event.post(pyg.event.Event(pyg.QUIT)); return "Exiting..."
    return f"Unknown: {cmd_str}"


def draw_console(surface, input_text, history, cursor_vis, x, y, w, h, scroll, font):
    surf = pyg.Surface((w, h)); surf.set_alpha(230); surf.fill((15, 15, 15))
    pyg.draw.rect(surf, (80, 80, 80), (0, 0, w, h), 2)
    surf.blit(font.render("Developer Console", True, (150, 150, 150)), (10, 5))
    pyg.draw.line(surf, (60, 60, 60), (5, 25), (w - 5, 25), 1)
    hs = pyg.Surface((w - 20, h - 80)); hs.fill((25, 25, 25))
    pyg.draw.rect(hs, (50, 50, 50), (0, 0, w - 20, h - 80), 1)
    vis = (h - 80) // 25
    start = max(0, len(history) - vis - scroll)
    end = min(len(history), start + vis)
    yo = 5
    for line in history[start:end]:
        c = (255, 255, 255) if line.startswith("]") else (200, 200, 200)
        if "Unknown" in line: c = (255, 100, 100)
        if "Available" in line: c = (100, 255, 100)
        hs.blit(font.render(line, True, c), (5, yo)); yo += 25
    surf.blit(hs, (10, 30))
    iy = h - 35
    pyg.draw.rect(surf, (40, 40, 40), (10, iy, w - 20, 25), 1)
    cur = "_" if cursor_vis else " "
    surf.blit(font.render(f"] {input_text}{cur}", True, (255, 255, 255)), (15, iy + 3))
    hint = pyg.font.Font(None, 16).render(
        "ESC: close | PGUP/PGDN: scroll | ENTER: exec", True, (100, 100, 100))
    surf.blit(hint, (10, h - 15))
    surface.blit(surf, (x, y))


def run_menu(screen):
    """Returns True when the player presses any key to start."""
    pyg.display.set_caption(f"Among AI: {version}")

    icon_path = os.path.join(BASE_DIR, "core", "amongusassets", "icon", "icon_128.png")
    if os.path.exists(icon_path):
        try:
            pyg.display.set_icon(pyg.image.load(icon_path))
        except Exception:
            pass

    logo = None
    for lp in ["AAlight.png", "AA.png"]:
        p = os.path.join(BASE_DIR, "core", "amongusassets", "icon", "dataicon", lp)
        if os.path.exists(p):
            try:
                logo = pyg.transform.scale(pyg.image.load(p), (240, 240))
                break
            except Exception:
                pass

    stars = [Star(start_x=random.randint(0, WINDOW_W)) for _ in range(150)]
    stars += [Star() for _ in range(50)]
    MAX_STARS = 1000

    crewmates = []
    MAX_CREW = 17
    for _ in range(5):
        used = [c.color for c in crewmates]
        if len(used) < MAX_CREW:
            c = EjectedCrewmate(used)
            c.x = random.randint(300, 1500)
            crewmates.append(c)

    console_open = False
    console_input = ""
    console_history = []
    console_scroll = 0
    cursor_vis = True
    cursor_timer = 0

    clock = pyg.time.Clock()
    tiny = pyg.font.Font(None, 20)
    console_font = pyg.font.Font(None, 22)
    press_font = pyg.font.Font(None, 56)

    spawn_timer = 0
    eject_timer = 0
    EJECT_INTERVAL = 300
    date_str = datetime.now().strftime("%d.%m.%Y")
    pulse = 0

    while True:
        for event in pyg.event.get():
            if event.type == pyg.QUIT:
                return False
            if event.type == pyg.KEYDOWN:
                if event.key == pyg.K_ESCAPE:
                    if console_open:
                        console_open = False
                        continue
                    return False
                if event.key == pyg.K_BACKQUOTE or event.key == 96:
                    console_open = not console_open
                    console_input = ""
                    console_scroll = 0
                    continue
                if console_open:
                    if event.key == pyg.K_RETURN:
                        if console_input.strip():
                            console_history.append(f"] {console_input}")
                            result = execute_console_command(
                                console_input, stars, crewmates, MAX_STARS)
                            if result == "__OPEN_HAMMER__":
                                console_history.append("Opening Hammer Editor...")
                                run_hammer(screen)
                                console_history.append("Hammer Editor closed")
                            else:
                                console_history.append(result)
                            console_input = ""
                            console_scroll = 0
                    elif event.key == pyg.K_BACKSPACE:
                        console_input = console_input[:-1]
                    elif event.key == pyg.K_PAGEUP:
                        console_scroll = min(console_scroll + 5, len(console_history))
                    elif event.key == pyg.K_PAGEDOWN:
                        console_scroll = max(console_scroll - 5, 0)
                    elif event.unicode and event.key != 96:
                        console_input += event.unicode
                    continue
                # 🎬 Any other key starts the game with a smooth fade-out
                snapshot = screen.copy()
                for alpha in range(0, 260, 25):
                    screen.blit(snapshot, (0, 0))
                    fade = pyg.Surface((WINDOW_W, WINDOW_H))
                    fade.fill((0, 0, 0))
                    fade.set_alpha(min(alpha, 255))
                    screen.blit(fade, (0, 0))
                    pyg.display.flip()
                    clock.tick(60)
                return True

        cursor_timer += 1
        if cursor_timer >= 30:
            cursor_vis = not cursor_vis
            cursor_timer = 0
        pulse = (pulse + 2) % 360

        spawn_timer += 1
        if spawn_timer >= 3 and len(stars) < MAX_STARS:
            spawn_timer = 0
            for _ in range(random.randint(1, 2)):
                if len(stars) < MAX_STARS:
                    stars.append(Star())

        eject_timer += 1
        if eject_timer >= EJECT_INTERVAL:
            eject_timer = 0
            used = [c.color for c in crewmates]
            if len(used) < MAX_CREW:
                crewmates.append(EjectedCrewmate(used))

        for s in stars[:]:
            s.update()
            if s.is_offscreen():
                stars.remove(s)
        for c in crewmates[:]:
            c.update()
            if c.is_offscreen():
                crewmates.remove(c)

        screen.fill((0, 0, 0))
        for s in stars:
            s.draw(screen)
        for c in crewmates:
            if not c.is_big:
                c.draw(screen)
        for c in crewmates:
            if c.is_big:
                c.draw(screen)

        if logo:
            screen.blit(logo, logo.get_rect(center=(WINDOW_W // 2, 180)))

        # "Press any key"
        alpha = int(180 + 75 * math.sin(math.radians(pulse)))
        ptext = press_font.render("Press any key to start", True, (255, 255, 255))
        ptext.set_alpha(alpha)
        screen.blit(ptext, ptext.get_rect(center=(WINDOW_W // 2, WINDOW_H // 2 + 100)))

        bottom = tiny.render(f"{date_str} | Among AI {version}", True, (60, 60, 60))
        screen.blit(bottom, bottom.get_rect(center=(WINDOW_W // 2, WINDOW_H - 25)))

        if console_open:
            draw_console(screen, console_input, console_history, cursor_vis,
                         560, 50, 800, 400, console_scroll, console_font)

        pyg.display.flip()
        clock.tick(60)


# ═══════════════════════════════════════════════════════════════
# 🎮 GAME
# ═══════════════════════════════════════════════════════════════

WIDTH, HEIGHT = WINDOW_W, WINDOW_H
CELL_SIZE = 90
FPS = 60
SPEED_PX_PER_SEC = 180

RISKY_KILL_CHANCE    = 0.3
TRAITOR_COOLDOWN     = 12.0
FLEE_DURATION        = 15.0
FLEE_SPEED_MULT      = 1.3
PANIC_RADIUS_CELLS   = 6
VOTING_DURATION      = 5.0
RESULTS_DURATION     = 3.0

WHITE, LIGHT_GRAY, GRID_LINE = (255, 255, 255), (220, 220, 220), (180, 180, 180)
BLACK, RED, BLUE = (0, 0, 0), (255, 0, 0), (0, 100, 255)
YELLOW, GREEN, RED_BAR = (255, 215, 0), (50, 200, 80), (220, 40, 40)

PLAYER_COLORS = {
    "red": (220, 40, 50), "blue": (50, 90, 220), "yellow": (240, 220, 50),
    "green": (40, 180, 70), "lime": (150, 230, 60), "pink": (255, 160, 200),
    "purple": (150, 70, 200), "coral": (255, 130, 110), "brown": (130, 80, 50),
    "black": (45, 45, 45), "banana": (245, 220, 130), "gray": (140, 140, 140),
    "cyan": (60, 220, 220), "orange": (255, 140, 50), "tan": (210, 180, 140),
    "white": (235, 235, 235),
}

def get_color(name):
    return PLAYER_COLORS.get(name, (100, 100, 100))

def get_text_color(name):
    c = get_color(name)
    if sum(c) > 600:
        return (60, 60, 60)
    return tuple(max(0, x - 50) for x in c)

# --- Chunks ---
CHUNK_SIZE = 8
WORLD_SEED = 42
WALL_DENSITY = 0.15
SAFE_RADIUS = 4
_wall_cache = {}

def chunk_seed(cx, cy):
    n = WORLD_SEED
    n = (n * 73856093) ^ (cx * 19349663) ^ (cy * 83492791)
    return n & 0xFFFFFFFF

def get_chunk_walls(cx, cy):
    key = (cx, cy)
    if key in _wall_cache:
        return _wall_cache[key]
    rng = random.Random(chunk_seed(cx, cy))
    w = set()
    for iy in range(CHUNK_SIZE):
        for ix in range(CHUNK_SIZE):
            if rng.random() < WALL_DENSITY:
                w.add((cx * CHUNK_SIZE + ix, cy * CHUNK_SIZE + iy))
    _wall_cache[key] = w
    return w

def is_wall_cell(cell):
    cx, cy = cell
    if abs(cx) <= SAFE_RADIUS and abs(cy) <= SAFE_RADIUS:
        return False
    return cell in get_chunk_walls(cx // CHUNK_SIZE, cy // CHUNK_SIZE)

def get_cell_from_pixel(px, py):
    return (int(px // CELL_SIZE), int(py // CELL_SIZE))

def has_los(a, b):
    x0, y0 = a; x1, y1 = b
    dx, dy = abs(x1 - x0), abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    while True:
        if (x0, y0) != a and (x0, y0) != b:
            if is_wall_cell((x0, y0)):
                return False
        if x0 == x1 and y0 == y1:
            return True
        e2 = 2 * err
        if e2 > -dy: err -= dy; x0 += sx
        if e2 < dx:  err += dx; y0 += sy

def a_star(start, goal, max_nodes=3000):
    if start == goal:
        return [start]
    if is_wall_cell(start) or is_wall_cell(goal):
        return None
    def h(a, b):
        return abs(a[0] - b[0]) + abs(a[1] - b[1])
    open_set = [(0, start)]
    came_from, g_score, nodes = {}, {start: 0}, 0
    while open_set and nodes < max_nodes:
        _, cur = heapq.heappop(open_set)
        nodes += 1
        if cur == goal:
            path = [cur]
            while cur in came_from:
                cur = came_from[cur]; path.append(cur)
            return path[::-1]
        x, y = cur
        for dx, dy in [(0, 1), (1, 0), (0, -1), (-1, 0)]:
            nb = (x + dx, y + dy)
            if is_wall_cell(nb):
                continue
            tg = g_score[cur] + 1
            if tg < g_score.get(nb, float('inf')):
                came_from[nb] = cur
                g_score[nb] = tg
                heapq.heappush(open_set, (tg + h(nb, goal), nb))
    return None

def load_sprite_from_atlas(path, x, y, w, h, sw=80):
    if os.path.exists(path):
        atlas = pyg.image.load(path)
        sprite = atlas.subsurface((x, y, w, h))
        return pyg.transform.scale(sprite, (sw, int(h * (sw / w))))
    surf = pyg.Surface((sw, int(sw * 1.28)), pyg.SRCALPHA)
    pyg.draw.circle(surf, RED, (sw // 2, int(sw * 0.64)), sw // 2 - 5)
    return surf

def load_static(path, width=80):
    if os.path.exists(path):
        img = pyg.image.load(path)
        ow, oh = img.get_size()
        return pyg.transform.scale(img, (width, int(oh * (width / ow))))
    surf = pyg.Surface((width, int(width * 1.28)), pyg.SRCALPHA)
    pyg.draw.circle(surf, RED, (width // 2, int(width * 0.64)), width // 2 - 5)
    return surf

# --- Tasks ---
tasks = []

def task_rect_at_cell(cell):
    return pyg.Rect(cell[0] * CELL_SIZE + CELL_SIZE // 2 - 30,
                    cell[1] * CELL_SIZE + CELL_SIZE // 2 - 30, 60, 60)

def add_task_at_cell(cell, task_type):
    if is_wall_cell(cell):
        return None
    for t in tasks:
        if not t["done"] and get_cell_from_pixel(
                t["rect"].centerx, t["rect"].centery) == cell:
            return None
    duration = {"short": 1.0, "middle": random.uniform(5.0, 10.0), "long": 15.0}[task_type]
    name_map = {"short": "Short", "middle": "Medium", "long": "Long"}
    t = {"rect": task_rect_at_cell(cell), "done": False,
         "name": f"{name_map[task_type]} {len(tasks) + 1}",
         "duration": duration, "task_type": task_type,
         "assigned_to": None, "in_progress_by": None,
         "progress": 0.0, "claimants": set(), "fake": False}
    tasks.append(t)
    return t

# --- Spawn colors ---
FIXED_COLORS = ["red", "blue", "yellow", "green"]
RANDOM_POOL = ["lime", "pink", "purple", "coral", "brown", "black",
               "banana", "gray", "cyan", "orange", "tan", "white"]

def build_color_order():
    s = RANDOM_POOL.copy()
    random.shuffle(s)
    return FIXED_COLORS + s[:11]

COLOR_ORDER = build_color_order()
SPAWN_CELLS = [(-1, 0), (1, 0), (0, -1), (0, 1), (-2, -1), (2, -1), (-2, 1), (2, 1),
               (-1, -2), (1, -2), (-1, 2), (1, 2), (0, 0), (-2, 0), (2, 0)]

# --- Player class ---
class Player:
    def __init__(self, name, prefix, start_cell):
        self.name = name
        self.prefix = prefix
        walk_path = os.path.join(BASE_DIR, "core", "amongusassets",
                                 "characters", f"{prefix}_walk.png")
        frames = [(0, 0, 350, 484), (350, 0, 350, 484),
                  (0, 484, 350, 484), (350, 484, 350, 484)]
        self.walk_frames = [load_sprite_from_atlas(walk_path, x, y, w, h, 80)
                            for x, y, w, h in frames]
        self.char_live = load_static(
            os.path.join(BASE_DIR, "core", "amongusassets",
                         "characters", f"{prefix}.png"), 80)
        self.char_dead = load_static(
            os.path.join(BASE_DIR, "core", "amongusassets",
                         "characters", f"{prefix}_dead.png"), 80)
        self.ref_w = self.walk_frames[0].get_width()
        self.ref_h = self.walk_frames[0].get_height()
        self.spawn_cell = start_cell
        self.x, self.y = self.cell_to_pixel(start_cell)
        self.facing = "down"
        self.is_walking = False
        self.is_dead = False
        self.body_gone = False
        self.current_frame = 0
        self.animation_timer = 0
        self.ai_state = "idle"
        self.ai_path = []
        self.ai_target_task = None
        self.score = 0
        self.ai_cooldown = 0.0
        self.current_task_doing = None
        self.task_timer = 0.0
        self.avoided = {}
        self.is_traitor = False
        self.traitor_cooldown = 0.0
        self.fake_mode = False
        self.hunt_target = None
        self.fleeing = False
        self.flee_timer = 0.0
        self.flee_from = None
        self.witnessed = {}

    def cell_to_pixel(self, cell):
        cx, cy = cell
        return (cx * CELL_SIZE + CELL_SIZE // 2 - self.ref_w // 2,
                cy * CELL_SIZE + CELL_SIZE // 2 - self.ref_h // 2)

    def get_cell(self):
        return get_cell_from_pixel(self.x + self.ref_w // 2, self.y + self.ref_h // 2)

    def get_sprite(self):
        if self.is_dead:
            return self.char_dead
        if self.is_walking:
            self.animation_timer += 1
            if self.animation_timer >= 8:
                self.animation_timer = 0
                self.current_frame = (self.current_frame + 1) % len(self.walk_frames)
            sprite = self.walk_frames[self.current_frame]
            if self.facing == "left":
                sprite = pyg.transform.flip(sprite, True, False)
            return sprite
        return self.char_live

players = []

def spawn_player():
    if len(players) >= 15:
        return None
    idx = len(players)
    color = COLOR_ORDER[idx]
    cell = SPAWN_CELLS[idx] if idx < len(SPAWN_CELLS) else (0, 0)
    p = Player(color, color, cell)
    players.append(p)
    print(f"➕ Added {color}")
    return p

def remove_player():
    if len(players) <= 4:
        return None
    p = players.pop()
    abandon_task(p)
    for t in tasks:
        t["claimants"].discard(p.name)
        if t["assigned_to"] == p.name:
            t["assigned_to"] = None
    print(f"➖ Removed {p.name}")
    return p

# --- Camera ---
zoom = 1.5
MIN_ZOOM, MAX_ZOOM = 0.3, 4.0
cam_x = 0
cam_y = 0

def screen_to_world(sx, sy):
    return (cam_x + sx / zoom, cam_y + sy / zoom)

def world_to_screen(wx, wy):
    return ((wx - cam_x) * zoom, (wy - cam_y) * zoom)

mmb_pressed = mmb_moved = False
mmb_start = mmb_cam_start = None
ai_paused = True

BUTTON_SIZE = 70
BUTTON_RECT = pyg.Rect(
    CELL_SIZE // 2 - BUTTON_SIZE // 2,
    CELL_SIZE // 2 - BUTTON_SIZE // 2,
    BUTTON_SIZE, BUTTON_SIZE)

# --- Voting ---
voting_state = "none"
voting_timer = 0.0
voting_votes = {}
voting_results = None

def start_voting():
    global voting_state, voting_timer, voting_votes, voting_results
    if voting_state != "none":
        return
    print("🗳 Voting started!")
    voting_state = "voting"
    voting_timer = VOTING_DURATION
    voting_votes = {}
    voting_results = None
    for p in players:
        if p.is_dead:
            p.body_gone = True
            continue
        p.x, p.y = p.cell_to_pixel(p.spawn_cell)
        p.ai_state = "idle"
        p.ai_path = []
        p.ai_target_task = None
        p.is_walking = False
        p.fleeing = False
        p.flee_timer = 0.0
        p.flee_from = None
        p.hunt_target = None
        p.fake_mode = False
        abandon_task(p)
    for t in tasks:
        if not t["done"]:
            t["in_progress_by"] = None
            t["progress"] = 0.0
            t["fake"] = False
            t["assigned_to"] = None
            t["claimants"] = set()

def compute_votes():
    votes = {}
    for p in players:
        if p.is_dead:
            continue
        if p.witnessed:
            target = max(p.witnessed, key=p.witnessed.get)
            tp = next((x for x in players if x.name == target and not x.is_dead), None)
            if tp:
                weight = min(p.witnessed[target], 3)
                for i in range(weight):
                    votes[f"{p.name}_w{i}"] = target
                continue
        if p.is_traitor:
            innocents = [x for x in players
                         if not x.is_dead and not x.is_traitor and x is not p]
            votes[p.name] = random.choice(innocents).name if innocents else "skip"
            continue
        votes[p.name] = "skip"
    return votes

def tally_votes(votes):
    counts = {}
    for target in votes.values():
        counts[target] = counts.get(target, 0) + 1
    if not counts:
        return None, 0
    max_v = max(counts.values())
    top = [k for k, v in counts.items() if v == max_v]
    if len(top) > 1:
        return None, max_v
    winner = top[0]
    if winner == "skip":
        return None, max_v
    return winner, max_v

def finish_voting():
    global voting_state, voting_timer, voting_votes, voting_results
    if voting_results and voting_results.get("winner"):
        wname = voting_results["winner"]
        wp = next((x for x in players if x.name == wname), None)
        if wp and not wp.is_dead:
            wp.is_dead = True
            wp.body_gone = True
            abandon_task(wp)
            role = "Impostor" if wp.is_traitor else "Crewmate"
            print(f"⚖️ Ejected: {wname} ({role})")
    else:
        print("⚖️ Nobody was ejected")
    voting_state = "none"
    voting_timer = 0.0
    voting_votes = {}
    voting_results = None
    for p in players:
        p.ai_cooldown = 1.0

def update_voting(dt):
    global voting_state, voting_timer, voting_votes, voting_results
    if voting_state == "voting":
        voting_timer -= dt
        if voting_timer <= 0:
            voting_votes = compute_votes()
            winner, count = tally_votes(voting_votes)
            voting_results = {"winner": winner, "count": count, "votes": voting_votes}
            voting_state = "results"
            voting_timer = RESULTS_DURATION
            print(f"🗳 Voting result: {winner}, votes={count}")
    elif voting_state == "results":
        voting_timer -= dt
        if voting_timer <= 0:
            finish_voting()

# --- Helpers ---
def step_towards(player, target_cell, dt, speed_mult=1.0):
    tx, ty = player.cell_to_pixel(target_cell)
    dx, dy = tx - player.x, ty - player.y
    dist = (dx * dx + dy * dy) ** 0.5
    if abs(dx) > abs(dy):
        player.facing = "right" if dx > 0 else "left"
    else:
        player.facing = "down" if dy > 0 else "up"
    step = SPEED_PX_PER_SEC * speed_mult * dt
    if dist <= step:
        player.x, player.y = tx, ty
        player.is_walking = True
        return True
    player.x += (dx / dist) * step
    player.y += (dy / dist) * step
    player.is_walking = True
    return False

def abandon_task(player):
    if player.current_task_doing:
        t = player.current_task_doing
        t["in_progress_by"] = None
        t["progress"] = 0.0
        t["fake"] = False
        t["claimants"].discard(player.name)
        player.current_task_doing = None
    player.ai_target_task = None
    player.ai_path = []
    player.ai_state = "idle"
    player.is_walking = False

def cleanup_dead():
    alive = {p.name for p in players if not p.is_dead}
    for t in tasks:
        if t["done"]:
            continue
        if t["assigned_to"] and t["assigned_to"] not in alive:
            t["assigned_to"] = None
        if t["in_progress_by"] and t["in_progress_by"] not in alive:
            t["in_progress_by"] = None
            t["progress"] = 0.0
            t["fake"] = False
        t["claimants"] &= alive

def can_report_corpse(player):
    pcell = player.get_cell()
    for other in players:
        if other is player or not other.is_dead or other.body_gone:
            continue
        ocell = other.get_cell()
        if abs(ocell[0] - pcell[0]) + abs(ocell[1] - pcell[1]) > 8:
            continue
        if not has_los(pcell, ocell):
            continue
        near = [p for p in players if p is not player and not p.is_dead
                and abs(p.get_cell()[0] - ocell[0]) + abs(p.get_cell()[1] - ocell[1]) <= 3]
        if near:
            continue
        return other
    return None

# --- Impostor ---
def traitor_can_kill(traitor, others):
    tcell = traitor.get_cell()
    victim = None
    for o in others:
        if o.is_dead or o.is_traitor or o.fleeing:
            continue
        ocell = o.get_cell()
        if abs(ocell[0] - tcell[0]) + abs(ocell[1] - tcell[1]) <= 1:
            victim = o
            break
    if victim is None:
        return None, []
    witnesses = [o for o in others
                 if o is not victim and not o.is_dead and not o.is_traitor
                 and has_los(o.get_cell(), tcell)]
    # 🎲 RISK: if witnesses are nearby, kill only with RISKY_KILL_CHANCE probability
    if witnesses and random.random() > RISKY_KILL_CHANCE:
        return None, []
    return victim, witnesses

def do_kill(traitor, victim, witnesses, others):
    victim.is_dead = True
    victim.fleeing = False
    abandon_task(victim)
    traitor.traitor_cooldown = TRAITOR_COOLDOWN
    traitor.ai_state = "idle"
    traitor.ai_path = []
    traitor.hunt_target = None
    print(f"🔪 {traitor.name} killed {victim.name}! Witnesses: {len(witnesses)}")

    tcell = traitor.get_cell()
    for w in witnesses:
        w.fleeing = True
        w.flee_timer = FLEE_DURATION
        w.flee_from = tcell
        w.witnessed[traitor.name] = w.witnessed.get(traitor.name, 0) + 1
        abandon_task(w)
        w.ai_cooldown = 0.0
        print(f"🏃 {w.name} witnessed a kill and is fleeing!")

    for other in others:
        if other is victim or other.is_dead or other.is_traitor or other.fleeing:
            continue
        if other in witnesses:
            continue
        odist = abs(other.get_cell()[0] - tcell[0]) + abs(other.get_cell()[1] - tcell[1])
        if odist > PANIC_RADIUS_CELLS:
            continue
        near_wit = any(has_los(other.get_cell(), w.get_cell()) for w in witnesses)
        if not near_wit:
            continue
        other.fleeing = True
        other.flee_timer = FLEE_DURATION * 0.8
        other.flee_from = tcell
        abandon_task(other)
        print(f"😱 {other.name} panicked")

    cleanup_dead()

# --- Crewmate AI ---
def decide_task_crew(player, others):
    cur_cell = player.get_cell()
    best_task, best_score, best_path = None, float('-inf'), None
    for task in tasks:
        if task["done"] or id(task) in player.avoided:
            continue
        if task["in_progress_by"] and task["in_progress_by"] != player.name:
            continue
        if task["assigned_to"] and task["assigned_to"] != player.name:
            assigned_other = next((o for o in others if o.name == task["assigned_to"]), None)
            if assigned_other and not assigned_other.is_dead:
                busy = (assigned_other.ai_target_task is task
                        or assigned_other.current_task_doing is task)
                if busy and has_los(cur_cell, assigned_other.get_cell()):
                    continue
            else:
                task["assigned_to"] = None
        task_cell = get_cell_from_pixel(task["rect"].centerx, task["rect"].centery)
        if abs(task_cell[0] - cur_cell[0]) + abs(task_cell[1] - cur_cell[1]) > 40:
            continue
        path = a_star(cur_cell, task_cell)
        if path is None or len(path) < 2:
            continue
        score = 20 - len(path)
        if score > best_score:
            best_score, best_task, best_path = score, task, path
    return best_task, best_path

def wander_crew(player):
    cur = player.get_cell()
    for _ in range(6):
        off = (random.randint(-5, 5), random.randint(-5, 5))
        wcell = (cur[0] + off[0], cur[1] + off[1])
        if is_wall_cell(wcell):
            continue
        path = a_star(cur, wcell, max_nodes=300)
        if path and len(path) > 1:
            player.ai_path = path[1:]
            player.ai_state = "walking"
            player.ai_target_task = None
            return True
    return False

def update_crewmate_ai(player, others, dt):
    for tid in list(player.avoided.keys()):
        player.avoided[tid] -= dt
        if player.avoided[tid] <= 0:
            del player.avoided[tid]

    if player.is_dead:
        abandon_task(player)
        return

    if player.fleeing:
        player.flee_timer -= dt
        if player.flee_timer <= 0:
            player.fleeing = False
            player.flee_from = None
            player.ai_cooldown = 1.0
            player.ai_state = "idle"
            player.is_walking = False
            return
        if player.flee_from:
            cur = player.get_cell()
            dx = cur[0] - player.flee_from[0]
            dy = cur[1] - player.flee_from[1]
            if dx == 0 and dy == 0:
                dx, dy = random.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
            if abs(dx) >= abs(dy):
                d = (1 if dx > 0 else -1, 0)
            else:
                d = (0, 1 if dy > 0 else -1)
            nxt = (cur[0] + d[0], cur[1] + d[1])
            if is_wall_cell(nxt):
                for alt in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                    n2 = (cur[0] + alt[0], cur[1] + alt[1])
                    if not is_wall_cell(n2):
                        nxt = n2
                        break
                else:
                    return
            step_towards(player, nxt, dt, FLEE_SPEED_MULT)
        return

    if player.current_task_doing is None:
        corpse = can_report_corpse(player)
        if corpse:
            ccell = corpse.get_cell()
            pcell = player.get_cell()
            dist = abs(ccell[0] - pcell[0]) + abs(ccell[1] - pcell[1])
            if dist <= 1:
                start_voting()
                return
            path = a_star(pcell, ccell)
            if path and len(path) > 1:
                player.ai_path = path[1:]
                player.ai_state = "walking"
                player.ai_target_task = None
                step_towards(player, player.ai_path[0], dt)
                return

    if player.current_task_doing is not None:
        task = player.current_task_doing
        player.task_timer -= dt
        task["progress"] = 1.0 - max(0, player.task_timer) / task["duration"]
        if player.task_timer <= 0:
            task["done"] = True
            task["in_progress_by"] = None
            task["progress"] = 1.0
            task["claimants"] = set()
            player.score += 20
            print(f"✅ {player.name}: {task['name']} +20")
            player.current_task_doing = None
            player.ai_state = "idle"
        player.is_walking = False
        return

    cur_cell = player.get_cell()
    for task in tasks:
        if task["done"]:
            continue
        tcell = get_cell_from_pixel(task["rect"].centerx, task["rect"].centery)
        if tcell != cur_cell:
            continue
        if task["in_progress_by"] and task["in_progress_by"] != player.name:
            continue
        if task["in_progress_by"] == player.name:
            continue
        if len(task["claimants"]) > 1:
            winner = random.choice(list(task["claimants"]))
            if winner != player.name:
                task["claimants"].discard(player.name)
                player.avoided[id(task)] = 3.0
                player.ai_state = "idle"
                player.ai_path = []
                player.ai_target_task = None
                player.ai_cooldown = 0.5
                return
            task["claimants"] = {player.name}
        task["in_progress_by"] = player.name
        task["assigned_to"] = player.name
        task["claimants"] = {player.name}
        task["progress"] = 0.0
        player.current_task_doing = task
        player.task_timer = task["duration"]
        return

    if player.ai_target_task is not None and not player.ai_target_task["done"]:
        assigned = player.ai_target_task["assigned_to"]
        if assigned and assigned != player.name:
            other = next((o for o in others if o.name == assigned), None)
            if other and has_los(cur_cell, other.get_cell()):
                player.avoided[id(player.ai_target_task)] = 15.0
                player.ai_target_task["claimants"].discard(player.name)
                player.ai_state = "idle"
                player.ai_path = []
                player.ai_target_task = None
                player.ai_cooldown = 0.5
                return

    if player.ai_state == "idle":
        if player.ai_cooldown > 0:
            player.ai_cooldown -= dt
            player.is_walking = False
            return
        task, path = decide_task_crew(player, others)
        if path and len(path) > 1:
            if task["assigned_to"] is None:
                task["assigned_to"] = player.name
            task["claimants"].add(player.name)
            player.ai_path = path[1:]
            player.ai_target_task = task
            player.ai_state = "walking"
            return
        if wander_crew(player):
            return
        player.ai_cooldown = 2.0
        player.is_walking = False
        return

    if player.ai_state == "walking" and player.ai_path:
        target = player.ai_path[0]
        if step_towards(player, target, dt):
            player.ai_path.pop(0)
            if not player.ai_path:
                player.ai_state = "idle"
                player.ai_target_task = None
                player.is_walking = False

# --- Impostor AI ---
def update_traitor_ai(player, others, dt):
    if player.is_dead:
        abandon_task(player)
        return

    player.traitor_cooldown = max(0.0, player.traitor_cooldown - dt)

    if player.current_task_doing is not None:
        task = player.current_task_doing
        player.task_timer -= dt
        task["progress"] = 1.0 - max(0, player.task_timer) / task["duration"]
        if player.task_timer <= 0:
            task["in_progress_by"] = None
            task["fake"] = False
            task["progress"] = 0.0
            player.current_task_doing = None
            player.ai_state = "idle"
            player.ai_cooldown = 1.5
        player.is_walking = False
        return

    if player.traitor_cooldown <= 0:
        victim, witnesses = traitor_can_kill(player, others)
        if victim:
            do_kill(player, victim, witnesses, others)
            return

    if player.ai_state == "idle":
        if player.ai_cooldown > 0:
            player.ai_cooldown -= dt
            player.is_walking = False
            return

        tcell = player.get_cell()
        best_v, best_d = None, 12
        for o in others:
            if o.is_dead or o.is_traitor or o.fleeing:
                continue
            ocell = o.get_cell()
            d = abs(ocell[0] - tcell[0]) + abs(ocell[1] - tcell[1])
            if d <= 1 or d >= best_d:
                continue
            w_count = sum(1 for w in others
                          if w is not o and not w.is_dead and not w.is_traitor
                          and has_los(ocell, w.get_cell()))
            if w_count == 0:
                best_v, best_d = o, d

        if best_v:
            path = a_star(tcell, best_v.get_cell())
            if path and len(path) > 1:
                player.ai_path = path[1:]
                player.ai_state = "walking"
                player.hunt_target = best_v
                player.fake_mode = False
                return

        available = [t for t in tasks if not t["done"] and t["in_progress_by"] is None]
        if available:
            task = random.choice(available)
            tgt = get_cell_from_pixel(task["rect"].centerx, task["rect"].centery)
            path = a_star(tcell, tgt)
            if path and len(path) > 1:
                player.ai_path = path[1:]
                player.ai_target_task = task
                player.ai_state = "walking"
                player.fake_mode = True
                return

        wander_crew(player)
        return

    if player.ai_state == "walking" and player.ai_path:
        target = player.ai_path[0]
        if step_towards(player, target, dt):
            player.ai_path.pop(0)
            if not player.ai_path:
                player.ai_state = "idle"
                if player.fake_mode and player.ai_target_task:
                    task = player.ai_target_task
                    task["in_progress_by"] = player.name
                    task["fake"] = True
                    task["progress"] = 0.0
                    player.current_task_doing = task
                    player.task_timer = task["duration"] * 0.6
                player.ai_target_task = None
                player.fake_mode = False
                player.hunt_target = None
                player.is_walking = False

# --- Victory ---
def check_win():
    alive = [p for p in players if not p.is_dead]
    traitors = [p for p in alive if p.is_traitor]
    crew = [p for p in alive if not p.is_traitor]
    if traitors and not crew:
        return "traitor"
    if not traitors and alive:
        return "crew"
    if traitors and len(traitors) >= len(crew):
        return "traitor"
    if tasks and all(t["done"] for t in tasks):
        return "crew"
    return None

# --- Mouse input ---
def get_player_at_screen_pos(pos):
    wx, wy = screen_to_world(pos[0], pos[1])
    for p in reversed(players):
        if p.x <= wx <= p.x + p.ref_w and p.y <= wy <= p.y + p.ref_h:
            return p
    return None

def toggle_traitor(p):
    p.is_traitor = not p.is_traitor
    abandon_task(p)
    p.traitor_cooldown = 2.0
    p.ai_cooldown = 0.5
    print(f"{'🎭' if p.is_traitor else '👤'} {p.name} → {'Impostor' if p.is_traitor else 'Crewmate'}")

def admin_kill(p):
    p.is_dead = True
    p.fleeing = False
    abandon_task(p)
    cleanup_dead()
    print(f"💀 {p.name} was killed (admin)")

def add_task_at_screen(pos, task_type):
    wx, wy = screen_to_world(pos[0], pos[1])
    cell = (int(wx // CELL_SIZE), int(wy // CELL_SIZE))
    if is_wall_cell(cell):
        print(f"❌ Wall at {cell}")
        return
    t = add_task_at_cell(cell, task_type)
    if t is None:
        print(f"❌ A task already exists at {cell}")
    else:
        print(f"➕ {t['name']} at {cell} ({t['duration']:.1f}s)")
        for p in players:
            if p.ai_state == "idle":
                p.ai_cooldown = 0

# --- Rendering ---
def draw_world(surface):
    left = int(cam_x // CELL_SIZE) - 1
    top = int(cam_y // CELL_SIZE) - 1
    right = int((cam_x + WIDTH / zoom) // CELL_SIZE) + 1
    bottom = int((cam_y + HEIGHT / zoom) // CELL_SIZE) + 1
    cs = CELL_SIZE * zoom
    for cy in range(top, bottom + 1):
        for cx in range(left, right + 1):
            sx = (cx * CELL_SIZE - cam_x) * zoom
            sy = (cy * CELL_SIZE - cam_y) * zoom
            color = WHITE if (cx + cy) % 2 == 0 else LIGHT_GRAY
            pyg.draw.rect(surface, color, (sx, sy, cs, cs))
            pyg.draw.rect(surface, GRID_LINE, (sx, sy, cs, cs), 1)
            if is_wall_cell((cx, cy)):
                pyg.draw.rect(surface, BLACK, (sx, sy, cs, cs))

# ═══════════════════════════════════════════════════════════════
# 🚀 MAIN GAME LOOP
# ═══════════════════════════════════════════════════════════════

def run_game():
    global cam_x, cam_y, zoom, mmb_pressed, mmb_moved, mmb_start, mmb_cam_start, ai_paused
    global voting_state, voting_timer, voting_votes, voting_results

    # Reset
    players.clear()
    tasks.clear()
    zoom = 1.5
    ai_paused = True
    mmb_pressed = False
    mmb_moved = False
    mmb_start = None
    mmb_cam_start = None
    voting_state = "none"
    voting_timer = 0.0
    voting_votes = {}
    voting_results = None

    for _ in range(4):
        spawn_player()
    add_task_at_cell((4, 4), "short")
    add_task_at_cell((-5, 3), "middle")
    add_task_at_cell((6, -4), "long")

    cam_x = players[0].x + players[0].ref_w // 2 - WIDTH / (2 * zoom)
    cam_y = players[0].y + players[0].ref_h // 2 - HEIGHT / (2 * zoom)

    font = pyg.font.Font(None, 24)
    font_big = pyg.font.Font(None, 48)
    font_win = pyg.font.Font(None, 120)

    clock = pyg.time.Clock()
    running = True
    winner = None

    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)

        for event in pyg.event.get():
            if event.type == pyg.QUIT:
                return
            if event.type == pyg.KEYDOWN:
                if event.key == pyg.K_ESCAPE:
                    return
                if event.key == pyg.K_SPACE and voting_state == "none":
                    for p in players:
                        p.is_dead = not p.is_dead
                    cleanup_dead()
                    print("💀 Death state toggled")
                elif event.key == pyg.K_j:
                    ai_paused = not ai_paused
                    print(f"⏸ AI paused: {ai_paused}")
                elif event.key == pyg.K_e and voting_state == "none":
                    spawn_player()
                elif event.key == pyg.K_q and voting_state == "none":
                    remove_player()

            if event.type == pyg.MOUSEBUTTONDOWN:
                if event.button == 2:
                    mmb_pressed = True
                    mmb_moved = False
                    mmb_start = event.pos
                    mmb_cam_start = (cam_x, cam_y)
                elif voting_state == "none":
                    wx, wy = screen_to_world(event.pos[0], event.pos[1])
                    if event.button == 1 and BUTTON_RECT.collidepoint(wx, wy):
                        start_voting()
                    elif event.button == 1:
                        clicked = get_player_at_screen_pos(event.pos)
                        if clicked and not clicked.is_dead:
                            toggle_traitor(clicked)
                        elif not clicked:
                            add_task_at_screen(event.pos, "short")
                    elif event.button == 3:
                        clicked = get_player_at_screen_pos(event.pos)
                        if clicked and not clicked.is_dead:
                            admin_kill(clicked)
                        elif not clicked:
                            add_task_at_screen(event.pos, "long")

            if event.type == pyg.MOUSEMOTION and mmb_pressed:
                if abs(event.pos[0] - mmb_start[0]) + abs(event.pos[1] - mmb_start[1]) > 5:
                    mmb_moved = True
                if mmb_moved:
                    dxs = event.pos[0] - mmb_start[0]
                    dys = event.pos[1] - mmb_start[1]
                    cam_x = mmb_cam_start[0] - dxs / zoom
                    cam_y = mmb_cam_start[1] - dys / zoom

            if event.type == pyg.MOUSEBUTTONUP and event.button == 2:
                if not mmb_moved and voting_state == "none":
                    add_task_at_screen(event.pos, "middle")
                mmb_pressed = False

            if event.type == pyg.MOUSEWHEEL:
                mx, my = pyg.mouse.get_pos()
                wx, wy = screen_to_world(mx, my)
                factor = 1.15 if event.y > 0 else 0.87
                zoom = max(MIN_ZOOM, min(MAX_ZOOM, zoom * factor))
                cam_x = wx - mx / zoom
                cam_y = wy - my / zoom

        if voting_state != "none":
            update_voting(dt)
        elif not ai_paused:
            cleanup_dead()
            for player in players:
                others = [o for o in players if o is not player and not o.is_dead]
                if player.is_traitor:
                    update_traitor_ai(player, others, dt)
                else:
                    update_crewmate_ai(player, others, dt)
            winner = check_win()

        # --- Rendering ---
        screen.fill(WHITE)
        draw_world(screen)

        for task in tasks:
            sx, sy = world_to_screen(task["rect"].x, task["rect"].y)
            sw = task["rect"].w * zoom
            sh = task["rect"].h * zoom
            if sx + sw < 0 or sy + sh < 0 or sx > WIDTH or sy > HEIGHT:
                continue
            color = GREEN if task["done"] else YELLOW
            pyg.draw.rect(screen, color, (sx, sy, sw, sh),
                          border_radius=int(8 * zoom))
            if task["assigned_to"]:
                p = next((o for o in players if o.name == task["assigned_to"]), None)
                if p and p.is_traitor:
                    border = (150, 0, 100)
                elif p:
                    border = get_color(p.name)
                else:
                    border = BLACK
            else:
                border = BLACK
            pyg.draw.rect(screen, border, (sx, sy, sw, sh),
                          max(1, int(3 * zoom)), border_radius=int(8 * zoom))
            if task["in_progress_by"] and not task["done"]:
                bh = max(2, int(6 * zoom))
                py_ = sy - bh - int(4 * zoom)
                pyg.draw.rect(screen, (80, 80, 80), (sx, py_, sw, bh))
                bar = RED_BAR if task["fake"] else GREEN
                pyg.draw.rect(screen, bar, (sx, py_, sw * task["progress"], bh))
            if zoom > 0.5:
                screen.blit(font.render(f"{task['duration']:.0f}s", True, BLACK),
                            (sx + int(4 * zoom), sy + int(4 * zoom)))

        # Voting button
        btn_cx, btn_cy = world_to_screen(BUTTON_RECT.centerx, BUTTON_RECT.centery)
        btn_r = int(BUTTON_SIZE * zoom / 2)
        if btn_r > 3:
            pyg.draw.circle(screen, (200, 30, 30),
                            (int(btn_cx), int(btn_cy)), btn_r)
            pyg.draw.circle(screen, (100, 0, 0),
                            (int(btn_cx), int(btn_cy)), btn_r, max(1, int(2 * zoom)))
            if zoom > 0.5:
                ex = font_big.render("!", True, (255, 255, 255))
                screen.blit(ex, (int(btn_cx - ex.get_width() // 2),
                                 int(btn_cy - ex.get_height() // 2)))

        # Paths
        for p in players:
            if p.is_dead:
                continue
            col = (180, 0, 60) if p.is_traitor else get_color(p.name)
            for cell in p.ai_path:
                wx = cell[0] * CELL_SIZE + CELL_SIZE // 2
                wy = cell[1] * CELL_SIZE + CELL_SIZE // 2
                sx, sy = world_to_screen(wx, wy)
                pyg.draw.circle(screen, col, (int(sx), int(sy)),
                                max(2, int(4 * zoom)))

        # Players
        for p in players:
            if p.is_dead and p.body_gone:
                continue
            sprite = p.get_sprite()
            sx, sy = world_to_screen(p.x, p.y)
            if abs(zoom - 1.0) < 0.01:
                screen.blit(sprite, (sx, sy))
                cx_mid = sx + sprite.get_width() // 2
            else:
                w = max(1, int(sprite.get_width() * zoom))
                h = max(1, int(sprite.get_height() * zoom))
                scaled = pyg.transform.scale(sprite, (w, h))
                screen.blit(scaled, (sx, sy))
                cx_mid = sx + w // 2
            if p.is_dead:
                lbl_col = (60, 180, 60)
            elif p.is_traitor:
                lbl_col = (200, 0, 40)
            else:
                lbl_col = get_text_color(p.name)
            lbl_txt = f"🎭{p.name}" if p.is_traitor and not p.is_dead else p.name
            lbl = font.render(lbl_txt, True, lbl_col)
            screen.blit(lbl, (cx_mid - lbl.get_width() // 2, sy - 18))

        # UI
        done_count = sum(1 for t in tasks if t["done"])
        traitor_count = sum(1 for p in players if p.is_traitor and not p.is_dead)
        screen.blit(font.render(
            f"Players: {len(players)}/15 | Impostors: {traitor_count} | "
            f"Tasks: {done_count}/{len(tasks)} | Zoom: {zoom:.2f}x | "
            f"{'⏸ PAUSED' if ai_paused else ''} "
            f"{'🗳 VOTING' if voting_state != 'none' else ''}",
            True, BLACK), (10, 10))

        for i, p in enumerate(players):
            if p.is_dead:
                col = (60, 180, 60)
            elif p.is_traitor:
                col = (200, 0, 40)
            else:
                col = get_text_color(p.name)
            marker = "🎭" if p.is_traitor and not p.is_dead else "💀" if p.is_dead else ""
            screen.blit(font.render(f"{marker}{p.name}: {p.score}", True, col),
                        (WIDTH - 180, 10 + i * 22))

        screen.blit(font.render(
            "LMB=task/impostor | RMB=task/kill | MMB=medium task/pan | "
            "Wheel=zoom | J=pause | E/Q=add/remove player | Space=toggle death | ESC=menu",
            True, BLACK), (10, HEIGHT - 30))

        # Voting
        if voting_state != "none":
            ov = pyg.Surface((WIDTH, HEIGHT), pyg.SRCALPHA)
            ov.fill((0, 0, 0, 120))
            screen.blit(ov, (0, 0))
            pw, ph = 600, 480
            px = (WIDTH - pw) // 2
            py_ = (HEIGHT - ph) // 2
            pyg.draw.rect(screen, (240, 240, 240), (px, py_, pw, ph))
            pyg.draw.rect(screen, BLACK, (px, py_, pw, ph), 3)
            title = "🗳 VOTING" if voting_state == "voting" else "⚖️ RESULTS"
            screen.blit(font_big.render(title, True, BLACK), (px + 20, py_ + 15))
            if voting_state == "voting":
                screen.blit(font.render(
                    f"Time left: {voting_timer:.1f}s", True, BLACK),
                    (px + 20, py_ + 70))
            else:
                y = py_ + 70
                if voting_results:
                    for voter, target in voting_results["votes"].items():
                        v_name = voter.split("_w")[0]
                        col = get_text_color(v_name)
                        screen.blit(font.render(f"{v_name} → {target}", True, col),
                                    (px + 40, y))
                        y += 24
                    if voting_results.get("winner"):
                        w = voting_results["winner"]
                        screen.blit(font_big.render(f"Ejected: {w}", True, (180, 0, 0)),
                                    (px + 20, py_ + ph - 60))
                    else:
                        screen.blit(font_big.render("Nobody was ejected", True, BLACK),
                                    (px + 20, py_ + ph - 60))

        # Victory
        if winner and voting_state == "none":
            ov = pyg.Surface((WIDTH, HEIGHT), pyg.SRCALPHA)
            ov.fill((0, 0, 0, 200))
            screen.blit(ov, (0, 0))
            if winner == "crew":
                msg, col = "CREWMATES WIN!", (60, 220, 80)
            else:
                msg, col = "IMPOSTORS WIN!", (220, 40, 40)
            t = font_win.render(msg, True, col)
            screen.blit(t, t.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 40)))
            hint2 = font_big.render("The game will close in 4 seconds...",
                                    True, (200, 200, 200))
            screen.blit(hint2, hint2.get_rect(center=(WIDTH // 2, HEIGHT // 2 + 80)))
            pyg.display.flip()
            pyg.time.wait(4000)
            return

        pyg.display.flip()


# ═══════════════════════════════════════════════════════════════
# 🚀 ENTRY POINT
# ═══════════════════════════════════════════════════════════════

def main():
    global screen
    pyg.init()
    screen = pyg.display.set_mode((WINDOW_W, WINDOW_H), pyg.FULLSCREEN)

    if not run_menu(screen):
        pyg.quit()
        return

    run_game()
    pyg.quit()


if __name__ == "__main__":
    main()
