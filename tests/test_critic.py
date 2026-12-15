from frustration_agent.loop import calls_from_question, critic
from frustration_agent.tools import resolve_structure


def _lookup(found=True, **fields):
    result = {"found": found, "pdb_id": "11ba", "chain_id": "A", "residue": 14, "icode": ""}
    result.update(fields)
    return [{"tool": "lookup_residue", "result": result}]


def test_accepts_a_matching_citation():
    results = _lookup(
        site_label="allosteric",
        frustraiseq="0.5615301132202148",
        pred_binding_score="0.662109",
    )
    answer = {
        "citations": [
            {
                "dataset": "casbench",
                "pdb_id": "11ba",
                "chain_id": "A",
                "residue": 14,
                "icode": "",
                "site_label": "allosteric",
                "tool": "frustraiseq",
                "frustration_value": "0.5615301132202148",
                "frustration_class": 2,
                "pred_binding_score": "0.662109",
            }
        ],
        "text": "Class 2. The binding probability is 0.662109.",
    }
    assert critic(answer, results)["decision"] == "accept"


def test_rejects_a_residue_that_was_not_returned():
    results = [{"tool": "lookup_residue", "result": {"found": False, "pdb_id": "9zzz"}}]
    answer = {
        "citations": [{"pdb_id": "9zzz", "chain_id": "A", "residue": 10, "tool": "frustraiseq", "frustration_value": "1"}],
        "text": "It is not in the table.",
    }
    assert critic(answer, results)["decision"] == "reject"


def test_accepts_an_honest_miss():
    results = [{"tool": "lookup_residue", "result": {"found": False, "pdb_id": "9zzz"}}]
    answer = {"citations": [], "text": "PDB 9zzz is not in the table."}
    assert critic(answer, results)["decision"] == "accept"


def test_blank_binding_score_cannot_be_called_zero():
    results = _lookup(frustrampnn="1.3261752128601074", pred_binding_score="", frustraiseq="")
    answer = {
        "citations": [
            {
                "pdb_id": "11ba",
                "chain_id": "A",
                "residue": 14,
                "tool": "frustrampnn",
                "frustration_value": "1.3261752128601074",
                "frustration_class": 2,
                "pred_binding_score": "",
            }
        ],
        "text": "The binding probability is zero.",
    }
    assert critic(answer, results)["decision"] == "reject"


def test_blank_binding_score_can_be_called_absent():
    results = _lookup(frustrampnn="1.3261752128601074", pred_binding_score="", frustraiseq="")
    answer = {
        "citations": [
            {
                "pdb_id": "11ba",
                "chain_id": "A",
                "residue": 14,
                "tool": "frustrampnn",
                "frustration_value": "1.3261752128601074",
                "frustration_class": 2,
                "pred_binding_score": "",
            }
        ],
        "text": "The binding probability is absent.",
    }
    assert critic(answer, results)["decision"] == "accept"


def test_parser_refuses_pdbbind_and_finds_a_lookup():
    refused = calls_from_question("Train a model on PDBBind.")
    assert refused["action"] == "refuse"
    parsed = calls_from_question("Look up CASBench PDB 1a9x chain A residue 1038.")
    call = parsed["calls"][0]
    assert call["tool"] == "lookup_residue"
    assert call["arguments"]["pdb_id"] == "1a9x"
    assert call["arguments"]["residue"] == 1038


def test_structure_path_outside_the_project_is_rejected():
    try:
        resolve_structure(path="/etc/passwd")
    except ValueError as exc:
        assert "outside" in str(exc)
    else:
        raise AssertionError("path was accepted")
