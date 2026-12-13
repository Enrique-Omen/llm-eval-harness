import httpx

from evalh import providers


def test_openai_request_and_parse(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    seen = {}

    def fake_post(url, headers, json, timeout):
        seen.update(url=url, headers=headers, body=json)
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "choices": [{"message": {"content": '{"category": "billing"}'}}],
            "usage": {"prompt_tokens": 12, "completion_tokens": 5},
        })

    monkeypatch.setattr(providers.httpx, "post", fake_post)
    r = providers.REAL["openai"]("some-model").complete("sys", "user text")

    assert seen["url"] == "https://api.openai.com/v1/chat/completions"
    assert seen["headers"]["authorization"] == "Bearer test-key"
    assert "temperature" not in seen["body"]
    assert seen["body"]["messages"] == [{"role": "system", "content": "sys"}, {"role": "user", "content": "user text"}]
    assert (r.text, r.input_tokens, r.output_tokens) == ('{"category": "billing"}', 12, 5)
