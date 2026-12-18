from evals.harness import compare_arms, compare_runs, write_answer


def _record(prompt_id, ok, steps, summary):
    return {
        "id": prompt_id,
        "repeat": 1,
        "ok": ok,
        "steps": steps,
        "seconds": 0.01,
        "summary": summary,
    }


def test_compare_marks_a_regression_and_an_improvement():
    previous = {
        "records": [
            _record("kept", True, 1, {"found": True, "frustration_class": "2"}),
            _record("broke", True, 1, {"found": True}),
            _record("fixed", False, 1, {"found": False}),
        ]
    }
    current = {
        "records": [
            _record("kept", True, 1, {"found": True, "frustration_class": "2"}),
            _record("broke", False, 2, {"found": False}),
            _record("fixed", True, 1, {"found": True}),
        ]
    }
    report = compare_runs(previous, current)
    assert report["regressed"] == ["broke"]
    assert report["improved"] == ["fixed"]
    assert report["same"] == 1


def test_compare_reports_a_changed_answer_that_still_passes():
    previous = {"records": [_record("class", True, 1, {"frustration_class": "1"})]}
    current = {"records": [_record("class", True, 1, {"frustration_class": "2"})]}
    report = compare_runs(previous, current)
    assert report["changed"][0]["id"] == "class"
    assert report["regressed"] == []


def test_blank_answer_states_that_the_probability_is_absent():
    proposal = {"action": "tools", "calls": [{"tool": "lookup_residue"}]}
    results = [
        {
            "tool": "lookup_residue",
            "result": {
                "found": True,
                "dataset": "casbench",
                "pdb_id": "1a9x",
                "chain_id": "A",
                "residue": 1038,
                "icode": "",
                "site_label": "rest",
                "frustrampnn": "1.3261752128601074",
                "frustraiseq": "",
                "pred_binding_score": "",
                "frustration_class": "",
            },
        }
    ]
    answer = write_answer("Look up the residue.", proposal, results)
    assert answer["grounded"] is True
    assert "absent" in answer["text"].lower()
    assert answer["detail"] >= 3
    assert answer["tokens"] > 0


def test_arms_mark_a_later_run_that_starts_failing():
    control = {"arm": "baseline", "records": [_record("kept", True, 1, {"found": True})]}
    changed = {"arm": "current", "records": [_record("kept", False, 1, {"found": False})]}
    report = compare_arms([control, changed])
    assert report["regressed"] == ["kept"]
    assert report["arms"] == ["baseline", "current"]
