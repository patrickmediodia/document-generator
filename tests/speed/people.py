"""Plays 50 people who use a running app, and times what they wait for.

    ./tests/speed/measure.sh people http://127.0.0.1:18600

It adds templates to that app, so never name one whose library matters.
"""

import asyncio
import collections
from collections.abc import Awaitable, Callable
import json
import random
import sys
import time

import httpx2
import word_files

PEOPLE = 50
# The mean pause between an answer and the next click, as in TPC-W.
_PAUSE_SECONDS = 7
_LONGEST_PAUSE_SECONDS = 70
_BUSY_SECONDS = 60
_TROUBLE_SECONDS = 15
# Of all clicks. Each round has three: the list, a form, and one of the rest.
_UPLOAD_SHARE = 0.02
_CLICKS_IN_A_ROUND = 3
_WORD = (
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
)


class Waits:
    """How long people waited for each kind of answer."""

    def __init__(self) -> None:
        """Starts with nobody having waited."""
        self._seconds: dict[tuple[str, int], list[float]] = (
            collections.defaultdict(list)
        )

    def note(self, name: str, status: int, seconds: float) -> None:
        """Keeps one wait. Refusals are fast, so they are kept apart."""
        self._seconds[name, status].append(seconds)

    def show(self, title: str) -> None:
        """Prints the middle, the slowest 5% and the worst of each kind."""
        print(f"\n{title}")
        for (name, status), waits in self._seconds.items():
            waits.sort()
            print(
                f"  {name:<14} {len(waits):>4} x {status}:"
                f" middle {waits[len(waits) // 2]:5.2f} s,"
                f" slowest 5% {waits[int(len(waits) * 0.95)]:5.2f} s,"
                f" worst {waits[-1]:5.2f} s",
                flush=True,
            )


class Person:
    """Someone with a browser, who does one thing at a time."""

    def __init__(self, client: httpx2.AsyncClient, waits: Waits) -> None:
        """Sets the browser, and where the waits are noted."""
        self._client = client
        self._waits = waits

    async def _send(
        self,
        name: str,
        method: str,
        path: str,
        content: bytes = b"",
        kind: str = "application/json",
    ) -> bytes:
        """Sends one request and waits for the whole answer.

        Returns:
            The answer's body.
        """
        started = time.monotonic()
        response = await self._client.request(
            method, path, content=content, headers={"content-type": kind}
        )
        seconds = time.monotonic() - started
        self._waits.note(name, response.status_code, seconds)
        return response.content

    async def open_gallery(self) -> list[str]:
        """Asks for the list of templates.

        Returns:
            Their IDs.
        """
        body = await self._send("gallery", "GET", "/api/templates")
        return [item["id"] for item in json.loads(body)["templates"]]

    async def open_form(self, template: str) -> dict[str, str]:
        """Asks for a template's fields.

        Returns:
            Answers to the text fields by field ID.
        """
        body = await self._send("form", "GET", f"/api/templates/{template}")
        return {
            field["id"]: "Ada Lovelace"
            for field in json.loads(body)["fields"]
            if field["type"] == "text"
        }

    async def download_word(
        self, template: str, answers: dict[str, str]
    ) -> None:
        """Fills a template."""
        path = f"/api/templates/{template}/documents"
        body = json.dumps({"format": "word", "answers": answers}).encode()
        await self._send("Word", "POST", path, body)

    async def download_pdf(
        self, template: str, answers: dict[str, str]
    ) -> None:
        """Makes a PDF of a template."""
        path = f"/api/templates/{template}/documents"
        body = json.dumps({"format": "pdf", "answers": answers}).encode()
        await self._send("PDF", "POST", path, body)

    async def upload(self, content: bytes, name: str = "upload") -> None:
        """Adds a template."""
        path = "/api/templates?filename=New.docx"
        await self._send(name, "POST", path, content, _WORD)

    async def send_wrong_answers(self, template: str, count: int) -> None:
        """Sends a request that is refused, with an error for each answer."""
        answers: dict[str, list[str]] = {
            str(number): [] for number in range(count)
        }
        path = f"/api/templates/{template}/documents"
        body = json.dumps({"format": "word", "answers": answers}).encode()
        await self._send("wrong answers", "POST", path, body)


