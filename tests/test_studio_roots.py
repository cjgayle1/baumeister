from pathlib import Path

import pytest

from baumeister.studio import DATA_DIR_ENV, ROOTS_NAME, data_dir, read_roots, register_root
from baumeister.studio.roots import XDG_DATA_ENV, roots_path


def test_the_override_names_the_data_directory(tmp_path: Path, studio_data: Path) -> None:
    assert data_dir() == studio_data
    assert roots_path() == studio_data / ROOTS_NAME


def test_without_the_override_the_xdg_base_holds_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(DATA_DIR_ENV)
    monkeypatch.setenv(XDG_DATA_ENV, str(tmp_path / "xdg"))
    assert data_dir() == tmp_path / "xdg" / "baumeister"


def test_with_neither_it_is_under_the_home_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(DATA_DIR_ENV)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert data_dir() == tmp_path / "home" / ".local" / "share" / "baumeister"


def test_an_absent_list_reads_as_empty() -> None:
    assert read_roots() == ()


def test_registering_appends_once_and_then_leaves_the_file_alone(tmp_path: Path) -> None:
    root = tmp_path / "runs"

    assert register_root(root) is True
    written = roots_path().read_bytes()
    stamp = roots_path().stat().st_mtime_ns
    assert register_root(root) is False

    assert written == f"{root.resolve()}\n".encode()
    assert roots_path().read_bytes() == written
    assert roots_path().stat().st_mtime_ns == stamp
    assert read_roots() == (root.resolve(),)


def test_a_root_named_relatively_is_listed_resolved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert register_root(Path("runs")) is True
    assert register_root(tmp_path / "runs") is False
    assert read_roots() == ((tmp_path / "runs").resolve(),)


def test_the_reader_drops_blanks_and_repeats_and_resolves_relative_entries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "list.txt"
    path.write_text(f"{tmp_path / 'b'}\n\n   \n{tmp_path / 'a'}\nb\n{tmp_path / 'a'}\n", "utf-8")

    assert read_roots(path) == ((tmp_path / "b").resolve(), (tmp_path / "a").resolve())


def test_a_list_without_a_final_newline_gains_a_line_not_a_longer_one(tmp_path: Path) -> None:
    path = tmp_path / "list.txt"
    path.write_text(str(tmp_path / "a"), encoding="utf-8")

    assert register_root(tmp_path / "b", path) is True
    assert read_roots(path) == ((tmp_path / "a").resolve(), (tmp_path / "b").resolve())


def test_a_line_that_is_not_utf8_reads_as_itself_and_a_root_is_still_added(tmp_path: Path) -> None:
    path = tmp_path / "list.txt"
    path.write_bytes(b"/tmp/caf\xe9\n")

    assert register_root(tmp_path / "runs", path) is True
    assert str(read_roots(path)[0]).startswith("/tmp/caf")
    assert read_roots(path)[1] == (tmp_path / "runs").resolve()
    assert path.read_bytes() == b"/tmp/caf\xe9\n" + f"{tmp_path / 'runs'}\n".encode()
    assert register_root(tmp_path / "runs", path) is False


def test_a_root_whose_name_ends_in_a_space_matches_its_own_line(tmp_path: Path) -> None:
    root = tmp_path / "runs "

    assert register_root(root) is True
    assert register_root(root) is False
    assert roots_path().read_text(encoding="utf-8").splitlines() == [str(root.resolve())]


@pytest.fixture(scope="module")
def data_dir_at_module_setup() -> Path:
    return data_dir()


def test_a_module_scoped_fixture_cannot_reach_the_real_list(
    data_dir_at_module_setup: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    assert data_dir_at_module_setup.is_relative_to(tmp_path_factory.getbasetemp())


def test_a_data_directory_that_is_a_file_is_an_os_error(studio_data: Path, tmp_path: Path) -> None:
    studio_data.write_text("not a directory", encoding="utf-8")
    with pytest.raises(OSError):
        register_root(tmp_path / "runs")
