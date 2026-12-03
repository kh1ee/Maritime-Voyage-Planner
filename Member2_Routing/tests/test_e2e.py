"""T28 - End-to-end tests (Member 3): user interface -> API -> routing engine.

Each test drives Member 4's real Streamlit app (app.py at the repository root) the way a
user would: choosing ports, clicking buttons and reading the results on screen. The app
calls a real API server, started here from voyage_planner/api.py, which calls the engine.
Nothing is mocked.

The app reads the API address from VOYAGE_API_URL; these tests point it at the local server.
The hosted API (Render) and the public app (Streamlit Cloud) are checked by hand: see
results/t28_e2e_results.md.

Run:  python -m pytest tests/test_e2e.py -v
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")
AppTest = st_testing.AppTest

PACKAGE = Path(__file__).resolve().parents[1]          # Member2_Routing/
# Member 4's app at the repository root; set E2E_APP to test another copy (for example Member2_Routing/app.py).
APP = Path(os.environ.get("E2E_APP", PACKAGE.parent / "app.py")).resolve()

pytestmark = pytest.mark.skipif(not APP.exists(), reason=f"app.py not found at {APP}")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def api_url():
    """Start the real API in its own process, as it runs when deployed."""
    port = _free_port()
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "voyage_planner.api:app", "--port", str(port)],
                            cwd=PACKAGE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(80):
        try:
            urllib.request.urlopen(f"{url}/health", timeout=1)
            break
        except OSError:
            time.sleep(0.25)
    else:
        proc.kill()
        pytest.fail("API server did not start")
    yield url
    proc.terminate()
    proc.wait(timeout=10)


@pytest.fixture
def app(api_url, monkeypatch):
    monkeypatch.setenv("VOYAGE_API_URL", api_url)
    at = AppTest.from_file(str(APP), default_timeout=120)
    at.run()
    assert not at.exception, at.exception
    return at


def metrics(at) -> dict:
    return {m.label: m.value for m in at.metric}


def no_errors(at):
    assert not at.exception, at.exception
    assert not at.error, [e.value for e in at.error]


def notes(at) -> str:
    return " ".join(str(m.value) for e in at.expander if e.label == "Route notes" for m in e.markdown)


def nm(value: str) -> float:
    return float(value.replace("NM", "").replace(",", "").strip())


# ---------------------------------------------------------------- app starts
def test_app_starts_with_all_tabs(app):
    assert [t.label for t in app.tabs] == ["Port-to-Port", "Multi-Leg", "Position-to-Port", "Route Alternatives",
                                           "Favourite Searches"]
    assert len(app.selectbox(key="origin").options) == 29          # every active port is offered


# ---------------------------------------------------------------- journey 1: port to port
def test_port_to_port_matches_benchmark(app):
    app.selectbox(key="origin").select("Singapore (Singapore)")
    app.selectbox(key="destination").select("Rotterdam (Netherlands)")
    app.button(key="calculate_port").click().run()
    no_errors(app)
    m = metrics(app)
    assert nm(m["Maritime Distance"]) == pytest.approx(8368.2, abs=0.1)       # BM_003
    assert float(m["Sailing Duration"].split()[0]) == pytest.approx(8368.2 / 15 / 24, abs=0.01)


def test_port_to_port_with_exclusions(app):
    app.multiselect[0].select("Suez Canal").select("Panama Canal")
    app.selectbox(key="origin").select("Singapore (Singapore)")
    app.selectbox(key="destination").select("Rotterdam (Netherlands)")
    app.button(key="calculate_port").click().run()
    no_errors(app)
    assert nm(metrics(app)["Maritime Distance"]) == pytest.approx(11856.3, abs=0.1)


def test_data_warning_reaches_the_user(app):
    """Member 1's Tocopilla finding must be visible in the app, not only in the API."""
    app.selectbox(key="origin").select("Houston (United States)")
    app.selectbox(key="destination").select("Tocopilla (Chile)")
    app.button(key="calculate_port").click().run()
    no_errors(app)
    assert "114.2" in notes(app)


