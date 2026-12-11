"""Two snakes, same board, same food. Run: python race.py --left bfs --right jev --seed 1"""
import argparse
import json
import time
from pathlib import Path

import pygame

from bfs_bot import bfs_move, safe_move
from game import CELL, SIZE, Snake
from jev_player import JevPlayer

NAMES = {"bfs": "BFS bot (40 lines)", "safe": "BFS + tail check", "jev": "Jev (typesafe/jev-1.14)",
         "jev-guard": "Jev + veto"}
WHITE, GREY, RED, GREEN = (230, 230, 230), (150, 150, 150), (244, 71, 71), (78, 201, 176)

parser = argparse.ArgumentParser()
parser.add_argument("--left", choices=NAMES, default="bfs")
parser.add_argument("--right", choices=NAMES, default="jev")
parser.add_argument("--seed", type=int, default=1)
parser.add_argument("--moves", type=int, default=300, help="moves each snake gets")
parser.add_argument("--speed", type=float, default=10, help="most moves per second (0 = no limit)")
parser.add_argument("--hold", type=float, default=1.5, help="seconds to freeze on a crash")
parser.add_argument("--max-cost", type=float, default=0.25, help="stop if Jev's spend reaches this (USD)")
parser.add_argument("--frames", help="save a PNG of every move into this folder")
args = parser.parse_args()


class Side:
    """One player: its snake, its brain, and its numbers for the scoreboard."""

    def __init__(self, kind):
        self.kind = kind
        self.snake = Snake(args.seed)
        self.jev = JevPlayer(args.max_cost, guard=kind == "jev-guard") if kind.startswith("jev") else None
        self.decisions = 0
        self.thinking = 0.0                   # seconds spent deciding
        self.path = []
        self.crash = None                     # the body just before a crash, to freeze on

    def play(self):
        start = time.perf_counter()
        if self.jev:
            direction = self.jev.move(self.snake)
        else:
            direction, self.path = (bfs_move if self.kind == "bfs" else safe_move)(self.snake)
        self.thinking += time.perf_counter() - start
        self.decisions += 1
        before = (list(self.snake.body), self.snake.food)
        if self.snake.step(direction) == "died":
            self.crash = before
        self.path = self.path[1:] if not self.crash else []   # the head is now on the first cell

    def per_second(self):
        return self.decisions / self.thinking if self.thinking else 0


pygame.init()
screen = pygame.display.set_mode((1280, 720))
pygame.display.set_caption("Jev vs BFS")
clock = pygame.time.Clock()
big = pygame.font.SysFont("dejavusans", 30, bold=True)
small = pygame.font.SysFont("dejavusansmono", 19)
sides = [Side(args.left), Side(args.right)]


def draw(move):
    screen.fill((20, 20, 20))
    title = f"seed {args.seed}   move {move}/{args.moves}"
    screen.blit(small.render(title, True, GREY), (640 - small.size(title)[0] // 2, 12))
    for side, left in zip(sides, (60, 700)):
        snake = side.snake
        length = len(side.crash[0]) if side.crash else len(snake.body)
        screen.blit(big.render(NAMES[side.kind], True, WHITE), (left, 40))
        screen.blit(small.render(f"score {snake.eaten:<3}  length {length:<3} best {snake.best:<3}",
                                 True, WHITE), (left, 84))
        rate = f"{side.per_second():,.0f}" if side.per_second() >= 10 else f"{side.per_second():.1f}"
        cost = f"${side.jev.cost:.4f}" if side.jev else "$0"
        screen.blit(small.render(f"deaths {snake.deaths}   {rate} decisions/s   cost {cost}", True,
                                 RED if snake.deaths else GREEN), (left, 110))
        if side.crash:
            body, food = side.crash
            frozen = Snake(args.seed)
            frozen.body, frozen.food = body, food
            frozen.draw(screen, left, 140)
            pygame.draw.rect(screen, (20, 20, 20), (left + 170, 140 + SIZE * CELL // 2 - 30, 180, 60), border_radius=8)
            screen.blit(big.render("CRASH", True, RED), (left + 212, 140 + SIZE * CELL // 2 - 20))
        else:
            snake.draw(screen, left, 140, side.path)
        if side.jev and side.jev.last:
            p = side.jev.last["probabilities"][side.jev.last["choice"]]
            note = f"Jev: {side.jev.last['choice']} ({p:.0%})"
        elif side.path:
            note = f"path to {'food' if side.path[-1] == snake.food else 'tail'}: {len(side.path)} cell{'s' if len(side.path) > 1 else ''}"
        else:
            note = ""
        screen.blit(small.render(note, True, GREY), (left, 140 + SIZE * CELL + 12))
    pygame.display.flip()
    if args.frames:
        Path(args.frames).mkdir(parents=True, exist_ok=True)
        pygame.image.save(screen, f"{args.frames}/move_{move:05d}.png")


start = time.time()
running = True
move = 0
draw(move)
while running and move < args.moves:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
    for side in sides:
        side.crash = None
        side.play()
    move += 1
    draw(move)
    if any(side.crash for side in sides) and args.hold:
        time.sleep(args.hold)
    if args.speed:
        clock.tick(args.speed)

summary = {"seed": args.seed, "moves": move, "wall_seconds": round(time.time() - start, 1), "players": []}
for side in sides:
    snake = side.snake
    row = {"player": side.kind, "score": snake.eaten, "length": len(snake.body), "best": snake.best,
           "deaths": snake.deaths, "died_at_length": snake.died_at,
           "decisions_per_second": round(side.per_second(), 1)}
    if side.jev:
        latencies = sorted(r["latency"] for r in side.jev.log) or [0]
        row.update({"calls": side.jev.calls, "errors": side.jev.errors, "vetoes": side.jev.vetoes, "cost_usd": round(side.jev.cost, 5),
                    "median_latency": latencies[len(latencies) // 2]})
    summary["players"].append(row)
print(json.dumps(summary))
Path("runs").mkdir(exist_ok=True)
name = f"runs/{time.strftime('%Y%m%d-%H%M%S')}-{args.left}-vs-{args.right}-seed{args.seed}.json"
logs = {side.kind: side.jev.log for side in sides if side.jev}
Path(name).write_text(json.dumps({"summary": summary, "jev_log": logs}, indent=1))
pygame.quit()
