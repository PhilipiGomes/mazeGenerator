"""
Refatoração: facilitar adicionar novos algoritmos (geradores e pathfinders)
- Geradores: registrar com @gen_register('Label') diretamente nos métodos da classe MazeGenerators
  — não é necessário alterar resto da UI para adicionar novos geradores; basta criar um método e decorá-lo.
- Pathfinders: registrar com @register_path_instant / @register_path_gen acima das funções instant/geradoras.
Mantive a mesma aparência e funcionalidades do programa original.
"""

import pygame
import random
import math
from collections import deque
import heapq
import itertools
import types

# === CONFIGURÁVEL PELO USUÁRIO (valores iniciais) ===
USER_GRID_W = 150   # número de colunas (valor inicial)
USER_GRID_H = 120   # número de linhas (valor inicial)
CELL_SIZE = 4     # tamanho inicial de cada célula (pode mudar dinamicamente ao aplicar novo grid)
USER_TOP_H = 28           # barra superior onde fica o texto (sem células abaixo)
USER_UI_WIDTH = 230       # painel lateral para controles
USER_WIDTH = CELL_SIZE * USER_GRID_W + USER_UI_WIDTH
USER_HEIGHT = USER_TOP_H + CELL_SIZE * USER_GRID_H
MAX_CELLS_WIDTH = 265
MAX_CELLS_HEIGHT = 153
# =====================================================

# grid dims (definidas a partir das variáveis de usuário)
GRID_W = USER_GRID_W
GRID_H = USER_GRID_H
TOP_H = USER_TOP_H           # barra superior onde fica o texto (sem células abaixo)
UI_WIDTH = USER_UI_WIDTH       # painel lateral para controles
WIDTH = USER_WIDTH
HEIGHT = USER_HEIGHT
FPS = 60

WHITE = (255,255,255)
BLACK = (0,0,0)
GRAY = (200,200,200)
BLUE = (50, 150, 255)
GREEN = (50,255,100)
RED = (255,80,80)
YELLOW = (255,220,80)
PURPLE = (140, 50, 200)
LIGHT = (240,240,240)

# --- registries para facilitar adição de algoritmos ---
GENERATOR_REGISTRY = []  # lista de (label, method_name)

def gen_register(label):
    """Decorator para registrar métodos da classe MazeGenerators como geradores.
    Basta decorar o método que tem a assinatura (self, animate=False).
    """
    def deco(func):
        GENERATOR_REGISTRY.append((label, func.__name__))
        return func
    return deco

# Pathfinders: registramos as funções instantâneas e as geradoras separadamente
PATH_REGISTRY = {}  # label -> {'instant': func, 'gen': gen_func}

def register_path_instant(label):
    def deco(func):
        entry = PATH_REGISTRY.setdefault(label, {})
        entry['instant'] = func
        return func
    return deco

def register_path_gen(label):
    def deco(func):
        entry = PATH_REGISTRY.setdefault(label, {})
        entry['gen'] = func
        return func
    return deco

# Cell with 4 walls: top(0), right(1), bottom(2), left(3)
class Cell:
    def __init__(self, x, y, grid):
        self.x = x
        self.y = y
        self.grid = grid
        self.walls = [True, True, True, True]
        self.visited = False
        self.distance = math.inf
        self.prev = None

    def neighbors_idx(self):
        x,y = self.x, self.y
        res = []
        if y>0: res.append((x,y-1,0))
        if x<self.grid.width-1: res.append((x+1,y,1))
        if y<self.grid.height-1: res.append((x,y+1,2))
        if x>0: res.append((x-1,y,3))
        return res

class Grid:
    def __init__(self, width=GRID_W, height=GRID_H):
        self.width = width
        self.height = height
        self.cells = [[Cell(x,y,self) for y in range(self.height)] for x in range(self.width)]
        self.start = (0,0)
        self.end = (self.width-1, self.height-1)

    def reset(self, keep_positions=False):
        self.cells = [[Cell(x,y,self) for y in range(self.height)] for x in range(self.width)]
        if not keep_positions:
            self.start = (0,0)
            self.end = (self.width-1, self.height-1)

    def cell(self, x,y):
        return self.cells[x][y]

    def remove_wall_between(self, a, b):
        ax,ay = a.x,a.y
        bx,by = b.x,b.y
        dx = bx-ax
        dy = by-ay
        if dx==1:
            a.walls[1] = False
            b.walls[3] = False
        elif dx==-1:
            a.walls[3] = False
            b.walls[1] = False
        elif dy==1:
            a.walls[2] = False
            b.walls[0] = False
        elif dy==-1:
            a.walls[0] = False
            b.walls[2] = False

