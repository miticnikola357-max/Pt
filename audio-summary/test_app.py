import io
import json
import os

import anthropic
import httpx2
import pytest

import app as web
from summarizer import Summary, SummaryError, summarize

SUMMARY = {"title": "T", "conclusion": "C", "key_points": ["K"], "action_items": []}


def claude(text, stop_reason="end_turn", status=200):
    """A real SDK client whose network is replaced by a canned reply."""
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        if status != 200:
            error = {"type": "error", "error": {"type": "x", "message": "bad"}}
            return httpx2.Response(status, json=error)
        usage = {"input_tokens": 1, "output_tokens": 1}
        message = {"id": "m", "type": "message", "role": "assistant", "model": "x", "content": [],
                   "stop_reason": None, "stop_sequence": None, "usage": usage}
        events = [{"type": "message_start", "message": message}]
        if text:
            events += [
                {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
                {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}},
                {"type": "content_block_stop", "index": 0},
            ]
        events += [
            {"type": "message_delta", "delta": {"stop_reason": stop_reason, "stop_sequence": None}, "usage": usage},
            {"type": "message_stop"},
        ]
        body = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)
        return httpx2.Response(200, text=body, headers={"content-type": "text/event-stream"})

    http = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler))
    return anthropic.Anthropic(api_key="k", max_retries=0, http_client=http), sent


def test_summarize():
    client, sent = claude(json.dumps(SUMMARY))
    assert summarize("hello there", client) == Summary(**SUMMARY)
    assert "hello there" in sent[0]["messages"][0]["content"]
    assert sent[0]["output_config"]["format"]["type"] == "json_schema"
    assert sent[0]["output_config"]["effort"] == "medium"


@pytest.mark.parametrize(
    "text, stop_reason, status, expected",
    [
        ('{"title": "T', "max_tokens", 200, "incomplete"),
        ("", "schema_enforcement_failed", 200, "incomplete"),
        ("", "refusal", 200, "declined"),
        ("", "", 401, "API key"),
        ("", "", 429, "rate limit"),
        ("", "", 500, "returned an error"),
    ],
)
def test_summarize_failures(text, stop_reason, status, expected):
    client, _ = claude(text, stop_reason, status)
    with pytest.raises(SummaryError, match=expected):
        summarize("hello", client)


@pytest.mark.parametrize("broken_profile", [False, True])
def test_missing_key(monkeypatch, tmp_path, broken_profile):
    for name in list(os.environ):
        if name.startswith("ANTHROPIC_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("HOME", str(tmp_path))
    if broken_profile:
        monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path))
    with pytest.raises(SummaryError, match="Not signed in"):
        summarize("hello")


def upload(client):
    response = client.post("/transcribe", data={"audio": (io.BytesIO(b"sound"), "a.mp3")})
    lines = [json.loads(line) for line in response.text.splitlines()]
    response.close()
    return lines


def test_transcribe_streams_and_deletes_the_upload(monkeypatch):
    seen = []

    def fake(path):
        seen.append(path)
        assert open(path, "rb").read() == b"sound"
        yield 0.0, 1.0, "hello"

    monkeypatch.setattr(web, "transcribe", fake)
    assert upload(web.app.test_client()) == [
        {"start": 0.0, "progress": 1.0, "text": "hello"}, {"done": True}]
    assert not os.path.exists(seen[0])


def test_transcribe_reports_errors(monkeypatch):
    def broken(path):
        raise ValueError("bad file")

    monkeypatch.setattr(web, "transcribe", broken)
    assert "Could not transcribe" in upload(web.app.test_client())[0]["error"]


def test_bad_requests():
    client = web.app.test_client()
    assert client.post("/transcribe").status_code == 400
    assert client.post("/summarize", json={"text": " "}).status_code == 400
    assert client.get("/", headers={"Host": "evil.example"}).status_code == 400
