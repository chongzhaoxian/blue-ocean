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


def test_chat_keeps_new_answers_above_the_composer(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from app import analyst_chat

    monkeypatch.setattr(analyst_chat, "make_client", object)
    monkeypatch.setattr(analyst_chat, "external_answer", lambda *_: ("A live music event is scheduled.", []))
    app = AppTest.from_string(
        "from app.analyst_chat import present_analyst_chat\n"
        "present_analyst_chat(None, {}, None)"
    ).run()

    app.chat_input[0].set_value("What local events are coming up?").run()

    assert not app.exception
    assert [element.name for element in app.chat_message] == ["user", "assistant"]
    assert [node.type for node in app.main if node.type in {"chat_message", "chat_input"}] == [
        "chat_message", "chat_message", "chat_input",
    ]


def test_internal_chat_shows_the_answer_without_a_logged_evidence_dropdown(monkeypatch):
    from streamlit.testing.v1 import AppTest
    from app import analyst_chat

    evidence = {"text": "The saved reviewer result was inconclusive.", "call_ids": ["review"]}
    monkeypatch.setattr(analyst_chat, "make_client", object)
    monkeypatch.setattr(analyst_chat, "review_answer", lambda *_: ("The result was inconclusive.", [evidence]))
    app = AppTest.from_string(
        "from app.analyst_chat import present_analyst_chat\n"
        "present_analyst_chat(None, {}, "
        "{'text': 'Saved weekly performance', 'call_ids': ['sales']})"
    ).run()

    app.chat_input[0].set_value("How was performance?").run()

    assert not app.exception
    assert [message.name for message in app.chat_message] == ["user", "assistant"]
    assert any("The result was inconclusive." in html.proto.body for html in app.chat_message[1].get("html"))
    assert not app.expander