def test_same_origin_and_destination_is_refused(app):
    app.selectbox(key="origin").select("Singapore (Singapore)")
    app.selectbox(key="destination").select("Singapore (Singapore)")
    app.button(key="calculate_port").click().run()
    assert not app.exception
    assert any("must be different" in e.value for e in app.error)


# ---------------------------------------------------------------- journey 2: multi-leg
def test_multi_leg_matches_benchmark(app):
    for port in ["Singapore (Singapore)", "Hong Kong (Hong Kong)", "Colombo (Sri Lanka)",
                 "Durban (South Africa)"]:
        app.selectbox(key="multi_stop").select(port)
        app.button(key="add_stop").click().run()
    app.button(key="calculate_multi").click().run()
    no_errors(app)
    total = [v for k, v in metrics(app).items() if "Distance" in k]
    assert any(nm(v) == pytest.approx(8271.0, abs=0.1) for v in total), metrics(app)     # BM_010


def test_multi_leg_needs_two_ports(app):
    app.selectbox(key="multi_stop").select("Singapore (Singapore)")
    app.button(key="add_stop").click().run()
    app.button(key="calculate_multi").click().run()
    assert not app.exception
    assert any("at least two ports" in e.value for e in app.error)


# ---------------------------------------------------------------- journey 3: vessel position
def test_position_to_port(app):
    app.number_input(key="position_latitude").set_value(35.0)
    app.number_input(key="position_longitude").set_value(-40.0)
    app.selectbox(key="position_destination").select("Rotterdam (Netherlands)")
    app.button(key="calculate_position").click().run()
    no_errors(app)
    assert any(nm(v) == pytest.approx(2174.9, abs=0.1) for k, v in metrics(app).items() if "Distance" in k)


# ---------------------------------------------------------------- journey 4: alternatives (required passages)
def test_route_alternatives_panama_vs_cape_horn(app):
    app.selectbox(key="alternative_origin").select("Houston (United States)")
    app.selectbox(key="alternative_destination").select("Tocopilla (Chile)")
    app.selectbox(key="passage_Option A").select("Panama Canal")
    app.selectbox(key="passage_Option B").select("Cape Horn")
    app.multiselect(key="exclusions_Option B").select("Panama Canal")
    app.button(key="FormSubmitter:route_alternatives-Compare Alternatives").click().run()
    no_errors(app)
    table = app.dataframe[0].value
    dist = dict(zip(table["Option"], table["Distance (NM)"]))
    assert dist["Option A"] == pytest.approx(3594.3, abs=0.1)      # BM_005
    assert dist["Option B"] == pytest.approx(9972.6, abs=0.1)      # BM_006
    assert nm(metrics(app)["Distance difference"]) == pytest.approx(9972.6 - 3594.3, abs=0.1)


# ---------------------------------------------------------------- history and favourites (added 3 Dec)
def test_search_is_remembered_and_can_be_favourited(app):
    app.selectbox(key="origin").select("Singapore (Singapore)")
    app.selectbox(key="destination").select("Rotterdam (Netherlands)")
    app.button(key="calculate_port").click().run()
    no_errors(app)
    history = app.session_state["recent_route_searches"]
    assert history and "Singapore" in history[0]["label"] and "Rotterdam" in history[0]["label"]
    app.button(key="favourite_port").click().run()
    no_errors(app)
    favourites = app.session_state["favourite_route_searches"]
    assert len(favourites) == 1 and favourites[0]["inputs"]["origin"] == "Singapore (Singapore)"
    app.button(key="favourite_port").click().run()                      # click again: removed
    assert app.session_state["favourite_route_searches"] == []


# ---------------------------------------------------------------- the API is down
def test_api_unreachable_gives_a_clear_message(monkeypatch):
    monkeypatch.setenv("VOYAGE_API_URL", f"http://127.0.0.1:{_free_port()}")     # nothing listening
    at = AppTest.from_file(str(APP), default_timeout=120)
    at.run()
    at.selectbox(key="origin").select("Singapore (Singapore)")
    at.selectbox(key="destination").select("Hong Kong (Hong Kong)")
    at.button(key="calculate_port").click().run()
    assert not at.exception
    assert any("Could not reach the routing API" in e.value for e in at.error)
