"""Tests for shop.py: a few records of an online shop's traces, worked out by hand.

The last tests need the real recording, which is not committed: data/re2ob_productcatalogservice_delay_1, from
the source that rewrite/input-tables.md names.

Run from this folder: uv run pytest
"""

from collections import Counter
from pathlib import Path
from statistics import median

import pytest

from shop import main, read, translate
from tables import Recording, load, lost_per_call

INCIDENT = Path(__file__).parent / "data" / "re2ob_productcatalogservice_delay_1"
needs_the_recording = pytest.mark.skipif(not INCIDENT.exists(), reason="the recording is not committed")


@pytest.fixture(scope="module")
def incident() -> Recording:
    return read(INCIDENT)


CATALOGUE = "hipstershop.ProductCatalogService/GetProduct"


def span(
    service: str,
    operation: str,
    id: str,
    parent: str = "",
    at: float = 0,
    ms: float = 1,
    status: int | None = 0,
):
    """One record, `at` seconds after the start."""
    return {
        "traceID": "t",
        "spanID": id,
        "parentSpanID": parent,
        "serviceName": service,
        "operationName": operation,
        "startTime": round(at * 1e6),
        "duration": round(ms * 1000),
        "statusCode": status,
    }


PAGE = [
    span("frontendservice", "frontend", "page", at=1, ms=50, status=None),
    span("frontendservice", CATALOGUE, "call", "page", at=1.010, ms=20),
    span("productcatalogservice", CATALOGUE, "work", "call", at=1.015, ms=4),
    span("frontendservice", "hipstershop.CartService/GetCart", "cart", "page", at=1.035, ms=5),
]


def test_a_record_named_after_its_own_service_is_work_there() -> None:
    page, work = translate(PAGE).visits
    assert (page.place, page.arrived, page.ended) == pytest.approx(("frontendservice", 1, 1.050))
    assert (work.place, work.arrived, work.ended) == pytest.approx(("productcatalogservice", 1.015, 1.019))


def test_time_on_calls_is_taken_from_the_work_that_made_them() -> None:
    page, work = translate(PAGE).visits
    assert page.on_calls == pytest.approx(0.025)
    assert work.on_calls == 0


def test_time_on_calls_is_unknown_where_some_calls_do_not_say_which_work_made_them() -> None:
    checkout = "hipstershop.CheckoutService/PlaceOrder"
    order = [
        span("checkoutservice", checkout, "order", "call", ms=9),
        span("checkoutservice", "hipstershop.CartService/GetCart", "cart", "order", ms=2),
        span("checkoutservice", "hipstershop.CurrencyService/Convert", "alone", ms=5),
    ]
    page, _, work = translate([*PAGE, *order]).visits
    assert page.on_calls == pytest.approx(0.025)
    assert work.on_calls is None


def test_the_shop_never_says_when_work_began() -> None:
    assert [visit.started for visit in translate(PAGE).visits] == [None, None]


@pytest.mark.parametrize(("status", "outcome"), [(0, "finished"), (13, "failed"), (None, None)])
def test_the_outcome_is_what_the_status_says_and_unknown_without_one(status, outcome) -> None:
    (work,) = translate([span("productcatalogservice", CATALOGUE, "work", status=status)]).visits
    assert work.outcome == outcome


@pytest.mark.parametrize(
    "operation",
    ["/grpc.health.v1.Health/Check", "opentelemetry.proto.collector.trace.v1.TraceService/Export"],
)
def test_health_checks_and_the_tracing_tools_messages_are_neither_work_nor_calls(operation: str) -> None:
    assert translate([*PAGE, span("productcatalogservice", operation, "x", at=1)]) == translate(PAGE)


def test_a_record_named_after_another_service_is_a_call_to_it() -> None:
    first, second = translate(PAGE).calls
    assert (first.sender, first.receiver) == ("frontendservice", "productcatalogservice")
    assert (first.made, first.seconds) == pytest.approx((1.010, 0.020))
    assert (second.sender, second.receiver) == ("frontendservice", "cartservice")


def test_a_call_outside_any_recorded_work_is_still_a_call() -> None:
    recording = translate([span("checkoutservice", "hipstershop.CurrencyService/Convert", "alone")])
    assert recording.visits == []
    assert [(c.sender, c.receiver) for c in recording.calls] == [("checkoutservice", "currencyservice")]


@needs_the_recording
def test_every_record_of_work_arrives_once(incident: Recording) -> None:
    arrived = {place: sum(row.arrived for row in rows) for place, rows in incident.places(10).items()}
    assert arrived == {
        "frontendservice": 17_204,
        "productcatalogservice": 91_733,
        "currencyservice": 51_411,
        "recommendationservice": 12_011,
        "checkoutservice": 590,
        "paymentservice": 590,
        "emailservice": 590,
    }


@needs_the_recording
def test_callers_and_receivers_count_the_same_work(incident: Recording) -> None:
    made: Counter[str] = Counter()
    for (_, receiver), rows in incident.links(10).items():
        made[receiver] += sum(row.passed for row in rows)
    arrived = {place: sum(row.arrived for row in rows) for place, rows in incident.places(10).items()}

    assert {place: made[place] - n for place, n in arrived.items() if made[place] != n} == {
        "frontendservice": -17_204,  # nobody in the recording calls it
        "currencyservice": 2,
    }
    assert set(made) - set(arrived) == {"cartservice", "adservice", "shippingservice"}


@needs_the_recording
def test_time_on_calls_agrees_with_the_links_where_it_is_known(incident: Recording) -> None:
    links = incident.links(10)
    for place, rows in incident.places(10).items():
        calling = [link for (sender, _), link in links.items() if sender == place]
        on_calls = [row.time_calls for row in rows if row.finished]
        known = [seconds for seconds in on_calls if seconds is not None]
        if place == "checkoutservice":
            assert known == []
        else:
            assert len(known) == len(on_calls)
            assert sum(known) == pytest.approx(sum(row.time for link in calling for row in link), rel=0.001)


@needs_the_recording
def test_the_saved_tables_show_that_only_the_catalogues_callers_lose_time(tmp_path, capsys) -> None:
    main(INCIDENT, tmp_path / "new" / "folder")

    lost = lost_per_call(*load(tmp_path / "new" / "folder"))
    middle = 72  # the fault comes after 12 of the 24 minutes
    known = {place: rows for place, rows in lost.items() if any(x is not None for x in rows)}
    before, after = (
        {place: median(x for x in rows[half] if x is not None) for place, rows in known.items()}
        for half in (slice(middle), slice(middle, None))
    )
    assert before["productcatalogservice"] < 0.005
    assert after["productcatalogservice"] == pytest.approx(0.200, abs=0.005)
    assert [place for place in known if after[place] > before[place] + 0.001] == ["productcatalogservice"]
    assert set(lost) - set(known) == {"cartservice", "adservice", "shippingservice"}
    printed = capsys.readouterr().out.splitlines()
    assert printed[:3] == [
        "outside the 144 slices: 0 pieces of work and 1 calls",
        "currencyservice: its callers made 51413 calls and 51411 arrived",
        "time lost per call, before and after the fault (the middle slice of each):",
    ]
    assert "  productcatalogservice      2.6 ms ->  203.1 ms" in printed
    assert "  cartservice             unknown -> unknown" in printed
