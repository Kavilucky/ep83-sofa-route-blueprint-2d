#!/usr/bin/env python3
"""Расчет горизонтального переноса жесткого прямоугольника в плане."""
import heapq
import math
import time
from html import escape
from shapely import affinity
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

PASSED = "ПРОЙДЁТ"
BLOCKED = "НЕ ПРОЙДЁТ"
UNKNOWN = "НУЖЕН ЗАМЕР / МАРШРУТ НЕ ПОДТВЕРЖДЁН"


def number(value, minimum, maximum):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Все размеры и координаты должны быть числами.")
    value = float(value)
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f"Число вне диапазона {minimum}…{maximum}.")
    return value


def polygon(points, limit):
    if not isinstance(points, list) or not 3 <= len(points) <= limit:
        raise ValueError("Нужен список из 3…%d вершин." % limit)
    coords = []
    for p in points:
        if not isinstance(p, list) or len(p) != 2:
            raise ValueError("Вершина должна иметь формат [x, y].")
        coords.append((number(p[0], -20, 20), number(p[1], -20, 20)))
    shape = Polygon(coords)
    if not shape.is_valid or shape.area <= 0.001:
        raise ValueError("Некорректная геометрия полигона: проверьте контур.")
    return shape


def pose(value):
    if not isinstance(value, list) or len(value) != 3:
        raise ValueError("Положение: [x, y, угол в градусах].")
    return (number(value[0], -20, 20), number(value[1], -20, 20),
            number(value[2], -360, 360) % 360)


def delta_angle(a, b):
    return (b-a+180) % 360-180


def midpoint(a, b):
    return ((a[0]+b[0])/2, (a[1]+b[1])/2, (a[2]+delta_angle(a[2], b[2])/2)%360)


