"""Original ink drawings and smooth joint animation; no generated code is executed."""
from __future__ import annotations
from functools import lru_cache
import math
import os
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

INK = (28, 31, 34, 255)
PAPER = (253, 252, 248)
ACCENT = (255, 216, 75, 255)
VERSION = "ink-motion-v2-svg"

@lru_cache(maxsize=64)
def font(size, bold=False):
    candidates = [os.getenv("DOODLE_FONT", "")]
    candidates += ["/usr/share/fonts/truetype/dejavu/DejaVuSans" + ("-Bold" if bold else "") + ".ttf",
                   "DejaVuSans.ttf"]
    for path in candidates:
        if path:
            try:
                return ImageFont.truetype(path, max(8, int(size)))
            except OSError:
                pass
    return ImageFont.load_default(size=max(8, int(size)))

class Pen:
    """Draw in a 100-unit square and antialias once, keeping every ink stroke stable."""
    def __init__(self, size, supersample=2):
        self.size = int(size)
        self.scale = self.size * supersample / 100
        self.image = Image.new("RGBA", (self.size * supersample,) * 2)
        self.draw = ImageDraw.Draw(self.image)
    def xy(self, points):
        return [(round(x * self.scale), round(y * self.scale)) for x, y in points]
    def line(self, points, width=1.25, color=INK):
        self.draw.line(self.xy(points), fill=color, width=max(1, round(width * self.scale)), joint="curve")
    def ellipse(self, box, fill=None, width=1.2, color=INK):
        self.draw.ellipse(tuple(round(v * self.scale) for v in box), fill=fill,
                          outline=color, width=max(1, round(width * self.scale)))
    def poly(self, points, fill=None, width=1.2):
        if fill:
            self.draw.polygon(self.xy(points), fill=fill)
        self.line(list(points) + [points[0]], width)
    def hatch(self, points, spacing=4):
        mask = Image.new("L", self.image.size)
        ImageDraw.Draw(mask).polygon(self.xy(points), fill=100)
        ink = Image.new("RGBA", self.image.size)
        draw = ImageDraw.Draw(ink)
        step = max(3, int(spacing * self.scale))
        for x in range(-self.image.width, self.image.width * 2, step):
            draw.line((x, self.image.height, x + self.image.width, 0),
                      fill=INK, width=max(1, round(.45 * self.scale)))
        alpha = Image.composite(ink.getchannel("A"), Image.new("L", ink.size), mask)
        ink.putalpha(alpha)
        self.image.alpha_composite(ink)
        self.draw = ImageDraw.Draw(self.image)
    def path(self, data, width=1.3):
        """Read numeric SVG path data, including shorthand curves and elliptical arcs."""
        if not isinstance(data, str) or len(data) > 2500 or not re.fullmatch(
                r"[MmLlHhVvCcSsQqTtAaZz0-9eE.,+\s-]+", data):
            raise ValueError("Only numeric SVG path data is supported")
        pattern = r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?"
        if re.sub(r"[\s,]", "", re.sub(pattern, "", data)):
            raise ValueError("Invalid SVG path token")
        tokens = re.findall(pattern, data)
        cursor = 0
        point = origin = (0., 0.)
        command = previous = None
        cubic_control = quadratic_control = point

        def curve(controls):
            sampled = []
            n = len(controls) - 1
            for index in range(25):
                t = index / 24
                sampled.append(tuple(sum(math.comb(n,k)*(1-t)**(n-k)*t**k*controls[k][axis]
                                         for k in range(n+1)) for axis in range(2)))
            self.line(sampled, width)

        while cursor < len(tokens):
            if tokens[cursor].isalpha():
                command = tokens[cursor]
                cursor += 1
            if command is None:
                raise ValueError("A drawing path needs a command")
            op = command.upper()
            relative = command.islower()
            if previous is None and op != "M":
                raise ValueError("A drawing path must begin with M")
            if op == "Z":
                self.line([point, origin], width)
                point = origin
                previous = op
                command = None
                continue
            count = {"M":2, "L":2, "H":1, "V":1, "C":6, "S":4,
                     "Q":4, "T":2, "A":7}.get(op)
            if count is None or cursor + count > len(tokens):
                raise ValueError("Incomplete drawing path command")
            try:
                values = [float(v) for v in tokens[cursor:cursor+count]]
            except ValueError as exc:
                raise ValueError("Incomplete drawing path coordinates") from exc
            if any(not math.isfinite(v) or abs(v) > (36000 if op=="A" and i==2 else 300)
                   for i,v in enumerate(values)):
                raise ValueError("Drawing coordinates outside canvas limits")
            cursor += count
            if op in ("H","V"):
                end = ((point[0]+values[0] if relative else values[0], point[1]) if op=="H"
                       else (point[0], point[1]+values[0] if relative else values[0]))
                self.line([point,end], width)
            elif op == "A":
                rx, ry, rotation, large, sweep, x, y = values
                if large not in (0,1) or sweep not in (0,1):
                    raise ValueError("Arc flags must be zero or one")
                end = (x+point[0],y+point[1]) if relative else (x,y)
                rx, ry = abs(rx), abs(ry)
                if point == end:
                    previous = op
                    point = end
                    continue
                if rx < 1e-6 or ry < 1e-6:
                    self.line([point,end], width)
                else:
                    phi = math.radians(rotation % 360)
                    cosine, sine = math.cos(phi), math.sin(phi)
                    dx,dy = (point[0]-end[0])/2,(point[1]-end[1])/2
                    xp,yp = cosine*dx+sine*dy,-sine*dx+cosine*dy
                    factor = xp*xp/(rx*rx)+yp*yp/(ry*ry)
                    if factor>1:
                        rx*=math.sqrt(factor)
                        ry*=math.sqrt(factor)
                    denominator = rx*rx*yp*yp+ry*ry*xp*xp
                    numerator = max(0.,rx*rx*ry*ry-denominator)
                    sign = -1 if large==sweep else 1
                    factor = sign*math.sqrt(numerator/denominator) if denominator else 0.
                    cxp,cyp = factor*rx*yp/ry,-factor*ry*xp/rx
                    center = (cosine*cxp-sine*cyp+(point[0]+end[0])/2,
                              sine*cxp+cosine*cyp+(point[1]+end[1])/2)
                    u = ((xp-cxp)/rx,(yp-cyp)/ry)
                    v = ((-xp-cxp)/rx,(-yp-cyp)/ry)
                    start = math.atan2(u[1],u[0])
                    delta = math.atan2(u[0]*v[1]-u[1]*v[0],u[0]*v[0]+u[1]*v[1])
                    if not sweep and delta>0:
                        delta-=2*math.pi
                    elif sweep and delta<0:
                        delta+=2*math.pi
                    sampled=[]
                    steps=max(12,math.ceil(abs(delta)*12))
                    for index in range(steps+1):
                        angle=start+delta*index/steps
                        x,y=rx*math.cos(angle),ry*math.sin(angle)
                        sampled.append((center[0]+cosine*x-sine*y,center[1]+sine*x+cosine*y))
                    sampled[0],sampled[-1]=point,end
                    self.line(sampled,width)
            else:
                pairs=list(zip(values[::2],values[1::2]))
                if relative:
                    pairs=[(x+point[0],y+point[1]) for x,y in pairs]
                end=pairs[-1]
                if op=="M":
                    origin=end
                    command="l" if relative else "L"
                elif op=="L":
                    self.line([point,end],width)
                elif op in ("C","S"):
                    if op=="S":
                        reflected=(2*point[0]-cubic_control[0],2*point[1]-cubic_control[1]) if previous in ("C","S") else point
                        pairs=[reflected]+pairs
                    curve([point]+pairs)
                    cubic_control=pairs[-2]
                elif op in ("Q","T"):
                    if op=="T":
                        reflected=(2*point[0]-quadratic_control[0],2*point[1]-quadratic_control[1]) if previous in ("Q","T") else point
                        pairs=[reflected]+pairs
                    curve([point]+pairs)
                    quadratic_control=pairs[0]
            point=end
            previous=op
    def finish(self):
        return self.image.resize((self.size, self.size), Image.Resampling.LANCZOS)

