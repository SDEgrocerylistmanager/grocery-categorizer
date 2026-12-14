import json

import httpx
import pytest

from app.departments import DEPARTMENTS
from app.llm_client import COOLDOWN, LlmUnavailable, OllamaClient


def client_with(handler, clock=lambda: 0, num_thread=None):
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return OllamaClient("test-model", http, "http://ollama/", clock=clock, num_thread=num_thread)


def answer(content):
    return httpx.Response(200, json={"message": {"role": "assistant", "content": content}})


def test_asks_the_model_for_one_of_the_departments():
    seen = []

    def handler(request):
        seen.append(request)
        return answer('{"department": "Produce"}')

    assert client_with(handler).department_for("aubergine") == "Produce"
    body = json.loads(seen[0].content)
    assert str(seen[0].url) == "http://ollama/api/chat"
    assert body["model"] == "test-model"
    assert body["messages"][-1] == {"role": "user", "content": "aubergine"}
    assert body["format"]["properties"]["department"]["enum"] == DEPARTMENTS
    assert body["options"]["temperature"] == 0
    assert "num_thread" not in body["options"]  # Ollama picks the threads


def test_sends_the_number_of_threads_when_set():
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return answer('{"department": "Produce"}')

    client_with(handler, num_thread=4).department_for("aubergine")
    assert seen[0]["options"]["num_thread"] == 4


@pytest.mark.parametrize("response", [
    httpx.Response(404, json={"error": "model not found"}),
    httpx.Response(200, text="not json"),
    httpx.Response(200, json={"unexpected": True}),
    answer("not json"),
    answer('{"department": "Garden"}'),
    answer('["Produce"]'),
])
def test_bad_answers_mean_unavailable(response):
    with pytest.raises(LlmUnavailable):
        client_with(lambda r: response).department_for("aubergine")


def test_after_a_failure_the_model_is_skipped_for_a_while():
    now = [0]
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            raise httpx.ConnectError("down", request=request)
        return answer('{"department": "Produce"}')

    llm = client_with(handler, clock=lambda: now[0])
    for _ in range(3):
        with pytest.raises(LlmUnavailable):
            llm.department_for("aubergine")
    assert len(calls) == 1
    now[0] = COOLDOWN
    assert llm.department_for("aubergine") == "Produce"


def test_warm_up_loads_the_model_with_the_same_options():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"done": True, "done_reason": "load"})

    client = client_with(handler, num_thread=4)
    assert client.warm_up() is True
    body = json.loads(seen[0].content)
    assert str(seen[0].url) == "http://ollama/api/generate"
    assert body["model"] == "test-model"
    assert "prompt" not in body  # no prompt: only load
    assert body["options"] == client.options == {"temperature": 0, "seed": 1, "num_thread": 4}


@pytest.mark.parametrize("handler", [
    lambda r: httpx.Response(404, json={"error": "model not found"}),
    lambda r: (_ for _ in ()).throw(httpx.ConnectError("refused")),
])
def test_warm_up_failure_is_false(handler):
    assert client_with(handler).warm_up() is False


def test_warm_up_retries_until_the_model_is_there():
    answers = iter([404, 404, 200])
    slept = []
    client = client_with(lambda r: httpx.Response(next(answers), json={}))
    assert client.warm_up_until_loaded(attempts=5, wait=10, sleep=slept.append) is True
    assert slept == [10, 10]


def test_warm_up_gives_up_after_the_attempts():
    slept = []
    client = client_with(lambda r: httpx.Response(404, json={}))
    assert client.warm_up_until_loaded(attempts=3, wait=7, sleep=slept.append) is False
    assert slept == [7, 7]  # no wait after the last attempt
