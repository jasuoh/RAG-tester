from rag_tester.core.models import CheckResult, Section, Status


def test_result_survives_json() -> None:
    result = CheckResult(
        id="planted.exact",
        section=Section.PLANTED,
        title="Planted facts",
        status=Status.FAIL,
        details={"facts": [{"name": "Zorvex cache", "rank": None}]},
    )
    assert CheckResult.model_validate_json(result.model_dump_json()) == result


def test_sections_are_in_run_order() -> None:
    assert [s.value for s in Section] == [
        "setup",
        "index",
        "public",
        "planted",
        "edge",
        "answers",
        "fuzz",
        "open_data",
        "bonus",
    ]
