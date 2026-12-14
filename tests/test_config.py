import pytest

from app.config import load_settings


@pytest.mark.parametrize("value, expected", [
    (None, None), ("", None), ("4", 4), ("0", None), ("-2", None), ("four", None),
])
def test_ollama_num_thread_is_a_positive_number_or_none(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("OLLAMA_NUM_THREAD", raising=False)
    else:
        monkeypatch.setenv("OLLAMA_NUM_THREAD", value)
    assert load_settings().ollama_num_thread == expected
