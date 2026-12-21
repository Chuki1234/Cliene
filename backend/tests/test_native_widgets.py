"""Built pages draw every dialog, menu, list and hint themselves (components/Controls.tsx, OrderDialog):
never the browser's <select>, <details>, date pickers, title= tooltips or alert / confirm / prompt boxes."""
from __future__ import annotations

import asyncio
import re
from pathlib import Path

from playwright.async_api import async_playwright

from Cliene.qa.master import NATIVE_WIDGETS_JS

DEVELOPER = Path(__file__).resolve().parents[1] / "Cliene" / "developer"
NATIVE = re.compile(r"<select\b|<details\b|<datalist\b|<dialog\b|showModal\(|\bwindow\.(alert|confirm|prompt)\(|"
                    r"\b(?<![.\w])(alert|prompt)\(|type=\\?\"(date|time|datetime-local|month|week|color)\\?\"|"
                    r"<(?:button|a|span|div|input|img|li|p)\b[^>\n]*\stitle=")


def test_no_page_generator_writes_a_browser_widget():
    found = [f"{p.name}:{n}: {line.strip()[:100]}" for p in DEVELOPER.glob("*.py")
             for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
             if NATIVE.search(line) and not line.lstrip().startswith("#")]
    assert not found, "\n".join(found)


def test_master_qa_names_every_browser_widget_and_ignores_the_pages_own():
    html = """<!doctype html><body>
      <select aria-label="Dịch vụ"><option>A</option></select>
      <details><summary>Hỏi?</summary>Đáp</details>
      <input type="date" aria-label="Ngày">
      <button title="Gợi ý">Nút</button>
      <iframe title="Bản đồ"></iframe>
      <button type="button" role="combobox" aria-expanded="false">Của trang</button>
      <div aria-hidden="true"><select></select></div></body>"""

    async def run():
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            page = await browser.new_page()
            await page.set_content(html)
            found = await page.evaluate(NATIVE_WIDGETS_JS)
            await browser.close()
            return found

    found = asyncio.run(run())
    kinds = sorted(f[0].split("#")[0] for f in found)
    assert kinds == ["button", "details", "input", "select"], found