# Generators: agora qualquer método decorado com @gen_register é automaticamente
# exposto para a UI. Isso facilita adicionar novos algoritmos — crie um método
# na classe, decore e pronto.
class MazeGenerators:
    def __init__(self, grid: Grid):
        self.grid = grid
        # montar lista de geradores com (label, method_name)
        self.gen_list = GENERATOR_REGISTRY.copy()

    @gen_register('DFS (Backtracker)')
    def dfs_backtracker(self, animate=False):
        stack = []
        start = self.grid.cell(0,0)
        start.visited = True
        stack.append(start)
        order = [start]
        while stack:
            current = stack[-1]
            neigh = []
            for nx,ny,_ in current.neighbors_idx():
                n = self.grid.cell(nx,ny)
                if not n.visited:
                    neigh.append(n)
            if neigh:
                nxt = random.choice(neigh)
                self.grid.remove_wall_between(current, nxt)
                nxt.visited = True
                stack.append(nxt)
                order.append(nxt)
                if animate:
                    yield ('visit', nxt)
            else:
                stack.pop()
        for c in order:
            c.visited = False
        if not animate:
            yield ('done', None)

    @gen_register('Prim')
    def prim(self, animate=False):
        start = self.grid.cell(random.randrange(self.grid.width), random.randrange(self.grid.height))
        start.visited = True
        walls = []
        def add_walls(c):
            for nx,ny,_ in c.neighbors_idx():
                n = self.grid.cell(nx,ny)
                if not n.visited:
                    walls.append((c, n))
        add_walls(start)
        while walls:
            a,b = random.choice(walls)
            try:
                walls.remove((a,b))
            except ValueError:
                pass
            if not b.visited:
                self.grid.remove_wall_between(a,b)
                b.visited = True
                add_walls(b)
                if animate:
                    yield ('visit', b)
        for x in range(self.grid.width):
            for y in range(self.grid.height):
                self.grid.cells[x][y].visited = False
        if not animate:
            yield ('done', None)

    @gen_register('Kruskal')
    def kruskal(self, animate=False):
        parent = {}
        def find(u):
            if parent[u]!=u:
                parent[u] = find(parent[u])
            return parent[u]
        def union(a,b):
            ra, rb = find(a), find(b)
            parent[rb] = ra
        edges = []
        for x in range(self.grid.width):
            for y in range(self.grid.height):
                parent[(x,y)] = (x,y)
                if x<self.grid.width-1:
                    edges.append(((x,y),(x+1,y)))
                if y<self.grid.height-1:
                    edges.append(((x,y),(x,y+1)))
        random.shuffle(edges)
        for (ax,ay),(bx,by) in edges:
            if find((ax,ay))!=find((bx,by)):
                union((ax,ay),(bx,by))
                a = self.grid.cell(ax,ay)
                b = self.grid.cell(bx,by)
                self.grid.remove_wall_between(a,b)
                if animate:
                    yield ('visit', b)
        if not animate:
            yield ('done', None)

    @gen_register('Rec.Division')
    def recursive_division(self, animate=False):
        for x in range(self.grid.width):
            for y in range(self.grid.height):
                self.grid.cells[x][y].walls = [False, False, False, False]
        def add_h_wall(y, x1, x2, gap_x):
            for x in range(x1, x2+1):
                c = self.grid.cell(x,y)
                c.walls[2] = True
                if y+1<self.grid.height:
                    self.grid.cell(x,y+1).walls[0] = True
            g = self.grid.cell(gap_x, y)
            g.walls[2] = False
            if y+1<self.grid.height:
                self.grid.cell(gap_x, y+1).walls[0] = False
        def add_v_wall(x, y1, y2, gap_y):
            for y in range(y1, y2+1):
                c = self.grid.cell(x,y)
                c.walls[1] = True
                if x+1<self.grid.width:
                    self.grid.cell(x+1,y).walls[3] = True
            g = self.grid.cell(x, gap_y)
            g.walls[1] = False
            if x+1<self.grid.width:
                self.grid.cell(x+1, gap_y).walls[3] = False
        def divide(x1,y1,x2,y2):
            w = x2-x1+1
            h = y2-y1+1
            if w<=1 or h<=1:
                return
            if w>h:
                x = random.randint(x1, x2-1)
                gap_y = random.randint(y1, y2)
                add_v_wall(x, y1, y2, gap_y)
                if animate:
                    yield ('visit', self.grid.cell(x,gap_y))
                for gen in divide(x1,y1,x, y2):
                    yield gen
                for gen in divide(x+1,y1,x2,y2):
                    yield gen
            else:
                y = random.randint(y1, y2-1)
                gap_x = random.randint(x1, x2)
                add_h_wall(y, x1, x2, gap_x)
                if animate:
                    yield ('visit', self.grid.cell(gap_x,y))
                for gen in divide(x1,y1,x2,y):
                    yield gen
                for gen in divide(x1,y+1,x2,y2):
                    yield gen
        for x in range(self.grid.width):
            self.grid.cell(x,0).walls[0] = True
            self.grid.cell(x,self.grid.height-1).walls[2] = True
        for y in range(self.grid.height):
            self.grid.cell(0,y).walls[3] = True
            self.grid.cell(self.grid.width-1,y).walls[1] = True
        for gen in divide(0,0, self.grid.width-1, self.grid.height-1):
            yield gen
        yield ('done', None)

    @gen_register('Hunt and Kill')
    def hunt_n_kill(self, animate=False):
        current = self.grid.cell(random.randrange(self.grid.width), random.randrange(self.grid.height))
        current.visited = True
        order = [current]
        while True:
            # random walk
            while True:
                neigh = []
                for nx,ny,_ in current.neighbors_idx():
                    n = self.grid.cell(nx,ny)
                    if not n.visited:
                        neigh.append(n)
                if neigh:
                    nxt = random.choice(neigh)
                    self.grid.remove_wall_between(current, nxt)
                    nxt.visited = True
                    current = nxt
                    order.append(current)
                    if animate:
                        yield ('visit', current)
                else:
                    break
            # hunt
            found = False
            for y in range(self.grid.height):
                for x in range(self.grid.width):
                    c = self.grid.cell(x,y)
                    if not c.visited:
                        visited_neigh = []
                        for nx,ny,_ in c.neighbors_idx():
                            n = self.grid.cell(nx,ny)
                            if n.visited:
                                visited_neigh.append(n)
                        if visited_neigh:
                            found = True
                            self.grid.remove_wall_between(c, random.choice(visited_neigh))
                            c.visited = True
                            current = c
                            order.append(current)
                            if animate:
                                yield ('visit', current)
                            break
                if found:
                    break
            if not found:
                break
        for c in order:
            c.visited = False
        if not animate:
            yield ('done', None)

