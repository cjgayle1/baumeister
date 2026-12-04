"""The three walks every check that is about shape rather than about one cell shares.

A column is a world (x, z) pair and its index is the courses that hold a placed cell, which is
roof coverage's whole question. A six-connected component of placed cells is what floating blocks
is; a four-connected group of columns is what a floor opening is. Lint computes its own column
index rather than widening `rooms/`, because the two packages ask different questions of the same
reduction and making an already-landed package's internals public for one caller is the more
expensive of the two (DP34).

Four-connected for columns and six-connected for cells, for `views/floors.py`'s reason: a diagonal
leak is not one a person can walk through, and a block touching another only at a corner is not
held up by it.
"""

from __future__ import annotations

from collections import deque

from baumeister.grid import Cell, Grid

Column = tuple[int, int]
"""A world (x, z) pair. Build space is a subtraction away and is done at the edge."""


def placed_courses(grid: Grid) -> dict[Column, tuple[int, ...]]:
    """Per column, the courses that hold a placed cell, ascending."""
    columns: dict[Column, list[int]] = {}
    for cell, _ in grid.blocks():
        columns.setdefault((cell.x, cell.z), []).append(cell.y)
    return {column: tuple(sorted(courses)) for column, courses in columns.items()}


def anything_above(courses: dict[Column, tuple[int, ...]], column: Column, y: int) -> bool:
    """Whether any course over this column holds a placed cell.

    A floor above is itself a placed course, so this answers "is the sky over it" and not "is
    there a roof directly over it": a room under another room's floor is covered.
    """
    return any(course > y for course in courses.get(column, ()))


def components(cells: frozenset[Cell]) -> list[frozenset[Cell]]:
    """The six-connected components of a set of placed cells, in reading order."""
    seen: set[Cell] = set()
    found: list[frozenset[Cell]] = []
    for start in sorted(cells, key=reading_order):
        if start in seen:
            continue
        seen.add(start)
        queue = deque([start])
        component: set[Cell] = {start}
        while queue:
            cell = queue.popleft()
            for neighbour in neighbours(cell):
                if neighbour in cells and neighbour not in seen:
                    seen.add(neighbour)
                    component.add(neighbour)
                    queue.append(neighbour)
        found.append(frozenset(component))
    return found


def groups(columns: frozenset[Column]) -> list[frozenset[Column]]:
    """The four-connected groups of a set of columns, in reading order."""
    seen: set[Column] = set()
    found: list[frozenset[Column]] = []
    for start in sorted(columns, key=flat_order):
        if start in seen:
            continue
        seen.add(start)
        queue = deque([start])
        group: set[Column] = {start}
        while queue:
            x, z = queue.popleft()
            for neighbour in around((x, z)):
                if neighbour in columns and neighbour not in seen:
                    seen.add(neighbour)
                    group.add(neighbour)
                    queue.append(neighbour)
        found.append(frozenset(group))
    return found


def neighbours(cell: Cell) -> tuple[Cell, ...]:
    x, y, z = cell
    return (
        Cell(x - 1, y, z),
        Cell(x + 1, y, z),
        Cell(x, y - 1, z),
        Cell(x, y + 1, z),
        Cell(x, y, z - 1),
        Cell(x, y, z + 1),
    )


def around(column: Column) -> tuple[Column, ...]:
    x, z = column
    return ((x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1))


def reading_order(cell: Cell) -> tuple[int, int, int]:
    """`Grid.blocks()`'s order: ascending y, then z, then x."""
    return (cell.y, cell.z, cell.x)


def flat_order(column: Column) -> tuple[int, int]:
    return (column[1], column[0])
