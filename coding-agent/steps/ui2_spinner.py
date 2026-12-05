"""Beat: a spinner that never looks frozen: our arc, a verb with a light sweeping across it, time and tokens."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from kaarigar.ui import Screen

screen = Screen(price=(1e-7, 5e-7))
screen.start()
for i in range(60):                       # pretend the model is working for 6 seconds
    screen.tin, screen.tout = i * 180, i * 9
    time.sleep(0.1)
screen.stop()
print("done")