# Pathfinding (registrados para facilitar adição/remoção)

def reconstruct_path(c):
    path = []
    cur = c
    while cur:
        path.append((cur.x, cur.y))
        cur = cur.prev
    path.reverse()
    return path

@register_path_instant('BFS')
def bfs(grid, start, end):
    # instant
    order = []
    for x in range(grid.width):
        for y in range(grid.height):
            grid.cells[x][y].visited = False
            grid.cells[x][y].prev = None
    sx,sy = start
    ex,ey = end
    q = deque()
    s = grid.cell(sx,sy)
    s.visited = True
    q.append(s)
    while q:
        cur = q.popleft()
        order.append(cur)
        if (cur.x,cur.y)==(ex,ey):
            return order, reconstruct_path(cur)
        for nx,ny,dir_idx in cur.neighbors_idx():
            if not cur.walls[dir_idx]:
                n = grid.cell(nx,ny)
                if not n.visited:
                    n.visited = True
                    n.prev = cur
                    q.append(n)
    return order, []

@register_path_gen('BFS')
def bfs_gen(grid, start, end):
    for x in range(grid.width):
        for y in range(grid.height):
            grid.cells[x][y].visited = False
            grid.cells[x][y].prev = None
    sx,sy = start
    ex,ey = end
    q = deque()
    s = grid.cell(sx,sy)
    s.visited = True
    q.append(s)
    yield ('visit', s)
    while q:
        cur = q.popleft()
        if (cur.x,cur.y)==(ex,ey):
            yield ('done', reconstruct_path(cur))
            return
        for nx,ny,dir_idx in cur.neighbors_idx():
            if not cur.walls[dir_idx]:
                n = grid.cell(nx,ny)
                if not n.visited:
                    n.visited = True
                    n.prev = cur
                    q.append(n)
                    yield ('visit', n)
    yield ('done', [])