def _new_file() -> bytes:
    """Builds a file that no library has yet.

    Returns:
        The file.
    """
    return word_files.ordinary(20, 5, f"Number {random.random()}")


async def _work(person: Person, until: float) -> None:
    """Goes on making documents with pauses, as a busy person does."""

    async def pause() -> None:
        pause = random.expovariate(1 / _PAUSE_SECONDS)
        await asyncio.sleep(min(pause, _LONGEST_PAUSE_SECONDS))

    # Not everyone starts at the same moment.
    await pause()
    while time.monotonic() < until:
        template = random.choice(await person.open_gallery())
        await pause()
        answers = await person.open_form(template)
        await pause()
        if random.random() < _CLICKS_IN_A_ROUND * _UPLOAD_SHARE:
            await person.upload(_new_file())
        elif random.random() < 0.5:
            await person.download_word(template, answers)
        else:
            await person.download_pdf(template, answers)
        await pause()


async def busy_minute(client: httpx2.AsyncClient) -> None:
    """Lets all people click on without typing much."""
    waits = Waits()
    until = time.monotonic() + _BUSY_SECONDS
    await asyncio.gather(
        *(_work(Person(client, waits), until) for _ in range(PEOPLE))
    )
    waits.show(f"Busy minute, {PEOPLE} people")


async def same_second(client: httpx2.AsyncClient) -> None:
    """Lets all people do the same thing at once, one thing after another."""
    waits = Waits()
    person = Person(client, waits)
    first = Person(client, Waits())
    template = (await first.open_gallery())[0]
    answers = await first.open_form(template)
    files = [_new_file() for _ in range(PEOPLE)]
    # One template for all, as when a meeting is asked to fill it in now.
    actions: list[Callable[[int], Awaitable[object]]] = [
        lambda _: person.open_gallery(),
        lambda _: person.open_form(template),
        lambda number: person.upload(files[number]),
        lambda _: person.download_word(template, answers),
        lambda _: person.download_pdf(template, answers),
    ]
    for act in actions:
        await asyncio.gather(*(act(number) for number in range(PEOPLE)))
    waits.show(f"Same second, {PEOPLE} people")


async def _repeat(
    act: Callable[[Person], Awaitable[object]], person: Person
) -> None:
    until = time.monotonic() + _TROUBLE_SECONDS
    while time.monotonic() < until:
        await act(person)


async def beside_trouble(client: httpx2.AsyncClient) -> None:
    """Times someone's gallery while another person sends something slow."""
    template = (await Person(client, Waits()).open_gallery())[0]
    slow_file = word_files.REPEATED["checkboxes"](50_000)
    troubles: dict[str, Callable[[Person], Awaitable[object]]] = {
        "one slow file after another": lambda other: other.upload(
            slow_file, "slow file"
        ),
        "wrong answers of 1 MB": lambda other: other.send_wrong_answers(
            template, 75_000
        ),
    }
    for name, act in troubles.items():
        waits = Waits()
        person = Person(client, waits)
        trouble = asyncio.create_task(_repeat(act, person))
        while not trouble.done():
            await person.open_gallery()
            await asyncio.sleep(0.1)
        await trouble
        waits.show(f"Beside {name}")


async def measure(url: str) -> None:
    """Plays every scene on one app."""
    # Each person has a connection, and nobody waits for another's.
    limits = httpx2.Limits(max_connections=None)
    async with httpx2.AsyncClient(
        base_url=url, timeout=120, limits=limits
    ) as client:
        await busy_minute(client)
        await same_second(client)
        await beside_trouble(client)


if __name__ == "__main__":
    asyncio.run(measure(sys.argv[1]))