@lru_cache(maxsize=192)
def icon(kind, size, paths=()):
    p = Pen(size)
    if kind == "book":
        p.poly([(24,17),(68,12),(80,22),(80,84),(35,92),(24,84)], (255,255,255,255))
        p.poly([(24,17),(35,27),(80,22),(68,12)])
        p.line([(35,27),(35,92)])
        p.line([(39,32),(74,28),(74,78),(39,84),(39,32)])
        for y in (34,40,46,52):
            p.line([(45,y),(66,y-3)], .65)
        for y in (86,89):
            p.line([(39,y),(76,y-7)], .5)
        p.hatch([(24,20),(32,29),(32,87),(24,82)], 3)
        p.path("M56 81 L56 94 L61 89 L65 92 L65 80")
    elif kind == "open_book":
        p.path("M12 25 Q34 16 50 30 Q70 16 89 25 L89 78 Q67 68 50 82 Q31 68 12 78 Z")
        p.path("M50 30 L50 82 M8 30 L8 83 Q30 75 50 87 Q70 75 93 83 L93 30")
        for y in (36,44,52,60,68):
            p.path(f"M19 {y} Q34 {y-5} 43 {y+1}", .65)
            p.path(f"M57 {y+1} Q73 {y-5} 82 {y}", .65)
        p.hatch([(9,80),(49,85),(49,88),(9,85)], 3)
    elif kind in ("document", "ballot"):
        p.poly([(23,10),(65,10),(79,25),(79,89),(23,89)], (255,255,255,255))
        p.line([(65,10),(65,25),(79,25)])
        if kind == "document":
            for y, end in ((37,67),(46,65),(55,69),(64,58),(73,66)):
                p.line([(33,y),(end,y)], .8)
        else:
            for y in (35,54,73):
                p.poly([(32,y),(42,y),(42,y+10),(32,y+10)])
                p.line([(48,y+5),(67,y+5)], .8)
            p.line([(32,58),(36,62),(45,50)], 1.8)
        p.hatch([(24,83),(78,83),(78,88),(24,88)], 3)
    elif kind == "scroll":
        p.path("M23 18 L76 18 Q88 18 84 31 L74 31 L74 79 Q75 90 62 90 L20 90 Q8 87 13 77 L25 77 L25 29 Q16 29 16 23 Q16 17 23 18 Z")
        p.path("M25 77 L67 77 Q59 90 68 89 M76 18 Q69 22 74 31")
        for y in (38,47,56,65):
            p.line([(34,y),(65,y)], .7)
    elif kind in ("church", "building"):
        if kind == "church":
            p.poly([(18,50),(49,28),(82,50),(82,91),(18,91)], (255,255,255,255))
            p.poly([(40,28),(40,19),(50,9),(60,19),(60,28)])
            p.line([(50,1),(50,10)], 1.5)
            p.line([(46,5),(54,5)], 1.5)
            p.ellipse((44,43,56,55))
            p.path("M41 90 L41 69 Q50 56 59 69 L59 90")
        else:
            p.poly([(16,28),(84,28),(84,91),(16,91)], (255,255,255,255))
            p.poly([(11,28),(50,9),(89,28)])
            for x in (26,42,58,74):
                p.line([(x,39),(x,80)], 2)
            p.poly([(10,84),(90,84),(90,91),(10,91)])
        p.hatch([(20,82),(36,82),(36,89),(20,89)], 3)
    elif kind == "crown":
        points = [(15,30),(32,49),(49,15),(68,49),(85,30),(77,79),(23,79)]
        p.poly(points, (255,255,255,255))
        p.poly([(23,71),(77,71),(77,82),(23,82)])
        p.hatch([(24,73),(76,73),(76,79),(24,79)], 3)
        for x,y in ((15,27),(49,12),(85,27)):
            p.ellipse((x-3,y-3,x+3,y+3))
        for x in (36,50,64):
            p.poly([(x,57),(x+3,62),(x,67),(x-3,62)])
    elif kind == "globe":
        p.ellipse((13,13,87,87), (255,255,255,255))
        p.ellipse((31,13,69,87), width=.8)
        p.ellipse((15,34,85,66), width=.7)
        p.line([(13,50),(87,50)], .7)
        p.line([(50,13),(50,87)], .7)
        p.path("M29 24 L39 21 L46 29 L42 38 L49 44 L39 50 L35 63 L27 58 L23 43 L29 34 Z", 1.5)
        p.path("M60 47 L71 43 L80 52 L73 67 L66 72 L61 62 Z", 1.4)
    elif kind == "scales":
        p.line([(50,17),(50,84)], 2.2)
        p.poly([(28,91),(72,91),(65,84),(35,84)])
        p.line([(18,33),(82,27)], 2)
        p.ellipse((46,17,54,25), (255,255,255,255))
        for x,y in ((23,33),(77,28)):
            p.line([(x,y),(x-13,y+31)], .8)
            p.line([(x,y),(x+13,y+31)], .8)
            p.path(f"M{x-16} {y+31} Q{x} {y+56} {x+16} {y+31} Z")
            p.hatch([(x-12,y+34),(x+12,y+34),(x,y+43)], 3)
    elif kind == "door":
        p.poly([(23,12),(77,12),(77,91),(23,91)], (255,255,255,255))
        p.poly([(29,19),(64,28),(64,91),(29,86)])
        p.ellipse((55,55,59,59), INK)
        p.hatch([(67,20),(73,20),(73,89),(67,89)], 3)
        p.line([(13,92),(88,92)])
    elif kind == "bridge":
        p.path("M8 68 L8 48 Q50 14 92 48 L92 68 L81 68 Q75 39 65 67 L56 67 Q50 39 43 67 L33 67 Q24 39 18 68 Z")
        p.path("M8 43 Q50 9 92 43 M10 80 Q22 72 34 80 Q46 88 58 80 Q70 72 91 80", .8)
        p.hatch([(12,49),(88,49),(88,54),(12,54)], 4)
    elif kind == "hand":
        p.path("M22 88 L19 63 L11 47 Q8 39 15 37 L28 53 L28 20 Q28 12 35 15 L38 44 L39 12 Q41 6 46 12 L48 44 L51 16 Q55 10 59 17 L58 47 L64 27 Q69 22 73 29 L68 62 Q67 80 59 87 Z")
        p.path("M28 61 Q50 53 57 69 M34 83 Q46 73 59 78", .7)
    elif kind == "chain":
        for x,y in ((23,59),(47,43),(71,27)):
            p.ellipse((x-13,y-9,x+18,y+23), (255,255,255,255), 2)
            p.ellipse((x-6,y-3,x+11,y+16), width=1)
        p.line([(34,58),(46,47)], 2)
        p.line([(58,42),(70,31)], 2)
    elif kind == "heart":
        p.path("M50 86 C35 73 7 49 16 29 C23 10 44 15 50 29 C61 8 85 16 87 33 C90 52 67 74 50 86 Z", 1.8)
        p.path("M21 35 Q20 24 31 23", .7)
        p.hatch([(50,81),(79,49),(83,36),(82,57),(57,81)], 3)
    elif kind == "cross":
        p.poly([(42,8),(58,8),(58,35),(82,35),(82,50),(58,50),(58,91),(42,91),(42,50),(18,50),(18,35),(42,35)], (255,255,255,255))
        p.hatch([(51,10),(56,10),(56,89),(51,89)], 3)
    elif kind == "tree":
        p.path("M42 91 L45 57 L33 43 L36 39 L49 49 L58 31 L63 33 L55 57 L60 91 Z")
        for box in ((17,23,53,53),(37,8,72,43),(57,25,87,57),(32,29,67,61)):
            p.ellipse(box, (255,255,255,255))
        p.line([(29,92),(73,92)], .8)
    elif kind == "lightbulb":
        p.path("M36 66 C37 55 20 47 24 29 C27 5 72 4 77 29 C81 46 62 54 64 66 Z")
        p.path("M36 70 L64 70 L63 78 L37 78 Z M40 83 L60 83 M45 88 L56 88")
        p.path("M43 64 L39 43 L49 48 L57 42 L55 64", .8)
        for a in range(0,360,45):
            rad=math.radians(a)
            p.line([(50+34*math.cos(rad),35+34*math.sin(rad)),
                    (50+42*math.cos(rad),35+42*math.sin(rad))], .9)
    elif kind == "clock":
        p.ellipse((13,13,87,87), (255,255,255,255), 1.8)
        p.ellipse((18,18,82,82), width=.7)
        for a in range(12):
            rad=a*math.pi/6
            p.line([(50+28*math.sin(rad),50-28*math.cos(rad)),
                    (50+31*math.sin(rad),50-31*math.cos(rad))], .8)
    elif kind == "shield":
        p.path("M17 19 L50 8 L83 19 L79 60 Q74 80 50 92 Q26 80 21 60 Z", 1.8)
        p.path("M25 25 L50 17 L75 25 L72 57 Q67 73 50 82 Q33 73 28 57 Z", .8)
        p.hatch([(52,22),(70,28),(67,56),(52,75)], 4)
    elif kind == "gear":
        points=[]
        for i in range(48):
            a=2*math.pi*i/48
            r=39 if i%4 in (1,2) else 31
            points.append((50+r*math.cos(a),50+r*math.sin(a)))
        p.poly(points, (255,255,255,255))
        p.ellipse((35,35,65,65), width=1.5)
    elif kind == "coins":
        for x,y in ((16,64),(42,44),(67,22)):
            p.poly([(x,y),(x+20,y),(x+20,86),(x,86)], (255,255,255,255))
            for top in range(int(y),87,8):
                p.ellipse((x,top-4,x+20,top+4), (255,255,255,255), .8)
    elif kind == "question":
        p.path("M30 31 C29 4 75 7 74 31 C74 48 50 45 50 64", 4)
        p.ellipse((47,77,54,84), INK)
    elif kind == "mountain":
        p.poly([(6,83),(39,18),(58,51),(73,25),(95,83)], (255,255,255,255))
        p.line([(30,37),(39,42),(44,33)], .8)
        p.hatch([(40,23),(58,56),(48,81),(48,50)], 4)
    elif kind == "box":
        p.poly([(16,31),(48,18),(84,31),(84,73),(49,88),(16,73)], (255,255,255,255))
        p.line([(16,31),(49,46),(84,31)])
        p.line([(49,46),(49,88)])
        p.line([(32,24),(67,39),(67,53)], 2)
        p.hatch([(17,35),(44,48),(44,82),(17,71)], 4)
    elif kind == "flame":
        p.path("M50 8 C58 36 88 42 76 73 C65 99 22 93 21 66 C19 51 33 40 33 28 C36 44 44 42 50 8 Z")
        p.path("M49 45 C66 64 69 76 52 85 C33 83 38 69 49 45 Z", .8)
    elif kind == "crowd":
        for x,y in ((26,27),(73,27),(50,39)):
            p.ellipse((x-10,y-14,x+10,y+6), (255,255,255,255))
            p.path(f"M{x-14} {y+46} L{x-14} {y+17} Q{x} {y+4} {x+14} {y+17} L{x+14} {y+46} Z")
            p.line([(x-5,y+46),(x-6,92)], 1.7)
            p.line([(x+5,y+46),(x+6,92)], 1.7)
    elif kind == "drawing":
        for path in paths:
            try:
                p.path(path)
            except (ValueError, OverflowError):
                continue
    return p.finish()

