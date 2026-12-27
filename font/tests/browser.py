import base64
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import Page, sync_playwright

root = Path(__file__).resolve().parents[1]
context = "you are absolutely"


def check(page: Page, engine: str, dark: bool, font: str) -> None:
    """Check typed text, caret position and preview opacity."""
    viewport = page.viewport_size
    assert viewport is not None
    fg, bg = ("white", "black") if dark else ("black", "white")
    size = 28 if viewport["width"] < 500 else 36
    page.set_content(f"""
        <style>
          @font-face {{font-family: Demo; src: url({font})}}
          body {{margin: 0; color: {fg}; background: {bg}}}
          div {{font: {size}px/1.5 Demo; white-space: pre; caret-color: transparent; outline: none}}
        </style>
        <div contenteditable spellcheck="false"></div>
    """)
    page.evaluate(f'document.fonts.load("{size}px Demo")')
    box = page.locator("div")
    box.click()
    for keys, expected, show in [
        ("öh", "öh", False),
        (" h", "öh h", True),
        ("Clear", "", False),
        ("tub", "tub", True),
        ("Clear", "", False),
        ("ber", "ber", True),
        ("Clear", "", False),
        ("I", "I", True),
        (" wo", "I wo", True),
        ("Clear", "", False),
        ("the", "the", True),
        ("Clear", "", False),
        ("DON", "DON", True),
        ("'", "DON'", True),
        ("Clear", "", False),
        ("HEL", "HEL", True),
        ("Clear", "", False),
        ("h", "h", True),
        ("ell", "hell", True),
        ("Backspace", "hel", True),
        ("Backspace", "he", True),
        ("Backspace", "h", True),
        ("Backspace", "", False),
        ("y", "y", True),
        ("ou", "you", True),
        (" ", "you ", True),
        ("a", "you a", True),
        ("r", "you ar", True),
        ("e", "you are", True),
        (" absolutely", context, True),
        (" ", context + " ", True),
        ("r", context + " r", True),
        ("ight", context + " right", None),
        (".", context + " right.", False),
        ("Backspace", context + " right", None),
        ("Backspace", context + " righ", True),
        ("x", context + " righx", False),
    ]:
        if keys == "Clear":
            box.fill("")
        elif keys == "Backspace":
            page.keyboard.press(keys)
        else:
            page.keyboard.type(keys)
        content = box.text_content()
        assert content is not None
        assert content.replace("\xa0", " ") == expected
        caret = "getSelection().getRangeAt(0).getBoundingClientRect().left"
        x = page.evaluate(caret)
        if expected:
            assert x > 0
        actual = Image.open(BytesIO(page.screenshot())).convert("L")
        box.evaluate("el => el.style.fontFeatureSettings = '\"calt\" 0'")
        assert abs(page.evaluate(caret) - x) < 0.1
        plain = Image.open(BytesIO(page.screenshot())).convert("L")
        box.evaluate('el => el.style.fontFeatureSettings = ""')
        delta = ImageChops.difference(actual, plain)
        bounds = delta.getbbox()
        peak = delta.getextrema()[1]
        assert isinstance(peak, (int, float))
        details = (engine, dark, expected, x, bounds, peak)
        if show or (show is None and bounds):
            assert bounds and bounds[0] >= x - 2 and 120 <= peak <= 135, details
        else:
            assert bounds is None, details


if __name__ == "__main__":
    with sync_playwright() as playwright:
        for engine in ("chromium", "firefox", "webkit"):
            with getattr(playwright, engine).launch() as browser:
                for ext in ("ttf", "woff2"):
                    data = (root / f"dist/GeistGPT-Regular.{ext}").read_bytes()
                    font = f"data:font/{ext};base64,{base64.b64encode(data).decode()}"
                    for width in (390, 1280):
                        page = browser.new_page(viewport={"width": width, "height": 90})
                        for dark in (False, True):
                            check(page, engine, dark, font)
                        page.close()
                    print(engine, ext, "passed")
