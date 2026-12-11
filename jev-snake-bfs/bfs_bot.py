"""A 40-line Snake bot: breadth-first search from the head to the food, with the snake's own body as walls."""
from collections import deque

from game import DIRECTIONS, SIZE


def bfs(start, goal, walls):
    """The shortest path from start to goal that avoids walls, as a list of cells. None if there is no way."""
    queue = deque([start])                    # cells waiting to be explored, oldest first
    visited = {start}                         # cells we have already put in the queue
    parent = {}                               # parent[cell] = the cell we came from
    while queue:
        cell = queue.popleft()
        if cell == goal:
            path = []
            while cell != start:              # walk the parents back from the goal to the start
                path.append(cell)
                cell = parent[cell]
            return path[::-1]
        x, y = cell
        for dx, dy in DIRECTIONS.values():
            nxt = (x + dx, y + dy)
            inside = 0 <= nxt[0] < SIZE and 0 <= nxt[1] < SIZE
            if inside and nxt not in walls and nxt not in visited:
                visited.add(nxt)
                parent[nxt] = cell
                queue.append(nxt)
    return None


def direction_to(head, cell):
    """Which direction takes the head into the cell next to it."""
    for name, (dx, dy) in DIRECTIONS.items():
        if (head[0] + dx, head[1] + dy) == cell:
            return name


def bfs_move(snake):
    """Follow the shortest path to the food. If there is none, take any move that doesn't kill us now."""
    head = snake.body[0]
    walls = set(snake.body[:-1])              # the tail moves away this turn, so it is not a wall
    path = bfs(head, snake.food, walls)
    if path:
        return direction_to(head, path[0]), path
    for name, (dx, dy) in DIRECTIONS.items():
        cell = (head[0] + dx, head[1] + dy)
        if 0 <= cell[0] < SIZE and 0 <= cell[1] < SIZE and cell not in walls:
            return name, []
    return snake.heading, []                  # boxed in: nothing is safe


def safe_move(snake):
    """The fix: only eat the food if, after eating, the head can still reach the tail. Else follow the tail."""
    head = snake.body[0]
    walls = set(snake.body[:-1])
    path = bfs(head, snake.food, walls)
    if path:
        after = (path[::-1] + snake.body)[:len(snake.body) + 1]   # the body once we have eaten (one longer)
        if bfs(after[0], after[-1], set(after[:-1])):
            return direction_to(head, path[0]), path
    to_tail = bfs(head, snake.body[-1], walls)
    if to_tail:
        return direction_to(head, to_tail[0]), to_tail
    return bfs_move(snake)
