import pygame, sys, random, heapq, time

GRID = 8
TILE = 90
W, H = 2000, 1200
FPS = 3

EMPTY, VAULT, CAMERA, DATA, EXIT, ALARM = range(6)

TILE_COLORS = {
    EMPTY:  (28, 30, 50),
    VAULT:  (255, 200, 50),
    CAMERA: (255, 80, 80),
    DATA:   (0, 200, 255),
    EXIT:   (80, 220, 120),
    ALARM:  (220, 80, 200),
}

TILE_BG = {
    EMPTY:  (40, 42, 65),
    VAULT:  (80, 65, 10),
    CAMERA: (80, 20, 20),
    DATA:   (10, 60, 80),
    EXIT:   (20, 70, 35),
    ALARM:  (75, 20, 75),
}

TILE_EMOJI = {
    EMPTY:  "",
    VAULT:  "💎",
    CAMERA: "📷",
    DATA:   "📄",
    EXIT:   "🚪",
    ALARM:  "🚨",
}

TILE_LABEL = {
    EMPTY:  "empty",
    VAULT:  "VAULT",
    CAMERA: "CAMERA",
    DATA:   "DATA",
    EXIT:   "EXIT",
    ALARM:  "ALARM",
}

POWER_VISIBILITY = "visibility"
POWER_CLOAKING   = "cloaking"
POWER_TELEPORT   = "teleport"
POWER_SCRAMBLE   = "scramble"

POWERS = {
    POWER_VISIBILITY: {"cost": 30, "name": "👁 Visibility", "duration": 3},
    POWER_CLOAKING:   {"cost": 25, "name": "🫥 Cloaking",   "duration": 2},
    POWER_TELEPORT:   {"cost": 40, "name": "✨ Teleport",   "duration": 0},
    POWER_SCRAMBLE:   {"cost": 35, "name": "🌪 Scramble",   "duration": 1},
}

class Agent:
    def __init__(self, name, color, pos, agent_type="ai"):
        self.name       = name
        self.color      = color
        self.r, self.c  = pos
        self.score      = 0
        self.secured    = 0
        self.detection  = 0
        self.alive      = True
        self.agent_type = agent_type
        self.resources  = 0
        self.active_powers = {}
        self.last_action   = ""
        self.last_pos      = None

    def pos(self): return (self.r, self.c)

    def get_risk_level(self):
        if self.detection >= 80: return "CRITICAL"
        if self.detection >= 60: return "HIGH"
        if self.detection >= 40: return "MEDIUM"
        if self.detection >= 20: return "LOW"
        return "SAFE"

    def risk_color(self):
        if self.detection >= 80: return (255, 60,  60)
        if self.detection >= 60: return (255, 150, 50)
        if self.detection >= 40: return (255, 220, 80)
        if self.detection >= 20: return (150, 255, 100)
        return (80, 220, 180)

    def has_power(self, p): return p in self.active_powers and self.active_powers[p] > 0

    def activate_power(self, p):
        if self.resources >= POWERS[p]["cost"]:
            self.resources -= POWERS[p]["cost"]
            self.active_powers[p] = POWERS[p]["duration"]
            return True
        return False

    def update_powers(self):
        for p in list(self.active_powers):
            self.active_powers[p] -= 1
            if self.active_powers[p] <= 0:
                del self.active_powers[p]


