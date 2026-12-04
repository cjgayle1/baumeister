from pathlib import Path

from typer.testing import CliRunner

from baumeister import __version__
from baumeister.assets import AssetCache, AssetCounts
from baumeister.cli import app


def test_version_flag_prints_package_version() -> None:
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.output.strip() == f"baumeister {__version__}"


def test_assets_fetch_from_a_local_jar_reports_its_counts(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts], offline_manifest: None
) -> None:
    jar, counts = synthetic_jar
    result = CliRunner().invoke(app, ["assets", "fetch", "--jar", str(jar)])

    assert result.exit_code == 0
    assert f"{counts.blockstates} blockstates" in result.stdout
    assert f"{counts.block_models} block models" in result.stdout
    assert f"{counts.block_textures} block textures" in result.stdout
    assert f"{counts.colormaps} colormaps" in result.stdout
    assert f"{counts.entity_textures} entity textures" in result.stdout
    assert str(temp_cache.root) in result.stdout
    assert temp_cache.is_complete()


def test_assets_fetch_on_a_populated_cache_says_so(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts], offline_manifest: None
) -> None:
    jar, _ = synthetic_jar
    runner = CliRunner()
    assert runner.invoke(app, ["assets", "fetch", "--jar", str(jar)]).exit_code == 0

    result = runner.invoke(app, ["assets", "fetch", "--jar", str(jar)])
    assert result.exit_code == 0
    assert "already populated" in result.stdout


def test_assets_fetch_force_re_extracts_over_a_populated_cache(
    temp_cache: AssetCache, synthetic_jar: tuple[Path, AssetCounts], offline_manifest: None
) -> None:
    jar, counts = synthetic_jar
    runner = CliRunner()
    assert runner.invoke(app, ["assets", "fetch", "--jar", str(jar)]).exit_code == 0

    result = runner.invoke(app, ["assets", "fetch", "--force", "--jar", str(jar)])
    assert result.exit_code == 0
    assert f"{counts.blockstates} blockstates" in result.stdout


def test_assets_fetch_reports_one_error_line_without_a_traceback(
    temp_cache: AssetCache, tmp_path: Path, offline_manifest: None
) -> None:
    jar = tmp_path / "not-a-jar.jar"
    jar.write_text("this is not a zip", encoding="utf-8")

    result = CliRunner().invoke(app, ["assets", "fetch", "--jar", str(jar)])

    assert result.exit_code == 1
    assert len(result.stderr.strip().splitlines()) == 1
    assert str(jar) in result.stderr
    assert "Traceback" not in result.stderr
    assert "Traceback" not in result.stdout
    assert not temp_cache.is_complete()


def test_assets_fetch_refuses_a_jar_that_is_not_there(temp_cache: AssetCache) -> None:
    result = CliRunner().invoke(app, ["assets", "fetch", "--jar", "/no/such/client.jar"])

    assert result.exit_code == 2
    assert not temp_cache.root.exists()
