"""Drive the running app in a real browser (installed Edge), capture screenshots and report problems.

Start a backend and a frontend first. This RESETS the backend's dataset, so point it at a throwaway
database.  Usage: python scripts/screenshots.py [frontend_url]
"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4173"
OUT = Path(__file__).resolve().parents[2] / "docs" / "screenshots"
PAGES = {"dashboard": "/", "sessions": "/sessions", "speakers": "/speakers", "rooms": "/rooms",
         "builder": "/builder", "timetable": "/timetable", "validation": "/validation", "analytics": "/analytics"}
problems: list[str] = []


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("console", lambda m: problems.append(f"console {m.type}: {m.text} @ {page.url}")
                if m.type in ("error", "warning") else None)
        page.on("pageerror", lambda e: problems.append(f"page error: {e} @ {page.url}"))
        page.on("response", lambda r: problems.append(f"HTTP {r.status}: {r.url}") if r.status >= 400 else None)

        def go(path: str) -> None:
            page.goto(BASE + path)
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(1200)

        def shot(name: str) -> None:
            page.wait_for_timeout(5500 if page.locator('[aria-live="polite"] [role="status"]').count() else 300)
            # Grow the viewport to the page height so the sticky header and sidebar render in place.
            size = page.viewport_size
            height = page.evaluate("document.documentElement.scrollHeight")
            page.set_viewport_size({"width": size["width"], "height": max(size["height"], height)})
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(800)
            page.screenshot(path=str(OUT / f"{name}.png"))
            page.set_viewport_size(size)

        page.request.post(f"{BASE}/api/v1/dataset/reset", data={"dataset": "primary"})
        go("/builder")
        page.get_by_role("button", name="Compare both algorithms").click()
        page.get_by_text("Algorithm comparison").wait_for()
        page.get_by_role("button", name="Generate schedule").click()
        page.get_by_text("Result · run").wait_for()
        shot("builder")
        go("/validation")
        page.get_by_role("button", name="Run validation").click()
        page.get_by_text("Schedule is valid").wait_for()
        shot("validation")
        for name, path in PAGES.items():
            if name in ("builder", "validation"):
                continue
            go(path)
            shot(name)

        # print view
        go("/timetable/print")
        shot("timetable-print")

        # keyboard: modal opens, traps focus and closes with Escape
        go("/sessions")
        page.get_by_role("button", name="+ New session").click()
        for _ in range(60):
            page.keyboard.press("Tab")
        if not page.evaluate("!!document.activeElement.closest('[role=dialog]')"):
            problems.append("focus escaped the modal")
        page.keyboard.press("Escape")
        if page.get_by_role("dialog").count():
            problems.append("Escape did not close the modal")

        # timetable filters
        go("/timetable")
        page.get_by_label("Filter by room").select_option(index=1)
        rows = page.locator('table[aria-label="Timetable"] tbody tr').count()
        if rows != 1:
            problems.append(f"room filter left {rows} rows")

        # responsive: no page-level horizontal overflow
        for label, size in {"tablet": (820, 1180), "mobile": (390, 844)}.items():
            page.set_viewport_size({"width": size[0], "height": size[1]})
            for name, path in PAGES.items():
                go(path)
                extra = page.evaluate("document.documentElement.scrollWidth - window.innerWidth")
                if extra > 1:
                    problems.append(f"{label} {name}: {extra}px horizontal overflow")
                if name in ("dashboard", "timetable"):
                    page.screenshot(path=str(OUT / f"{name}-{label}.png"))

        # benchmark evidence
        page.set_viewport_size({"width": 1440, "height": 900})
        page.request.post(f"{BASE}/api/v1/dataset/reset", data={"dataset": "greedy_trap"})
        go("/builder")
        page.get_by_role("button", name="Compare both algorithms").click()
        page.get_by_text("Algorithm comparison").wait_for()
        shot("benchmark-greedy-trap")
        page.request.post(f"{BASE}/api/v1/dataset/reset", data={"dataset": "primary"})
        browser.close()

    print(f"screenshots: {len(list(OUT.glob('*.png')))} in {OUT}")
    print(f"problems: {len(problems)}")
    print("\n".join(dict.fromkeys(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