class Game:
    def __init__(self):
        self.turn     = 0
        self.max_turn = 60
        self.over     = False
        self.last_action_log = []

        self.player_grid    = [[EMPTY]*GRID for _ in range(GRID)]
        self.opponent_grid  = [[EMPTY]*GRID for _ in range(GRID)]
        self.player_visited  = [[False]*GRID for _ in range(GRID)]
        self.opponent_visited= [[False]*GRID for _ in range(GRID)]

        # Reveal layer: stores the ORIGINAL tile type for display purposes
        self.player_reveal   = [[None]*GRID for _ in range(GRID)]
        self.opponent_reveal = [[None]*GRID for _ in range(GRID)]

        self.player_move_count   = 0
        self.opponent_move_count = 0

        all_cells = [(r,c) for r in range(GRID) for c in range(GRID)]
        random.shuffle(all_cells)
        idx = 0
        self.vaults     = all_cells[idx:idx+4];  idx += 4
        self.data_tiles = all_cells[idx:idx+12]; idx += 12
        self.cameras    = all_cells[idx:idx+6];  idx += 6
        self.alarms     = all_cells[idx:idx+5];  idx += 5

        for grid in [self.player_grid, self.opponent_grid]:
            for r,c in self.vaults:     grid[r][c] = VAULT
            for r,c in self.data_tiles: grid[r][c] = DATA
            for r,c in self.cameras:    grid[r][c] = CAMERA
            for r,c in self.alarms:     grid[r][c] = ALARM

        self.exitA = self.get_random_edge_pos()
        self.exitB = self.get_random_edge_pos()
        self.player_grid[self.exitA[0]][self.exitA[1]]   = EXIT
        self.opponent_grid[self.exitB[0]][self.exitB[1]] = EXIT

        player_start   = self.get_random_edge_pos(exclude=[self.exitA])
        opponent_start = self.get_random_edge_pos(exclude=[player_start, self.exitA, self.exitB])

        self.player   = Agent("Shadow",  (100, 200, 255), player_start,   "ai")
        self.opponent = Agent("Phantom", (255, 150, 100), opponent_start, "ai")

        for pos, visited, reveal, grid in [
            (player_start,   self.player_visited,   self.player_reveal,   self.player_grid),
            ((self.exitA[0], self.exitA[1]), self.player_visited, self.player_reveal, self.player_grid),
            (opponent_start, self.opponent_visited, self.opponent_reveal, self.opponent_grid),
            ((self.exitB[0], self.exitB[1]), self.opponent_visited, self.opponent_reveal, self.opponent_grid),
        ]:
            r, c = pos
            visited[r][c] = True
            reveal[r][c]  = grid[r][c]

    def get_random_edge_pos(self, exclude=None):
        if exclude is None: exclude = []
        edges = list(set(
            [(0,c) for c in range(GRID)] +
            [(GRID-1,c) for c in range(GRID)] +
            [(r,0) for r in range(GRID)] +
            [(r,GRID-1) for r in range(GRID)]
        ))
        edges = [e for e in edges if e not in exclude]
        return random.choice(edges) if edges else (random.randint(0,GRID-1), random.randint(0,GRID-1))

    def neighbors(self, r, c):
        for dr, dc in [(1,0),(-1,0),(0,1),(0,-1)]:
            nr, nc = r+dr, c+dc
            if 0 <= nr < GRID and 0 <= nc < GRID:
                yield nr, nc

    def apply_tile(self, agent, grid, visited, reveal, old_r, old_c):
        r, c = agent.r, agent.c
        tile = grid[r][c]

        if visited is not None:
            visited[r][c] = True
        if reveal is not None:
            if reveal[r][c] is None:
                reveal[r][c] = tile  # remember original tile type

        if tile == DATA:
            agent.score += 20
            grid[r][c] = EMPTY
            agent.last_action = "📄 Collected DATA (+20)"
            self.last_action_log.append(f"{agent.name}: {agent.last_action}")

        elif tile == VAULT:
            agent.score += 50
            agent.detection += 15
            grid[r][c] = EMPTY
            agent.last_action = "💎 VAULT hacked (+50, +15 det)"
            self.last_action_log.append(f"{agent.name}: {agent.last_action}")

        elif tile == CAMERA:
            add = 10 if not agent.has_power(POWER_CLOAKING) else 0
            agent.detection += add
            agent.last_action = f"📷 CAMERA ({'+'+str(add) if add else 'blocked'})"
            self.last_action_log.append(f"{agent.name}: {agent.last_action}")

        elif tile == ALARM:
            add = 25 if not agent.has_power(POWER_CLOAKING) else 0
            agent.detection += add
            grid[r][c] = EMPTY
            agent.last_action = f"🚨 ALARM ({'+'+str(add) if add else 'blocked'})"
            self.last_action_log.append(f"{agent.name}: {agent.last_action}")

        elif tile == EXIT:
            if agent.score > 0:
                agent.secured += agent.score
                agent.last_action = f"🚪 ESCAPED +{agent.score}pts!"
                self.last_action_log.append(f"{agent.name}: {agent.last_action}")
            agent.score = 0

        if agent.detection > 100:
            agent.detection = 100
            agent.alive = False
            self.last_action_log.append(f"💀 {agent.name} ELIMINATED!")

    def move_agent(self, agent, grid, visited, reveal, new_r, new_c, is_player=True):
        if 0 <= new_r < GRID and 0 <= new_c < GRID:
            old_r, old_c = agent.r, agent.c
            agent.last_pos = (old_r, old_c)
            agent.r, agent.c = new_r, new_c
            self.apply_tile(agent, grid, visited, reveal, old_r, old_c)

            if not agent.has_power(POWER_CLOAKING):
                agent.detection = min(100, agent.detection + 2)

            agent.update_powers()

            if is_player:
                self.player_move_count += 1
                if self.player_move_count % 4 == 0:
                    agent.resources = min(100, agent.resources + 10)
                    self.last_action_log.append(f"⭐ {agent.name} gained 10 resources!")
            else:
                self.opponent_move_count += 1
                if self.opponent_move_count % 4 == 0:
                    agent.resources = min(100, agent.resources + 10)
                    self.last_action_log.append(f"⭐ {agent.name} gained 10 resources!")

    def is_game_over(self):
        if self.turn >= self.max_turn: return True
        if not self.player.alive or not self.opponent.alive: return True
        return False

    def get_winner(self):
        if not self.player.alive and not self.opponent.alive:
            return "⚖️  TIE — Both Eliminated"
        if not self.player.alive:
            return f"🏆  {self.opponent.name} Wins! {self.player.name} eliminated."
        if not self.opponent.alive:
            return f"🏆  {self.player.name} Wins! {self.opponent.name} eliminated."
        p = self.player.secured + self.player.score
        o = self.opponent.secured + self.opponent.score
        if p > o:   return f"🏆  {self.player.name} Wins!  {p} vs {o}"
        if o > p:   return f"🏆  {self.opponent.name} Wins!  {o} vs {p}"
        return f"⚖️  Tie — Both scored {p} pts"