@register_path_instant('A*')
def astar(grid, start, end):
    for x in range(grid.width):
        for y in range(grid.height):
            grid.cells[x][y].distance = math.inf
            grid.cells[x][y].prev = None
            grid.cells[x][y].visited = False
    sx,sy = start
    ex,ey = end
    def h(a,b):
        return abs(a.x-b[0]) + abs(a.y-b[1])
    start_c = grid.cell(sx,sy)
    start_c.distance = 0
    counter = itertools.count()
    pq = [(h(start_c,(ex,ey)), next(counter), 0, start_c)]
    order = []
    while pq:
        _, _, dist, cur = heapq.heappop(pq)
        if cur.visited:
            continue
        cur.visited = True
        order.append(cur)
        if (cur.x,cur.y)==(ex,ey):
            return order, reconstruct_path(cur)
        for nx,ny,dir_idx in cur.neighbors_idx():
            if not cur.walls[dir_idx]:
                n = grid.cell(nx,ny)
                nd = dist + 1
                if nd < n.distance:
                    n.distance = nd
                    n.prev = cur
                    heapq.heappush(pq, (nd + h(n,(ex,ey)), next(counter), nd, n))
    return order, []

@register_path_gen('A*')
def astar_gen(grid, start, end):
    for x in range(grid.width):
        for y in range(grid.height):
            grid.cells[x][y].distance = math.inf
            grid.cells[x][y].prev = None
            grid.cells[x][y].visited = False
    sx,sy = start
    ex,ey = end
    def h(a,b):
        return abs(a.x-b[0]) + abs(a.y-b[1])
    start_c = grid.cell(sx,sy)
    start_c.distance = 0
    counter = itertools.count()
    pq = [(h(start_c,(ex,ey)), next(counter), 0, start_c)]
    yield ('visit', start_c)
    while pq:
        _, _, dist, cur = heapq.heappop(pq)
        if cur.visited:
            continue
        cur.visited = True
        yield ('visit', cur)
        if (cur.x,cur.y)==(ex,ey):
            yield ('done', reconstruct_path(cur))
            return
        for nx,ny,dir_idx in cur.neighbors_idx():
            if not cur.walls[dir_idx]:
                n = grid.cell(nx,ny)
                nd = dist + 1
                if nd < n.distance:
                    n.distance = nd
                    n.prev = cur
                    heapq.heappush(pq, (nd + h(n,(ex,ey)), next(counter), nd, n))
    yield ('done', [])

