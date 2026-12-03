from base64 import b64encode
from copy import deepcopy
import json
import math
import os

import streamlit as st
import pandas as pd
import folium
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pathlib import Path
from streamlit.components.v1 import html


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Maritime Voyage Planner",
    page_icon="🚢",
    layout="wide"
)

# Scope the red treatment to primary action and download buttons.
st.markdown(
    """
    <style>
    .stButton button:is([data-testid="baseButton-primary"], [data-testid="stBaseButton-primary"]):enabled,
    .stDownloadButton button:is([data-testid="baseButton-primary"], [data-testid="stBaseButton-primary"]):enabled {
        background-color: #D32F2F;
        border-color: #D32F2F;
        color: #FFFFFF;
    }

    [data-testid="stHorizontalBlock"]:has(:is(.st-key_calculate_port, .st-key-calculate_port)):has(:is(.st-key_compare_port, .st-key-compare_port)),
    [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] .stDownloadButton) {
        justify-content: flex-start;
        gap: 0.75rem;
        flex-wrap: wrap;
    }

    [data-testid="stHorizontalBlock"]:has(:is(.st-key_calculate_port, .st-key-calculate_port)):has(:is(.st-key_compare_port, .st-key-compare_port)) > [data-testid="stColumn"],
    [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] .stDownloadButton) > [data-testid="stColumn"] {
        flex: 0 0 auto;
        width: auto;
        min-width: 0;
    }

    :is(.st-key_calculate_port, .st-key-calculate_port, .st-key_compare_port, .st-key-compare_port) button {
        min-height: 3rem;
        padding: 0.625rem 1.125rem;
    }

    :is(.st-key_calculate_port, .st-key-calculate_port, .st-key_compare_port, .st-key-compare_port) button p {
        font-size: 1rem;
        font-weight: 600;
    }

    :is(.st-key_favourite_port, .st-key-favourite_port) button {
        min-height: 3rem;
        min-width: 3rem;
    }

    :is(.st-key_favourite_port, .st-key-favourite_port) button:disabled {
        background-color: #D32F2F;
        border-color: #D32F2F;
        color: #FFFFFF;
        opacity: 0.65;
    }

    :is(.st-key_favourite_port, .st-key-favourite_port) button p {
        font-size: 1.4rem;
        line-height: 1;
    }

    .voyage-title {
        background:
            linear-gradient(90deg, #102a43b3, #102a431f 70%),
            var(--voyage-world-map) center 37% / max(100%, 42rem) auto no-repeat,
            linear-gradient(115deg, #102a43 0%, #164962 60%, #17646e 100%);
        border: 1px solid #3c7186;
        border-radius: 0.75rem;
        padding: clamp(1rem, 3vw, 2rem);
    }

    .voyage-title h1 {
        color: #ffffff;
        font-size: clamp(1.625rem, 4vw, 2.625rem);
        line-height: 1.15;
        margin: 0;
        padding: 0;
    }

    /* Keep enough scroll room to clear the cover even before results are shown. */
    [data-testid="stMainBlockContainer"]:has(.voyage-cover) {
        padding-top: 3rem;
        min-height: 200vh;
        min-height: 200svh;
    }

    .voyage-cover {
        display: grid;
        grid-template-rows: 1fr auto 1fr;
        justify-items: center;
        min-height: calc(100vh - 4rem);
        min-height: calc(100svh - 4rem);
        margin-bottom: 5rem;
        padding: clamp(1.25rem, 4vw, 3rem);
        border-radius: 0.75rem;
        text-align: center;
        color: #ffffff;
        background:
            linear-gradient(180deg, #102a4380, #071827e6),
            var(--voyage-world-map) center / cover no-repeat,
            linear-gradient(120deg, #102a43, #17646e);
    }

    .voyage-cover-copy {
        grid-row: 2;
        max-width: 44rem;
    }

    .voyage-cover h1 {
        color: inherit;
        font-size: clamp(2rem, 6vw, 4.75rem);
        line-height: 1.08;
        padding: 0;
        margin: 0 0 1rem;
    }

    .voyage-cover p {
        color: #e1f1f6;
        font-size: clamp(1rem, 2.4vw, 1.3rem);
        line-height: 1.5;
        margin: 0;
    }

    .voyage-cover a {
        grid-row: 3;
        align-self: end;
        margin-top: 1.25rem;
        padding: 0.5rem 1rem;
        color: #ffffff;
        text-decoration: none;
        border: 1px solid #a3cbd9;
        border-radius: 2rem;
    }

    .voyage-cover a:hover,
    .voyage-cover a:focus-visible {
        color: #ffffff;
        background: #245970;
        text-decoration: underline;
    }

    .voyage-title {
        scroll-margin-top: 5rem;
    }
    .voyage-results-table {
        width: 100%;
        table-layout: fixed;
    }

    .voyage-results-table td,
    .voyage-results-table th {
        white-space: normal;
        overflow-wrap: anywhere;
        text-align: left;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# Map silhouette derived from Natural Earth 1:110m land polygons (public domain).
banner_map = Path(__file__).resolve().parent / "assets" / "banner-world-map.png"
banner_map_url = "data:image/png;base64," + b64encode(banner_map.read_bytes()).decode("ascii")
st.markdown(
    f'<section class="voyage-cover" aria-labelledby="voyage-cover-title" style="--voyage-world-map: url({banner_map_url})">'
    '<div class="voyage-cover-copy">'
    '<h1 id="voyage-cover-title">Plan your voyage</h1>'
    '<p>Plan sea voyages between ports or from a vessel position. Compare routes with passage restrictions, '
    'estimate distance and sailing time, and download your results.</p>'
    '</div>'
    '<a href="#voyage-planner">Scroll to the planner <span aria-hidden="true">↓</span></a>'
    '</section>',
    unsafe_allow_html=True,
)
st.markdown(
    f'<div id="voyage-planner" class="voyage-title" style="--voyage-world-map: url({banner_map_url})">'
    '<h1 id="maritime-voyage-planner">🚢 Maritime Voyage Planner</h1></div>',
    unsafe_allow_html=True,
)


# ============================================================
# LOAD PORT DATASET
# ============================================================

DATASET_PATH = Path(__file__).resolve().parent / "data" / "voyage_planner_datasets.xlsx"

@st.cache_data
def load_ports():

    df = pd.read_excel(
        DATASET_PATH,
        sheet_name="Port Reference"
    )

    df = df[
        df["status"].astype(str).str.lower() == "active"
    ].copy()

    df = df.sort_values("port_name")

    return df


try:
    ports_df = load_ports()

except Exception as error:
    st.error(f"Failed to load port dataset: {error}")
    st.stop()


port_options = {
    f"{row['port_name']} ({row['country']})": row
    for _, row in ports_df.iterrows()
}

port_names = list(port_options.keys())


# ============================================================
# VOYAGE SETTINGS
# ============================================================

st.subheader("Voyage Settings")

speed = st.number_input(
    "Vessel Speed (knots)",
    min_value=0.1,
    max_value=50.0,
    value=15.0,
    step=0.5,
    key="voyage_speed",
)

restriction_options = {
    "Suez Canal": "suez",
    "Panama Canal": "panama",
    "Strait of Gibraltar": "gibraltar",
    "Strait of Malacca": "malacca",
    "Cape Horn": "cape_horn",
    "Cape of Good Hope": "cape_good_hope",
}

selected_passages = st.multiselect(
    "Passage Restrictions",
    list(restriction_options),
    placeholder="No additional exclusions",
    key="selected_passages",
)
restrictions = [restriction_options[passage] for passage in selected_passages]

st.caption(
    "Passage Restrictions apply across all voyage tabs and to every leg. "
    "Route Alternatives adds each option’s exclusions to this list. "
    "The routing engine excludes the Northwest Passage by default."
)


# ============================================================
# ROUTING FUNCTIONS
# ============================================================

def api_route(origin, destination, excluded_passages):
    payload = {**origin, **destination}
    if excluded_passages:
        payload["excluded_passage"] = [passage.upper() for passage in excluded_passages]
    result = request_routing_api("route", payload)
    return route_from_response(result)


def route_from_response(result):
    return SimpleNamespace(
        properties={"length": result["distance_nm"]},
        geometry=result["route_geometry"],
        warnings=result.get("warnings", []),
        routing_points=result.get("routing_points", []),
    )


def request_routing_api(endpoint, payload):
    api_url = os.environ.get(
        "VOYAGE_API_URL", "https://maritime-voyage-planner.onrender.com"
    ).rstrip("/")
    return fetch_routing_result(api_url, endpoint, payload)


@st.cache_data(ttl=3600, max_entries=256, show_spinner="Contacting routing API…")
def fetch_routing_result(api_url, endpoint, payload):
    request = Request(
        f"{api_url}/{endpoint}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=90) as response:
            result = json.load(response)
    except HTTPError as error:
        try:
            message = json.loads(error.read())["message"]
        except (ValueError, KeyError, TypeError):
            message = f"Routing API returned HTTP {error.code}."
        raise ValueError(message) from error
    except (URLError, TimeoutError) as error:
        raise ValueError("Could not reach the routing API. Please try again shortly.") from error
    except ValueError as error:
        raise ValueError("The routing API returned unreadable data. Please try again.") from error

    distance_key = "distance_nm" if endpoint == "route" else "total_distance_nm"
    try:
        if result["status"] != "success" or not math.isfinite(float(result[distance_key])):
            raise ValueError
        if endpoint == "route" and not result["route_geometry"]["coordinates"]:
            raise ValueError
    except (ValueError, TypeError, KeyError) as error:
        raise ValueError("The routing API returned an incomplete route result.") from error
    return result


def show_route_notes(*warning_groups):
    warnings = dict.fromkeys(warning for group in warning_groups for warning in group)
    st.warning("Academic estimate; not for navigation.")
    for warning in warnings:
        if "not for navigation" not in warning.lower():
            st.warning(warning)


def add_network_connections(voyage_map, route):
    requested_locations = []
    for point in route.routing_points:
        requested = [point.get("requested_latitude"), point.get("requested_longitude")]
        network_lat = point.get("network_latitude")
        network_lon = point.get("network_longitude")
        if not point.get("snap_distance_nm") or None in (*requested, network_lat, network_lon):
            continue
        network_lon = requested[1] + (network_lon - requested[1] + 180) % 360 - 180
        folium.PolyLine(
            [requested, [network_lat, network_lon]],
            color="#525252",
            weight=3,
            dash_array="6 6",
            tooltip=f"Network access gap: {point['snap_distance_nm']:,.2f} NM (excluded from route distance)",
        ).add_to(voyage_map)
        requested_locations.append(requested)
    return requested_locations


def display_route_table(rows):
    frame = pd.DataFrame(rows)
    formatters = {
        column: "{:,.2f}".format
        for column in frame.select_dtypes(include="number")
        if "(Days)" in column or "(NM)" in column or "(days)" in column
    }
    st.markdown(
        frame.to_html(index=False, classes="voyage-results-table", formatters=formatters, border=0),
        unsafe_allow_html=True,
    )


def request_multi_leg(stops, required_passages, excluded_passages):
    legs = []
    for origin, destination, required in zip(stops, stops[1:], required_passages):
        leg = {
            "origin_port_id": str(port_options[origin]["port_id"]),
            "destination_port_id": str(port_options[destination]["port_id"]),
        }
        if required != "None":
            leg["required_passage"] = restriction_options[required].upper()
        legs.append(leg)

    result = request_routing_api("voyage", {
        "legs": legs,
        "excluded_passage": [passage.upper() for passage in excluded_passages],
    })
    if len(result.get("legs", [])) != len(legs):
        raise ValueError("The routing API returned an incomplete voyage.")
    return result


def route_coordinates(role, point):
    longitude, latitude = map(float, point)
    return {f"{role}_coordinates": {"longitude": longitude, "latitude": latitude}}


def calculate_route(origin, destination):
    route = api_route(
        {"origin_port_id": str(origin["port_id"])},
        {"destination_port_id": str(destination["port_id"])},
        restrictions,
    )

    distance = float(route.properties["length"])

    duration_hours = distance / speed
    duration_days = duration_hours / 24

    return route, distance, duration_hours, duration_days


def create_route_map(route, origin, destination):

    coordinates = [
        [lat, lon]
        for lon, lat in route.geometry["coordinates"]
    ]

    voyage_map = folium.Map(
        location=coordinates[0],
        zoom_start=3
    )

    folium.PolyLine(
        coordinates,
        color="blue",
        weight=4,
        tooltip="Maritime Route"
    ).add_to(voyage_map)

    folium.Marker(
        [
            float(origin["approach_latitude"]),
            float(origin["approach_longitude"])
        ],
        tooltip="Origin",
        popup=origin["port_name"],
        icon=folium.Icon(color="green")
    ).add_to(voyage_map)

    folium.Marker(
        [
            float(destination["approach_latitude"]),
            float(destination["approach_longitude"])
        ],
        tooltip="Destination",
        popup=destination["port_name"],
        icon=folium.Icon(color="purple")
    ).add_to(voyage_map)

    voyage_map.fit_bounds(coordinates + add_network_connections(voyage_map, route))

    return voyage_map



# ============================================================
# ROUTE COMPARISON FUNCTIONS — STEP 6
# ============================================================

def calculate_comparison_route(origin, destination, restrictions_list):

    route = api_route(
        origin,
        destination,
        restrictions_list,
    )
    return comparison_route_details(route)


def comparison_route_details(route):
    distance = float(route.properties["length"])

    if distance <= 0:
        raise ValueError("No valid maritime route was returned.")

    coordinates = [
        [lat, lon]
        for lon, lat in route.geometry["coordinates"]
    ]

    if not coordinates:
        raise ValueError("No route coordinates were returned.")

    return {
        "route": route,
        "distance": distance,
        "hours": distance / speed,
        "days": distance / speed / 24,
        "coordinates": coordinates,
        "warnings": route.warnings,
    }


def create_comparison_map(unrestricted_routes, restricted_routes, markers):

    all_coordinates = []

    first_location = markers[0]["location"]

    comparison_map = folium.Map(
        location=first_location,
        zoom_start=3,
        tiles="OpenStreetMap"
    )

    # Draw unrestricted routes — SOLID BLUE
    for index, route in enumerate(unrestricted_routes, start=1):

        folium.PolyLine(
            locations=route["coordinates"],
            color="blue",
            weight=4,
            opacity=0.85,
            tooltip=(
                f"Unrestricted Leg {index}: "
                f"{route['distance']:,.2f} NM"
            )
        ).add_to(comparison_map)

        all_coordinates.extend(route["coordinates"])
        all_coordinates.extend(add_network_connections(comparison_map, route["route"]))

    # Draw restricted routes — SOLID RED
    for index, route in enumerate(restricted_routes, start=1):

        folium.PolyLine(
            locations=route["coordinates"],
            color="red",
            weight=4,
            opacity=0.85,
            tooltip=(
                f"Restricted Leg {index}: "
                f"{route['distance']:,.2f} NM"
            )
        ).add_to(comparison_map)

        all_coordinates.extend(route["coordinates"])
        all_coordinates.extend(add_network_connections(comparison_map, route["route"]))

    # Add markers
    for marker in markers:

        folium.Marker(
            location=marker["location"],
            popup=marker["name"],
            tooltip=marker["name"],
            icon=folium.Icon(color=marker["color"])
        ).add_to(comparison_map)

        all_coordinates.append(marker["location"])

    # Add legend
    legend_html = """
    <div style="
        position: fixed;
        bottom: 30px;
        left: 30px;
        z-index: 9999;
        background-color: white;
        border: 2px solid grey;
        border-radius: 6px;
        padding: 12px;
        font-size: 13px;
        color: black;
    ">
        <b>Route Comparison</b><br><br>
        <span style="color: blue;">━━━━━</span>
        Unrestricted Route<br>
        <span style="color: red;">━━━━━</span>
        Restricted Route<br>
        <span style="color: #525252;">– – –</span> Network access gap (excluded)
    </div>
    """

    comparison_map.get_root().html.add_child(
        folium.Element(legend_html)
    )

    comparison_map.fit_bounds(all_coordinates)

    return comparison_map


def display_comparison_results(unrestricted_routes, restricted_routes, *voyage_warnings):

    unrestricted_distance = sum(
        route["distance"] for route in unrestricted_routes
    )

    restricted_distance = sum(
        route["distance"] for route in restricted_routes
    )

    unrestricted_days = unrestricted_distance / speed / 24
    restricted_days = restricted_distance / speed / 24

    comparison_df = pd.DataFrame([
        {
            "Route": "Unrestricted",
            "Distance (NM)": round(unrestricted_distance, 2),
            "Duration (Days)": round(unrestricted_days, 2)
        },
        {
            "Route": "Restricted",
            "Distance (NM)": round(restricted_distance, 2),
            "Duration (Days)": round(restricted_days, 2)
        },
        {
            "Route": "Difference",
            "Distance (NM)": round(
                restricted_distance - unrestricted_distance, 2
            ),
            "Duration (Days)": round(
                restricted_days - unrestricted_days, 2
            )
        }
    ])

    st.subheader("Route Comparison")

    display_route_table(comparison_df)

    show_route_notes(*voyage_warnings, *(route["warnings"] for route in unrestricted_routes + restricted_routes))

    return unrestricted_distance, restricted_distance


# ============================================================

# ============================================================
# EXPORT FUNCTIONS — STEP 7
# ============================================================

def export_voyage_results(voyage_type, voyage_mode, rows, itinerary=None,
                          vessel_position=None):

    payload = {
        "voyage_type": voyage_type,
        "voyage_mode": voyage_mode,
        "vessel_speed_knots": float(speed),
        "passage_restrictions": list(restrictions),
        "itinerary": itinerary,
        "vessel_position": vessel_position,
        "results": rows
    }

    csv_rows = []

    for row in rows:
        csv_rows.append({
            "Voyage Type": voyage_type,
            "Voyage Mode": voyage_mode,
            "Vessel Speed (knots)": float(speed),
            "Passage Restrictions": ", ".join(restrictions),
            **row
        })

    csv_data = pd.DataFrame(csv_rows).to_csv(index=False)

    json_data = json.dumps(
        payload,
        indent=4,
        ensure_ascii=False
    )

    st.subheader("Export Voyage Results")

    col1, col2 = st.columns(2)

    with col1:
        st.download_button(
            "Download CSV",
            data=csv_data,
            file_name=f"{voyage_type.lower().replace('-', '_')}_{voyage_mode.lower()}.csv",
            mime="text/csv",
            key=f"export_{voyage_type}_{voyage_mode}_csv",
            type="primary"
        )

    with col2:
        st.download_button(
            "Download JSON",
            data=json_data,
            file_name=f"{voyage_type.lower().replace('-', '_')}_{voyage_mode.lower()}.json",
            mime="application/json",
            key=f"export_{voyage_type}_{voyage_mode}_json",
            type="primary"
        )


# ============================================================
# VALIDATION FUNCTIONS — STEP 8A
# ============================================================



def validate_coordinates(longitude, latitude):
    """Validate longitude and latitude values."""

    try:
        longitude = float(longitude)
        latitude = float(latitude)
    except (TypeError, ValueError):
        raise ValueError(
            "Longitude and latitude must be numeric values."
        )

    if not math.isfinite(longitude) or not math.isfinite(latitude):
        raise ValueError(
            "Longitude and latitude must be finite numbers."
        )

    if not -180 <= longitude <= 180:
        raise ValueError(
            "Longitude must be between -180 and 180 degrees."
        )

    if not -90 <= latitude <= 90:
        raise ValueError(
            "Latitude must be between -90 and 90 degrees."
        )

    return [longitude, latitude]


def validate_speed(vessel_speed):
    """Ensure vessel speed is valid."""

    try:
        vessel_speed = float(vessel_speed)
    except (TypeError, ValueError):
        raise ValueError(
            "Vessel speed must be a numeric value."
        )

    if not math.isfinite(vessel_speed) or vessel_speed <= 0:
        raise ValueError(
            "Vessel speed must be greater than zero."
        )

    return vessel_speed


def validate_route_result(route):
    """Check that the routing engine returned a usable route."""

    if route is None:
        raise ValueError(
            "The routing engine did not return a route."
        )

    if not hasattr(route, "properties"):
        raise ValueError(
            "The routing engine returned an invalid route."
        )

    distance = float(route.properties["length"])

    if not math.isfinite(distance) or distance <= 0:
        raise ValueError(
            "The calculated route distance must be greater than zero."
        )

    geometry = route.geometry

    if not geometry or not geometry.get("coordinates"):
        raise ValueError(
            "The routing engine returned no route coordinates."
        )

    coordinates = geometry["coordinates"]

    if len(coordinates) < 2:
        raise ValueError(
            "The calculated route contains insufficient coordinates."
        )

    for coordinate in coordinates:
        if len(coordinate) < 2:
            raise ValueError(
                "The route contains an invalid coordinate."
            )

        validate_coordinates(
            coordinate[0],
            coordinate[1]
        )

    return distance


def validate_itinerary(stops):
    """Validate a multi-leg voyage itinerary."""

    if len(stops) < 2:
        raise ValueError(
            "A multi-leg voyage requires at least two ports."
        )

    for index in range(len(stops) - 1):
        if stops[index] == stops[index + 1]:
            raise ValueError(
                "Consecutive duplicate ports are not allowed."
            )

    return True


# RESULTS PERSISTENCE — STEP 8B
# Retain a successful result only while its inputs remain unchanged.
def persisted_action(action_key, signature, clicked, *, toggle=False):
    state_key = f"persist_{action_key}"
    if clicked:
        previous_signature = st.session_state.pop(state_key, None)
        return not toggle or previous_signature != signature
    if state_key in st.session_state:
        if st.session_state[state_key] == signature:
            return True
        st.session_state.pop(state_key, None)
    return False

def remember_route_search(action, label, route_keys):
    if action and not st.session_state.get(action):
        return

    keys = ("voyage_speed", "selected_passages", *route_keys)
    inputs = deepcopy({key: st.session_state[key] for key in keys})
    exclusions = ", ".join(inputs["selected_passages"]) or "No extra exclusions"
    leg_requirements = [
        f"Leg {key.split('_', 3)[2]} via {value}"
        for key, value in inputs.items()
        if key.startswith("leg_passage_") and value != "None"
    ]
    if leg_requirements:
        label += " · " + ", ".join(leg_requirements)
    entry = {
        "label": f"{label} · {inputs['voyage_speed']:g} kn · {exclusions}",
        "inputs": inputs,
        "action": action,
    }
    history = st.session_state.get("recent_route_searches", [])
    group = route_search_group(entry)
    same_type = [item for item in history if route_search_group(item) == group and item != entry]
    other_types = [item for item in history if route_search_group(item) != group]
    st.session_state["recent_route_searches"] = [entry, *same_type[:2], *other_types]


def load_route_search(inputs):
    st.session_state.update(deepcopy(inputs))
    st.toast("Search inputs loaded. Open the matching voyage tab to run the search.")


def update_favourite(entry, *, save):
    favourites = st.session_state.get("favourite_route_searches", [])
    others = [item for item in favourites if item != entry]
    st.session_state["favourite_route_searches"] = [deepcopy(entry), *others] if save else others


def route_search_group(entry):
    action = entry["action"]
    return action.split("_", 1)[1] if action else "alternatives"

# APPLICATION TABS
# ============================================================

tab1, tab2, tab3, alternatives_tab, favourites_tab = st.tabs([
    "Port-to-Port",
    "Multi-Leg",
    "Position-to-Port",
    "Route Alternatives",
    "Favourite Searches",
])

history_panels = {
    group: tab.container()
    for group, tab in (
        ("port", tab1),
        ("multi", tab2),
        ("position", tab3),
        ("alternatives", alternatives_tab),
    )
}

with alternatives_tab:
    st.header("Compare Route Alternatives")
    st.caption("Use the same origin and destination for both options. Select stops in sailing order. Voyage settings apply to both options.")

    with st.form("route_alternatives"):
        origin = st.selectbox("Origin port", port_names, key="alternative_origin")
        destination = st.selectbox("Destination port", port_names, index=1, key="alternative_destination")
        alternatives = []
        for label, column in zip(("Option A", "Option B"), st.columns(2)):
            with column:
                st.subheader(label)
                stops = st.multiselect(f"Intermediate stops ({label})", port_names, key=f"stops_{label}")
                passage = st.selectbox(
                    f"Required passage ({label})", ["None", *restriction_options],
                    help="For options without intermediate stops.",
                    key=f"passage_{label}",
                )
                exclusions = st.multiselect(
                    f"Additional exclusions ({label})", list(restriction_options),
                    key=f"exclusions_{label}",
                )
                alternatives.append((label, stops, passage, exclusions))
        submitted = st.form_submit_button("Compare Alternatives")

    if submitted:
        passage_names = {value.upper(): name for name, value in restriction_options.items()}
        rows = []
        option_notes = []
        for label, stops, passage, exclusions in alternatives:
            itinerary = [origin, *stops, destination]
            if origin == destination or origin in stops or destination in stops:
                st.error(f"{label}: Choose distinct endpoints and different ports for intermediate stops.")
                continue
            if stops and passage != "None":
                st.error(f"{label}: Choose a required passage or intermediate stops.")
                continue

            excluded = list(dict.fromkeys([*restrictions, *(restriction_options[item] for item in exclusions)]))
            payload = {
                "origin_port_id": str(port_options[origin]["port_id"]),
                "destination_port_id": str(port_options[destination]["port_id"]),
                "excluded_passage": [item.upper() for item in excluded],
            }
            if stops:
                payload["intermediate_stops"] = [str(port_options[stop]["port_id"]) for stop in stops]
            if passage != "None":
                payload["required_passage"] = restriction_options[passage].upper()

            try:
                result = request_routing_api("voyage" if stops else "route", payload)
                distance = float(result["total_distance_nm" if stops else "distance_nm"])
                if not math.isfinite(distance) or distance <= 0:
                    raise ValueError("The API returned an invalid route distance.")
            except (ValueError, TypeError, KeyError) as error:
                st.error(f"{label}: {error}")
                continue

            option_notes.extend(f"{label}: {warning}" for warning in result.get("warnings", []))
            rows.append({
                "Option": label,
                "Itinerary": " → ".join(itinerary),
                "Required passage": passage,
                "Passages used": ", ".join(passage_names.get(value, value.replace("_", " ").title()) for value in result.get("passages_used", [])),
                "Distance (NM)": round(distance, 2),
                "Sailing duration (days)": round(distance / speed / 24, 2),
            })

        if rows:
            display_route_table(rows)
            st.download_button(
                "Download comparison CSV",
                data=pd.DataFrame(rows).to_csv(index=False),
                file_name="route_alternatives.csv",
                mime="text/csv",
            )
        show_route_notes(option_notes)
        if len(rows) == 2:
            remember_route_search(
                None,
                f"Route Alternatives · {origin} → {destination}",
                (
                    "alternative_origin", "alternative_destination",
                    "stops_Option A", "passage_Option A", "exclusions_Option A",
                    "stops_Option B", "passage_Option B", "exclusions_Option B",
                ),
            )
            difference = rows[1]["Distance (NM)"] - rows[0]["Distance (NM)"]
            if difference == 0:
                st.metric("Distance difference", "0.00 NM", help="Both options cover the same distance.")
            else:
                shorter = "Option A" if difference > 0 else "Option B"
                st.metric("Distance difference", f"{abs(difference):,.2f} NM")
                st.caption(f"{shorter} is shorter.")


# ============================================================
# TAB 1 — PORT-TO-PORT
# ============================================================

with tab1:

    st.header("Port-to-Port Voyage Planning")

    origin_name = st.selectbox(
        "Origin Port",
        port_names,
        key="origin"
    )

    destination_name = st.selectbox(
        "Destination Port",
        port_names,
        key="destination",
        index=min(1, len(port_names) - 1)
    )

    calculate_column, compare_column, favourite_column = st.columns(3)
    calculate_clicked = calculate_column.button("Calculate Route", key="calculate_port", type="primary")
    compare_clicked = compare_column.button("Compare Routes", key="compare_port", type="primary")
    route_inputs = (origin_name, destination_name, float(speed), tuple(restrictions))

    standard_export = None
    if persisted_action("calculate_port", route_inputs, calculate_clicked, toggle=True):

        try:

            if origin_name == destination_name:
                st.error(
                    "Origin and destination ports must be different."
                )

            else:

                origin = port_options[origin_name]
                destination = port_options[destination_name]

                route, distance, hours, days = calculate_route(
                    origin,
                    destination
                )

                st.session_state["persist_calculate_port"] = route_inputs
                remember_route_search(
                    "calculate_port",
                    f"Port-to-Port · Calculate · {origin_name} → {destination_name}",
                    ("origin", "destination"),
                )
                st.success("Route calculated successfully!")
                show_route_notes(route.warnings)

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Maritime Distance",
                    f"{distance:,.2f} NM"
                )

                col2.metric(
                    "Sailing Time",
                    f"{hours:,.2f} hours"
                )

                col3.metric(
                    "Sailing Duration",
                    f"{days:,.2f} days"
                )

                voyage_map = create_route_map(
                    route,
                    origin,
                    destination
                )

                html(
                    voyage_map._repr_html_(),
                    height=550
                )


                standard_export = st.empty()
                with standard_export.container():
                    export_voyage_results(
                        "Port-to-Port",
                        "Standard",
                        [{
                            "Origin": origin["port_name"],
                            "Destination": destination["port_name"],
                            "Distance (NM)": round(distance, 2),
                            "Duration (Hours)": round(hours, 2),
                            "Duration (Days)": round(days, 2)
                        }],
                        itinerary=[origin["port_name"], destination["port_name"]]
                    )

        except Exception as error:
            # ERROR RECOVERY — STEP 8C.2
            st.session_state.pop("persist_calculate_port", None)

            st.error(f"Route calculation failed: {error}")



    # --------------------------------------------------------
    # PORT-TO-PORT ROUTE COMPARISON
    # --------------------------------------------------------

    if persisted_action("compare_port", route_inputs, compare_clicked, toggle=True):

        try:

            if not restrictions:
                st.warning(
                    "Select a passage restriction before comparing routes."
                )

            elif origin_name == destination_name:
                st.error(
                    "Origin and destination ports must be different."
                )

            else:

                origin = port_options[origin_name]
                destination = port_options[destination_name]

                origin_request = {"origin_port_id": str(origin["port_id"])}
                destination_request = {"destination_port_id": str(destination["port_id"])}

                unrestricted = calculate_comparison_route(
                    origin_request,
                    destination_request,
                    []
                )

                restricted = calculate_comparison_route(
                    origin_request,
                    destination_request,
                    restrictions
                )

                st.session_state["persist_compare_port"] = route_inputs
                remember_route_search(
                    "compare_port",
                    f"Port-to-Port · Compare · {origin_name} → {destination_name}",
                    ("origin", "destination"),
                )
                st.success("Routes compared successfully!")

                display_comparison_results(
                    [unrestricted],
                    [restricted]
                )

                markers = [
                    {
                        "location": [
                            float(origin["approach_latitude"]),
                            float(origin["approach_longitude"])
                        ],
                        "name": origin["port_name"],
                        "color": "green"
                    },
                    {
                        "location": [
                            float(destination["approach_latitude"]),
                            float(destination["approach_longitude"])
                        ],
                        "name": destination["port_name"],
                        "color": "purple"
                    }
                ]

                comparison_map = create_comparison_map(
                    [unrestricted],
                    [restricted],
                    markers
                )

                html(
                    comparison_map._repr_html_(),
                    height=550
                )


                export_voyage_results(
                    "Port-to-Port",
                    "Comparison",
                    [
                        {
                            "Route": label,
                            "Origin": origin["port_name"],
                            "Destination": destination["port_name"],
                            "Distance (NM)": round(result["distance"], 2),
                            "Duration (Days)": round(result["days"], 2)
                        }
                        for label, result in [
                            ("Unrestricted", unrestricted),
                            ("Restricted", restricted)
                        ]
                    ],
                    itinerary=[origin["port_name"], destination["port_name"]]
                )
                if standard_export is not None:
                    standard_export.empty()

        except Exception as error:
            # ERROR RECOVERY — STEP 8C.2
            st.session_state.pop("persist_compare_port", None)

            st.error(f"Route comparison failed: {error}")


    active_actions = {
        action for action in ("calculate_port", "compare_port")
        if st.session_state.get(f"persist_{action}") == route_inputs
    }
    active_search = next(
        (entry for entry in st.session_state.get("recent_route_searches", [])
         if entry["action"] in active_actions
         and entry["inputs"]["origin"] == origin_name
         and entry["inputs"]["destination"] == destination_name
         and entry["inputs"]["voyage_speed"] == speed
         and entry["inputs"]["selected_passages"] == selected_passages),
        None,
    )
    saved = active_search in st.session_state.get("favourite_route_searches", [])
    if active_search is None:
        favourite_column.button("♡", key="favourite_port", type="primary", disabled=True, help="Run a route to favourite it.")
    else:
        favourite_column.button(
            "♥ Saved" if saved else "♡",
            key="favourite_port",
            type="secondary" if saved else "primary",
            help="Remove from Favourite Searches" if saved else "Add to Favourite Searches",
            on_click=update_favourite,
            args=(active_search,),
            kwargs={"save": not saved},
        )

    completed_buttons = [
        f":is(.st-key_{key}, .st-key-{key}) .stButton button:enabled"
        for key in ("calculate_port", "compare_port")
        if st.session_state.get(f"persist_{key}") == route_inputs
    ]
    if completed_buttons:
        st.markdown(
            f"""
            <style>
            {", ".join(completed_buttons)} {{
                background-color: #616161;
                border-color: #616161;
                color: #FFFFFF;
            }}
            </style>
            """,
            unsafe_allow_html=True,
        )


# ============================================================
# TAB 2 — MULTI-LEG
# ============================================================

with tab2:

    st.header("Multi-Leg Voyage Planning")

    st.write(
        "Select multiple ports to create a voyage itinerary."
    )

    # Initialize itinerary
    if "voyage_stops" not in st.session_state:
        st.session_state.voyage_stops = []

    # Port selection
    selected_stop = st.selectbox(
        "Select Port",
        port_names,
        key="multi_stop"
    )

    # Itinerary controls
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("Add Stop", key="add_stop"):
            if (
                st.session_state.voyage_stops
                and st.session_state.voyage_stops[-1] == selected_stop
            ):
                st.warning("Consecutive duplicate ports are not allowed.")
            else:
                st.session_state.voyage_stops.append(selected_stop)

    with col2:
        if st.button("Remove Last Stop", key="remove_stop"):
            if st.session_state.voyage_stops:
                st.session_state.voyage_stops.pop()

    with col3:
        if st.button("Clear Itinerary", key="clear_stops"):
            st.session_state.voyage_stops = []

    # Display itinerary
    st.subheader("Current Itinerary")

    if st.session_state.voyage_stops:
        for index, port in enumerate(
            st.session_state.voyage_stops,
            start=1
        ):
            st.write(f"{index}. {port}")
    else:
        st.info("No ports added yet.")

    leg_passage_keys = []
    leg_passages = []
    stops = st.session_state.voyage_stops
    if len(stops) >= 2:
        st.subheader("Required passages by leg")
        for index, (origin, destination) in enumerate(zip(stops, stops[1:]), start=1):
            key = f"leg_passage_{index}_{port_options[origin]['port_id']}_{port_options[destination]['port_id']}"
            leg_passage_keys.append(key)
            leg_passages.append(st.selectbox(
                f"Leg {index} · {origin} → {destination}",
                ["None", *restriction_options],
                key=key,
            ))

    multi_inputs = (tuple(stops), float(speed), tuple(restrictions), tuple(leg_passages))

    # Calculate multi-leg voyage
    if persisted_action("calculate_multi", multi_inputs, st.button(
        "Calculate Multi-Leg Voyage",
        key="calculate_multi",
        type="primary"
    )):

        if len(st.session_state.voyage_stops) < 2:
            st.error("Please add at least two ports.")

        else:
            try:

                stops = st.session_state.voyage_stops
                validate_itinerary(stops)

                leg_results = []
                all_coordinates = []

                voyage = request_multi_leg(stops, leg_passages, restrictions)
                total_distance = float(voyage["total_distance_nm"])

                voyage_map = folium.Map(
                    location=[0, 0],
                    zoom_start=2
                )

                route_colors = [
                    "blue", "red", "green",
                    "purple", "orange", "darkblue"
                ]

                for i in range(len(stops) - 1):

                    origin = port_options[stops[i]]
                    destination = port_options[stops[i + 1]]

                    route = route_from_response(voyage["legs"][i])
                    distance = float(route.properties["length"])
                    days = distance / speed / 24

                    coordinates = [
                        [lat, lon]
                        for lon, lat in route.geometry["coordinates"]
                    ]

                    all_coordinates.extend(coordinates)
                    all_coordinates.extend(add_network_connections(voyage_map, route))

                    folium.PolyLine(
                        locations=coordinates,
                        color=route_colors[i % len(route_colors)],
                        weight=4,
                        tooltip=f"Leg {i + 1}: {distance:,.2f} NM"
                    ).add_to(voyage_map)

                    leg_results.append({
                        "Leg": i + 1,
                        "Origin": origin["port_name"],
                        "Destination": destination["port_name"],
                        "Required passage": leg_passages[i],
                        "Distance (NM)": round(distance, 2),
                        "Duration (Days)": round(days, 2)
                    })

                # Add port markers
                for i, port_name in enumerate(stops):

                    port = port_options[port_name]

                    location = [
                        float(port["approach_latitude"]),
                        float(port["approach_longitude"])
                    ]

                    all_coordinates.append(location)
                    marker_color = (
                        "green" if i == 0
                        else "purple" if i == len(stops) - 1
                        else "blue"
                    )

                    folium.Marker(
                        location=location,
                        popup=f"Stop {i + 1}: {port['port_name']}",
                        icon=folium.Icon(color=marker_color)
                    ).add_to(voyage_map)

                total_hours = total_distance / speed
                total_days = total_hours / 24

                st.session_state["persist_calculate_multi"] = multi_inputs
                remember_route_search(
                    "calculate_multi",
                    "Multi-Leg · Calculate · " + " → ".join(st.session_state.voyage_stops),
                    ("voyage_stops", *leg_passage_keys),
                )
                st.success("Multi-leg voyage calculated successfully!")
                show_route_notes(voyage.get("warnings", []))

                col1, col2, col3 = st.columns(3)

                col1.metric(
                    "Total Distance",
                    f"{total_distance:,.2f} NM"
                )

                col2.metric(
                    "Total Sailing Time",
                    f"{total_hours:,.2f} hours"
                )

                col3.metric(
                    "Total Sailing Duration",
                    f"{total_days:,.2f} days"
                )

                st.subheader("Leg-by-Leg Breakdown")

                display_route_table(leg_results)

                voyage_map.fit_bounds(all_coordinates)

                html(
                    voyage_map._repr_html_(),
                    height=550
                )


                export_voyage_results(
                    "Multi-Leg",
                    "Standard",
                    [
                        {
                            "Leg": row["Leg"],
                            "Origin": row["Origin"],
                            "Destination": row["Destination"],
                            "Required passage": row["Required passage"],
                            "Distance (NM)": row["Distance (NM)"],
                            "Duration (Days)": row["Duration (Days)"]
                        }
                        for row in leg_results
                    ] + [{
                        "Leg": "TOTAL",
                        "Origin": stops[0],
                        "Destination": stops[-1],
                        "Distance (NM)": round(total_distance, 2),
                        "Duration (Days)": round(total_days, 2)
                    }],
                    itinerary=list(stops)
                )

            except Exception as error:
                # ERROR RECOVERY — STEP 8C.2
                st.session_state.pop("persist_calculate_multi", None)
                st.error(f"Multi-leg calculation failed: {error}")



    # --------------------------------------------------------
    # MULTI-LEG ROUTE COMPARISON
    # --------------------------------------------------------

    if persisted_action("compare_multi", multi_inputs, st.button("Compare Multi-Leg Routes", key="compare_multi", type="primary")):

        if len(st.session_state.voyage_stops) < 2:

            st.error("Please add at least two ports.")

        elif not restrictions and not any(passage != "None" for passage in leg_passages):

            st.warning(
                "Set a required passage on a leg or choose a passage exclusion before comparing routes."
            )

        else:

            try:

                stops = st.session_state.voyage_stops
                validate_itinerary(stops)

                unrestricted_voyage = request_multi_leg(stops, ["None"] * (len(stops) - 1), [])
                restricted_voyage = request_multi_leg(stops, leg_passages, restrictions)
                unrestricted_routes = []
                restricted_routes = []
                markers = []
                leg_results = []

                for i in range(len(stops) - 1):

                    origin = port_options[stops[i]]
                    destination = port_options[stops[i + 1]]

                    unrestricted = comparison_route_details(route_from_response(unrestricted_voyage["legs"][i]))
                    restricted = comparison_route_details(route_from_response(restricted_voyage["legs"][i]))

                    unrestricted_routes.append(unrestricted)
                    restricted_routes.append(restricted)

                    leg_results.append({
                        "Leg": i + 1,
                        "Origin": origin["port_name"],
                        "Destination": destination["port_name"],
                        "Required passage": leg_passages[i],
                        "Unrestricted (NM)": round(
                            unrestricted["distance"], 2
                        ),
                        "Restricted (NM)": round(
                            restricted["distance"], 2
                        ),
                        "Difference (NM)": round(
                            restricted["distance"] - unrestricted["distance"],
                            2
                        )
                    })

                for i, port_name in enumerate(stops):

                    port = port_options[port_name]

                    markers.append({
                        "location": [
                            float(port["approach_latitude"]),
                            float(port["approach_longitude"])
                        ],
                        "name": f"Stop {i + 1}: {port['port_name']}",
                        "color": (
                            "green" if i == 0
                            else "purple" if i == len(stops) - 1
                            else "blue"
                        )
                    })

                st.session_state["persist_compare_multi"] = multi_inputs
                remember_route_search(
                    "compare_multi",
                    "Multi-Leg · Compare · " + " → ".join(st.session_state.voyage_stops),
                    ("voyage_stops", *leg_passage_keys),
                )
                st.success("Multi-leg routes compared successfully!")

                st.subheader("Leg-by-Leg Comparison")

                display_route_table(leg_results)

                display_comparison_results(
                    unrestricted_routes,
                    restricted_routes,
                    unrestricted_voyage.get("warnings", []),
                    restricted_voyage.get("warnings", []),
                )

                comparison_map = create_comparison_map(
                    unrestricted_routes,
                    restricted_routes,
                    markers
                )

                html(
                    comparison_map._repr_html_(),
                    height=550
                )


                export_voyage_results(
                    "Multi-Leg",
                    "Comparison",
                    [
                        {
                            "Leg": row["Leg"],
                            "Origin": row["Origin"],
                            "Destination": row["Destination"],
                            "Required passage": row["Required passage"],
                            "Unrestricted (NM)": row["Unrestricted (NM)"],
                            "Restricted (NM)": row["Restricted (NM)"],
                            "Difference (NM)": row["Difference (NM)"]
                        }
                        for row in leg_results
                    ],
                    itinerary=list(stops)
                )

            except Exception as error:
                # ERROR RECOVERY — STEP 8C.2
                st.session_state.pop("persist_compare_multi", None)

                st.error(f"Multi-leg comparison failed: {error}")


# ============================================================
# TAB 3 — POSITION-TO-PORT
# ============================================================

with tab3:

    st.header("Position-to-Port Voyage Planning")

    st.write(
        "Enter the vessel's current coordinates and select "
        "a destination port."
    )

    # Vessel position inputs
    latitude = st.number_input(
        "Vessel Latitude",
        min_value=-90.0,
        max_value=90.0,
        value=1.2903,
        format="%.4f",
        key="position_latitude"
    )

    longitude = st.number_input(
        "Vessel Longitude",
        min_value=-180.0,
        max_value=180.0,
        value=103.8519,
        format="%.4f",
        key="position_longitude"
    )

    # Destination selection
    position_destination_name = st.selectbox(
        "Destination Port",
        port_names,
        key="position_destination"
    )

    if persisted_action("calculate_position", (float(latitude), float(longitude), position_destination_name, float(speed), tuple(restrictions)), st.button(
        "Calculate Position-to-Port Route",
        key="calculate_position",
        type="primary"
    )):

        try:

            destination = port_options[
                position_destination_name
            ]

            vessel_coordinates = [float(longitude), float(latitude)]
            route = api_route(
                route_coordinates("origin", vessel_coordinates),
                {"destination_port_id": str(destination["port_id"])},
                restrictions,
            )

            distance = float(
                route.properties["length"]
            )

            if distance <= 0:
                raise ValueError(
                    "No valid maritime route was returned."
                )

            # Calculate sailing duration
            hours = distance / speed
            days = hours / 24

            st.session_state["persist_calculate_position"] = (float(latitude), float(longitude), position_destination_name, float(speed), tuple(restrictions))
            remember_route_search(
                "calculate_position",
                f"Position-to-Port · Calculate · {latitude:.4f}, {longitude:.4f} → {position_destination_name}",
                ("position_latitude", "position_longitude", "position_destination"),
            )
            st.success(
                "Position-to-Port route calculated successfully!"
            )
            show_route_notes(route.warnings)

            # Display results
            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Maritime Distance",
                f"{distance:,.2f} NM"
            )

            col2.metric(
                "Sailing Time",
                f"{hours:,.2f} hours"
            )

            col3.metric(
                "Sailing Duration",
                f"{days:,.2f} days"
            )

            # Create interactive map
            map_coordinates = [
                [lat, lon]
                for lon, lat in route.geometry["coordinates"]
            ]

            if not map_coordinates:
                raise ValueError(
                    "No route coordinates were returned."
                )

            voyage_map = folium.Map(
                location=[latitude, longitude],
                zoom_start=3
            )

            # Draw maritime route
            folium.PolyLine(
                locations=map_coordinates,
                color="blue",
                weight=4,
                tooltip=f"Maritime Distance: {distance:,.2f} NM"
            ).add_to(voyage_map)

            # Vessel position marker
            folium.Marker(
                location=[latitude, longitude],
                popup="Current Vessel Position",
                tooltip="Vessel Position",
                icon=folium.Icon(color="green")
            ).add_to(voyage_map)

            # Destination marker
            destination_location = [
                float(destination["approach_latitude"]),
                float(destination["approach_longitude"])
            ]

            folium.Marker(
                location=destination_location,
                popup=destination["port_name"],
                tooltip="Destination Port",
                icon=folium.Icon(color="purple")
            ).add_to(voyage_map)

            # Fit map to route
            voyage_map.fit_bounds(
                map_coordinates
                + [[latitude, longitude]]
                + [destination_location]
                + add_network_connections(voyage_map, route)
            )

            html(
                voyage_map._repr_html_(),
                height=550
            )


            export_voyage_results(
                "Position-to-Port",
                "Standard",
                [{
                    "Destination": destination["port_name"],
                    "Distance (NM)": round(distance, 2),
                    "Duration (Hours)": round(hours, 2),
                    "Duration (Days)": round(days, 2)
                }],
                itinerary=[destination["port_name"]],
                vessel_position={
                    "latitude": float(latitude),
                    "longitude": float(longitude)
                }
            )

        except Exception as error:
            # ERROR RECOVERY — STEP 8C.2
            st.session_state.pop("persist_calculate_position", None)

            st.error(
                f"Position-to-Port calculation failed: {error}"
            )


    # --------------------------------------------------------
    # POSITION-TO-PORT ROUTE COMPARISON
    # --------------------------------------------------------

    if persisted_action("compare_position", (float(latitude), float(longitude), position_destination_name, float(speed), tuple(restrictions)), st.button("Compare Routes", key="compare_position", type="primary")):

        try:

            if not restrictions:

                st.warning(
                    "Select a passage restriction before comparing routes."
                )

            else:

                destination = port_options[
                    position_destination_name
                ]

                start_coordinates = [
                    float(longitude),
                    float(latitude)
                ]


                unrestricted = calculate_comparison_route(
                    route_coordinates("origin", start_coordinates),
                    {"destination_port_id": str(destination["port_id"])},
                    []
                )

                restricted = calculate_comparison_route(
                    route_coordinates("origin", start_coordinates),
                    {"destination_port_id": str(destination["port_id"])},
                    restrictions
                )

                st.session_state["persist_compare_position"] = (float(latitude), float(longitude), position_destination_name, float(speed), tuple(restrictions))
                remember_route_search(
                    "compare_position",
                    f"Position-to-Port · Compare · {latitude:.4f}, {longitude:.4f} → {position_destination_name}",
                    ("position_latitude", "position_longitude", "position_destination"),
                )
                st.success("Position-to-Port routes compared successfully!")

                display_comparison_results(
                    [unrestricted],
                    [restricted]
                )

                markers = [
                    {
                        "location": [
                            float(latitude),
                            float(longitude)
                        ],
                        "name": "Current Vessel Position",
                        "color": "green"
                    },
                    {
                        "location": [
                            float(destination["approach_latitude"]),
                            float(destination["approach_longitude"])
                        ],
                        "name": destination["port_name"],
                        "color": "purple"
                    }
                ]

                comparison_map = create_comparison_map(
                    [unrestricted],
                    [restricted],
                    markers
                )

                html(
                    comparison_map._repr_html_(),
                    height=550
                )


                export_voyage_results(
                    "Position-to-Port",
                    "Comparison",
                    [
                        {
                            "Route": label,
                            "Destination": destination["port_name"],
                            "Distance (NM)": round(result["distance"], 2),
                            "Duration (Days)": round(result["days"], 2)
                        }
                        for label, result in [
                            ("Unrestricted", unrestricted),
                            ("Restricted", restricted)
                        ]
                    ],
                    itinerary=[destination["port_name"]],
                    vessel_position={
                        "latitude": float(latitude),
                        "longitude": float(longitude)
                    }
                )

        except Exception as error:
            # ERROR RECOVERY — STEP 8C.2
            st.session_state.pop("persist_compare_position", None)

            st.error(
                f"Position-to-Port comparison failed: {error}"
            )

favourites = st.session_state.get("favourite_route_searches", [])
history = st.session_state.get("recent_route_searches", [])
for group, panel in history_panels.items():
    with panel:
        st.subheader("Recent Route Searches")
        searches = [entry for entry in history if route_search_group(entry) == group][:3]
        if not searches:
            st.caption("Successful searches for this tab will appear here.")
        for index, entry in enumerate(searches):
            description, load_column, heart_column = st.columns([5, 1, 1])
            description.write(entry["label"])
            load_column.button(
                "Load inputs",
                key=f"load_recent_{group}_{index}",
                help=f"Load {entry['label']}",
                on_click=load_route_search,
                args=(entry["inputs"],),
            )
            saved = entry in favourites
            heart_column.button(
                "♥ Saved" if saved else "♡",
                key=f"favourite_recent_{group}_{index}",
                type="secondary" if saved else "primary",
                help="Remove from Favourite Searches" if saved else "Add to Favourite Searches",
                on_click=update_favourite,
                args=(entry,),
                kwargs={"save": not saved},
            )

with favourites_tab:
    if favourites:
        searches = {f"{number}. {entry['label']}": entry for number, entry in enumerate(favourites, 1)}
        selection = st.selectbox("Favourite search", list(searches))
        entry = searches[selection]
        load_column, remove_column = st.columns(2)
        load_column.button(
            "Load favourite inputs",
            on_click=load_route_search,
            args=(entry["inputs"],),
        )
        remove_column.button(
            "Remove favourite",
            on_click=update_favourite,
            args=(entry,),
            kwargs={"save": False},
        )
    else:
        st.caption("Select the heart beside any recent search to save it here.")