# ── AI: MINIMAX (Shadow) ──────────────────────────────────────────────────────

def evaluate_state(game, agent, visited):
    score_value  = agent.secured + agent.score
    detection_p  = agent.detection * 2
    resources_b  = agent.resources * 0.5
    alive_b      = 100 if agent.alive else -1000
    unexplored_b = 200 if visited and not visited[agent.r][agent.c] else 0
    return score_value - detection_p + resources_b + alive_b + unexplored_b

def minimax(game, agent, depth, is_maximizing, alpha, beta, grid, visited):
    if depth == 0 or not agent.alive:
        return evaluate_state(game, agent, visited), None

    neighbors = list(game.neighbors(agent.r, agent.c))
    if not neighbors: return evaluate_state(game, agent, visited), None

    def priority(pos):
        r, c = pos
        if not visited[r][c]:
            return (0 if grid[r][c] in (VAULT, DATA) else 1, grid[r][c])
        return (2 if grid[r][c] == EXIT else 3, grid[r][c])

    neighbors.sort(key=priority)

    best_value = -float('inf') if is_maximizing else float('inf')
    best_move  = None

    for nr, nc in neighbors:
        old = (agent.r, agent.c, agent.detection, agent.score, agent.secured,
               agent.resources, agent.active_powers.copy(),
               [row[:] for row in grid], [row[:] for row in visited])

        agent.r, agent.c = nr, nc
        if visited: visited[nr][nc] = True
        game.apply_tile(agent, grid, None, None, old[0], old[1])

        value, _ = minimax(game, agent, depth-1, not is_maximizing, alpha, beta, grid, visited)

        agent.r, agent.c = old[0], old[1]
        agent.detection, agent.score, agent.secured = old[2], old[3], old[4]
        agent.resources, agent.active_powers = old[5], old[6]
        grid[:] = old[7]; visited[:] = old[8]

        if is_maximizing:
            if value > best_value: best_value, best_move = value, (nr, nc)
            alpha = max(alpha, value)
        else:
            if value < best_value: best_value, best_move = value, (nr, nc)
            beta = min(beta, value)
        if beta <= alpha: break

    return best_value, best_move

