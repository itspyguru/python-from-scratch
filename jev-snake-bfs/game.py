"""Snake on a 20 x 20 grid. The same seed always gives the same food, so two players can race fairly."""
import random

import pygame

SIZE = 20                                     # the board is 20 x 20 cells
CELL = 26                                     # pixels per cell on screen
DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

BOARD = (30, 30, 30)                          # VS Code dark
LINE = (45, 45, 48)
FOOD = (244, 135, 113)                        # red
HEAD = (79, 193, 255)                         # accent blue
BODY = (38, 120, 170)
PATH = (220, 220, 170)                        # yellow, the path the bot plans


class Snake:
    def __init__(self, seed=0):
        self.seed = seed
        self.eaten = 0                        # food eaten in total = the score
        self.deaths = 0
        self.moves = 0
        self.best = 3                         # longest the snake has ever been
        self.died_at = []                     # length of the snake at every death
        self.reset()

    def reset(self):
        middle = SIZE // 2
        self.body = [(middle, middle), (middle - 1, middle), (middle - 2, middle)]   # head first
        self.heading = "right"
        self.place_food()

    def place_food(self):
        """Food number N always comes from the same recipe: seed and N. Skip cells the snake is on."""
        rng = random.Random(self.seed * 10000 + self.eaten)
        while True:
            cell = (rng.randrange(SIZE), rng.randrange(SIZE))
            if cell not in self.body:
                self.food = cell
                return

    def step(self, direction):
        """Move one cell. Returns 'ate', 'moved' or 'died'."""
        dx, dy = DIRECTIONS[direction]
        x, y = self.body[0]
        head = (x + dx, y + dy)
        self.moves += 1
        grows = head == self.food
        rest = self.body if grows else self.body[:-1]   # the tail moves out of the way, unless we eat
        inside = 0 <= head[0] < SIZE and 0 <= head[1] < SIZE
        if not inside or head in rest:
            self.deaths += 1
            self.died_at.append(len(self.body))
            self.reset()
            return "died"
        self.body = [head] + rest
        self.heading = direction
        if grows:
            self.eaten += 1
            self.best = max(self.best, len(self.body))
            self.place_food()
            return "ate"
        return "moved"

    def draw(self, screen, left, top, path=None):
        """Draw the board with its top-left corner at (left, top). `path` = cells to mark in yellow."""
        pygame.draw.rect(screen, BOARD, (left, top, SIZE * CELL, SIZE * CELL))
        for i in range(SIZE + 1):
            pygame.draw.line(screen, LINE, (left + i * CELL, top), (left + i * CELL, top + SIZE * CELL))
            pygame.draw.line(screen, LINE, (left, top + i * CELL), (left + SIZE * CELL, top + i * CELL))
        for x, y in path or []:
            pygame.draw.rect(screen, PATH, (left + x * CELL + 10, top + y * CELL + 10, CELL - 20, CELL - 20))
        fx, fy = self.food
        pygame.draw.circle(screen, FOOD, (left + fx * CELL + CELL // 2, top + fy * CELL + CELL // 2), CELL // 2 - 3)
        for i, (x, y) in enumerate(self.body):
            colour = HEAD if i == 0 else BODY
            pygame.draw.rect(screen, colour, (left + x * CELL + 2, top + y * CELL + 2, CELL - 4, CELL - 4),
                             border_radius=6)