# Drawing & UI
class App:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption('Gerador de Labirintos')
        self.clock = pygame.time.Clock()
        # Grid criado com dimensões atuais
        self.grid = Grid(GRID_W, GRID_H)
        self.grid.reset()
        self.generators = MazeGenerators(self.grid)
        # selector lists — agora montados a partir dos registries
        self.gen_list = GENERATOR_REGISTRY.copy()  # [(label, method_name), ...]
        # path_list como [(label, {'instant':func,'gen':func}), ...]
        self.path_list = list(PATH_REGISTRY.items())
        # indices
        self.gen_index = 0
        self.path_index = 0
        self.gen_choice = self.gen_list[self.gen_index][1]
        self.path_choice = self.path_list[self.path_index][0]
        # resize controls
        self.temp_w = GRID_W
        self.temp_h = GRID_H
        self.anim_speed = 4   # 0..10 slider (bigger = mais passos por frame)
        self.anim_gen = None
        self.anim_path_gen = None
        self.visited_list = []
        self.path = []
        self.running = True
        self.dragging = None
        self.slider_drag = False
        self.panel_x = WIDTH - UI_WIDTH
        self.buttons = []
        self.create_ui_elements()

    def resize_window(self, new_w, new_h):
        global GRID_W, GRID_H, WIDTH, HEIGHT, CELL_SIZE
        # get current window pixel size
        cur_w, cur_h = self.screen.get_size()
        # available pixels for grid area (do not touch the UI panel)
        avail_w = max(20, cur_w - UI_WIDTH)
        avail_h = max(20, cur_h - TOP_H)
        # compute cell size that would make new_w x new_h fit
        cell_w = avail_w // int(new_w)
        cell_h = avail_h // int(new_h)
        new_cell = min(cell_w, cell_h)
        # If cell size would be less than 4px, resize window to fit grid with cell size 4px
        if new_cell < 4:
            CELL_SIZE = 4
            GRID_W = max(4, min(MAX_CELLS_WIDTH, int(new_w)))
            GRID_H = max(4, min(MAX_CELLS_HEIGHT, int(new_h)))
            WIDTH = max(CELL_SIZE * GRID_W + UI_WIDTH, USER_WIDTH)
            HEIGHT = max(TOP_H + CELL_SIZE * GRID_H, USER_HEIGHT)
            self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        else:
            CELL_SIZE = new_cell
            GRID_W = max(4, min(MAX_CELLS_WIDTH, int(new_w)))
            GRID_H = max(4, min(MAX_CELLS_HEIGHT, int(new_h)))
            WIDTH = max(cur_w, USER_WIDTH)
            HEIGHT = max(cur_h, USER_HEIGHT)
            self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.panel_x = WIDTH - UI_WIDTH
        # recreate grid and generators
        self.grid = Grid(GRID_W, GRID_H)
        self.grid.reset()
        self.generators = MazeGenerators(self.grid)
        # recreate UI elements (rects depend on panel_x)
        self.create_ui_elements()

    def create_ui_elements(self):
        bx = self.panel_x + 10
        by = TOP_H + 10
        w = UI_WIDTH - 20
        h = 28
        gap = 8
        # selectors as fields with arrows
        field_h = h
        self.gen_field_rect = pygame.Rect(bx, by, w, field_h)
        self.gen_left_rect = pygame.Rect(bx, by, field_h, field_h)
        self.gen_right_rect = pygame.Rect(bx + w - field_h, by, field_h, field_h)
        by += field_h + gap
        self.path_field_rect = pygame.Rect(bx, by, w, field_h)
        self.path_left_rect = pygame.Rect(bx, by, field_h, field_h)
        self.path_right_rect = pygame.Rect(bx + w - field_h, by, field_h, field_h)
        by += field_h + gap*2
        # grid size controls
        self.w_label_rect = pygame.Rect(bx, by, w//2-6, h)
        self.h_label_rect = pygame.Rect(bx + w//2+6, by, w//2-6, h)
        by += h + gap
        # width +/-
        btn_w = 34
        self.w_minus_rect = pygame.Rect(bx, by, btn_w, h)
        self.w_plus_rect = pygame.Rect(bx + btn_w + 6, by, btn_w, h)
        # height +/-
        self.h_minus_rect = pygame.Rect(bx + w//2+6, by, btn_w, h)
        self.h_plus_rect = pygame.Rect(bx + w//2+6 + btn_w + 6, by, btn_w, h)
        by += h + gap
        # apply button
        self.apply_rect = pygame.Rect(bx, by, w, h)
        by += h + gap*2
        # action buttons
        self.buttons = []
        acts = [
            ('Gerar (rápido)','gen_once'), ('Gerar (animado)','gen_anim'),
            ('Path (rápido)','run_once'), ('Path (animado)','run_anim'),
            ('Limpar path/visitas','clear'), ('Resetar grid','reset')
        ]
        for text,val in acts:
            self.buttons.append({'rect':pygame.Rect(bx,by,w,h),'type':'action','val':val,'text':text})
            by += h + gap
        self.slider_rect = pygame.Rect(bx, by+10, w, 16)

    def cell_rect(self, x,y):
        return pygame.Rect(x*CELL_SIZE, TOP_H + y*CELL_SIZE, CELL_SIZE, CELL_SIZE)

    def draw(self):
        # background
        self.screen.fill(LIGHT)
        # top bar (texto) - fundo branco, texto preto
        pygame.draw.rect(self.screen, WHITE, (0,0, WIDTH, TOP_H))
        font = pygame.font.SysFont(None, 22)
        txt = f'Grid: {self.grid.width}x{self.grid.height}    Cell size: {CELL_SIZE}px    Geração: {self.gen_list[self.gen_index][0]}    Path: {self.path_list[self.path_index][0]}    Velocidade: {self.anim_speed}'
        surf = font.render(txt, True, BLACK)
        self.screen.blit(surf, (6, 6))

        # grid background
        grid_area = pygame.Rect(0, TOP_H, CELL_SIZE*self.grid.width, CELL_SIZE*self.grid.height)
        pygame.draw.rect(self.screen, WHITE, grid_area)

        # draw visited and path
        for c in self.visited_list:
            rect = self.cell_rect(c.x, c.y)
            pygame.draw.rect(self.screen, YELLOW, rect)
        for x,y in self.path:
            rect = self.cell_rect(x,y)
            pygame.draw.rect(self.screen, GREEN, rect)
        # start/end
        srect = self.cell_rect(*self.grid.start)
        erect = self.cell_rect(*self.grid.end)
        pygame.draw.rect(self.screen, BLUE, srect)
        pygame.draw.rect(self.screen, RED, erect)

        # draw walls
        for x in range(self.grid.width):
            for y in range(self.grid.height):
                c = self.grid.cell(x,y)
                x0 = x*CELL_SIZE
                y0 = TOP_H + y*CELL_SIZE
                if c.walls[0]:
                    pygame.draw.line(self.screen, BLACK, (x0,y0), (x0+CELL_SIZE,y0))
                if c.walls[1]:
                    pygame.draw.line(self.screen, BLACK, (x0+CELL_SIZE,y0), (x0+CELL_SIZE,y0+CELL_SIZE))
                if c.walls[2]:
                    pygame.draw.line(self.screen, BLACK, (x0,y0+CELL_SIZE), (x0+CELL_SIZE,y0+CELL_SIZE))
                if c.walls[3]:
                    pygame.draw.line(self.screen, BLACK, (x0,y0), (x0,y0+CELL_SIZE))

        # UI panel
        pygame.draw.rect(self.screen, WHITE, (self.panel_x, TOP_H, UI_WIDTH, CELL_SIZE*self.grid.height))
        fontb = pygame.font.SysFont(None, 18)
        # gen selector field w/ arrows (appearance inverted)
        pygame.draw.rect(self.screen, LIGHT, self.gen_field_rect)
        pygame.draw.rect(self.screen, BLACK, self.gen_field_rect, 1)
        pygame.draw.rect(self.screen, GRAY, self.gen_left_rect)
        # left arrow (graphically inverted as requested)
        pygame.draw.polygon(self.screen, BLACK, [
            (self.gen_left_rect.centerx-6, self.gen_left_rect.centery),
            (self.gen_left_rect.centerx+2, self.gen_left_rect.centery-6),
            (self.gen_left_rect.centerx+2, self.gen_left_rect.centery+6)
        ])
        pygame.draw.rect(self.screen, GRAY, self.gen_right_rect)
        pygame.draw.polygon(self.screen, BLACK, [
            (self.gen_right_rect.centerx+6, self.gen_right_rect.centery),
            (self.gen_right_rect.centerx-2, self.gen_right_rect.centery-6),
            (self.gen_right_rect.centerx-2, self.gen_right_rect.centery+6)
        ])
        # label
        lbl = self.gen_list[self.gen_index][0]
        self.screen.blit(fontb.render(lbl, True, BLACK), (self.gen_field_rect.x + 36, self.gen_field_rect.y+6))
        # path selector (appearance inverted)
        pygame.draw.rect(self.screen, LIGHT, self.path_field_rect)
        pygame.draw.rect(self.screen, BLACK, self.path_field_rect, 1)
        pygame.draw.rect(self.screen, GRAY, self.path_left_rect)
        pygame.draw.polygon(self.screen, BLACK, [
            (self.path_left_rect.centerx-6, self.path_left_rect.centery),
            (self.path_left_rect.centerx+2, self.path_left_rect.centery-6),
            (self.path_left_rect.centerx+2, self.path_left_rect.centery+6)
        ])
        pygame.draw.rect(self.screen, GRAY, self.path_right_rect)
        pygame.draw.polygon(self.screen, BLACK, [
            (self.path_right_rect.centerx+6, self.path_right_rect.centery),
            (self.path_right_rect.centerx-2, self.path_right_rect.centery-6),
            (self.path_right_rect.centerx-2, self.path_right_rect.centery+6)
        ])
        lbl2 = self.path_list[self.path_index][0]
        self.screen.blit(fontb.render(lbl2, True, BLACK), (self.path_field_rect.x + 36, self.path_field_rect.y+6))

        # grid size controls
        pygame.draw.rect(self.screen, WHITE, self.w_label_rect)
        pygame.draw.rect(self.screen, BLACK, self.w_label_rect, 1)
        pygame.draw.rect(self.screen, WHITE, self.h_label_rect)
        pygame.draw.rect(self.screen, BLACK, self.h_label_rect, 1)
        self.screen.blit(fontb.render(f'Width: {self.temp_w}', True, BLACK), (self.w_label_rect.x+6, self.w_label_rect.y+6))
        self.screen.blit(fontb.render(f'Height: {self.temp_h}', True, BLACK), (self.h_label_rect.x+6, self.h_label_rect.y+6))
        # width buttons
        pygame.draw.rect(self.screen, LIGHT, self.w_minus_rect);
        pygame.draw.rect(self.screen, BLACK, self.w_minus_rect,1);
        self.screen.blit(fontb.render('-', True, BLACK), (self.w_minus_rect.x+10, self.w_minus_rect.y+4))
        pygame.draw.rect(self.screen, LIGHT, self.w_plus_rect);
        pygame.draw.rect(self.screen, BLACK, self.w_plus_rect,1);
        self.screen.blit(fontb.render('+', True, BLACK), (self.w_plus_rect.x+10, self.w_plus_rect.y+4))
        # height buttons
        pygame.draw.rect(self.screen, LIGHT, self.h_minus_rect);
        pygame.draw.rect(self.screen, BLACK, self.h_minus_rect,1);
        self.screen.blit(fontb.render('-', True, BLACK), (self.h_minus_rect.x+10, self.h_minus_rect.y+4))
        pygame.draw.rect(self.screen, LIGHT, self.h_plus_rect);
        pygame.draw.rect(self.screen, BLACK, self.h_plus_rect,1);
        self.screen.blit(fontb.render('+', True, BLACK), (self.h_plus_rect.x+10, self.h_plus_rect.y+4))
        # apply
        pygame.draw.rect(self.screen, LIGHT, self.apply_rect)
        pygame.draw.rect(self.screen, BLACK, self.apply_rect,1)
        self.screen.blit(fontb.render('Aplicar Tamanho', True, BLACK), (self.apply_rect.x+8, self.apply_rect.y+6))

        # draw action buttons
        for btn in self.buttons:
            pygame.draw.rect(self.screen, LIGHT, btn['rect'])
            pygame.draw.rect(self.screen, BLACK, btn['rect'], 1)
            txts = fontb.render(btn['text'], True, BLACK)
            self.screen.blit(txts, (btn['rect'].x+6, btn['rect'].y+6))
        # slider
        pygame.draw.rect(self.screen, (220,220,220), self.slider_rect)
        pygame.draw.rect(self.screen, BLACK, self.slider_rect, 1)
        kx = int(self.slider_rect.x + (self.anim_speed/10.0) * self.slider_rect.w)
        pygame.draw.circle(self.screen, PURPLE, (kx, self.slider_rect.y + self.slider_rect.h//2), 7)
        ltxt = fontb.render('Velocidade (0 lento -> 10 rápido)', True, BLACK)
        self.screen.blit(ltxt, (self.slider_rect.x, self.slider_rect.y - 20))

        pygame.display.flip()

    def run_generator_once(self):
        self.grid.reset(keep_positions=True)
        label, method_name = self.gen_list[self.gen_index]
        method = getattr(self.generators, method_name)
        # método retorna um generator mesmo para animate=False (compatibilidade)
        gen = method(animate=False)
        # consumir generator
        for _ in gen:
            pass
        self.visited_list = []
        self.path = []

    def start_generator_anim(self):
        self.grid.reset(keep_positions=True)
        label, method_name = self.gen_list[self.gen_index]
        method = getattr(self.generators, method_name)
        self.anim_gen = method(animate=True)
        self.visited_list = []
        self.path = []

    def step_generator(self):
        if not self.anim_gen:
            return
        steps = 1 + self.anim_speed
        for _ in range(steps):
            try:
                ev, cell = next(self.anim_gen)
                if ev=='visit' and cell:
                    self.visited_list.append(cell)
                elif ev=='done':
                    self.anim_gen = None
                    break
            except StopIteration:
                self.anim_gen = None
                break

    def run_pathfinder(self):
        self.visited_list = []
        self.path = []
        label, data = self.path_list[self.path_index]
        s = self.grid.start
        e = self.grid.end
        instant = data.get('instant')
        if instant:
            order, path = instant(self.grid, s, e)
            self.visited_list = order
            self.path = path

    def start_path_anim(self):
        self.visited_list = []
        self.path = []
        label, data = self.path_list[self.path_index]
        s = self.grid.start
        e = self.grid.end
        gen = data.get('gen')
        if gen:
            self.anim_path_gen = gen(self.grid, s, e)

    def step_path(self):
        if not self.anim_path_gen:
            return
        steps = 1 + self.anim_speed
        for _ in range(steps):
            try:
                ev, payload = next(self.anim_path_gen)
                if ev=='visit':
                    self.visited_list.append(payload)
                elif ev=='done':
                    self.path = payload
                    self.anim_path_gen = None
                    break
            except StopIteration:
                self.anim_path_gen = None
                break

    def handle_ui_click(self, pos):
        # selectors arrows
        if self.gen_left_rect.collidepoint(pos):
            self.gen_index = (self.gen_index - 1) % len(self.gen_list)
            return True
        if self.gen_right_rect.collidepoint(pos):
            self.gen_index = (self.gen_index + 1) % len(self.gen_list)
            return True
        if self.path_left_rect.collidepoint(pos):
            self.path_index = (self.path_index - 1) % len(self.path_list)
            return True
        if self.path_right_rect.collidepoint(pos):
            self.path_index = (self.path_index + 1) % len(self.path_list)
            return True
        # grid size controls
        if self.w_minus_rect.collidepoint(pos):
            self.temp_w = max(4, self.temp_w - 1); return True
        if self.w_plus_rect.collidepoint(pos):
            self.temp_w = min(MAX_CELLS_WIDTH, self.temp_w + 1); return True
        if self.h_minus_rect.collidepoint(pos):
            self.temp_h = max(4, self.temp_h - 1); return True
        if self.h_plus_rect.collidepoint(pos):
            self.temp_h = min(MAX_CELLS_HEIGHT, self.temp_h + 1); return True
        if self.apply_rect.collidepoint(pos):
            self.resize_window(self.temp_w, self.temp_h)
            return True
        # action buttons
        for btn in self.buttons:
            if btn['rect'].collidepoint(pos):
                v = btn['val']
                if v=='gen_once':
                    self.run_generator_once()
                elif v=='gen_anim':
                    self.start_generator_anim()
                elif v=='run_once':
                    self.run_pathfinder()
                elif v=='run_anim':
                    self.start_path_anim()
                elif v=='clear':
                    self.visited_list = []
                    self.path = []
                elif v=='reset':
                    self.grid.reset()
                    self.visited_list = []
                    self.path = []
                return True
        if self.slider_rect.collidepoint(pos):
            self.slider_drag = True
            self.update_slider_value(pos)
            return True
        return False

    def update_slider_value(self, pos):
        relx = pos[0] - self.slider_rect.x
        frac = max(0.0, min(1.0, relx / self.slider_rect.w))
        self.anim_speed = int(round(frac * 10))

    def handle_events(self):
        for e in pygame.event.get():
            if e.type==pygame.QUIT:
                self.running = False
            elif e.type==pygame.KEYDOWN:
                if e.key==pygame.K_ESCAPE:
                    self.running = False
            elif e.type==pygame.MOUSEBUTTONDOWN:
                if e.button==1:
                    # UI click first
                    if self.handle_ui_click(e.pos):
                        continue
                    mx,my = e.pos
                    if my < TOP_H:
                        continue
                    cellx,celly = (mx//CELL_SIZE), ((my-TOP_H)//CELL_SIZE)
                    mods = pygame.key.get_mods()
                    if 0<=cellx<self.grid.width and 0<=celly<self.grid.height:
                        if mods & pygame.KMOD_SHIFT:
                            self.grid.end = (cellx, celly)
                            self.dragging = 'end'
                        else:
                            self.grid.start = (cellx, celly)
                            self.dragging = 'start'
            elif e.type==pygame.MOUSEBUTTONUP:
                self.dragging = None
                self.slider_drag = False
            elif e.type==pygame.MOUSEMOTION:
                if self.dragging:
                    mx,my = e.pos
                    if my<TOP_H:
                        continue
                    cellx,celly = (mx//CELL_SIZE), ((my-TOP_H)//CELL_SIZE)
                    if 0<=cellx<self.grid.width and 0<=celly<self.grid.height:
                        if self.dragging=='start':
                            self.grid.start = (cellx,celly)
                        else:
                            self.grid.end = (cellx,celly)
                if self.slider_drag:
                    self.update_slider_value(e.pos)

    def loop(self):
        while self.running:
            self.handle_events()
            # animations
            if self.anim_gen:
                self.step_generator()
            if self.anim_path_gen is not None:
                self.step_path()
            self.draw()
            self.clock.tick(FPS)
        pygame.quit()

if __name__=='__main__':
    app = App()
    app.loop()