def shadow_turn(game):
    agent = game.player
    unexp = [(r,c) for r,c in game.neighbors(agent.r, agent.c)
             if not game.player_visited[r][c]]

    if unexp:
        unexp.sort(key=lambda p: -[0,1,3][min(2, game.player_grid[p[0]][p[1]])])
        best_move = unexp[0]
    else:
        _, best_move = minimax(game, agent, 3, True, -float('inf'), float('inf'),
                               game.player_grid, game.player_visited)

    if best_move and agent.last_pos and best_move == agent.last_pos:
        alts = [m for m in game.neighbors(agent.r, agent.c) if m != agent.last_pos]
        if alts: best_move = random.choice(alts)

    if best_move:
        game.move_agent(agent, game.player_grid, game.player_visited,
                        game.player_reveal, best_move[0], best_move[1], is_player=True)

    if (agent.resources >= POWERS[POWER_VISIBILITY]["cost"]
            and random.random() < 0.15
            and not agent.has_power(POWER_VISIBILITY)):
        if agent.activate_power(POWER_VISIBILITY):
            game.last_action_log.append(f"✨ {agent.name} used 👁 Reveal!")
            for nr, nc in game.neighbors(agent.r, agent.c):
                game.player_visited[nr][nc] = True
                if game.player_reveal[nr][nc] is None:
                    game.player_reveal[nr][nc] = game.player_grid[nr][nc]


# ── AI: A* (Phantom) ─────────────────────────────────────────────────────────

def heuristic(a, b): return abs(a[0]-b[0]) + abs(a[1]-b[1])

def astar_path(game, start, goals, grid):
    if not goals: return None
    open_set = [(0, start)]
    came_from, g = {}, {start: 0}
    goal = None
    while open_set:
        _, cur = heapq.heappop(open_set)
        if cur in goals: goal = cur; break
        for nxt in game.neighbors(*cur):
            t = g[cur] + 1
            if nxt not in g or t < g[nxt]:
                g[nxt] = t
                heapq.heappush(open_set, (t + min(heuristic(nxt, gl) for gl in goals), nxt))
                came_from[nxt] = cur
    if goal is None or goal == start:
        nb = list(game.neighbors(*start))
        return random.choice(nb) if nb else None
    cur = goal
    while came_from.get(cur) != start:
        if cur not in came_from:
            nb = list(game.neighbors(*start))
            return random.choice(nb) if nb else None
        cur = came_from[cur]
    return cur

def phantom_turn(game):
    agent = game.opponent
    if (agent.resources >= POWERS[POWER_VISIBILITY]["cost"]
            and random.random() < 0.2
            and not agent.has_power(POWER_VISIBILITY)):
        if agent.activate_power(POWER_VISIBILITY):
            game.last_action_log.append(f"✨ {agent.name} used 👁 Reveal!")
            for nr, nc in game.neighbors(agent.r, agent.c):
                game.opponent_visited[nr][nc] = True
                if game.opponent_reveal[nr][nc] is None:
                    game.opponent_reveal[nr][nc] = game.opponent_grid[nr][nc]

    if (agent.detection > 50 and agent.resources >= POWERS[POWER_CLOAKING]["cost"]
            and not agent.has_power(POWER_CLOAKING)):
        if agent.activate_power(POWER_CLOAKING):
            game.last_action_log.append(f"✨ {agent.name} used 🫥 Cloaking!")

    unexp = [p for p in game.neighbors(agent.r, agent.c)
             if not game.opponent_visited[p[0]][p[1]]]
    if unexp:
        nr, nc = random.choice(unexp)
        game.move_agent(agent, game.opponent_grid, game.opponent_visited,
                        game.opponent_reveal, nr, nc, is_player=False)
        return

    if (agent.r, agent.c) == game.exitB and agent.score > 0:
        game.move_agent(agent, game.opponent_grid, game.opponent_visited,
                        game.opponent_reveal, agent.r, agent.c, is_player=False)
        return

    def try_move(goals):
        m = astar_path(game, agent.pos(), goals, game.opponent_grid)
        if m:
            game.move_agent(agent, game.opponent_grid, game.opponent_visited,
                            game.opponent_reveal, m[0], m[1], is_player=False)
            return True
        return False

    if agent.detection > 70 and try_move([game.exitB]): return
    if agent.detection > 40 and try_move(game.data_tiles): return
    if game.vaults and try_move(game.vaults): return
    if try_move(game.data_tiles): return
    nb = list(game.neighbors(agent.r, agent.c))
    if nb:
        nr, nc = random.choice(nb)
        game.move_agent(agent, game.opponent_grid, game.opponent_visited,
                        game.opponent_reveal, nr, nc, is_player=False)


