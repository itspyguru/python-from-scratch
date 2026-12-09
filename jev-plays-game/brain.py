"""Turn the game into words, and the two players that read them: a 1-line rule, and Jev."""
import threading
import time

from game import GRAVITY
from jev import ask_jev


def describe(game, ahead=0.0):
    """The bird's situation in plain words, `ahead` seconds in the future (if nobody flaps)."""
    y = game.bird_y + game.speed_y * ahead + 0.5 * GRAVITY * ahead ** 2
    speed = game.speed_y + GRAVITY * ahead
    wall = game.next_wall(ahead)
    below = y - wall["gap_y"]                 # positive = the bird is below the middle of the gap

    if below > 60:
        place = "far below the gap"
    elif below > 15:
        place = "a little below the middle of the gap"
    elif below < -60:
        place = "far above the gap"
    elif below < -15:
        place = "a little above the middle of the gap"
    else:
        place = "in the middle of the gap"

    if speed > 50:
        motion = "falling"
    elif speed < -50:
        motion = "rising"
    else:
        motion = "floating"
    return {"bird": place, "bird_is": motion}


def rule_player(state):
    """The baseline: one if-statement, no AI."""
    if "below" in state["bird"] and state["bird_is"] != "rising":
        return "flap"
    return "wait"


class JevPlayer:
    """Asks Jev in the background, so the game never stops to wait for an answer."""

    def __init__(self, game, max_calls=2000):
        self.game = game
        self.max_calls = max_calls
        self.lock = threading.Lock()
        self.latency = 0.45                   # seconds; updated after every answer
        self.newest = None                    # the newest answer we have not used yet
        self.last_flap = 0.0
        self.calls = 0
        self.cost = 0.0
        self.log = []
        self.running = True
        self.last_answer = None

    def start(self):
        threading.Thread(target=self.send_questions, daemon=True).start()

    def send_questions(self):
        """Every 0.1 s, start a new thread that asks Jev one question. About 4 are waiting at any time."""
        while self.running and self.game.alive and self.calls < self.max_calls:
            threading.Thread(target=self.ask_once, daemon=True).start()
            time.sleep(0.1)

    def ask_once(self):
        sent = time.time()
        state = describe(self.game, ahead=self.latency)   # ask about the moment the answer lands
        choice, probs, cost = ask_jev(state)
        took = time.time() - sent
        with self.lock:
            self.calls += 1
            self.cost += cost
            self.latency = 0.8 * self.latency + 0.2 * took
            self.log.append({"t": round(self.game.time, 2), "state": state, "choice": choice,
                             "probabilities": probs, "latency": round(took, 3), "cost": cost})
            if self.newest is None or sent > self.newest["sent"]:
                self.newest = {"sent": sent, "state": state, "choice": choice, "probabilities": probs}

    def decide(self):
        """Called every frame. Returns 'flap', 'wait', or None if there is nothing new."""
        with self.lock:
            answer, self.newest = self.newest, None
        if answer is None or answer["sent"] < self.last_flap:
            return None                       # no answer yet, or it was about the world before our last flap
        if answer["choice"] == "flap":
            self.last_flap = time.time()
        self.last_answer = answer
        return answer["choice"]
