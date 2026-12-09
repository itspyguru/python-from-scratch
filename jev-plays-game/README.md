# Jev plays a game (pyGuru Build #11)

**Gap Flyer** is a tiny Flappy-style game in pygame. A bird must fly through gaps in moving walls.
Here it's played by **Jev** (`typesafe/jev-1.14` on OpenRouter), a "System One" model: you send it the
situation and a typed question ("flap or wait?"), and it sends back a choice with probabilities, in
about 0.4 s.

```bash
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                # then paste your own OpenRouter key into .env

python jev.py                       # one test question
python main.py                      # you play: press SPACE to flap
python main.py --player rules       # a 1-line if-statement plays (baseline, no AI)
python main.py --player jev-wait    # Jev plays; the game freezes while Jev thinks
python main.py --player jev         # Jev plays in real time (a new question every 0.1 s)
```

Options: `--seed 3` (same walls every time), `--max-seconds 60`, `--frames frames/` (save every 10th frame).
Every run prints a summary and saves each decision to `runs/`.

## Files

| File | Job |
|---|---|
| `game.py` | the game: physics, walls, `pygame.Rect` collisions, drawing |
| `jev.py` | one function, `ask_jev(state)`: POST to OpenRouter's decisions endpoint |
| `brain.py` | `describe()` turns the game into words; `rule_player`; `JevPlayer` (a thread per question) |
| `main.py` | the game loop, the players, the panel, the summary |

## Why real time is hard, and what we do

Jev answers in about 0.4 s. In that time the bird falls a long way, so an answer about "now" is
already out of date when it arrives. Two fixes, both needed (measured, see the research note):

1. **Ask about the future.** `describe(game, ahead=latency)` describes where the bird *will be*
   when the answer lands (if nobody flaps).
2. **Throw away stale answers.** After a flap, any answer that was asked before the flap is about
   a world that no longer exists, so `decide()` ignores it.

And Jev reads words better than numbers: `{"bird": "far below the gap", "bird_is": "falling"}`.

Measured on our server (9 Dec 2026): median answer 0.41 s, ~9.8 calls a second at ~$0.000015 each, so
~$0.009 per minute of play. `max_calls=2000` stops the questions after about 3.4 minutes (~$0.03).