# ── RENDER ────────────────────────────────────────────────────────────────────

FONT_CACHE = {}

def font(size, bold=False):
    key = (size, bold)
    if key not in FONT_CACHE:
        FONT_CACHE[key] = pygame.font.SysFont("Arial", size, bold=bold)
    return FONT_CACHE[key]

def draw_rect_border(surf, color, rect, radius=8, border=0, border_color=None):
    pygame.draw.rect(surf, color, rect, border_radius=radius)
    if border and border_color:
        pygame.draw.rect(surf, border_color, rect, border, border_radius=radius)

def draw_bar(surf, x, y, w, h, value, max_val, fg, bg=(40,42,65), radius=4):
    draw_rect_border(surf, bg, (x, y, w, h), radius)
    filled = int(w * min(value, max_val) / max_val)
    if filled > 0:
        draw_rect_border(surf, fg, (x, y, filled, h), radius)
    pygame.draw.rect(surf, (80, 85, 120), (x, y, w, h), 1, border_radius=radius)

def draw_grid_view(screen, game, agent, grid, visited, reveal, x0, y0, label):
    # Panel shadow
    pygame.draw.rect(screen, (12,13,25), (x0-4, y0-30, GRID*TILE+10, GRID*TILE+42), border_radius=10)

    # Label bar
    label_color = agent.color
    pygame.draw.rect(screen, (25,27,50), (x0, y0-28, GRID*TILE, 26), border_radius=6)
    pygame.draw.rect(screen, label_color, (x0, y0-28, GRID*TILE, 26), 1, border_radius=6)
    lbl = font(14, bold=True).render(label, True, label_color)
    screen.blit(lbl, (x0 + GRID*TILE//2 - lbl.get_width()//2, y0-26))

    # Grid border
    pygame.draw.rect(screen, (40,43,70), (x0-1, y0-1, GRID*TILE+2, GRID*TILE+2), border_radius=4)

    probs = get_tile_probability(game, grid, agent.r, agent.c, visited)

    for r in range(GRID):
        for c in range(GRID):
            x = x0 + c*TILE
            y = y0 + r*TILE
            cell_rect = (x, y, TILE-1, TILE-1)

            if visited[r][c]:
                original = reveal[r][c] if reveal[r][c] is not None else grid[r][c]
                current  = grid[r][c]

                bg = TILE_BG.get(original, (28,30,50))
                draw_rect_border(screen, bg, cell_rect, radius=4)

                # Dimmer if tile was collected
                if current == EMPTY and original not in (EMPTY, EXIT, CAMERA):
                    dim = pygame.Surface((TILE-1, TILE-1), pygame.SRCALPHA)
                    dim.fill((0,0,0,120))
                    screen.blit(dim, (x, y))

                # Emoji icon
                emoji = TILE_EMOJI.get(original, "")
                if emoji:
                    emo_surf = font(28, bold=False).render(emoji, True, (255,255,255))
                    screen.blit(emo_surf, (x + (TILE-1)//2 - emo_surf.get_width()//2,
                                           y + 8))

                # Label text
                lbl_text = TILE_LABEL.get(original, "")
                if lbl_text and lbl_text != "empty":
                    col = TILE_COLORS.get(original, (200,200,200))
                    if current == EMPTY and original not in (EMPTY, EXIT, CAMERA):
                        col = tuple(max(0, v-60) for v in col)
                        lbl_text = lbl_text + " ✓"
                    txt = font(11, bold=True).render(lbl_text, True, col)
                    screen.blit(txt, (x + (TILE-1)//2 - txt.get_width()//2, y + TILE-22))

                # Grid line
                pygame.draw.rect(screen, (55,58,90), cell_rect, 1, border_radius=4)

            else:
                # Hidden tile
                draw_rect_border(screen, (22,24,42), cell_rect, radius=4)
                pygame.draw.rect(screen, (45,48,75), cell_rect, 1, border_radius=4)

                # Show probability hints for adjacent hidden tiles
                if (abs(r - agent.r) + abs(c - agent.c)) == 1:
                    lines = [
                        (f"💎 {int(probs['vault'])}%",  (220,170,50)),
                        (f"📄 {int(probs['data'])}%",   (80,200,240)),
                        (f"📷 {int(probs['camera'])}%", (230,80,80)),
                        (f"🚨 {int(probs['alarm'])}%",  (210,80,200)),
                    ]
                    for i, (txt, col) in enumerate(lines):
                        s = font(9, bold=False).render(txt, True, col)
                        screen.blit(s, (x+4, y+4 + i*14))
                else:
                    q = font(22, bold=True).render("?", True, (55,58,90))
                    screen.blit(q, (x+(TILE-1)//2-q.get_width()//2,
                                    y+(TILE-1)//2-q.get_height()//2))

    # Draw agent circle
    ax = x0 + agent.c*TILE + TILE//2
    ay = y0 + agent.r*TILE + TILE//2
    # Glow ring
    pygame.draw.circle(screen, tuple(min(255,v+60) for v in agent.color), (ax,ay), 22, 3)
    pygame.draw.circle(screen, agent.color, (ax, ay), 17)
    pygame.draw.circle(screen, (255,255,255), (ax, ay), 17, 2)
    init = font(13, bold=True).render(agent.name[0], True, (10,10,20))
    screen.blit(init, (ax - init.get_width()//2, ay - init.get_height()//2))

    # Stats below grid
    sy = y0 + GRID*TILE + 6
    for i, (label_s, val, col) in enumerate([
        ("Secured", str(agent.secured), (80,220,120)),
        ("In Hand", str(agent.score),   (255,200,80)),
        ("Detect",  f"{agent.detection}%", agent.risk_color()),
    ]):
        txt = font(12, bold=False).render(f"{label_s}: ", True, (130,135,170))
        screen.blit(txt, (x0 + i*280//3*GRID//8 + 2, sy))
        val_s = font(12, bold=True).render(val, True, col)
        screen.blit(val_s, (x0 + i*280//3*GRID//8 + 2 + txt.get_width(), sy))

def get_tile_probability(game, grid, r, c, visited):
    unknown = vaults = data = cameras = alarms = 0
    for row in range(GRID):
        for col in range(GRID):
            if not visited[row][col]:
                unknown += 1
                t = grid[row][col]
                if t == VAULT:  vaults  += 1
                elif t == DATA: data    += 1
                elif t == CAMERA: cameras += 1
                elif t == ALARM: alarms  += 1
    if unknown == 0:
        return {"vault":0,"data":0,"camera":0,"alarm":0}
    return {
        "vault":  vaults/unknown*100,
        "data":   data/unknown*100,
        "camera": cameras/unknown*100,
        "alarm":  alarms/unknown*100,
    }

def draw_info_panel(screen, game, x, y, w, h):
    draw_rect_border(screen, (18,20,38), (x, y, w, h), radius=10,
                     border=1, border_color=(55,58,90))

    def agent_block(agent, ay, label):
        # Agent header
        pygame.draw.rect(screen, (25,28,52), (x+8, ay, w-16, 32), border_radius=6)
        pygame.draw.rect(screen, agent.color, (x+8, ay, w-16, 32), 1, border_radius=6)
        dot = pygame.Surface((10,10), pygame.SRCALPHA)
        pygame.draw.circle(dot, agent.color, (5,5), 5)
        screen.blit(dot, (x+16, ay+11))
        hdr = font(13, bold=True).render(f"  {label}", True, agent.color)
        screen.blit(hdr, (x+22, ay+8))

        ay += 38
        # Score row
        for lbl, val, col in [
            ("Secured", agent.secured, (80,220,120)),
            ("In Hand", agent.score,   (255,200,80)),
        ]:
            lt = font(11).render(lbl+":", True, (120,125,160))
            screen.blit(lt, (x+14, ay))
            vt = font(11, bold=True).render(str(val), True, col)
            screen.blit(vt, (x+14+lt.get_width()+2, ay))
            ay += 18

        # Detection bar
        rc = agent.get_risk_level()
        dt = font(11).render(f"Detection  {agent.detection}/100  [{rc}]", True, agent.risk_color())
        screen.blit(dt, (x+14, ay)); ay += 16
        draw_bar(screen, x+14, ay, w-28, 10, agent.detection, 100, agent.risk_color())
        ay += 16

        # Resources bar
        rt = font(11).render(f"Resources  {agent.resources}/100", True, (120,160,255))
        screen.blit(rt, (x+14, ay)); ay += 16
        draw_bar(screen, x+14, ay, w-28, 10, agent.resources, 100, (80,130,255))
        ay += 16

        # Powers
        if agent.active_powers:
            pt = font(10, bold=True).render("Active Powers:", True, (160,120,220))
            screen.blit(pt, (x+14, ay)); ay += 15
            for p, dur in agent.active_powers.items():
                pname = POWERS[p]["name"]
                ps = font(10).render(f"  {pname} ({dur}t)", True, (150,220,150))
                screen.blit(ps, (x+14, ay)); ay += 14
        return ay + 8

    next_y = agent_block(game.player,   y+10, "SHADOW")
    next_y = agent_block(game.opponent, next_y, "PHANTOM")

    # Action log
    pygame.draw.rect(screen, (22,24,44), (x+8, next_y, w-16, h-(next_y-y)-10), border_radius=6)
    pygame.draw.rect(screen, (55,58,90), (x+8, next_y, w-16, h-(next_y-y)-10), 1, border_radius=6)
    lt = font(11, bold=True).render("ACTION LOG", True, (130,135,180))
    screen.blit(lt, (x+14, next_y+8))
    for i, action in enumerate(game.last_action_log[-14:]):
        col = (160,220,160) if "+" in action else (200,200,230)
        if "ELIM" in action or "💀" in action: col = (255,80,80)
        at = font(10).render(action[:46], True, col)
        screen.blit(at, (x+14, next_y+24+i*17))

def draw_top_bar(screen, game):
    pygame.draw.rect(screen, (14,15,30), (0, 0, W, 55))
    pygame.draw.line(screen, (55,58,90), (0,55), (W,55), 1)
    title = font(20, bold=True).render("⚫  SHADOW HEIST  —  Minimax vs A*", True, (180,100,255))
    screen.blit(title, (W//2 - title.get_width()//2, 14))
    turn_t = font(14).render(f"Turn {game.turn} / {game.max_turn}", True, (110,115,160))
    screen.blit(turn_t, (20, 18))
    hint = font(12).render("ENTER  →  advance one move     SPACE  →  restart", True, (70,75,110))
    screen.blit(hint, (W - hint.get_width() - 20, 20))

def draw_game_over(screen, game):
    overlay = pygame.Surface((W, H), pygame.SRCALPHA)
    overlay.fill((5,5,15,210))
    screen.blit(overlay, (0,0))
    pygame.draw.rect(screen, (25,27,50), (W//2-360, H//2-80, 720, 160), border_radius=16)
    pygame.draw.rect(screen, (100,80,200), (W//2-360, H//2-80, 720, 160), 2, border_radius=16)
    wt = font(32, bold=True).render(game.get_winner(), True, (255,200,80))
    screen.blit(wt, (W//2 - wt.get_width()//2, H//2-55))
    rt = font(16).render("Press SPACE to restart", True, (150,155,200))
    screen.blit(rt, (W//2 - rt.get_width()//2, H//2+20))

def draw(screen, game):
    screen.fill((10, 11, 22))
    draw_top_bar(screen, game)

    left_x   = 40
    right_x  = left_x + GRID*TILE + 70
    panel_x  = right_x + GRID*TILE + 40
    panel_w  = W - panel_x - 20
    panel_h  = H - 80

    draw_grid_view(screen, game, game.player,   game.player_grid,   game.player_visited,
                   game.player_reveal,   left_x,  80, "SHADOW'S VIEW")
    draw_grid_view(screen, game, game.opponent, game.opponent_grid, game.opponent_visited,
                   game.opponent_reveal, right_x, 80, "PHANTOM'S VIEW")
    draw_info_panel(screen, game, panel_x, 68, panel_w, panel_h)

    if game.over:
        draw_game_over(screen, game)


# ── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Shadow Heist — Minimax vs A*")
    clock = pygame.time.Clock()
    game = Game()
    next_to_move = 0

    while True:
        clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            elif event.type == pygame.KEYDOWN:
                if game.over and event.key == pygame.K_SPACE:
                    game = Game(); next_to_move = 0
                elif not game.over and event.key == pygame.K_RETURN:
                    if next_to_move == 0:
                        shadow_turn(game)
                    else:
                        phantom_turn(game)
                    game.turn += 1
                    if game.is_game_over(): game.over = True
                    next_to_move = 1 - next_to_move

        draw(screen, game)
        pygame.display.flip()

if __name__ == "__main__":
    main()