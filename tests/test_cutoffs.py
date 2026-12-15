from frustration_agent.tools import frustration_class, score_sequence


def test_class_boundaries():
    assert frustration_class(-1.01) == 0
    assert frustration_class(-1) == 0
    assert frustration_class(-0.99) == 1
    assert frustration_class(0.549) == 1
    assert frustration_class(0.55) == 2
    assert frustration_class(1.2) == 2


def test_long_sequence_is_refused_before_the_model_loads():
    result = score_sequence("A" * 513)
    assert result["ok"] is False
    assert result["length"] == 513


def test_non_amino_acid_is_refused():
    result = score_sequence("A1C")
    assert result["ok"] is False
    assert "1" in result["error"]


def test_empty_sequence_is_refused():
    assert score_sequence("   ")["ok"] is False