# Soft watercolour washes and hair styles so different people are told apart
# at a glance. Chosen from the label, so a named person keeps the same look.
WASHES = ((244,196,120,150),(158,200,224,150),(196,222,170,150),(236,170,170,150),(206,186,226,150),(250,226,150,150))
HAIRSTYLES = ("short","long","none","curly")

def look(label):
    import zlib
    value=zlib.crc32(str(label).casefold().encode())
    return WASHES[value%len(WASHES)], HAIRSTYLES[(value//7)%len(HAIRSTYLES)]

@lru_cache(maxsize=256)
def person(size, pose, expression, adornment, phase, wash=None, hairstyle="none"):
    """A stable torso with articulated arms, eyes and mouth; 30-frame-per-second poses."""
    p = Pen(size)
    time = phase / 30
    wave = math.sin(time * math.pi)
    bob = .5 * math.sin(time * math.pi) if pose == "walk" else 0
    head_y = 22 + bob
    p.ellipse((32,head_y-17,68,head_y+17), (255,255,255,255), 1.5)
    # A sparse ink-and-hatching costume, deliberately original rather than a creator likeness.
    if wash:
        p.draw.polygon(p.xy([(42,41),(49,43.5),(58,41),(62,73),(50,77),(38,73)]), fill=wash)
    p.path("M42 41 Q49 44 58 41 L62 73 Q49 78 38 73 Z")
    if adornment in ("robe", "beard_cap"):
        p.poly([(42,42),(50,48),(58,42),(65,76),(35,76)], (255,255,255,255))
        p.hatch([(52,49),(58,45),(62,73),(52,74)], 3)
    else:
        p.hatch([(51,46),(58,44),(60,72),(52,74)], 3)
    if adornment == "hair":
        p.path("M31 21 Q24 3 40 3 Q61 -4 69 14 L70 43 M33 10 L35 0 M44 7 L49 0")
    elif adornment in ("none", "glasses") and hairstyle == "short":
        p.path(f"M33 {head_y-6} Q36 {head_y-21} 50 {head_y-19} Q64 {head_y-21} 67 {head_y-6} Q60 {head_y-14} 50 {head_y-13} Q40 {head_y-14} 33 {head_y-6} Z")
    elif adornment in ("none", "glasses") and hairstyle == "long":
        p.path(f"M33 {head_y} Q30 {head_y-22} 50 {head_y-19} Q70 {head_y-22} 67 {head_y} L69 {head_y+24} M33 {head_y} L31 {head_y+24}")
    elif adornment in ("none", "glasses") and hairstyle == "curly":
        for x, lift in ((37,1.5),(43,-.5),(50,-1.5),(57,-.5),(63,1.5)):
            p.ellipse((x-3.6, head_y-18+lift, x+3.6, head_y-11+lift), (255,255,255,255), .8)
    if adornment in ("cap", "beard_cap"):
        p.path("M30 12 Q32 -1 55 1 Q70 1 73 12 L59 17 L29 15 Z", 1.5)
        p.line([(34,10),(66,9)], .7)
    if adornment in ("beard", "beard_cap"):
        p.path("M34 27 Q38 44 50 47 Q65 43 66 26 L60 33 L50 30 L42 34 Z")
        p.hatch([(38,34),(50,38),(61,34),(51,44)], 3)
    blink = phase >= 115
    for x in (43,57):
        if blink:
            p.line([(x-2,head_y-1),(x+2,head_y-1)], 1)
        else:
            p.ellipse((x-1,head_y-3,x+1,head_y+1), INK, .7)
    if adornment == "glasses":
        p.ellipse((36,head_y-7,49,head_y+4), width=.7)
        p.ellipse((51,head_y-7,64,head_y+4), width=.7)
        p.line([(49,head_y-3),(51,head_y-3)], .8)
    if expression in ("worried", "sad"):
        p.path(f"M43 {head_y+11} Q50 {head_y+5} 57 {head_y+11}", .8)
        p.line([(38,head_y-8),(46,head_y-10)], .7)
        p.line([(54,head_y-10),(62,head_y-8)], .7)
    elif expression == "happy":
        p.path(f"M42 {head_y+6} Q50 {head_y+16} 59 {head_y+6}", .9)
    elif pose == "talk" and phase % 20 < 10:
        p.ellipse((46,head_y+7,54,head_y+12), width=.8)
    else:
        p.path(f"M44 {head_y+9} Q50 {head_y+11} 56 {head_y+8}", .8)
    left_shoulder, right_shoulder = (42,45), (58,45)
    arms = {
        "neutral": ([(33,58),(31,70)], [(68,58),(70,70)]),
        "talk": ([(28,53),(20,43+wave*4)], [(74,54),(83,44-wave*5)]),
        "point": ([(34,58),(38,67)], [(74,44),(91,34+wave*4)]),
        "read": ([(33,55),(40,61)], [(68,55),(60,61)]),
        "think": ([(32,57),(43,65)], [(72,43),(60,30+wave)]),
        "offer": ([(31,57),(20,59)], [(73,57),(89,53+wave*3)]),
        "reach": ([(33,49),(16,42+wave*2)], [(75,43),(92,33-wave*3)]),
        "walk": ([(35,59),(25+wave*8,66)], [(65,59),(75-wave*8,67)]),
        "celebrate": ([(28,33),(21,15+wave*3)], [(73,33),(80,15-wave*3)]),
        "sad": ([(32,58),(30,74)], [(69,58),(71,74)]),
    }
    left, right = arms.get(pose, arms["neutral"])
    p.line([left_shoulder]+left, 1.7)
    p.line([right_shoulder]+right, 1.7)
    for hand in (left[-1],right[-1]):
        p.ellipse((hand[0]-1.4,hand[1]-1.4,hand[0]+1.4,hand[1]+1.4), (255,255,255,255), .7)
    if pose == "point":
        x,y=right[-1]
        p.line([(x,y),(x+5,y-3)], 1)
    if pose == "read":
        p.path("M33 57 Q43 52 50 58 Q59 52 68 57 L66 71 Q58 66 50 72 Q42 66 34 71 Z")
        p.line([(50,58),(50,72)], .8)
    stride = wave*9 if pose == "walk" else 0
    p.line([(44,75),(42-stride*.6,87),(34-stride,94)], 2)
    p.line([(56,75),(59+stride*.6,87),(67+stride,94)], 2)
    p.line([(30-stride,95),(39-stride,95)], 1.6)
    p.line([(63+stride,95),(72+stride,95)], 1.6)
    p.line([(27,98),(76,98)], .5, (28,31,34,90))
    return p.finish()

def wrap(text, face, maximum):
    result=[]
    line=""
    for word in text.split():
        candidate=(line+" "+word).strip()
        if line and face.getlength(candidate)>maximum:
            result.append(line)
            line=word
        else:
            line=candidate
    if line:
        result.append(line)
    return result

def slots(layout, count):
    """Logical 1280x720 positions reserve a clean lower caption area."""
    if count == 1:
        return [(640,290,460)]
    if count == 2:
        return [(330,295,420),(950,295,420)]
    if count == 3:
        if layout in ("central","radial","choice"):
            return [(640,235,320),(235,350,290),(1045,350,290)]
        return [(225,305,330),(640,305,330),(1055,305,330)]
    if count == 4:
        return [(330,185,220),(950,185,220),(330,438,210),(950,438,210)]
    return [(640,300,240),(245,175,215),(1035,175,215),(245,440,205),(1035,440,205)]

def smooth(value):
    value=max(0.,min(1.,value))
    return value*value*(3-2*value)

def arrow(draw, start, end, progress, scale, style="arrow", time=0):
    dx,dy=end[0]-start[0],end[1]-start[1]
    length=math.hypot(dx,dy)
    if length<1 or progress<=0:
        return
    ux,uy=dx/length,dy/length
    target=(start[0]+dx*progress,start[1]+dy*progress)
    width=max(2,round(2.3*scale))
    if style == "broken":
        for step in range(0,int(length*progress),max(1,int(14*scale))):
            a=step/length
            b=min(length*progress,step+7*scale)/length
            draw.line((start[0]+dx*a,start[1]+dy*a,start[0]+dx*b,start[1]+dy*b),fill=INK,width=width)
    else:
        draw.line((*start,*target),fill=INK,width=width)
    def head(x,y,direction=1):
        back=(x-direction*ux*13*scale,y-direction*uy*13*scale)
        draw.line((back[0]-uy*6*scale,back[1]+ux*6*scale,x,y,
                   back[0]+uy*6*scale,back[1]-ux*6*scale), fill=INK,width=width)
    head(*target)
    if style == "both":
        head(*start,direction=-1)
    # One small ink dash moves along a completed connector to show flow.
    if progress>=.99 and style!="broken":
        position=(time*.32)%1
        x,y=start[0]+dx*position,start[1]+dy*position
        r=2.3*scale
        draw.ellipse((x-r,y-r,x+r,y+r),fill=(191,141,18,255))

class Scene:
    def __init__(self, shot, width=1920, height=1080):
        self.shot=shot
        self.width,self.height=width,height
        self.scale=width/1280
        self.positions=slots(shot["layout"],len(shot["nodes"]))
        self.base=Image.new("RGB",(width,height),PAPER)
        self.labels=[]
        for node,(_,_,size) in zip(shot["nodes"],self.positions):
            face=font(27*self.scale)
            label=node["label"]
            lines=wrap(label,face,(size+95)*self.scale)
            if len(lines)>2:
                face=font(22*self.scale)
                lines=wrap(label,face,(size+95)*self.scale)
            while len(lines)>2 and face.size>round(17*self.scale):
                face=font(face.size-1)
                lines=wrap(label,face,(size+95)*self.scale)
            self.labels.append((face,lines[:3]))
    def render(self, time, captions=None):
        frame=self.base.copy()
        draw=ImageDraw.Draw(frame)
        positions=self.positions
        ids={n["id"]:i for i,n in enumerate(self.shot["nodes"])}
        for link in self.shot["links"]:
            a,b=ids[link["from"]],ids[link["to"]]
            x1,y1,s1=positions[a]
            x2,y2,s2=positions[b]
            dx,dy=x2-x1,y2-y1
            length=max(1,math.hypot(dx,dy))
            ux,uy=dx/length,dy/length
            start=((x1+ux*s1*.46)*self.scale,(y1+uy*s1*.46)*self.scale)
            end=((x2-ux*s2*.46)*self.scale,(y2-uy*s2*.46)*self.scale)
            arrow(draw,start,end,smooth((time-.4)/.7),self.scale,link.get("style","arrow"),time)
        for index,(node,(cx,cy,size)) in enumerate(zip(self.shot["nodes"],positions)):
            enter=smooth((time-index*.14)/.48)
            if index==0:
                enter=.70+.30*enter
            if enter<=0:
                continue
            px=round((cx-size/2)*self.scale)
            py=round((cy-size/2+(1-enter)*18)*self.scale)
            pixels=round(size*self.scale)
            if node["kind"]=="person":
                wash,hairstyle=look(node["label"])
                art=person(pixels,node["pose"],node["expression"],node["adornment"],round(time*30)%120,wash,hairstyle)
            else:
                paths=tuple(node.get("paths",[]))
                if node["kind"]=="drawing" and time<1.2:
                    paths=paths[:max(1,math.ceil(len(paths)*smooth(time/1.2)))]
                art=icon(node["kind"],pixels,paths)
                if node["kind"]=="gear":
                    art=art.rotate(-time*13,resample=Image.Resampling.BICUBIC)
                elif node["kind"]=="hand" and node["pose"] in ("offer","reach","point"):
                    px+=round(math.sin(time*math.pi)*5*self.scale)
            if enter<.999:
                art=art.copy()
                art.putalpha(art.getchannel("A").point(lambda x:round(x*enter)))
            frame.paste(art,(px,py),art)
            # Additional ink motion is confined to the object, not a camera shake.
            if enter>.98 and node["kind"] in ("clock","open_book","door"):
                extra=Image.new("RGBA",(pixels,pixels))
                d=ImageDraw.Draw(extra)
                k=pixels/100
                if node["kind"]=="clock":
                    angle=time*.8
                    d.line((50*k,50*k,(50+23*math.sin(angle))*k,(50-23*math.cos(angle))*k),
                           fill=INK,width=max(2,round(1.5*k)))
                    d.line((50*k,50*k,37*k,39*k),fill=INK,width=max(2,round(1.6*k)))
                elif node["kind"]=="open_book":
                    reach=12+8*math.sin(time*1.7)
                    d.line((50*k,31*k,(50+reach)*k,23*k,(50+reach)*k,71*k,50*k,81*k),
                           fill=(28,31,34,140),width=max(1,round(.7*k)))
                else:
                    edge=45+12*math.sin(min(time,1.5)*math.pi/3)
                    d.line((29*k,19*k,edge*k,28*k,edge*k,91*k,29*k,86*k),
                           fill=INK,width=max(1,round(1.1*k)))
                frame.paste(extra,(px,py),extra)
            face,lines=self.labels[index]
            top=(cy+size/2+12)*self.scale
            for j,line in enumerate(lines):
                if not line:
                    continue
                box=draw.textbbox((0,0),line,font=face)
                x=cx*self.scale-(box[2]-box[0])/2
                y=top+j*32*self.scale
                if y+32*self.scale>615*self.scale:
                    y=585*self.scale
                draw.text((x,y),line,font=face,fill=INK,anchor="lt")
            if lines and time>1.:
                # A short deliberate marker stroke underneath the key label.
                line=lines[-1]
                length=min(face.getlength(line),190*self.scale)
                y=min(614*self.scale,top+len(lines)*32*self.scale)
                fraction=smooth((time-1.)/.5)
                draw.line((cx*self.scale-length/2,y,
                           cx*self.scale-length/2+length*fraction,y),fill=ACCENT,width=max(2,round(3*self.scale)))
        if captions:
            self.caption(frame,captions)
        return frame
    def caption(self,frame,text):
        draw=ImageDraw.Draw(frame)
        face=font(30*self.scale,True)
        lines=wrap(text,face,self.width*.86)
        if len(lines)>2:
            face=font(26*self.scale,True)
            lines=wrap(text,face,self.width*.88)
        line_height=38*self.scale
        top=self.height-34*self.scale-line_height*len(lines)
        for index,line in enumerate(lines):
            width=face.getlength(line)
            draw.text(((self.width-width)/2,top+index*line_height),line,
                      font=face,fill=(255,218,61),stroke_width=max(1,round(2*self.scale)),
                      stroke_fill=(22,24,27),anchor="lt")

def thumbnail(board, headline, path, title=""):
    from difflib import SequenceMatcher
    shots=board["shots"]
    topic=title.split(":",1)[0].strip()
    stop={"the","entire","history","explained","what","how","why","and","versus",
          "who","whom","does","are","for","with","about","from","difference","between"}
    terms=[w for w in re.findall(r"\w{3,}",topic.casefold()) if w not in stop]
    candidates=[s for s in shots if s["layout"]=="comparison" and len(s["nodes"])==2]
    if not candidates:
        candidates=[s for s in shots if 1<len(s["nodes"])<4] or shots
    def relevance(scene):
        words=re.findall(r"\w{3,}"," ".join(n["label"] for n in scene["nodes"]).casefold())
        relation=sum(max((SequenceMatcher(None,term,word).ratio() for word in words),default=0.)
                     for term in terms)
        people=[n["adornment"] for n in scene["nodes"] if n["kind"]=="person"]
        return relation + (.1 if len(set(people))>1 else 0.)
    selected=max(candidates,key=relevance) if terms else candidates[0]
    if re.search(r"\b(?:vs|versus)\b",topic,re.I) and len(topic)<=55:
        headline=topic
    selected={**selected,"layout":"comparison","nodes":selected["nodes"][:2],"links":[]}
    scene=Scene(selected,1280,720)
    image=scene.render(1.8)
    draw=ImageDraw.Draw(image)
    # The thumbnail has its own large headline, away from the subject drawings.
    draw.rectangle((0,0,1280,122),fill=PAPER)
    face=font(62,True)
    text=" ".join(headline.split()[:5])
    while face.getlength(text)>1150 and face.size>26:
        face=font(face.size-2,True)
    draw.rounded_rectangle((640-face.getlength(text)/2-22,19,
                            640+face.getlength(text)/2+22,100),radius=10,fill=ACCENT)
    draw.text((640-face.getlength(text)/2,27),text,font=face,fill=INK,anchor="lt")
    image.convert("RGB").save(path,"JPEG",quality=94,subsampling=0)
    return {"beat_id":selected["beat_id"],"headline":text,
            "subjects":[{"kind":n["kind"],"label":n["label"]} for n in selected["nodes"]]}
