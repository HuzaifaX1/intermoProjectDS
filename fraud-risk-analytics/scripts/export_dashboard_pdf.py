"""Optional: export the three dashboard pages to reports/Risk_Command_Dashboard.pdf using Playwright.
pip install playwright && playwright install chromium   (then)   python scripts/export_dashboard_pdf.py"""
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.goto((ROOT / "dashboard/Risk_Command_Dashboard.html").as_uri())
    for i, page in enumerate(("p1", "p2", "p3"), 1):
        pg.click(f"nav button[data-p={page}]"); pg.screenshot(path=str(ROOT / f"reports/screenshots/w4_dashboard_page{i}.png"), full_page=True)
    for thr in ("0.5", "0.3"):
        pg.click("nav button[data-p=p1]")
        pg.evaluate(f"document.querySelector('#thr').value={thr};document.querySelector('#thr').dispatchEvent(new Event('input'))")
        pg.screenshot(path=str(ROOT / f"reports/screenshots/w4_dashboard_threshold_{thr.replace('.','')}.png"), full_page=True)
    pg.click("nav button[data-p=p1]"); pg.pdf(path=str(ROOT / "dashboard/Risk_Command_Dashboard.pdf"), format="A3", landscape=True, print_background=True)
    b.close()
print("wrote dashboard/Risk_Command_Dashboard.pdf and screenshots")
