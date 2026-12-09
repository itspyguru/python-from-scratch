import sys

from playwright.sync_api import sync_playwright

from jev import ask_jev
from page_reader import read_elements

ACTIONS = {
    "click": "Click a link or button from `elements`",
    "type": "Type text into a search box or text field from `elements`",
    "press_enter": "Press Enter to submit the text that was just typed",
    "done": "The `goal` is already achieved on this page, nothing left to do",
}
SURE = 0.6
RISKY = 0.7
MAX_STEPS = 10


def text_options(goal):
    words = goal.split()
    options = []
    for start in range(len(words)):
        for end in range(start + 1, min(start + 5, len(words)) + 1):
            options.append(" ".join(words[start:end]))
    return options


def build_questions(goal, elements):
    targets = {e["id"]: None for e in elements}
    targets["none"] = "No element is needed for the next action"
    return {
        "action": {
            "type": "choice",
            "instructions": "What is the next browser action that gets closer to `goal`? `history` lists what was already done.",
            "criteria": ACTIONS,
        },
        "target": {
            "type": "choice",
            "instructions": "Which element in `elements` should the next action use? Each line starts with the element id.",
            "criteria": targets,
        },
        "risky": {
            "type": "noul",
            "instructions": "Would the next action buy, pay, place an order, delete, send or post something that is hard to undo?",
            "criteria": {"true": "hard to undo", "false": "safe, easy to undo"},
        },
    }


def pick_text(goal, field):
    question = {
        "text": {
            "type": "choice",
            "instructions": f"Which option is exactly the text to type into the {field} field, as written in `goal`?",
            "criteria": {t: None for t in text_options(goal)},
        }
    }
    answers, cost, seconds = ask_jev({"goal": goal}, question)
    text = answers["text"]["choice"]
    print(f'   text    "{text}"  {answers["text"]["probabilities"][text]:.2f}')
    return text, cost


def ask_user(question):
    reply = input(f"   ?? {question} (y/n): ")
    return reply.strip().lower() == "y"


def run_goal(page, goal):
    history = []
    cost_so_far = 0
    for step in range(1, MAX_STEPS + 1):
        elements = read_elements(page)
        names = {e["id"]: f'{e["role"]} "{e["name"]}"' for e in elements}
        state = {
            "goal": goal,
            "page": {"url": page.url, "title": page.title()},
            "elements": [f"{e['id']} {names[e['id']]}" for e in elements],
            "history": history,
        }
        answers, cost, seconds = ask_jev(state, build_questions(goal, elements))
        cost_so_far += cost

        action = answers["action"]["choice"]
        p_action = answers["action"]["probabilities"][action]
        target = answers["target"]["choice"]
        p_target = answers["target"]["probabilities"][target]
        risky = answers["risky"]["noul"]
        print(f"\nStep {step}  ({len(elements)} elements, {seconds:.2f} s)")
        print(f"   action  {action}  {p_action:.2f}")
        print(f"   target  {target} {names.get(target, '')}  {p_target:.2f}")
        print(f"   risky   {risky:.2f}")

        if p_action < SURE and not ask_user(f"{action}? Jev is only {p_action:.0%} sure"):
            print("   => stopped by you")
            return cost_so_far

        if action == "done":
            print("   => done")
            return cost_so_far

        if action in ("click", "type"):
            if target == "none":
                print("   => Jev found nothing to use on this page, stopping")
                return cost_so_far
            if p_target < SURE and not ask_user(f"Use {names[target]}? Jev is only {p_target:.0%} sure"):
                print("   => stopped by you")
                return cost_so_far

        if risky >= RISKY and not ask_user(f"This looks risky ({risky:.0%}). Go ahead?"):
            print("   => stopped by you")
            return cost_so_far

        element = page.locator(f"aria-ref={target}")
        if action == "click":
            element.click()
            history.append(f"clicked {names[target]}")
        elif action == "type":
            text, text_cost = pick_text(goal, names[target])
            cost_so_far += text_cost
            element.fill(text)
            history.append(f'typed "{text}" into {names[target]}')
        elif action == "press_enter":
            page.keyboard.press("Enter")
            history.append("pressed Enter")
        page.wait_for_timeout(1000)
        page.wait_for_load_state()
        print(f"   => {history[-1]}  |  now on: {page.title()}")
    print(f"\n   => stopped after {MAX_STEPS} steps")
    return cost_so_far


def main(start_url):
    total_cost = 0
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        page = browser.new_page()
        page.goto(start_url)
        while True:
            goal = input("\nYou: ")
            if goal in ("", "quit"):
                break
            total_cost += run_goal(page, goal)
            print(f"\nTotal cost so far: ${total_cost:.6f}")
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1])
