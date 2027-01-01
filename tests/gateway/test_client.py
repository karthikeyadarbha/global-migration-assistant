"""The gateway, against a small local server standing in for llama.cpp."""

import io
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.gateway.__main__ import main
from app.gateway.client import HttpModel, ModelUnavailable, ask_json, from_env
from app.gateway.standin import StandInModel


@pytest.fixture
def server():
    """Set server.reply to (status, body); server.got holds the request."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers["Content-Length"])
            self.server.got = (self.path, json.loads(self.rfile.read(length)))
            self.server.headers = self.headers
            status, body = self.server.reply
            self.send_response(status)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.url = f"http://127.0.0.1:{server.server_port}"
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    yield server
    server.shutdown()
    thread.join()
    server.server_close()


def completion(text, finish="stop"):
    return 200, json.dumps({"choices": [
        {"message": {"content": text}, "finish_reason": finish}]})


def test_sends_the_messages_and_returns_the_reply(server):
    server.reply = completion("  Hello  ")
    assert HttpModel(server.url + "/", "m").chat("rules", "hi") == "Hello"
    path, body = server.got
    assert path == "/v1/chat/completions"
    assert [m["content"] for m in body["messages"]] == ["rules", "hi"]
    assert (body["model"], body["temperature"]) == ("m", 0)
    assert "response_format" not in body


def test_asks_for_a_json_shape(server):
    schema = {"type": "object"}
    server.reply = completion('{"type": "decline"}')
    reply = ask_json(HttpModel(server.url, "m"), "s", "u", schema)
    assert reply == {"type": "decline"}
    assert server.got[1]["response_format"]["json_schema"]["schema"] == schema


@pytest.mark.parametrize("reply", [
    (500, "broken"), (200, "not json"), (200, "{}"),
    completion(""), completion(None), completion("half", "length"),
])
def test_bad_replies_mean_no_model(server, reply):
    server.reply = reply
    with pytest.raises(ModelUnavailable):
        HttpModel(server.url, "m").chat("s", "u")


@pytest.mark.parametrize("text", ["not json", "[1]"])
def test_a_reply_in_the_wrong_shape_is_refused(text):
    with pytest.raises(ModelUnavailable):
        ask_json(StandInModel(text), "s", "u", {})


def test_nothing_listening_means_no_model():
    with pytest.raises(ModelUnavailable):
        HttpModel("http://127.0.0.1:1", "m", timeout=2).chat("s", "u")


def test_no_setting_means_no_model(monkeypatch, capsys):
    monkeypatch.delenv("MODEL_URL", raising=False)
    assert from_env() is None
    assert main(["hi"]) == 1
    assert "MODEL_URL" in capsys.readouterr().err


def test_a_key_is_never_sent_unencrypted_or_shown(server):
    server.reply = completion("Hello")
    model = HttpModel(server.url, "m", key="sk-secret")
    model.chat("s", "u")
    assert server.headers["Authorization"] is None
    assert "sk-secret" not in repr(model) and model.outside


def test_openrouter_is_told_to_keep_nothing_and_not_to_reason(monkeypatch):
    sent = []

    def answer(request, timeout):
        sent.append(request)
        return io.BytesIO(completion("Hello")[1].encode())

    monkeypatch.setattr("urllib.request.urlopen", answer)
    monkeypatch.setenv("MODEL_URL", "https://openrouter.ai/api")
    monkeypatch.setenv("MODEL_NAME", "ibm-granite/granite-4.2-8b")
    monkeypatch.setenv("MODEL_API_KEY", "sk-secret")
    model = from_env()
    assert model.chat("s", "u") == "Hello" and model.outside
    body = json.loads(sent[0].data)
    assert sent[0].full_url == "https://openrouter.ai/api/v1/chat/completions"
    assert sent[0].get_header("Authorization") == "Bearer sk-secret"
    assert body["provider"] == {
        "zdr": True, "data_collection": "deny", "require_parameters": True}
    assert body["reasoning"] == {"effort": "none"}
    assert "chat_template_kwargs" not in body


def test_a_model_on_this_machine_is_not_outside():
    assert not HttpModel("http://127.0.0.1:8080", "m").outside
