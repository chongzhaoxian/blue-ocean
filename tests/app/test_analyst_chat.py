from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.analyst_chat import external_answer, review_answer, web_source_html


def test_public_search_sends_only_the_public_question_and_renders_verified_urls():
    client = Mock()
    citation = SimpleNamespace(type="url_citation", start_index=0, end_index=9,
                               title="Source <one>", url="https://example.com/source")
    response = SimpleNamespace(service_tier="priority", output=[SimpleNamespace(
        type="message", content=[SimpleNamespace(type="output_text", text="Evidence.", annotations=[citation])],
    )])
    client.responses.create.return_value = response
    result = external_answer(client, "Look up public information", [])
    request = client.responses.create.call_args.kwargs
    assert request["model"] == "gpt-6.2-sol"
    assert request["service_tier"] == "priority"
    assert request["tools"][0]["type"] == "web_search"
    assert "Look up public information" in request["input"]
    assert "Store 01" not in request["input"]
    assert "https://example.com/source" in web_source_html(*result)
    text = "Evidence. ([example.com](https://example.com/source))"
    rendered = web_source_html(text, [{"url": "https://example.com/source", "title": "Source", "end": len(text)}])
    assert "[example.com]" not in rendered
    assert rendered.count("https://example.com/source") == 1
    assert "javascript:" not in web_source_html(
        "Untrusted", [{"url": "javascript:alert(1)", "title": "unsafe", "end": 9}],
    )


def test_review_chat_does_not_attach_web_tools_or_invent_figures():
    client = Mock()
    client.responses.parse.return_value = SimpleNamespace(output_parsed=SimpleNamespace(
        answer="The reviewer found insufficient evidence.", source_ids=["F1"],
    ))
    facts = {"F1": {"text": "The saved reviewer result was inconclusive.", "call_ids": ["review"]}}
    result = review_answer(client, "Why?", facts, [])
    assert result[1] == list(facts.values())
    request = client.responses.parse.call_args.kwargs
    assert request["model"] == "gpt-6.2-sol"
    assert request["service_tier"] == "priority"
    assert "tools" not in request
    client.responses.parse.return_value.output_parsed.answer = "The store fell 99%."
    with pytest.raises(ValueError):
        review_answer(client, "Why?", facts, [])


def test_one_box_routes_public_questions_and_preserves_store_evidence():
    from app.analyst_chat import question_source

    assert question_source("What are the upcoming Klang Valley events?", []) == "web"
    assert question_source("Any competitor news?", []) == "web"
    assert question_source("Why did the review reject competition for Store 01?", []) == "review"
    history = [{"role": "assistant", "source": "web", "text": "A concert is scheduled."}]
    assert question_source("What about next week?", history) == "web"
    assert question_source("Could that explain our sales gap?", history) == "review"
    assert question_source("Search the web for Store 08's sales decline", history) == "review"
    assert question_source("Look up S08's sales in public sources", []) == "review"
