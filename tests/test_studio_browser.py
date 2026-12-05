from __future__ import annotations

import json
import os
import re
import shutil
from base64 import b64encode
from collections.abc import Iterator
from html.parser import HTMLParser
from pathlib import Path
from threading import Event, Thread
from typing import TYPE_CHECKING, NoReturn
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

from baumeister.assets.cache import default_cache
from baumeister.schematic.reader import read_schematic
from baumeister.studio import Marks, read_marks, register_root, write_marks
from baumeister.studio.catalog import run_id
from baumeister.studio.index import INDEX_NAME, rebuild
from baumeister.studio.server import MARK_NOTE_LIMIT, PAGE_DIRECTORY, StudioHandler, StudioServer
from baumeister.views import Side, diagram_png, elevation
from baumeister.views.png import Rgb, indexed_png
from studio_tree import (
    ALPHA,
    ALPHA_ARM,
    ALPHA_IDS,
    BETA,
    JUDGE_LABEL,
    JUDGED_ID,
    StudioTree,
    link_parent,
    write_viewer_assets,
)

if TYPE_CHECKING:
    from playwright.sync_api import Browser, Page, Route

    from conftest import GridFactory

pytestmark = pytest.mark.studio
HTTP_HOST = "studio.test"


class _PageAssets(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.paths: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            if name in {"src", "href"} and value:
                url = urlsplit(value)
                if not url.scheme and not url.netloc and url.path:
                    self.paths.add(unquote(url.path).lstrip("/"))


def _no_studio(reason: str) -> NoReturn:
    if os.environ.get("BAUMEISTER_REQUIRE_STUDIO"):
        pytest.fail(reason)
    pytest.skip(reason)


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    try:
        from playwright.sync_api import Error, sync_playwright
    except ModuleNotFoundError:
        _no_studio("Playwright is not installed; run: uv sync")

    rebuild = "run: cd studio && npm ci && npm run build"
    index = PAGE_DIRECTORY / "index.html"
    if not index.is_file():
        _no_studio(f"The Studio page is missing index.html; {rebuild}")
    assets = _PageAssets()
    assets.feed(index.read_text(encoding="utf-8"))
    missing = sorted(path for path in assets.paths if not (PAGE_DIRECTORY / path).is_file())
    if missing:
        _no_studio(f"The Studio page is missing assets: {', '.join(missing)}; {rebuild}")
    if not any(path.endswith(".js") for path in assets.paths):
        _no_studio(f"The Studio page has no JavaScript entry; {rebuild}")

    with sync_playwright() as playwright:
        try:
            chromium = playwright.chromium.launch(
                channel="chromium",
                args=[
                    "--enable-unsafe-swiftshader",
                    "--no-proxy-server",
                    f"--host-resolver-rules=MAP {HTTP_HOST} 127.0.0.1",
                ],
            )
        except Error as error:
            if "Executable doesn't exist" in str(error):
                _no_studio(
                    "Playwright Chromium is missing; run: uv run playwright install chromium"
                )
            if "Host system is missing dependencies" in str(error):
                _no_studio(f"Playwright Chromium system dependencies are missing: {error}")
            raise
        with chromium:
            yield chromium


@pytest.fixture
def studio_url(
    browser: Browser, studio_data: Path, studio_tree: StudioTree, fixture_grid: GridFactory
) -> Iterator[str]:
    png = diagram_png(elevation(fixture_grid("hut"), Side.SOUTH))
    for root in studio_tree.roots:
        for render in root.rglob("iter_01/renders/*.png"):
            render.write_bytes(png)
        register_root(root)
    (studio_tree.judged / "iter_01/renders/iso_090.png").write_bytes(png)
    with StudioServer(studio_data, port=0, allow_hosts=(HTTP_HOST,)) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    with browser.new_context(viewport={"width": 1440, "height": 900}) as context:
        page = context.new_page()
        page.set_default_timeout(7000)
        page_errors: list[str] = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        yield page
        assert not page_errors


def test_gallery_images_rotation_filters_and_favorites(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    page.goto(studio_url)
    expect(page.locator("body")).to_have_css("background-color", "rgb(17, 19, 23)")
    expect(page.get_by_role("status")).to_have_text(f"{studio_tree.run_count} runs")
    card = page.get_by_role("link", name=re.compile("hut.py.*Favorite"))
    image = card.locator("img")
    expect(image).to_have_attribute("src", re.compile(r"/iso_045\.png\?v=[a-f0-9]{64}$"))
    assert image.evaluate("(img) => img.decode().then(() => img.naturalWidth)") > 0
    card.hover()
    expect(image).to_have_attribute("src", re.compile(r"/iso_135\.png\?v=[a-f0-9]{64}$"))
    expect(image).to_have_attribute("src", re.compile(r"/iso_225\.png\?v=[a-f0-9]{64}$"))
    page.get_by_role("button", name="Favorites").hover()
    expect(image).to_have_attribute("src", re.compile(r"/iso_045\.png\?v=[a-f0-9]{64}$"))

    page.get_by_role("combobox", name="Set", exact=True).select_option(label=ALPHA)
    expect(page.get_by_role("status")).to_have_text(f"2 of {studio_tree.run_count} runs")
    page.get_by_role("combobox", name="Arm", exact=True).select_option(ALPHA_ARM)
    page.get_by_role("combobox", name="Prompt", exact=True).select_option(JUDGED_ID)
    expect(page.get_by_role("status")).to_have_text(f"1 of {studio_tree.run_count} runs")
    assert parse_qs(urlsplit(page.url).query) == {
        "set": [ALPHA],
        "arm": [ALPHA_ARM],
        "prompt": [JUDGED_ID],
    }
    page.get_by_role("combobox", name="Set", exact=True).select_option(label=BETA)
    expect(page.get_by_role("combobox", name="Arm", exact=True)).to_have_value("")
    expect(page.get_by_role("combobox", name="Prompt", exact=True)).to_have_value("")
    expect(page.get_by_role("link", name=re.compile("well-house"))).to_be_visible()

    page.get_by_role("button", name="Clear", exact=True).click()
    page.get_by_role("combobox", name="Tag", exact=True).select_option("moss")
    page.get_by_role("button", name="Favorites").click()
    expect(card).to_be_visible()
    expect(page.locator(".card")).to_have_count(1)
    assert parse_qs(urlsplit(page.url).query) == {"tag": ["moss"], "favorite": ["1"]}
    page.get_by_role("combobox", name="Set", exact=True).select_option(label=ALPHA)
    expect(page.get_by_text("No runs match these filters")).to_be_visible()
    expect(page.get_by_role("combobox", name="Tag", exact=True)).to_have_value("moss")
    expect(page.get_by_role("button", name="Favorites")).to_have_attribute("aria-pressed", "true")


def test_review_marks_and_pick_survive_rebuild(
    studio_url: str, page: Page, studio_tree: StudioTree, studio_data: Path
) -> None:
    from playwright.sync_api import expect

    left, right = (run_id(str(run)) for run in (studio_tree.cottage, studio_tree.hut))
    card = page.locator(f"#card-{left}")
    page.goto(studio_url)
    card.click()
    favorite = page.get_by_role("button", name="Favorite", exact=True)
    favorite.click()
    expect(favorite).to_have_attribute("aria-pressed", "true")
    marks = page.get_by_role("region", name="Marks")
    marks.get_by_role("button", name="Add tag").click()
    assert marks.locator("#existing-tags option").evaluate_all(
        "(options) => options.map(option => option.value)"
    ) == ["moss", "roof"]
    marks.get_by_label("Tag", exact=True).fill("palette")
    marks.get_by_role("button", name="Add", exact=True).click()
    expect(marks.get_by_text("palette", exact=False)).to_be_visible()
    marks.get_by_role("button", name="Add note").click()
    notes = marks.get_by_role("textbox", name="Note")
    notes.fill("A softer roof palette.")
    notes.press("ArrowLeft")
    expect(notes).to_be_focused()
    marks.get_by_role("button", name="Save", exact=True).click()
    expect(marks.get_by_text("A softer roof palette.")).to_be_visible()

    page.get_by_role("link", name="← Gallery").click()
    expect(card).to_be_focused()
    page.get_by_role("combobox", name="Tag", exact=True).select_option("palette")
    page.get_by_role("button", name="Favorites").click()
    expect(card).to_have_accessible_name(re.compile("Favorite"))
    expect(page.locator(".card")).to_have_count(1)
    card.click()
    inspector = page.get_by_role("complementary", name="Run inspector")
    inspector.get_by_role("link", name="Compare", exact=True).click()
    expect(page.get_by_role("combobox", name="Left run")).to_have_value(left)
    page.get_by_role("combobox", name="Right run").focus()
    page.get_by_role("combobox", name="Right run").select_option(right)
    expect(page.get_by_role("combobox", name="Right run")).to_be_focused()
    page.get_by_role("button", name="135°").click()
    for side in ("Left", "Right"):
        expect(page.get_by_role("region", name=side).get_by_role("img")).to_have_attribute(
            "src", re.compile(r"/iso_135\.png\?v=[a-f0-9]{64}$")
        )
    comparison_url = page.url
    nav = page.get_by_role("navigation", name="Studio navigation")
    nav.get_by_role("link", name="Picks history").click()
    nav.get_by_role("link", name="Compare", exact=True).click()
    expect(page).to_have_url(comparison_url)
    expect(page.get_by_role("combobox", name="Left run")).to_have_value(left)
    expect(page.get_by_role("combobox", name="Right run")).to_have_value(right)
    page.get_by_text("Add note", exact=True).click()
    page.get_by_role("textbox", name="Note").fill("The cottage roof suits the prompt.")
    winner = page.get_by_role("button", name="Left better")
    winner.click()
    expect(winner).to_have_attribute("aria-pressed", "true")
    expect(page.get_by_text("Pick saved")).to_be_visible()

    index = studio_data / INDEX_NAME
    index.unlink()
    rebuild(roots=None, path=index)
    page.goto(f"{studio_url}/?tag=palette&favorite=1")
    card.click()
    expect(favorite).to_have_attribute("aria-pressed", "true")
    expect(marks.get_by_text("A softer roof palette.")).to_be_visible()
    expect(marks.get_by_role("button", name="Remove tag palette")).to_be_visible()
    page.get_by_role("link", name="← Gallery").click()
    page.get_by_role("link", name="Picks history").click()
    expect(page.get_by_text("The cottage roof suits the prompt.")).to_be_visible()
    expect(page.get_by_text("Left better", exact=True)).to_be_visible()
    expect(page.get_by_text("OK", exact=True)).to_have_count(2)

    left_manifest = studio_tree.cottage / "manifest.json"
    left_manifest.write_bytes(left_manifest.read_bytes() + b"\n")
    (studio_tree.hut / "manifest.json").unlink()
    page.reload()
    expect(page.get_by_text("Replaced", exact=True)).to_be_visible()
    expect(page.get_by_text("Gone", exact=True)).to_be_visible()


def test_gallery_favorite_toggle_and_remove_tag(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    hut = run_id(str(studio_tree.hut))
    page.goto(studio_url)
    page.get_by_role("combobox", name="Tag", exact=True).select_option("moss")
    card = page.locator(f"#card-{hut}")
    favorite = page.get_by_role("button", name="Favorite hut.py", exact=True)
    card.hover()
    favorite.focus()
    favorite.press("Space")
    expect(favorite).to_have_attribute("aria-pressed", "false")
    expect(favorite).to_be_focused()
    expect(favorite).to_be_enabled()
    favorite.press("Enter")
    expect(favorite).to_have_attribute("aria-pressed", "true")
    card.click()
    page.get_by_role("button", name="Remove tag moss").click()
    expect(page.get_by_role("button", name="Remove tag moss")).to_have_count(0)
    page.get_by_role("link", name="← Gallery").click()
    expect(page.get_by_text("No runs match these filters")).to_be_visible()


def test_compare_rejects_a_replaced_render_until_reload_and_refuses_missing_runs(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    left, right = (run_id(str(run)) for run in (studio_tree.cottage, studio_tree.hut))
    page.goto(f"{studio_url}/compare?left={left}&right={right}")
    pick = page.get_by_role("button", name="Tie", exact=True)
    expect(pick).to_be_enabled()
    image = page.get_by_role("region", name="Left").get_by_role("img")
    original_url = image.get_attribute("src")
    before = image.screenshot()
    render = studio_tree.cottage / "iter_01/renders/iso_045.png"
    render.write_bytes(indexed_png([Rgb(200, 40, 160)], [bytes(20)] * 20))
    page.get_by_text("Add note", exact=True).click()
    note = page.get_by_role("textbox", name="Note")
    note.fill("Compare the new roof.")
    pick = page.get_by_role("button", name="Tie", exact=True)
    pick.click()
    expect(page.get_by_role("alert")).to_contain_text("A build changed")
    expect(pick).to_have_attribute("aria-disabled", "true")
    assert page.request.get(f"{studio_url}/api/picks").json()["picks"] == []
    page.get_by_role("button", name="Reload comparison").click()
    expect(pick).to_be_enabled()
    url = image.get_attribute("src")
    assert url is not None and original_url is not None
    assert urlsplit(url).path == urlsplit(original_url).path
    fingerprint = parse_qs(urlsplit(url).query)["v"][0]
    assert fingerprint != parse_qs(urlsplit(original_url).query)["v"][0]
    assert image.screenshot() != before
    assert image.evaluate("(img) => img.naturalWidth") == 20
    expect(note).to_have_value("Compare the new roof.")
    with page.expect_request(
        lambda request: request.method == "POST" and request.url.endswith("/api/picks")
    ) as saved:
        pick.click()
    body = json.loads(saved.value.post_data or "{}")
    assert body["left"]["fingerprint"] == fingerprint
    expect(page.get_by_text("Pick saved")).to_be_visible()
    (studio_tree.hut / "manifest.json").unlink()
    page.get_by_role("button", name="Left better").click()
    expect(page.get_by_role("alert")).to_contain_text("One of these runs is no longer available")
    expect(page.get_by_role("button", name="Reload comparison")).to_be_visible()


def test_compare_collections_steps_through_shared_prompts(
    studio_url: str, page: Page, studio_tree: StudioTree, studio_data: Path
) -> None:
    from playwright.sync_api import expect

    beta_result = studio_tree.beta_run.parent
    for prompt_id in ALPHA_IDS:
        result = studio_tree.beta / prompt_id
        shutil.copytree(beta_result, result)
        manifest = result / "manifest.json"
        payload = json.loads(manifest.read_bytes())
        payload["id"] = prompt_id
        manifest.write_text(json.dumps(payload), encoding="utf-8")
    alternate = studio_tree.alpha / "alternate"
    shutil.copytree(studio_tree.judged.parent, alternate)
    manifest = alternate / "manifest.json"
    payload = json.loads(manifest.read_bytes())
    payload["arm"]["name"] = "alternate"
    manifest.write_text(json.dumps(payload), encoding="utf-8")
    rebuild(roots=None, path=studio_data / INDEX_NAME)

    page.goto(f"{studio_url}/compare")
    page.get_by_role("button", name="Collections").click()
    page.get_by_role("combobox", name="Left set").select_option(label=ALPHA)
    page.get_by_role("combobox", name="Right set").select_option(label=BETA)
    expect(page.get_by_role("combobox", name="Prompt", exact=True)).to_have_value(JUDGED_ID)
    arm = page.get_by_role("combobox", name="Left arm")
    arm.select_option(label="alternate")
    expect(page.get_by_role("region", name="Left").get_by_role("img")).to_have_attribute(
        "src", re.compile(run_id(str(alternate / "run")))
    )
    page.get_by_role("button", name="Next prompt").click()
    expect(page.get_by_role("combobox", name="Prompt", exact=True)).to_have_value(ALPHA_IDS[1])
    expect(page.get_by_role("button", name="Next prompt")).to_be_disabled()
    expect(page.get_by_role("region", name="Right").get_by_role("img")).to_have_attribute(
        "src", re.compile(run_id(str(studio_tree.beta / ALPHA_IDS[1] / "run")))
    )
    angle = page.get_by_role("button", name="135°", exact=True)
    angle.click()
    comparison_url = page.url
    comparison_href = f"/compare?{urlsplit(comparison_url).query}"
    nav = page.get_by_role("navigation", name="Studio navigation")
    sidebar_compare = nav.get_by_role("link", name="Compare", exact=True)
    sidebar_compare.click()
    expect(page).to_have_url(comparison_url)
    nav.get_by_role("link", name="Picks history").click()
    expect(sidebar_compare).to_have_attribute("href", comparison_href)
    expect(page.get_by_role("link", name="← Compare")).to_have_attribute("href", comparison_href)
    nav.get_by_role("link", name="Picks history").click()
    sidebar_compare.click()
    expect(page).to_have_url(comparison_url)
    expect(page.get_by_role("button", name="Collections")).to_have_attribute("aria-pressed", "true")
    expect(angle).to_have_attribute("aria-pressed", "true")


def test_run_views_tabs_scores_clipboard_and_download(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    page.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=studio_url)
    page.goto(f"{studio_url}/?set={ALPHA}")
    page.get_by_role("link", name=re.compile(JUDGED_ID)).click()
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    expect(page.get_by_role("main")).to_be_focused()
    image = page.get_by_role("img", name=re.compile("render of"))
    expect(image).to_have_attribute("src", re.compile(r"/iso_045\.png\?v=[a-f0-9]{64}$"))
    expect(page.get_by_role("button", name="Iteration 01")).to_have_attribute(
        "aria-pressed", "true"
    )
    page.get_by_role("button", name="135°").click()
    expect(image).to_have_attribute("src", re.compile(r"/iso_135\.png\?v=[a-f0-9]{64}$"))
    page.get_by_text("More views", exact=True).click()
    expect(page.get_by_role("group", name="Angles")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("group", name="Angles")).to_be_hidden()
    page.get_by_text("More views", exact=True).click()
    page.get_by_role("button", name=re.compile("iso_090")).click()
    expect(image).to_have_attribute("src", re.compile(r"/iso_090\.png\?v=[a-f0-9]{64}$"))
    judge = page.get_by_text("Judge scores", exact=True)
    judge.click()
    expect(page.get_by_role("heading", name=JUDGE_LABEL)).to_be_visible()
    expect(page.get_by_text("the massing line, scored 4")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("heading", name=JUDGE_LABEL)).to_be_hidden()
    expect(judge).to_be_focused()

    iterations = page.get_by_role("tab", name="Iterations")
    iterations.focus()
    page.keyboard.press("ArrowRight")
    blueprint = page.get_by_role("tab", name="Blueprint")
    expect(blueprint).to_be_focused()
    expect(iterations).to_have_attribute("aria-selected", "true")
    page.keyboard.press("Enter")
    source = (studio_tree.judged / "iter_01/blueprint.py").read_text()
    expect(page.get_by_text("blueprint.py", exact=True)).to_be_visible()
    expect(page.locator(".blueprint-code")).to_contain_text("def build")
    page.get_by_role("tabpanel", name="Blueprint").get_by_role("button", name="Copy").click()
    expect(page.get_by_role("button", name="Copied")).to_be_visible()
    assert page.evaluate("navigator.clipboard.readText()") == source

    page.get_by_role("tab", name="Lint").click()
    expect(page.get_by_text(re.compile("Clean checks"))).to_be_visible()
    finding = page.locator(".check > summary").first
    finding.click()
    expect(page.get_by_text("Sample locations")).to_be_visible()
    expect(page.locator(".locations code").first).to_contain_text("Finalized")
    expect(page.locator(".locations code").nth(1)).to_contain_text("Blueprint")
    expect(page.get_by_text(re.compile("Raw placement .*Carve share"))).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_text("Sample locations")).to_be_hidden()
    expect(finding).to_be_focused()
    download = page.get_by_role("link", name="Download .schem")
    expect(download).to_have_accessible_description("final.schem")
    with page.expect_download() as event:
        download.click()
    assert event.value.suggested_filename == "final.schem"
    assert event.value.path().read_bytes() == (studio_tree.judged / "final.schem").read_bytes()


def test_blueprint_clipboard_on_plain_http(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    origin = studio_url.replace("127.0.0.1", HTTP_HOST)
    run = run_id(str(studio_tree.judged))
    page.goto(f"{origin}/runs/{run}?tab=blueprint")
    assert page.evaluate("!window.isSecureContext && navigator.clipboard === undefined")

    source = (studio_tree.judged / "iter_01/blueprint.py").read_text(encoding="utf-8")
    copy = page.get_by_role("button", name="Copy", exact=True)
    copy.click()
    expect(page.get_by_role("button", name="Copied", exact=True)).to_be_visible()
    page.evaluate("""() => {
        const target = document.createElement("textarea");
        target.id = "paste-target";
        document.body.prepend(target);
        target.focus();
    }""")
    target = page.locator("#paste-target")
    page.keyboard.press("ControlOrMeta+V")
    expect(target).to_have_value(source)
    target.clear()

    page.evaluate("document.execCommand = () => false")
    copy.click()
    expect(page.get_by_role("status")).to_have_text("Press Cmd+C to copy")
    assert page.evaluate("window.getSelection().toString()") == source
    page.keyboard.press("ControlOrMeta+C")
    target.press("ControlOrMeta+V")
    expect(target).to_have_value(source)


def test_remix_command_and_lineage_on_plain_http(
    studio_url: str, page: Page, studio_tree: StudioTree, studio_data: Path
) -> None:
    from playwright.sync_api import expect

    origin = studio_url.replace("127.0.0.1", HTTP_HOST)
    manifest = studio_tree.hut / "manifest.json"
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    link_parent(studio_tree.cottage, studio_tree.hut)
    rebuild(roots=None, path=studio_data / INDEX_NAME)
    parent, child = (run_id(str(run)) for run in (studio_tree.hut, studio_tree.cottage))
    page.goto(f"{origin}/runs/{parent}")
    assert page.evaluate("!window.isSecureContext && navigator.clipboard === undefined")
    remix = page.get_by_text("Remix", exact=True)
    remix.click()
    command = (
        f"Use the Baumeister skill to remix the run at {json.dumps(str(studio_tree.hut))}. "
        "Apply this change: <your change>"
    )
    expect(page.get_by_label("Remix command", exact=True)).to_have_text(command)
    page.get_by_role("button", name="Copy remix command").click()
    expect(page.get_by_role("button", name="Copied", exact=True)).to_be_visible()
    page.evaluate("""() => {
        const target = document.createElement("textarea");
        target.id = "paste-target";
        document.body.prepend(target);
        target.focus();
    }""")
    target = page.locator("#paste-target")
    target.press("ControlOrMeta+V")
    expect(target).to_have_value(command)
    target.evaluate("(element) => element.remove()")

    expect(page.get_by_role("heading", name="Children")).to_be_visible()
    child_link = page.get_by_role("link", name="cottage.py", exact=True)
    expect(child_link.locator("time")).to_have_attribute(
        "datetime", re.compile(r"\d{4}-\d{2}-\d{2}T")
    )
    expect(child_link).to_have_accessible_description(re.compile("1 iteration"))
    child_link.click()
    expect(page).to_have_url(re.compile(rf"/runs/{child}\?"))
    remix.click()
    expect(page.get_by_role("heading", name="Parent")).to_be_visible()
    parent_link = page.get_by_role("link", name="hut.py", exact=True)
    expect(parent_link).to_have_attribute("href", f"/runs/{parent}")
    expect(parent_link.locator("time")).to_be_visible()
    expect(parent_link).to_have_accessible_description(re.compile("1 iteration"))
    page.keyboard.press("Escape")
    expect(parent_link).to_be_hidden()
    expect(remix).to_be_focused()

    (studio_tree.hut / "manifest.json").unlink()
    (studio_tree.cottage / "iter_01/blueprint.py").unlink()
    page.reload()
    remix.click()
    expect(page.get_by_text("hut.py (gone)", exact=True)).to_be_visible()
    expect(page.get_by_text("No readable blueprint in the latest iteration.")).to_be_visible()


@pytest.mark.parametrize("checks", [None, [], {"floating_blocks": None}])
def test_malformed_lint_stays_in_the_lint_panel(
    studio_url: str, page: Page, studio_tree: StudioTree, checks: object
) -> None:
    from playwright.sync_api import expect

    lint_path = studio_tree.judged / "iter_01/lint.json"
    lint = json.loads(lint_path.read_bytes())
    lint["checks"] = checks
    lint_path.write_text(json.dumps(lint), encoding="utf-8")

    run = run_id(str(studio_tree.judged))
    page.goto(f"{studio_url}/runs/{run}?tab=lint")
    expect(page.get_by_role("tabpanel", name="Lint").get_by_role("status")).to_have_text(
        "Invalid lint report"
    )
    expect(page.get_by_role("heading", level=1)).to_be_visible()
    expect(page.locator(".hero-frame")).to_be_visible()
    page.get_by_role("tab", name="Blueprint").click()
    expect(page.get_by_text("blueprint.py", exact=True)).to_be_visible()


def test_run_history_filters_deep_links_and_reduced_motion(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    for item in studio_tree.alpha_runs:
        shutil.copytree(item / "iter_01", item / "iter_02")
        manifest = item / "manifest.json"

        data = json.loads(manifest.read_bytes())
        data["iterations"].append({"index": 2, "directory": "iter_02"})
        manifest.write_text(json.dumps(data), encoding="utf-8")
        (item / "iter_01/renders/iso_135.png").unlink()

    lint_path = studio_tree.judged / "iter_01/lint.json"
    legacy = json.loads(lint_path.read_bytes())
    legacy["schema"] = 1
    del legacy["carve"]
    legacy["raw"].update(share=0.5, over=True)
    lint_path.write_text(json.dumps(legacy), encoding="utf-8")

    run = run_id(str(studio_tree.judged))
    page.goto(f"{studio_url}/runs/{run}?iteration=999&view=unknown&tab=unknown&set={ALPHA}")
    expect(page).to_have_url(re.compile("iteration=2&view=iso_045&tab=iterations"))
    expect(page.get_by_role("button", name="Iteration 02")).to_have_attribute(
        "aria-pressed", "true"
    )
    page.get_by_role("button", name="135°").click()
    expect(page.locator(".hero-frame")).to_have_attribute("src", re.compile("/iter_02/.*135.png"))
    page.get_by_role("button", name="Iteration 01").click()
    expect(page.locator(".hero-frame")).to_have_attribute("src", re.compile("/iter_01/.*045.png"))
    page.get_by_role("tab", name="Lint").click()
    expect(page.get_by_text("Raw placement 50%", exact=False)).to_be_visible()
    expect(page.get_by_text("Over limit", exact=False)).to_be_visible()
    expect(page.get_by_text("Carve share", exact=False)).to_have_count(0)
    page.get_by_role("main").focus()
    previous = page.get_by_role("link", name="← Previous")
    following = page.get_by_role("link", name="Next →")
    key = "ArrowRight" if previous.get_attribute("aria-disabled") == "true" else "ArrowLeft"
    neighbor = following if key == "ArrowRight" else previous
    href = neighbor.get_attribute("href")
    assert href is not None
    original_url = page.url
    # Go back as soon as the neighboring run renders, while URL normalization may be pending.
    page.evaluate(
        """href => {
            const neighbor = new URL(href, location.href).pathname;
            window.returnedFromNeighbor = false;
            addEventListener('popstate', () => {
                window.returnedFromNeighbor = true;
            }, { once: true });
            const observer = new MutationObserver(() => {
                if (location.pathname !== neighbor) return;
                const selected = document.querySelector(
                    '#panel-iterations .iteration-strip [aria-pressed=true]'
                );
                if (!selected?.textContent.includes('Iteration 02')) return;
                observer.disconnect();
                history.back();
            });
            observer.observe(document.body, { subtree: true, childList: true, attributes: true });
        }""",
        href,
    )
    page.keyboard.press(key)
    page.wait_for_function("() => window.returnedFromNeighbor")
    expect(page).to_have_url(original_url)
    expect(page.get_by_role("tab", name="Lint")).to_have_attribute("aria-selected", "true")
    page.get_by_text("Judge scores", exact=True).click()
    page.keyboard.press("Escape")
    expect(page.get_by_role("heading", name=JUDGE_LABEL)).to_be_hidden()
    expect(page).to_have_url(re.compile(rf"/runs/{run}\?"))
    page.keyboard.press("Escape")
    expect(page).to_have_url(f"{studio_url}/?set={ALPHA}")

    page.emulate_media(reduced_motion="reduce")
    card = page.get_by_role("link", name=re.compile(JUDGED_ID))
    card.hover()
    page.wait_for_function("() => new Promise(resolve => setTimeout(() => resolve(true), 750))")
    expect(card.locator("img")).to_have_attribute(
        "src", re.compile(r"/iso_045\.png\?v=[a-f0-9]{64}$")
    )
    card.click()
    page.get_by_role("link", name="← Gallery").click()
    expect(card).to_be_focused()
    expect(page.get_by_role("combobox", name="Set", exact=True)).to_have_value(ALPHA)


def test_gallery_retry_and_failed_view_keeps_the_picture(studio_url: str, page: Page) -> None:
    from playwright.sync_api import expect

    route = f"**/api/runs?set={ALPHA}"
    page.route(route, lambda request: request.abort())
    page.goto(f"{studio_url}/?set={ALPHA}")
    expect(page.get_by_text("Couldn\N{RIGHT SINGLE QUOTATION MARK}t load runs")).to_be_visible()
    expect(page.get_by_role("combobox", name="Set", exact=True)).to_have_value(ALPHA)
    page.unroute(route)
    page.get_by_role("button", name="Retry").click()
    page.get_by_role("link", name=re.compile(JUDGED_ID)).click()
    image = page.locator(".hero-frame")
    expect(image).to_have_attribute("src", re.compile(r"/iso_045\.png\?v=[a-f0-9]{64}$"))

    broken = "**/renders/iso_135.png?*"
    page.route(broken, lambda request: request.abort())
    page.get_by_role("button", name="135°").click()
    expect(page.get_by_text("Couldn\N{RIGHT SINGLE QUOTATION MARK}t load 135°")).to_be_visible()
    expect(image).to_have_attribute("src", re.compile(r"/iso_045\.png\?v=[a-f0-9]{64}$"))
    expect(page).to_have_url(re.compile("view=iso_045"))
    expect(page.get_by_role("button", name="45°")).to_have_attribute("aria-pressed", "true")
    page.unroute(broken)
    page.get_by_role("button", name="Retry").click()
    expect(image).to_have_attribute("src", re.compile(r"/iso_135\.png\?v=[a-f0-9]{64}$"))


def test_mobile_menu_closes_before_destination_focus(studio_url: str, page: Page) -> None:
    from playwright.sync_api import expect

    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(f"{studio_url}/?set={ALPHA}")
    card = page.get_by_role("link", name=re.compile(JUDGED_ID)).first
    card.click()
    expect(page.get_by_role("main", name="Run details")).to_be_focused()
    menu_button = page.get_by_role("button", name="Open menu")
    menu_button.click()
    menu = page.get_by_role("dialog", name="Studio menu")
    expect(menu).to_be_visible()
    page.go_back()
    expect(menu).to_be_hidden()
    expect(menu_button).to_have_attribute("aria-expanded", "false")
    expect(card).to_be_focused()

    menu_button.click()
    menu.get_by_role("link", name="Compare", exact=True).click()
    expect(menu).to_be_hidden()
    expect(page.get_by_role("main")).to_be_focused()


def test_shortcuts_ignore_ime_key_events(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    run_id_value = run_id(str(studio_tree.hut))
    page.goto(f"{studio_url}/runs/{run_id_value}")
    expect(page).to_have_url(re.compile(r"tab=iterations"))
    expect(page.get_by_role("main")).to_be_focused()
    for ignored in ({"isComposing": True}, {"keyCode": 229}):
        assert page.evaluate(
            """options => document.activeElement.dispatchEvent(new KeyboardEvent('keydown', {
                key: 'Escape', bubbles: true, cancelable: true, ...options,
            }))""",
            ignored,
        )
    expect(page.get_by_role("main", name="Run details")).to_be_focused()
    page.keyboard.press("Escape")
    expect(page).to_have_url(f"{studio_url}/")


@pytest.fixture
def viewer_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BAUMEISTER_CACHE_DIR", str(tmp_path / "viewer-cache"))


def test_viewer_draws_textures_and_changes_pixels_at_a_lower_floor(
    studio_url: str, page: Page, studio_tree: StudioTree, viewer_cache: None
) -> None:
    from playwright.sync_api import expect

    write_viewer_assets(studio_tree.hut / "final.schem")
    page.goto(f"{studio_url}/runs/{run_id(str(studio_tree.hut))}")
    page.get_by_role("button", name="3D", exact=True).click()
    floor = page.get_by_role("slider", name="Floor", exact=False)
    expect(floor).to_be_visible()
    canvas = page.get_by_label("3D view of the finalized build")
    expect(canvas).to_be_visible()
    full = canvas.screenshot()
    colors = page.evaluate(
        """async (png) => {
            const image = new Image();
            image.src = 'data:image/png;base64,' + png;
            await image.decode();
            const canvas = document.createElement('canvas');
            canvas.width = image.width;
            canvas.height = image.height;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(image, 0, 0);
            const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
            let textured = 0;
            for (let i = 0; i < data.length; i += 4) {
                if (data[i + 1] > data[i + 2] && data[i + 1] > 80) textured++;
            }
            return textured;
        }""",
        b64encode(full).decode(),
    )
    assert colors > 100, "The canvas should show the fixture's green textures"
    height = read_schematic(studio_tree.hut / "final.schem").size.height
    expect(floor).to_have_value(str(height))
    floor.press("Home")
    expect(floor).to_have_value("0")
    page.evaluate(
        "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
    )
    empty = canvas.screenshot()
    assert empty != full
    assert page.evaluate(
        """async (png) => {
            const image = new Image();
            image.src = 'data:image/png;base64,' + png;
            await image.decode();
            const copy = document.createElement('canvas');
            copy.width = image.width;
            copy.height = image.height;
            const context = copy.getContext('2d');
            context.drawImage(image, 0, 0);
            const pixels = context.getImageData(10, 10, copy.width - 20, copy.height - 20).data;
            return pixels.every((value, index) => value === [221, 228, 234, 255][index % 4]);
        }""",
        b64encode(empty).decode(),
    )
    floor.press("ArrowRight")
    expect(floor).to_have_value("1")
    page.evaluate(
        "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
    )
    bottom = canvas.screenshot()
    assert bottom not in (empty, full)
    page.get_by_role("button", name="Full build").click()
    expect(floor).not_to_have_value("0")
    page.evaluate(
        "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
    )
    assert canvas.screenshot() == full

    old_canvas = canvas.element_handle()
    manifest = studio_tree.hut / "manifest.json"
    manifest.write_bytes(manifest.read_bytes() + b"\n")
    page.get_by_role("button", name="Favorite", exact=True).click()
    page.wait_for_function("canvas => !canvas.isConnected", arg=old_canvas)
    expect(floor).to_have_value(str(height))
    assert canvas.screenshot() == full
    expect(page.get_by_role("button", name="Retry")).to_have_count(0)

    page.get_by_role("button", name="135°").click()
    expect(canvas).to_have_count(0)
    expect(page.get_by_role("img", name=re.compile("render of"))).to_have_attribute(
        "src", re.compile(r"/iso_135\.png\?v=[a-f0-9]{64}$")
    )

    def bottom_layer_only(route: Route) -> None:
        grid = route.fetch().json()
        width, _, length = grid["size"]
        area = width * length
        grid["runs"] = [
            [start, min(count, area - start), state]
            for start, count, state in grid["runs"]
            if start < area
        ]
        route.fulfill(json=grid)

    page.route("**/grid?v=*", bottom_layer_only)
    page.get_by_role("button", name="3D", exact=True).click()
    expect(floor).to_have_value(str(height))
    assert canvas.screenshot() == bottom


def test_viewer_missing_cache_keeps_static_render(
    studio_url: str, page: Page, studio_tree: StudioTree, viewer_cache: None
) -> None:
    from playwright.sync_api import expect

    cache = default_cache()
    for directory in (cache.blockstates_dir, cache.block_models_dir, cache.block_textures_dir):
        directory.mkdir(parents=True)
    page.goto(f"{studio_url}/runs/{run_id(str(studio_tree.hut))}?view=iso_135")
    image = page.get_by_role("img", name=re.compile("render of"))
    expect(image).to_be_visible()
    still = image.get_attribute("src")
    page.get_by_role("button", name="3D", exact=True).click()
    expect(page.get_by_text("baumeister assets fetch", exact=True)).to_be_visible()
    expect(image).to_be_visible()
    assert image.get_attribute("src") == still
    expect(page.get_by_label("3D view of the finalized build")).to_be_hidden()


def test_still_and_viewer_failures_share_the_stage_status(
    studio_url: str, page: Page, studio_tree: StudioTree, viewer_cache: None
) -> None:
    from playwright.sync_api import expect

    page.set_viewport_size({"width": 390, "height": 844})
    broken = "**/renders/*.png?*"
    page.route(broken, lambda request: request.abort())
    page.goto(f"{studio_url}/runs/{run_id(str(studio_tree.hut))}?view=3d")

    stage_status = page.locator(".hero-status")
    expect(stage_status).to_have_count(1)
    expect(stage_status.get_by_text("baumeister assets fetch", exact=True)).to_be_visible()
    expect(
        stage_status.get_by_text(re.compile("Couldn\N{RIGHT SINGLE QUOTATION MARK}t load .*°"))
    ).to_be_visible()
    retries = stage_status.get_by_role("button", name="Retry", exact=True)
    expect(retries).to_have_count(2)
    retries.nth(1).click(trial=True)
    page.unroute(broken)
    retries.first.click()
    expect(page.locator(".hero-frame")).to_be_visible()


def test_two_tabs_merge_marks_and_show_the_saved_result(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    url = f"{studio_url}/runs/{run_id(str(studio_tree.cottage))}"
    other = page.context.new_page()
    page.goto(url)
    other.goto(url)
    favorite = page.get_by_role("button", name="Favorite", exact=True)
    other_favorite = other.get_by_role("button", name="Favorite", exact=True)
    expect(other_favorite).to_have_attribute("aria-pressed", "false")
    favorite.click()
    expect(favorite).to_have_attribute("aria-pressed", "true")
    other.get_by_role("button", name="Add note").click()
    other.get_by_role("textbox", name="Note").fill("From the second tab.")
    other.get_by_role("button", name="Save", exact=True).click()
    expect(other.get_by_text("From the second tab.")).to_be_visible()
    expect(other_favorite).to_have_attribute("aria-pressed", "true")
    assert read_marks(studio_tree.cottage) == Marks(True, (), "From the second tab.")

    page.get_by_role("button", name="Add tag").click()
    page.get_by_label("Tag", exact=True).fill("roof")
    page.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_role("button", name="Remove tag roof")).to_be_visible()
    expect(other.get_by_role("button", name="Remove tag roof")).to_have_count(0)
    other.get_by_role("button", name="Add tag").click()
    other.get_by_label("Tag", exact=True).fill("moss")
    other.get_by_role("button", name="Add", exact=True).click()
    expect(other.get_by_role("button", name="Remove tag moss")).to_be_visible()
    expect(other.get_by_role("button", name="Remove tag roof")).to_be_visible()
    assert read_marks(studio_tree.cottage).tags == ("roof", "moss")
    other.close()


def test_legacy_long_note_stays_editable_and_tag_trimming_matches_python(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    run = studio_tree.cottage
    note = "a" * (MARK_NOTE_LIMIT + 1)
    write_marks(run, Marks(note=note))
    page.goto(f"{studio_url}/runs/{run_id(str(run))}")
    favorite = page.get_by_role("button", name="Favorite", exact=True)
    favorite.click()
    expect(favorite).to_have_attribute("aria-pressed", "true")
    assert read_marks(run).note == note
    page.get_by_role("button", name="Edit note").click()
    expect(
        page.get_by_text(f"{MARK_NOTE_LIMIT + 1} / {MARK_NOTE_LIMIT} characters")
    ).to_be_visible()
    save = page.get_by_role("button", name="Save", exact=True)
    expect(save).to_be_disabled()
    page.get_by_role("textbox", name="Note").fill("Trimmed.")
    save.click()
    expect(page.get_by_text("Trimmed.")).to_be_visible()
    page.get_by_role("button", name="Add tag").click()
    page.get_by_label("Tag", exact=True).fill(" \ufeffmoss\u0085")
    page.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_role("button", name="Add tag")).to_be_visible()
    assert read_marks(run).tags == ("\ufeffmoss",)


def test_compare_reloads_a_moved_result_in_same_named_collections(
    studio_url: str, page: Page, studio_tree: StudioTree, studio_data: Path, tmp_path: Path
) -> None:
    from playwright.sync_api import expect

    other = tmp_path / "same-name" / studio_tree.alpha.name
    shutil.copytree(studio_tree.alpha, other)
    register_root(other)
    rebuild(roots=None, path=studio_data / INDEX_NAME)
    page.goto(f"{studio_url}/compare?mode=sets")
    collection = page.locator("aside").get_by_title(ALPHA, exact=True)
    expect(collection).to_have_count(1)
    expect(collection).to_have_text(f"{ALPHA}{2 * len(studio_tree.alpha_runs)}")
    left = page.get_by_role("combobox", name="Left set")
    right = page.get_by_role("combobox", name="Right set")
    left.select_option(str(studio_tree.alpha))
    right.select_option(str(other))
    expect(left.locator("option:checked")).to_have_text(re.compile(ALPHA + " · "))
    expect(right.locator("option:checked")).to_have_text(re.compile(ALPHA + " · "))
    assert (
        left.locator("option:checked").text_content()
        != right.locator("option:checked").text_content()
    )
    expect(page.get_by_role("combobox", name="Prompt", exact=True)).to_have_value(JUDGED_ID)
    pick = page.get_by_role("button", name="Tie", exact=True)
    expect(pick).to_be_enabled()
    moved = studio_tree.judged.parent.rename(studio_tree.alpha / "moved-result") / "run"
    rebuild(roots=None, path=studio_data / INDEX_NAME)
    pick.click()
    expect(page.get_by_role("alert")).to_contain_text("One of these runs is no longer available")
    page.get_by_role("button", name="Reload comparison").click()
    expect(page.get_by_role("region", name="Left").get_by_role("img")).to_have_attribute(
        "src", re.compile(run_id(str(moved)))
    )
    expect(page.get_by_role("combobox", name="Prompt", exact=True)).to_have_value(JUDGED_ID)
    pick.click()
    expect(page.get_by_text("Pick saved")).to_be_visible()


def test_compare_waits_for_pictures_and_a_pending_pick_survives_navigation(
    studio_url: str, page: Page, studio_tree: StudioTree, monkeypatch: pytest.MonkeyPatch
) -> None:
    from playwright.sync_api import expect

    left, right = (run_id(str(run)) for run in (studio_tree.cottage, studio_tree.hut))
    release_image = Event()
    delayed = studio_tree.hut / "iter_01/renders/iso_045.png"
    serve_file = StudioHandler._file  # pyright: ignore[reportPrivateUsage]

    def hold_image(handler: StudioHandler, path: Path) -> None:
        if path == delayed:
            release_image.wait(10)
        serve_file(handler, path)

    monkeypatch.setattr(StudioHandler, "_file", hold_image)
    page.add_init_script("""
        const fetchNormally = window.fetch;
        window.pickPosts = 0;
        window.fetch = async function (url, init) {
            if (url === "/api/picks" && init?.method === "POST") {
                window.pickPosts++;
                const response = await fetchNormally(url, init);
                await new Promise(resolve => { window.finishPick = resolve; });
                return response;
            }
            return fetchNormally(url, init);
        };
    """)
    page.goto(f"{studio_url}/compare?left={left}&right={right}", wait_until="domcontentloaded")
    pick = page.get_by_role("button", name="Tie", exact=True)
    try:
        expect(page.get_by_role("region", name="Right").get_by_role("img")).to_be_visible()
        expect(pick).to_be_disabled()
    finally:
        release_image.set()
    pick.click()
    page.wait_for_function("typeof window.finishPick === 'function'")
    page.get_by_role("link", name="Picks history").click()
    page.get_by_role("link", name="← Compare").click()
    expect(page.get_by_role("img")).to_have_count(2)
    expect(pick).to_be_disabled()
    pick.evaluate("(button) => button.click()")
    assert page.evaluate("window.pickPosts") == 1
    page.evaluate("window.finishPick()")
    expect(page.get_by_text("Pick saved")).to_be_visible()
    expect(pick).to_be_disabled()
    assert len(page.request.get(f"{studio_url}/api/picks").json()["picks"]) == 1


def test_compare_retries_a_lost_pick_response_with_the_same_key(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    left, right = (run_id(str(run)) for run in (studio_tree.cottage, studio_tree.hut))
    bodies: list[object] = []

    def drop_first_response(route: Route) -> None:
        bodies.append(json.loads(route.request.post_data or "{}"))
        response = route.fetch()
        if len(bodies) == 1:
            assert response.status == 201
            route.abort()
        else:
            assert response.status == 200
            route.fulfill(response=response)

    page.route("**/api/picks", drop_first_response)
    page.goto(f"{studio_url}/compare?left={left}&right={right}")
    pick = page.get_by_role("button", name="Tie", exact=True)
    pick.click()
    expect(page.get_by_role("alert")).to_contain_text("save pick")
    pick.click()
    expect(page.get_by_text("Pick saved")).to_be_visible()
    assert len(bodies) == 2 and bodies[0] == bodies[1]
    assert len(page.request.get(f"{studio_url}/api/picks").json()["picks"]) == 1


def test_compare_with_a_broken_image_cannot_record_a_pick(
    studio_url: str, page: Page, studio_tree: StudioTree
) -> None:
    from playwright.sync_api import expect

    left, right = (run_id(str(run)) for run in (studio_tree.cottage, studio_tree.hut))
    page.route(f"**/runs/{right}/files/**/iso_045.png?*", lambda route: route.abort())
    page.goto(f"{studio_url}/compare?left={left}&right={right}")
    expect(
        page.get_by_role("region", name="Right").get_by_text("Render unavailable")
    ).to_be_visible()
    expect(page.get_by_role("button", name="Tie", exact=True)).to_be_disabled()


def test_remix_limits_long_lineage(
    studio_url: str, page: Page, studio_tree: StudioTree, studio_data: Path
) -> None:
    from playwright.sync_api import expect

    parent = studio_tree.cottage
    for index in range(11):
        new_run = parent.with_name(f"child-{index}")
        shutil.copytree(studio_tree.hut, new_run)
        link_parent(new_run, parent)
    rebuild(roots=None, path=studio_data / INDEX_NAME)
    page.goto(f"{studio_url}/runs/{run_id(str(parent))}")
    page.get_by_text("Remix", exact=True).click()
    children = page.locator(".remix-family ul li")
    expect(children).to_have_count(10)
    page.get_by_role("button", name="Show all 11").click()
    expect(children).to_have_count(11)


def test_viewer_only_checks_assets_for_the_runs_drop(
    studio_url: str, page: Page, studio_tree: StudioTree, viewer_cache: None
) -> None:
    from playwright.sync_api import expect

    run = studio_tree.hut
    write_viewer_assets(run / "final.schem")
    manifest = run / "manifest.json"
    original = json.loads(manifest.read_bytes())
    original["drop"] = "1.21.4"
    manifest.write_text(json.dumps(original), encoding="utf-8")
    page.goto(f"{studio_url}/runs/{run_id(str(run))}?view=3d")
    expect(
        page.get_by_text(
            "This run was built for drop 1.21.4. Studio can only show 3D for cached drops."
        )
    ).to_be_visible()
    expect(page.get_by_text("baumeister assets fetch", exact=True)).to_have_count(0)
    expect(page.get_by_role("img", name=re.compile("render of"))).to_be_visible()
    write_viewer_assets(run / "final.schem", drop="1.21.4")
    page.get_by_role("button", name="Retry", exact=True).click()
    expect(page.get_by_label("3D view of the finalized build")).to_be_visible()
