import re

from baumeister.drop import DROP
from fixtures import container


def compose_text() -> str:
    return container.COMPOSE_FILE.read_text(encoding="utf-8")


def test_the_server_runs_the_pinned_drop() -> None:
    found = re.search(r'^\s+VERSION: "([^"]+)"$', compose_text(), re.MULTILINE)

    assert found is not None
    assert found.group(1) == DROP


def test_the_server_loads_worldedit() -> None:
    assert "worldedit:" in compose_text()


def test_rcon_is_bound_to_loopback_on_the_port_the_container_module_names() -> None:
    found = re.search(r'"127\.0\.0\.1:(\d+):25575"', compose_text())

    assert found is not None
    assert int(found.group(1)) == container.RCON_PORT


def test_the_password_is_the_one_the_container_module_names() -> None:
    assert f'RCON_PASSWORD: "{container.RCON_PASSWORD}"' in compose_text()
