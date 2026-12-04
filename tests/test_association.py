"""FR-04/8.3: uncovered head + suitable person + motorcycle, else Unknown."""

import numpy as np
import pytest
from backend.detection import associate_heads, head_quality


def head(label="Without Helmet", score=0.92, box=None):
    return {"label": label, "confidence": score, "box": box or [55, 25, 80, 55]}


def person(box=None, score=0.9):
    return {"box": box or [40, 20, 110, 260], "confidence": score}


def motorcycle(box=None, score=0.9):
    return {"box": box or [20, 130, 140, 285], "confidence": score}


def run(heads, people=None, bikes=None):
    return associate_heads(
        heads,
        people if people is not None else [person()],
        bikes if bikes is not None else [motorcycle()],
        (300, 400, 3),
    )


def test_clear_uncovered_rider_and_helmet_rider():
    assert run([head()])[0]["association"]["status"] == "associated"
    assert run([head("With Helmet")])[0]["association"]["status"] == "associated"


@pytest.mark.parametrize(
    "heads,people,bikes",
    [
        ([head()], [], [motorcycle()]),
        ([head()], [person()], []),
        (
            [head(box=[255, 25, 280, 55])],
            [person(box=[245, 20, 310, 260])],
            [motorcycle()],
        ),
        ([head(score=0.4)], [person()], [motorcycle()]),
        ([head(box=[55, 25, 60, 30])], [person()], [motorcycle()]),
        ([head()], [person(score=0.2)], [motorcycle()]),
        ([head()], [person()], [motorcycle(score=0.2)]),
        ([head()], [person(), person()], [motorcycle()]),
        ([head()], [person()], [motorcycle(), motorcycle()]),
    ],
)
def test_missing_uncertain_pedestrian_or_ambiguous_context_is_unknown(
    heads, people, bikes
):
    assert run(heads, people, bikes)[0]["association"]["status"] == "Unknown"


def test_missing_helmet_box_does_not_infer_no_helmet():
    assert run([]) == []


def test_carried_helmet_does_not_cover_an_uncovered_rider():
    items = run([head(), head("With Helmet", box=[65, 165, 95, 195])])
    assert (
        items[0]["label"] == "Without Helmet"
        and items[0]["association"]["status"] == "associated"
    )
    assert items[1]["association"]["status"] == "Unknown"


def test_neighbor_helmet_does_not_change_other_riders_status():
    people = [person(), person(box=[145, 20, 195, 240])]
    bike = [motorcycle(box=[20, 130, 220, 285])]
    items = run([head(), head("With Helmet", box=[155, 25, 180, 55])], people, bike)
    assert [h["label"] for h in items] == ["Without Helmet", "With Helmet"]
    assert all(h["association"]["status"] == "associated" for h in items)
    assert (
        items[0]["association"]["person_index"]
        != items[1]["association"]["person_index"]
    )


def test_visible_driver_and_passenger_can_be_separate():
    people = [person(), person(box=[145, 20, 195, 240])]
    items = run(
        [head(), head(box=[155, 25, 180, 55])],
        people,
        [motorcycle(box=[20, 130, 220, 285])],
    )
    assert all(h["association"]["status"] == "associated" for h in items)
    assert (
        items[0]["association"]["motorcycle_index"]
        == items[1]["association"]["motorcycle_index"]
    )


def test_conflicting_classes_on_same_head_are_unknown():
    assert all(
        h["association"]["status"] == "Unknown"
        for h in run([head(), head("With Helmet", score=0.85)])
    )


def test_blurred_low_detail_crop_is_uncertain():
    frame = np.full((300, 400, 3), 100, dtype=np.uint8)
    value = head()
    value["quality_reason"] = head_quality(frame, value["box"])
    result = run([value])[0]
    assert (
        result["association"]["status"] == "Unknown"
        and "detail" in result["association"]["reason"]
    )
