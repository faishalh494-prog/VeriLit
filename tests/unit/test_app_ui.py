from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[2] / "app.py"


def test_app_starts_in_demo_mode_without_credentials(monkeypatch):
    monkeypatch.delenv("WATSONX_API_KEY", raising=False)
    monkeypatch.delenv("WATSONX_PROJECT_ID", raising=False)
    monkeypatch.delenv("OPENALEX_API_KEY", raising=False)
    app = AppTest.from_file(APP_PATH, default_timeout=10)
    app.run()
    assert not app.exception
    assert app.sidebar.radio


def test_demo_run_populates_sections(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")

    app = AppTest.from_file(APP_PATH, default_timeout=20)
    app.run()

    question = app.text_area(key="research_question")
    question.set_value("Does the demo treatment improve outcomes?")
    app.run()

    start_buttons = [
        button for button in app.button
        if button.label.strip().lower() == "run fixture research"
    ]

    assert start_buttons, [
        button.label for button in app.button
    ]

    start_buttons[0].click()
    app.run()

    assert not app.exception
    assert app.session_state["active_mode"] == "DEMO_MODE"
    assert app.session_state["active_result"] is not None