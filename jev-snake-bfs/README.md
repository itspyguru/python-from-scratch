# Jev vs a 40-line BFS bot: who plays Snake better?

Two snakes, the same 20 x 20 board, the same food. On the left a breadth-first search bot (`bfs_bot.py`); on the right
TypeSafe's Jev (`typesafe/jev-1.14` on OpenRouter), told what is around the snake's head in plain words.

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # paste your OpenRouter key
python race.py --left bfs --right jev --seed 1           # the race
python race.py --left bfs --right safe --seed 8 --moves 1500 --speed 30   # the twist: BFS traps itself
```

| File | What it does |
|---|---|
| `game.py` | Snake on a grid; food number N always comes from (seed, N), so both players get the same food |
| `bfs_bot.py` | `bfs()` with a queue, a visited set and parents; `bfs_move()` chases the food; `safe_move()` only eats if it can still reach its tail |
| `jev.py` | one call to Jev's decisions endpoint |
| `jev_player.py` | the board in words for Jev, plus calls, time and cost |
| `race.py` | side by side, live scoreboard; `--frames DIR` saves a PNG per move; a JSON log goes to `runs/` |

Players: `bfs`, `safe`, `jev`, `jev-guard` (Jev, but our code vetoes a move into a wall or the body).
A crash restarts that snake at length 3 and counts a death; the score (food eaten) keeps counting.
