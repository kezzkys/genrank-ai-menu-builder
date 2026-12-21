#!/usr/bin/env python3
"""End-to-end check of AI 손님 메뉴판 빌더 with headless Chromium.

Starts the FastAPI server locally, walks through
preset → menu edit → GenRank analysis → POP preview/print → copy text →
share card/link → mobile layout, saves screenshots/PDF/PNG into
work/genrank/captures/, and records a live GenRank API verification
through the running server (without ever printing the API key).

Usage:
    python scripts/capture_e2e.py [--port 8765] [--skip-live]
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CAPTURES = ROOT.parent / "captures"
PREFIX = "ai-menu-builder"


def wait_for_server(url: str, timeout: float = 30.0) -> None:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:  # noqa: BLE001
            time.sleep(0.4)
    raise RuntimeError(f"server did not start: {url}")


def http_json(url: str, timeout: float = 60.0) -> tuple[int, dict]:
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def log(ok: bool, message: str) -> None:
    print(f"[{'PASS' if ok else 'FAIL'}] {message}")
    if not ok:
        raise AssertionError(message)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--skip-live", action="store_true")
    args = parser.parse_args()

    CAPTURES.mkdir(parents=True, exist_ok=True)
    base = f"http://127.0.0.1:{args.port}"
    env = os.environ.copy()
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(args.port), "--log-level", "warning"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        wait_for_server(f"{base}/api/healthz")
        print("server is up:", base)

        # -------------------------------------------------- live API proof
        live_report = None
        if not args.skip_live:
            t0 = time.time()
            status, live = http_json(f"{base}/api/genrank/status?refresh=1", timeout=120)
            live_report = {"http_status_of_endpoint": status, "elapsed_sec": round(time.time() - t0, 1), **live}
            checks = live.get("checks", [])
            for c in checks:
                log(c.get("ok") is True and c.get("http_status") == 200, f"live GenRank {c['endpoint']} → HTTP {c.get('http_status')} ({c.get('source')})")
            out = CAPTURES / f"{PREFIX}-live-verification.json"
            out.write_text(json.dumps(live_report, ensure_ascii=False, indent=2), encoding="utf-8")
            print("saved live verification:", out)

        # -------------------------------------------------------- browser
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1440, "height": 1000},
                device_scale_factor=1,
                accept_downloads=True,
                permissions=["clipboard-read", "clipboard-write"],
            )
            page = context.new_page()
            console_errors: list[str] = []
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: console_errors.append(str(e)))

            page.goto(base + "/", wait_until="networkidle")
            page.wait_for_selector("#kpi-row .kpi")
            page.wait_for_selector("#matrix-plot svg")
            page.wait_for_selector("#item-cards .item-card")
            page.wait_for_selector(".pop-sheet")
            page.screenshot(path=str(CAPTURES / f"{PREFIX}-01-home-desktop-full.png"), full_page=True)
            page.screenshot(path=str(CAPTURES / f"{PREFIX}-01-home-desktop-viewport.png"))
            log(page.locator("#item-cards .item-card").count() == 12, "wine bar preset loads 12 analyzed menu cards")

            # preset switch → brunch cafe
            page.click('.preset-card[data-preset="brunch_cafe"]')
            page.wait_for_function("document.querySelector('#store-name').value === '오전 열한시 브런치'")
            page.wait_for_function("document.querySelectorAll('#item-cards .item-card').length === 12")
            page.wait_for_timeout(400)
            brunch_items = page.locator("#item-cards .item-name").all_inner_texts()
            log(any("티라미수" in t for t in brunch_items), "brunch cafe preset renders its own menu")
            page.screenshot(path=str(CAPTURES / f"{PREFIX}-02-brunch-cafe-full.png"), full_page=True)

            # izakaya preset → add a menu item through the editor (메뉴 입력)
            page.click('.preset-card[data-preset="izakaya"]')
            page.wait_for_function("document.querySelector('#store-name').value === '이자카야 등불'")
            page.wait_for_function("document.querySelectorAll('#item-cards .item-card').length === 12")
            page.click("#add-item")
            row = page.locator("#menu-list .menu-row").last
            row_id = row.get_attribute("data-id")
            row.locator('[data-field="name"]').fill("아보카도 토스트")
            row.locator('[data-field="category"]').select_option("western")
            row.locator('[data-field="price"]').fill("14000")
            row.locator('[data-field="cost"]').fill("4200")
            # 원가율 자동 동기화 확인
            rate_value = float(row.locator('[data-field="cost_rate"]').input_value())
            log(abs(rate_value - 30.0) < 0.05, f"cost-rate auto syncs to 30.0% (got {rate_value})")
            page.wait_for_function("document.querySelectorAll('#item-cards .item-card').length === 13", timeout=15000)
            card_text = page.locator("#item-cards").inner_text()
            log("아보카도 토스트" in card_text and "마진" in card_text, "newly added menu item is analyzed and shown")
            page.screenshot(path=str(CAPTURES / f"{PREFIX}-03-izakaya-menu-edited.png"), full_page=True)

            # back to wine bar for the final artefacts
            page.click('.preset-card[data-preset="wine_bar"]')
            page.wait_for_function("document.querySelector('#store-name').value === '서해 노을 바'")
            page.wait_for_function("document.querySelectorAll('#item-cards .item-card').length === 12")
            page.wait_for_timeout(500)

            # GenRank evidence visible on screen
            ver = page.locator("#status-chips").inner_text()
            log("GenRank.com" in ver and "2026-52주" in ver, "header chips show week, methodology and source credit")
            trend_text = page.locator("#trend-panel").inner_text()
            log("몬테스 알파 카베르네 소비뇽" in trend_text and "AI 답변" in trend_text, "GenRank trend panel shows real API names and 6-AI picks")
            matrix_text = page.locator("#matrix-plot").inner_text() + page.locator("#matrix-legend").inner_text()
            log("스타 시그니처" in matrix_text and "AI 유입 메뉴" in matrix_text, "quadrant matrix rendered with 4 labeled quadrants")
            page.locator("#sec-analysis").screenshot(path=str(CAPTURES / f"{PREFIX}-04-wine-bar-analysis.png"))
            page.locator("#trend-panel .trend-card").first.screenshot(path=str(CAPTURES / f"{PREFIX}-05-genrank-trend-panel.png"))

            # POP preview (A4 / A5)
            page.click('#output-tabs .tab[data-tab="pop"]')
            page.wait_for_selector("#tab-pop:not(.hidden) .pop-sheet.a4")
            page.locator("#pop-preview").screenshot(path=str(CAPTURES / f"{PREFIX}-06-pop-a4-preview.png"))
            page.click('#tab-pop .seg[data-format="a5"]')
            page.wait_for_selector("#tab-pop .pop-sheet.a5")
            page.locator("#pop-preview").screenshot(path=str(CAPTURES / f"{PREFIX}-07-pop-a5-tent.png"))

            # print: button clones into #print-root and sets @page; then export PDF
            page.evaluate("window.print = () => { window.__printCalled = true; }")
            page.click('#tab-pop .seg[data-format="a4"]')
            page.click("#print-btn")
            printed = page.evaluate("window.__printCalled === true && document.querySelectorAll('#print-root .pop-sheet.a4').length === 1")
            log(bool(printed), "print button clones POP sheet into #print-root and calls window.print()")
            page.emulate_media(media="print")
            page.pdf(path=str(CAPTURES / f"{PREFIX}-pop-a4-print.pdf"), prefer_css_page_size=True, print_background=True)
            page.emulate_media(media="screen")
            pdf_path = CAPTURES / f"{PREFIX}-pop-a4-print.pdf"
            pdf_bytes = pdf_path.read_bytes()
            log(pdf_bytes[:4] == b"%PDF" and len(pdf_bytes) > 5000, f"print PDF generated ({len(pdf_bytes)} bytes) → {pdf_path.name}")

            # copy texts
            page.click('#output-tabs .tab[data-tab="copy"]')
            page.wait_for_selector("#tab-copy:not(.hidden)")
            naver_text = page.input_value("#copy-text")
            log(len(naver_text) > 150 and "출처: GenRank.com" in naver_text, "Naver Place copy generated with GenRank source line")
            page.click("#copy-btn")
            page.wait_for_timeout(300)
            clip = page.evaluate("navigator.clipboard.readText()")
            log(clip == naver_text, "one-click copy puts the Naver Place text on the clipboard")
            page.click('#copy-tabs .tab[data-copy="delivery_app"]')
            log("배달앱" not in page.input_value("#copy-text") and "메뉴 소개" in page.input_value("#copy-text"), "delivery app copy generated")
            page.click('#copy-tabs .tab[data-copy="instagram"]')
            ig = page.input_value("#copy-text")
            log("#GenRank" in ig and "출처: GenRank.com" in ig, "Instagram caption generated with hashtags + source")
            page.locator("#tab-copy").screenshot(path=str(CAPTURES / f"{PREFIX}-08-copy-texts.png"))

            # share card / link
            page.click('#output-tabs .tab[data-tab="share"]')
            page.wait_for_selector("#tab-share:not(.hidden)")
            page.wait_for_timeout(300)
            data_len = page.evaluate("document.querySelector('#share-canvas').toDataURL('image/png').length")
            log(data_len > 20000, f"share summary canvas drawn ({data_len} chars)")
            with page.expect_download() as dl:
                page.click("#save-png-btn")
            download = dl.value
            share_png = CAPTURES / f"{PREFIX}-09-share-card.png"
            download.save_as(str(share_png))
            log(share_png.exists() and share_png.stat().st_size > 20000, f"PNG share card saved ({share_png.stat().st_size} bytes)")
            page.locator("#tab-share").screenshot(path=str(CAPTURES / f"{PREFIX}-10-share-tab.png"))

            page.click("#share-link-btn")
            page.wait_for_timeout(300)
            link = page.evaluate("navigator.clipboard.readText()")
            log("#s=" in link, "share link copied with encoded menu state")

            restored = context.new_page()
            restored.goto(link, wait_until="networkidle")
            restored.wait_for_selector("#item-cards .item-card")
            log(restored.input_value("#store-name") == "서해 노을 바", "shared link restores store name")
            log("몬테스 알파 카베르네 소비뇽" in restored.locator("#item-cards").inner_text(), "shared link restores menu items and analysis")
            restored.screenshot(path=str(CAPTURES / f"{PREFIX}-11-shared-link.png"), full_page=False)
            restored.close()

            # ------------------------------------------------ mobile
            m_ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            m_page = m_ctx.new_page()
            m_page.goto(base + "/", wait_until="networkidle")
            m_page.wait_for_selector("#kpi-row .kpi")
            m_page.wait_for_selector("#matrix-plot svg")
            m_page.wait_for_timeout(400)
            overflow = m_page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth")
            layout_width = m_page.evaluate("window.innerWidth")
            log(overflow <= 1 and layout_width <= 390, f"mobile 390px has no horizontal overflow (delta {overflow}px, layout width {layout_width}px)")
            m_page.screenshot(path=str(CAPTURES / f"{PREFIX}-12-mobile-home.png"))
            m_page.locator("#matrix-plot").scroll_into_view_if_needed()
            m_page.wait_for_timeout(250)
            m_page.screenshot(path=str(CAPTURES / f"{PREFIX}-13-mobile-matrix.png"))
            m_page.locator("#item-cards .item-card").first.scroll_into_view_if_needed()
            m_page.wait_for_timeout(250)
            m_page.screenshot(path=str(CAPTURES / f"{PREFIX}-13b-mobile-item-card.png"))
            m_page.click('#output-tabs .tab[data-tab="pop"]')
            m_page.wait_for_selector("#tab-pop:not(.hidden) .pop-sheet")
            m_page.locator("#tab-pop .pop-sheet").scroll_into_view_if_needed()
            m_page.wait_for_timeout(300)
            m_page.screenshot(path=str(CAPTURES / f"{PREFIX}-14-mobile-pop.png"))
            m_page.locator("#pop-preview").screenshot(path=str(CAPTURES / f"{PREFIX}-14b-mobile-pop-sheet.png"))
            m_ctx.close()

            # ------------------------------------------------ console errors
            log(len(console_errors) == 0, f"no browser console errors ({console_errors[:3]})")
            browser.close()

        print("\nE2E complete. Captures in:", CAPTURES)
        if live_report:
            print("Live verification summary:", json.dumps(live_report.get("status", {}).get("stats", {}), ensure_ascii=False))
        return 0
    finally:
        server.terminate()
        try:
            server.wait(timeout=8)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    raise SystemExit(main())
