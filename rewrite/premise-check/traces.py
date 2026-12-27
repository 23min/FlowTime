"""From traces to visits and calls: what the translators of traced systems share."""

from collections import defaultdict
from collections.abc import Hashable, Iterable
from dataclasses import dataclass

from tables import Call, Outcome, Visit


@dataclass(frozen=True, slots=True)
class Span:
    """One record of a trace: work at a place, or a call that the place made to the one it `asked`.

    `parent` is the record this one belongs to, and None if the source doesn't say."""

    id: Hashable
    parent: Hashable | None
    place: str
    asked: str | None
    start: float
    seconds: float
    outcome: Outcome | None = None


def visits_and_calls(spans: Iterable[Span]) -> tuple[list[Visit], list[Call]]:
    """Time spent on calls goes to the work that made them. Where some of a place's calls don't say which
    work that was, it is unknown for all of the place's work."""
    work, calls = [], []
    unplaced = set()  # places with calls that don't say which piece of work made them
    on_calls: dict[Hashable, float] = defaultdict(float)
    for span in spans:
        if span.asked is None:
            work.append(span)
            continue
        calls.append(Call(span.place, span.asked, span.start, span.seconds))
        on_calls[span.parent] += span.seconds
        if span.parent is None:
            unplaced.add(span.place)
    visits = [
        Visit(
            place=span.place,
            arrived=span.start,
            started=None,
            ended=span.start + span.seconds,
            outcome=span.outcome,
            on_calls=None if span.place in unplaced else on_calls[span.id],
        )
        for span in work
    ]
    return visits, calls
