"""What the tests of both pages share: a browser, and a way to open the pages of a recording in it."""

from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Error, Page, sync_playwright

from page import main
from tables import Recording, save


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except Error as error:
            pytest.skip(f"no browser: {error.message.splitlines()[0]}")
        yield browser
        browser.close()


@pytest.fixture
def show(browser: Browser, tmp_path: Path) -> Iterator[Callable[..., Page]]:
    """Opens the base page of a folder of tables, or of a recording. No page may fail, or ask for anything
    but the other pages. The reader is far from UTC, where it is often another day."""
    view = browser.new_page(viewport={"width": 1200, "height": 900}, timezone_id="Pacific/Auckland")
    view.set_default_timeout(5000)
    page = tmp_path / "page.html"
    errors: list[str] = []
    requests: list[str] = []
    view.on("pageerror", lambda error: errors.append(str(error)))
    view.on("request", lambda request: requests.append(request.url))

    def folder(name: str, source: Path | Recording) -> Path:
        if isinstance(source, Recording):
            save(source, 60, tmp_path / name)
            return tmp_path / name
        return source

    def open_page(source: Path | Recording, compared_with: Recording | None = None) -> Page:
        second = [folder("second", compared_with)] if compared_with else []
        main(folder("first", source), page, *second)
        view.goto(page.as_uri())
        return view

    yield open_page
    drawn = view.content()
    view.close()
    assert "NaN" not in drawn
    assert errors == []
    assert {request.partition("#")[0] for request in requests} <= {
        written.as_uri() for written in tmp_path.rglob("*.html")
    }
