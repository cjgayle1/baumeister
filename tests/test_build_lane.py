"""The step's done-condition against the real renderer: one `build` of the hut, end to end.

Everything else about `build` is proved in the fast lane through `tests/fake_renderer.py`. This
is the one test in the step where Node actually runs, so what it asserts is what only the real
thing can say: seven textured pictures inside the pixel and byte budget, nothing undrawable, no
retry spent, and a wall time recorded against D15's ten seconds.
"""

from pathlib import Path
from typing import Final

import pytest

from baumeister.lint import LINT_NAME
from baumeister.pipeline import build_run
from baumeister.render import IMAGE_BUDGET_BYTES, IMAGE_SIDE, JOB_NAME
from baumeister.run import BLUEPRINT_NAME, RENDERS_NAME

pytestmark = pytest.mark.render

FIXTURES: Final = Path(__file__).resolve().parent.parent / "fixtures"
HUT: Final = FIXTURES / "hut.py"
SEED: Final = 1
HUT_VIEWS: Final = ("iso_045", "iso_135", "iso_225", "iso_315", "top", "cut_y04", "sec_z05_s")
PNG_SIGNATURE: Final = b"\x89PNG\r\n\x1a\n"
TARGET_MS: Final = 10_000
"""D15's target for the default set of a thirty-block-a-side build. Recorded, not asserted on
here beyond a generous ceiling: the number that matters is the one the ledger carries."""


def test_one_build_of_the_hut_leaves_a_complete_iteration(renderer: Path, tmp_path: Path) -> None:
    result = build_run(HUT, runs_root=tmp_path / "runs", seed=SEED)

    assert result.run.schematic_path.is_file()
    assert result.iteration.path == result.run.path / "iter_01"
    assert result.iteration.blueprint_path.read_bytes() == HUT.read_bytes()
    assert (result.iteration.renders_path / JOB_NAME).is_file()
    assert sorted(path.name for path in result.iteration.path.iterdir()) == sorted(
        (BLUEPRINT_NAME, RENDERS_NAME, "views.json", LINT_NAME)
    )
    assert result.lint is not None

    assert [path.stem for path in result.renders] == list(HUT_VIEWS)
    for name, record in result.views.views.items():
        picture = result.iteration.path / record.file
        assert picture.is_file(), f"{name} wrote no file"
        assert picture.read_bytes()[:8] == PNG_SIGNATURE
        assert max(record.pixels) <= IMAGE_SIDE, f"{name} is {record.pixels}"
        assert record.bytes < IMAGE_BUDGET_BYTES, f"{name} is {record.bytes} bytes"

    assert result.views.unrendered == ()
    assert result.views.retries == ()
    assert result.views.wall_ms is not None
    assert 0 < result.views.wall_ms < TARGET_MS * 3, (
        f"the default set took {result.views.wall_ms} ms against D15's {TARGET_MS} ms target"
    )
