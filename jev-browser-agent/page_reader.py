import re

ROLES = "link|button|textbox|searchbox|combobox|checkbox|radio"
MAX_ELEMENTS = 150
LINE = re.compile(rf"""- '?({ROLES}) "(.+?)".*?\[ref=(\w+)\]""")


def read_elements(page):
    snapshot = page.aria_snapshot(mode="ai")
    elements = []
    for role, name, ref in LINE.findall(snapshot):
        elements.append({"id": ref, "role": role, "name": name})
    return elements[:MAX_ELEMENTS]


if __name__ == "__main__":
    import sys
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(sys.argv[1])
        elements = read_elements(page)
        for e in elements[:15]:
            print(e["id"], e["role"], e["name"])
        print(len(elements), "elements")
        browser.close()
