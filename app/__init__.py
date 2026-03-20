"""A simple example of the Quart Web-app with data-star powered UI."""

import asyncio
from typing import Any
from uuid import uuid4

import htpy as h
from datastar_py import ServerSentEventGenerator as SSE  # noqa: N814
from datastar_py.quart import datastar_response, read_signals
from htpy import Element
from quart import Quart, request

__all__ = ("app",)

DATA_STAR_JS = "https://cdn.jsdelivr.net/gh/starfederation/datastar@v1.0.0-RC.7/bundles/datastar.js"


app = Quart(__name__)


class Board:
    width: int
    height: int
    patches: list[tuple[int, int, bool]]
    cells: list[list[bool]]

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.cells = [
            [False for _ in range (width)]
            for _ in range(height)
        ]
        self.patches = []

    def toggle_one(self, x: int, y: int) -> None:
        state = self.cells[y][x] = not self.cells[y][x]
        self.patches.append((x, y, state))

    def toggle(self, x: int, y: int) -> None:
        self.patches = []
        self.toggle_one(x, y)
        for dx in range(self.width):
            if dx != x:
                self.toggle_one(dx, y)
        for dy in range(self.height):
            if dy != y:
                self.toggle_one(x, dy)


BOARDS = {}


def button(x: int, y: int, *, state: bool) -> Element:
    emoji = "🌚🌝"[state]
    return h.button({
        "data-on:click": f"@post('/click?x={x}&y={y}')",
    }, id=f"{y}-{x}")[emoji]


@app.route("/")
def index() -> str:
    board = Board(10, 10)
    uid = uuid4().hex
    BOARDS[uid] = board

    cells = h.fragment[(
        h.div[(button(x, y, state=False) for x in range(board.width))]
        for y in range(board.height)
    )]
    return str(h.html[
        h.head[
            h.script(type="module", src=DATA_STAR_JS),
            h.style["""
                button {
                    width: 22px;
                }
            """],
        ],
        h.body({
            "data-signals:uid": f"'{uid}'",
            "data-init": "@get('/updates')",
        })[
            cells
        ],
    ])


@app.route("/updates")
@datastar_response
async def updates() -> Any:  # noqa: ANN401
    signals = await read_signals() or {}
    uid = signals["uid"]
    board = BOARDS[uid]
    # TODO: handle the case when we have an too old UID. Get a new board, maybe?

    # send all currently enabled cells
    for y, row in enumerate(board.cells):
        for x, state in enumerate(row):
            yield SSE.patch_elements(str(button(x, y, state=state)))

    # wait for changes and send them
    old_patches = None
    while True:
        patches = board.patches
        if patches and id(patches) != old_patches:
            old_patches = id(patches)
            for x, y, state in patches:
                yield SSE.patch_elements(str(button(x, y, state=state)))
        await asyncio.sleep(0.1)


@app.post("/click")
async def click() -> str:
    x = int(request.args.get("x", "0"))
    y = int(request.args.get("y", "0"))
    body = await request.json
    uid = body["uid"]
    BOARDS[uid].toggle(x, y)
    return "ok"


if __name__ == "__main__":
    app.run()
