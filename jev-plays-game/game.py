"""Gap Flyer: a small Flappy-style game. A little bird flies through gaps in moving green walls."""
import random

import pygame

WIDTH, HEIGHT = 480, 640
GRAVITY = 500        # pixels per second, per second (pulls the bird down)
FLAP_SPEED = -220    # one flap sets the speed to 220 px/s upwards
WALL_SPEED = 110     # walls move left at 110 px/s
WALL_WIDTH = 70
GAP = 230            # height of the hole in each wall
WALL_SPACING = 280   # pixels between two walls
BIRD_X = 110
BIRD_R = 16

SKY = (24, 26, 48)
WALL = (76, 175, 80)          # green walls
WALL_EDGE = (46, 125, 50)     # darker green outline
WALL_SHINE = (129, 212, 120)  # light stripe so the wall looks round
BIRD = (255, 196, 61)         # yellow body
BELLY = (255, 236, 179)       # pale belly
WING = (245, 160, 40)         # orange wing
BEAK = (255, 120, 70)
WHITE = (240, 240, 240)


class Game:
    def __init__(self, seed=None):
        self.random = random.Random(seed)
        self.bird_y = HEIGHT / 2
        self.speed_y = 0
        self.score = 0
        self.alive = True
        self.time = 0.0
        self.walls = []                       # each wall: {"x": left edge, "gap_y": middle of the hole}
        for i in range(3):
            self.add_wall(WIDTH + i * WALL_SPACING)

    def add_wall(self, x):
        if self.walls:                        # keep the next hole within reach of the last one
            last = self.walls[-1]["gap_y"]
            gap_y = self.random.randint(max(170, last - 160), min(HEIGHT - 170, last + 160))
        else:
            gap_y = HEIGHT // 2
        self.walls.append({"x": x, "gap_y": gap_y, "passed": False})

    def flap(self):
        self.speed_y = FLAP_SPEED

    def next_wall(self, ahead=0.0):
        """The first wall the bird has not passed yet (or will not have passed, `ahead` seconds from now)."""
        for wall in self.walls:
            if wall["x"] - WALL_SPEED * ahead + WALL_WIDTH > BIRD_X - BIRD_R:
                return wall

    def wall_rects(self, wall):
        top = pygame.Rect(int(wall["x"]), 0, WALL_WIDTH, int(wall["gap_y"] - GAP / 2))
        bottom = pygame.Rect(int(wall["x"]), int(wall["gap_y"] + GAP / 2), WALL_WIDTH, HEIGHT)
        return top, bottom

    def update(self, dt):
        """Move everything forward by dt seconds, then check for a crash."""
        self.time += dt
        self.speed_y += GRAVITY * dt
        self.bird_y += self.speed_y * dt
        for wall in self.walls:
            wall["x"] -= WALL_SPEED * dt
            if not wall["passed"] and wall["x"] + WALL_WIDTH < BIRD_X - BIRD_R:
                wall["passed"] = True
                self.score += 1
        if self.walls[0]["x"] < -WALL_WIDTH:
            self.walls.pop(0)
            self.add_wall(self.walls[-1]["x"] + WALL_SPACING)

        bird = pygame.Rect(BIRD_X - BIRD_R, int(self.bird_y) - BIRD_R, BIRD_R * 2, BIRD_R * 2)
        for wall in self.walls:
            top, bottom = self.wall_rects(wall)
            if bird.colliderect(top) or bird.colliderect(bottom):
                self.alive = False
        if self.bird_y > HEIGHT - BIRD_R or self.bird_y < BIRD_R:
            self.alive = False

    def draw(self, screen):
        screen.fill(SKY)
        for wall in self.walls:
            for rect in self.wall_rects(wall):
                pygame.draw.rect(screen, WALL, rect, border_radius=10)
                shine = pygame.Rect(rect.x + 10, rect.y, 10, rect.height)
                pygame.draw.rect(screen, WALL_SHINE, shine)
                pygame.draw.rect(screen, WALL_EDGE, rect, width=4, border_radius=10)
        self.draw_bird(screen, BIRD_X, int(self.bird_y))

    def draw_bird(self, screen, x, y):
        """A round bird: body, belly, a wing that flaps, an eye and a beak."""
        pygame.draw.polygon(screen, WING, [(x - 14, y), (x - 26, y - 7), (x - 24, y + 6)])    # tail
        pygame.draw.ellipse(screen, BIRD, (x - 18, y - 15, 36, 30))                           # body
        pygame.draw.ellipse(screen, BELLY, (x - 8, y + 1, 22, 12))                            # belly
        wing_up = int(self.time * 8) % 2 == 0 or self.speed_y < 0                            # flaps while rising
        wing_y = y - 10 if wing_up else y + 2
        pygame.draw.ellipse(screen, WING, (x - 16, wing_y, 18, 11))                           # wing
        pygame.draw.polygon(screen, BEAK, [(x + 14, y - 3), (x + 27, y + 1), (x + 14, y + 6)])
        pygame.draw.circle(screen, WHITE, (x + 7, y - 6), 6)                                  # eye
        pygame.draw.circle(screen, SKY, (x + 9, y - 6), 3)
