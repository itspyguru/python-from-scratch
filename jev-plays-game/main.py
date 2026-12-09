"""Jev plays Gap Flyer. Run: python main.py --player jev   (or keyboard, rules, jev-wait)"""
import argparse
import json
import time
from pathlib import Path

import pygame

from brain import JevPlayer, describe, rule_player
from game import HEIGHT, WIDTH, WHITE, Game
from jev import ask_jev

parser = argparse.ArgumentParser()
parser.add_argument("--player", choices=["keyboard", "rules", "jev", "jev-wait"], default="keyboard")
parser.add_argument("--seed", type=int, default=None)
parser.add_argument("--frames", help="save a PNG every 10th frame into this folder")
parser.add_argument("--max-seconds", type=float, default=120, help="stop after this much game time")
args = parser.parse_args()

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Gap Flyer")
clock = pygame.time.Clock()
big = pygame.font.SysFont(None, 64)
small = pygame.font.SysFont(None, 26)

game = Game(args.seed)
jev = None
calls, cost, log = 0, 0.0, []
shown = None                                  # the last answer, for the panel at the bottom

if args.player == "jev":
    jev = JevPlayer(game)
    jev.start()
    while jev.calls == 0:                     # "get ready": wait for the very first answer
        time.sleep(0.05)

clock.tick()                                  # reset the clock, so the wait above doesn't count as game time
start = time.time()
frame = 0
running = True
while running and game.alive and game.time < args.max_seconds:
    dt = clock.tick(60) / 1000
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE and args.player == "keyboard":
            game.flap()

    if args.player == "rules":
        if rule_player(describe(game)) == "flap":
            game.flap()
    elif args.player == "jev":
        if jev.decide() == "flap":
            game.flap()
        shown = jev.last_answer
    elif args.player == "jev-wait":
        dt = 1 / 60                           # the game stands still while Jev thinks
        if frame % 6 == 0:                    # ask 10 times per second of game time
            sent = time.time()
            state = describe(game)
            choice, probs, c = ask_jev(state)
            calls, cost = calls + 1, cost + c
            log.append({"t": round(game.time, 2), "state": state, "choice": choice, "probabilities": probs,
                             "latency": round(time.time() - sent, 3), "cost": c})
            shown = {"state": state, "choice": choice, "probabilities": probs}
            if choice == "flap":
                game.flap()

    game.update(dt)
    game.draw(screen)
    screen.blit(big.render(str(game.score), True, WHITE), (WIDTH // 2 - 15, 30))
    if shown:
        p = shown["probabilities"]["flap"]
        pygame.draw.rect(screen, (14, 15, 30), (0, HEIGHT - 76, WIDTH, 76))
        pygame.draw.rect(screen, (60, 60, 90), (20, HEIGHT - 64, 200, 22), border_radius=6)
        pygame.draw.rect(screen, (255, 196, 61), (20, HEIGHT - 64, int(200 * p), 22), border_radius=6)
        screen.blit(small.render(f"Jev: {shown['choice']}  (flap {p:.0%})", True, WHITE), (232, HEIGHT - 62))
        words = f"{shown['state']['bird']}, {shown['state']['bird_is']}"
        screen.blit(small.render(words, True, (170, 170, 200)), (20, HEIGHT - 32))
    pygame.display.flip()
    if args.frames and frame % 10 == 0:
        Path(args.frames).mkdir(parents=True, exist_ok=True)
        pygame.image.save(screen, f"{args.frames}/frame_{frame:05d}.png")
    frame += 1

wall_seconds = time.time() - start
if jev:
    jev.running = False
    calls, cost, log = jev.calls, jev.cost, jev.log
summary = {"player": args.player, "seed": args.seed, "score": game.score, "crashed": not game.alive,
           "game_seconds": round(game.time, 1), "wall_seconds": round(wall_seconds, 1),
           "jev_calls": calls, "calls_per_second": round(calls / wall_seconds, 1), "cost_usd": round(cost, 5)}
if log:
    latencies = sorted(row["latency"] for row in log)
    summary["median_latency"] = latencies[len(latencies) // 2]
print(json.dumps(summary))
Path("runs").mkdir(exist_ok=True)
name = f"runs/{time.strftime('%Y%m%d-%H%M%S')}-{args.player}-seed{args.seed}.json"
Path(name).write_text(json.dumps({"summary": summary, "decisions": log}, indent=1))
pygame.quit()