class Route:
    def __init__(self, data):
        if not isinstance(data, dict):
            raise ValueError("Ожидается JSON-объект.")
        self.plan = polygon(data.get("floor"), 256)
        x0,y0,x1,y1 = self.plan.bounds
        if x1-x0>12 or y1-y0>12:
            raise ValueError("Размер плана ограничен 12 × 12 м.")
        obstacles = data.get("obstacles", [])
        if not isinstance(obstacles, list) or len(obstacles)>30:
            raise ValueError("До 30 препятствий.")
        self.obstacles = [polygon(p, 128) for p in obstacles]
        self.free = self.plan.difference(unary_union(self.obstacles)) if self.obstacles else self.plan
        sofa=data.get("sofa")
        if not isinstance(sofa, dict):
            raise ValueError("Укажите sofa: length, width и gap.")
        self.length=number(sofa.get("length"), .2, 5)
        self.width=number(sofa.get("width"), .2, 5)
        self.gap=number(sofa.get("gap"), 0, .5)
        self.radius=math.hypot(self.length/2,self.width/2)
        self.body=box(-self.length/2,-self.width/2,self.length/2,self.width/2)
        self.start=pose(data.get("start"))
        self.goal=pose(data.get("goal"))
        opening=data.get("mandatory_clear_width")
        self.opening=number(opening, .05, 12) if opening is not None else None
        self.deadline=math.inf

    def footprint(self, p):
        return affinity.translate(affinity.rotate(self.body,p[2],origin=(0,0)),p[0],p[1])

    def envelope(self, shape, extra):
        # Буфер описывает верхнюю границу движения и запас. Поправка
        # компенсирует вписанные хорды дискретного кругового буфера.
        return shape.buffer((extra+1e-7)/math.cos(math.pi/64),quad_segs=16)

    def safe(self, p):
        return self.free.covers(self.envelope(self.footprint(p),self.gap))

    def edge_safe(self, a, b, depth=0):
        """Подтверждаем весь интервал, а не только его крайние позы."""
        if time.monotonic()>self.deadline:
            return False
        if not self.safe(a) or not self.safe(b):
            return False
        bound=math.dist(a[:2],b[:2])+self.radius*abs(math.radians(delta_angle(a[2],b[2])))
        if self.free.covers(self.envelope(self.footprint(a),self.gap+bound)):
            return True
        if depth>=10 or bound<.002:
            return False
        m=midpoint(a,b)
        return self.edge_safe(a,m,depth+1) and self.edge_safe(m,b,depth+1)

    def verify(self, poses):
        return (len(poses)>=2 and all(self.edge_safe(a,b) for a,b in zip(poses,poses[1:])))

    def find(self, step=.20, limit=900):
        """Ограниченный поиск A*: сдвиги по сетке и повороты на 15°."""
        if not self.safe(self.start) or not self.safe(self.goal):
            return None,0
        if self.edge_safe(self.start,self.goal):
            return [self.start,self.goal],1
        # Дешевые кандидаты с прямым перемещением, поворотом и вторым сдвигом.
        for x,y in [(self.goal[0],self.start[1]),(self.start[0],self.goal[1])]:
            candidate=[self.start,(x,y,self.start[2]),(x,y,self.goal[2]),self.goal]
            if self.verify(candidate):
                return candidate,1
        origin=self.start
        def at(k):
            return (origin[0]+k[0]*step,origin[1]+k[1]*step,(origin[2]+15*k[2])%360)
        def score(p):
            return math.dist(p[:2],self.goal[:2])+self.radius*abs(math.radians(delta_angle(p[2],self.goal[2])))
        start=(0,0,0)
        pending=[(score(origin),0,start)]
        distances={start:0.0}; parents={}; expanded=0
        moves=[(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]
        x0,y0,x1,y1=self.plan.bounds
        while pending and expanded<limit and time.monotonic()<self.deadline:
            _,cost,key=heapq.heappop(pending)
            if cost!=distances.get(key):
                continue
            current=at(key); expanded+=1
            if math.dist(current[:2],self.goal[:2])<=step*1.5 and abs(delta_angle(current[2],self.goal[2]))<=15 and self.edge_safe(current,self.goal):
                keys=[key]
                while keys[-1]!=start:
                    keys.append(parents[keys[-1]])
                return [at(k) for k in reversed(keys)]+[self.goal],expanded
            for dx,dy,da in moves:
                nx=(key[0]+dx,key[1]+dy,(key[2]+da)%24)
                nxt=at(nx)
                if not (x0<=nxt[0]<=x1 and y0<=nxt[1]<=y1):
                    continue
                new=cost+(step if da==0 else self.radius*math.radians(15))
                if new>=distances.get(nx,math.inf) or not self.edge_safe(current,nxt):
                    continue
                distances[nx]=new; parents[nx]=key
                heapq.heappush(pending,(new+score(nxt),new,nx))
        return None,expanded

    def calculate(self, supplied=None):
        self.deadline=time.monotonic()+15
        if self.opening is not None and self.opening<min(self.length,self.width):
            return {"status":BLOCKED,"reason":"Обязательный подтвержденный проем уже минимального габарита дивана.","poses":[],"expanded":0}
        if self.opening is not None and self.opening<min(self.length,self.width)+2*self.gap:
            return {"status":UNKNOWN,"reason":"В обязательном проеме не подтвержден выбранный запас для рук.","poses":[],"expanded":0}
        if supplied is not None:
            if not isinstance(supplied,list) or not 2<=len(supplied)<=500:
                raise ValueError("Траектория: от 2 до 500 положений.")
            points=[pose(p) for p in supplied]
            if points[0]!=self.start or points[-1]!=self.goal:
                raise ValueError("Траектория должна начинаться и заканчиваться заданными позами.")
            valid=self.verify(points)
            return {"status":PASSED if valid else UNKNOWN,"reason":"Все интервалы подтверждены." if valid else "Заданная траектория не подтверждена; проверьте замеры или попробуйте другой путь.","poses":points if valid else [],"expanded":0}
        points,expanded=self.find()
        return {"status":PASSED if points else UNKNOWN,
                "reason":"Все интервалы подтверждены." if points else "Ограниченный поиск не подтвердил путь; уточните план или попробуйте задать промежуточные положения.",
                "poses":points or [],"expanded":expanded}

    def drawing(self, result):
        x0,y0,x1,y1=self.plan.bounds
        scale=min(760/(x1-x0),650/(y1-y0))
        def xy(v):
            return (100+(v[0]-x0)*scale,190+(v[1]-y0)*scale)
        def poly(shape,color,fill):
            pts=" ".join(f"{x:.2f},{y:.2f}" for x,y in map(xy,shape.exterior.coords))
            return f'<polygon points="{pts}" stroke="{color}" stroke-width="4" fill="{fill}"/>'
        status=result["status"]
        tone="#0F8A6B" if status==PASSED else "#E85D2A"
        parts=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="1050" viewBox="0 0 960 1050">',
               '<rect width="960" height="1050" fill="#F4F1EA"/>',
               '<text x="95" y="85" font-family="sans-serif" font-size="38" fill="#14181F">План заноса дивана</text>',
               f'<text x="95" y="135" font-family="sans-serif" font-size="24" fill="#14181F">2D • {self.length:g} × {self.width:g} м • запас {self.gap:g} м</text>',
               poly(self.plan,"#14181F","#FBF8F2")]
        for obstacle in self.obstacles:
            parts.append(poly(obstacle,"#E85D2A","#E2DDD2"))
        if result["poses"]:
            pixels=[xy(p) for p in result["poses"]]
            parts.append('<polyline points="'+" ".join(f"{x:.2f},{y:.2f}" for x,y in pixels)+'" fill="none" stroke="#0F8A6B" stroke-width="4"/>')
            parts.append(poly(self.footprint(result["poses"][-1]),"#0F8A6B","#D7E8DF"))
        parts.append(poly(self.footprint(self.start),"#14181F","none"))
        parts.extend([f'<rect x="90" y="875" width="780" height="120" fill="#FBF8F2" stroke="{tone}" stroke-width="4"/>',
                      f'<text x="115" y="930" font-family="sans-serif" font-size="25" fill="{tone}">{escape(status)}</text>',
                      '<text x="115" y="970" font-family="sans-serif" font-size="22" fill="#14181F">Вердикт для заданной 2D-модели и замеров</text>','</svg>'])
        return "".join(parts)


def check(data):
    route=Route(data)
    result=route.calculate(data.get("poses"))
    result["svg"]=route.drawing(result)
    return result
