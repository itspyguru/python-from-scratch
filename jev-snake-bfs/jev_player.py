"""Turn the board into words for Jev, and keep count of its calls, time and cost."""
import time

from game import DIRECTIONS, SIZE
from jev import ask_jev


def describe(snake):
    """What the snake sees, in plain words: where the food is, and what is in each of the four cells around the head."""
    hx, hy = snake.body[0]
    fx, fy = snake.food
    parts = []
    if fy != hy:
        parts.append(f"{abs(fy - hy)} {'cell' if abs(fy - hy) == 1 else 'cells'} {'up' if fy < hy else 'down'}")
    if fx != hx:
        parts.append(f"{abs(fx - hx)} {'cell' if abs(fx - hx) == 1 else 'cells'} {'left' if fx < hx else 'right'}")
    state = {"food": " and ".join(parts), "heading": snake.heading}
    for name, (dx, dy) in DIRECTIONS.items():
        cell = (hx + dx, hy + dy)
        if not (0 <= cell[0] < SIZE and 0 <= cell[1] < SIZE):
            state[name] = "wall"
        elif cell in snake.body[:-1]:
            state[name] = "your body"
        elif cell == snake.food:
            state[name] = "food"
        else:
            state[name] = "free"
    return state


class JevPlayer:
    def __init__(self, max_cost=0.25, guard=False):
        self.max_cost = max_cost              # safety limit: a bug can never spend more than this
        self.guard = guard                    # if True, our code vetoes a move into a wall or the body
        self.vetoes = 0
        self.calls = 0
        self.errors = 0
        self.cost = 0.0
        self.thinking = 0.0                   # seconds spent waiting for answers
        self.log = []
        self.last = None

    def move(self, snake):
        if self.cost >= self.max_cost:
            raise SystemExit(f"stopped: Jev spend reached ${self.cost:.4f}")
        state = describe(snake)
        sent = time.time()
        try:
            choice, probs, cost = ask_jev(state)
        except Exception as error:            # a failed call: keep going straight, and count it
            self.errors += 1
            print("Jev call failed:", error)
            return snake.heading
        took = time.time() - sent
        self.calls += 1
        self.cost += cost
        self.thinking += took
        jev_choice = choice
        safe = [name for name in probs if state[name] in ("free", "food")]
        if self.guard and choice not in safe and safe:
            choice = max(safe, key=lambda name: probs[name])   # Jev's best guess among the moves that don't kill us
            self.vetoes += 1
        self.last = {"state": state, "choice": choice, "probabilities": probs}
        self.log.append({"move": snake.moves, "length": len(snake.body), "state": state, "jev_choice": jev_choice,
                         "choice": choice, "probabilities": probs, "latency": round(took, 3), "cost": cost})
        return choice
