import base64, json, math, urllib.parse, urllib.request
import pandas as pd
import pydeck as pdk
from PIL import Image
import streamlit as st
from streamlit_js_eval import get_geolocation

AGENT = {"User-Agent": "AI-SmartCare-student-project/1.0"}

def fetch(url, data=None):
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=AGENT), timeout=30) as r:
        return json.load(r)

@st.cache_data(ttl=86400, show_spinner=False)
def locate(place):
    q = urllib.parse.urlencode({"q": place, "format": "json", "limit": 1})
    found = fetch("https://nominatim.openstreetmap.org/search?" + q)
    return (float(found[0]["lat"]), float(found[0]["lon"])) if found else None

@st.cache_data(ttl=3600, show_spinner="Finding doctors nearby...")
def nearby(lat, lon):
    query = f'[out:json][timeout:25];nwr["amenity"~"^(doctors|clinic|hospital)$"](around:15000,{lat},{lon});out center 200;'
    result = fetch("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": query}).encode())
    places = []
    for e in result["elements"]:
        tags, pos = e.get("tags", {}), e.get("center", e)
        if "name" not in tags:
            continue
        km = 111 * math.hypot(pos["lat"] - lat, (pos["lon"] - lon) * math.cos(math.radians(lat)))
        places.append({"name": tags["name"], "lat": pos["lat"], "lon": pos["lon"], "km": km,
                       "type": tags["amenity"], "phone": tags.get("phone") or tags.get("contact:phone"),
                       "speciality": tags.get("healthcare:speciality", "")})
    return sorted(places, key=lambda p: p["km"])

AUTO, OTHER = "My current location (auto)", "Other (type below)"
TOWNS = ["Cuddalore", "Manjakuppam, Cuddalore", "Pachayankuppam, Cuddalore", "Nellikuppam", "Panruti",
         "Chidambaram", "Virudhachalam", "Neyveli", "Villupuram", "Puducherry", "Chennai"]

def ask_location():
    """Opens the browser's own location prompt."""
    if "gps" in st.session_state or st.session_state.get("gps_denied"):
        return
    data = get_geolocation()  # None until the person answers the prompt
    if data and "coords" in data:
        c = data["coords"]
        st.session_state.gps = (round(c["latitude"], 3), round(c["longitude"], 3))
        st.caption("📍 Location found")
    elif data:
        st.session_state.gps_denied = True

def location_picker():
    """Pin image and location list. Returns (chosen option, typed town)."""
    with open("assets/pin.png", "rb") as f:
        pin = base64.b64encode(f.read()).decode()
    st.markdown(f"<img src='data:image/png;base64,{pin}' style='height:24px;vertical-align:middle;margin-right:8px'><b>Select location</b>", unsafe_allow_html=True)
    options = [AUTO, *TOWNS, OTHER]
    pick = st.selectbox("Select location", options, key="pick", label_visibility="collapsed")
    typed = st.text_input("Town or area", key="typed").strip() if pick == OTHER else ""
    return pick, typed

def find_position():
    """Returns (latitude, longitude, label), or None while we still need the location."""
    pick, typed = location_picker()
    if pick == OTHER and not typed:
        st.info("Type your town or area above.")
        return None
    if pick == AUTO:
        ask_location()  # the browser prompt appears here
        if "gps" not in st.session_state:
            if st.session_state.get("gps_denied"):
                st.warning("Location is blocked or switched off. Pick your town in the list above.")
            else:
                st.info("Turn on your phone's location and tap Allow when the browser asks.")
            return None
        return (*st.session_state.gps, "your current location")
    place = typed or pick
    here = locate(f"{place}, India")
    if not here:
        st.warning("Place not found. Try a nearby town name.")
        return None
    return (*here, place)

def pin_map(places, path=None):
    with open("assets/pin.png", "rb") as f:
        url = "data:image/png;base64," + base64.b64encode(f.read()).decode()
    with Image.open("assets/pin.png") as img:
        w, h = img.size
    data = pd.DataFrame(places)[["name", "lat", "lon"]]
    data["icon"] = [{"url": url, "width": w, "height": h, "anchorY": h}] * len(data)
    layer = pdk.Layer("IconLayer", data=data, get_icon="icon", get_position=["lon", "lat"], get_size=36, pickable=True)
    view = pdk.data_utils.compute_view(path or data[["lon", "lat"]].values.tolist())
    layers = [layer]
    if path:
        layers.insert(0, pdk.Layer("PathLayer", data=[{"path": path}], get_path="path", get_color=[30, 136, 255], width_min_pixels=5))
    view.zoom = min(view.zoom, 14)
    st.pydeck_chart(pdk.Deck(layers=layers, initial_view_state=view, map_style=None, tooltip={"text": "{name}"}), height=300)

def step_text(step):
    m = step["maneuver"]
    road = f" on {step['name']}" if step.get("name") else ""
    if m["type"] == "arrive":
        return "Arrive at your destination"
    action = "Start" if m["type"] == "depart" else f"{m['type'].replace('new name', 'continue').capitalize()} {m.get('modifier', '')}".strip()
    return f"{action}{road} ({step['distance']:.0f} m)"

def directions(start, places):
    st.subheader("🧭 Directions")
    i = st.selectbox("Choose a doctor or hospital", range(len(places)), index=None,
                     format_func=lambda i: places[i]["name"], placeholder="Select to see the route")
    if i is None:
        return
    goal = places[i]
    st.link_button("▶ Start live navigation (Google Maps)",
                   f"https://www.google.com/maps/dir/?api=1&origin={start[0]},{start[1]}&destination={goal['lat']},{goal['lon']}")
    try:
        route = fetch(f"https://router.project-osrm.org/route/v1/driving/{start[1]},{start[0]};{goal['lon']},{goal['lat']}?overview=full&geometries=geojson&steps=true")["routes"][0]
    except Exception:
        st.warning("Could not load the route here. Use the navigation button above.")
        return
    st.success(f"{goal['name']}: {route['distance'] / 1000:.1f} km, about {max(1, round(route['duration'] / 60))} min by road")
    pin_map([{"name": "Start", "lat": start[0], "lon": start[1]}, goal], route["geometry"]["coordinates"])
    st.markdown("\n".join(f"{n}. {step_text(x)}" for n, x in enumerate(route["legs"][0]["steps"], 1)))

@st.fragment  # keeps the prediction on screen while the location is chosen
def show(specialist="General Physician"):
    st.subheader("Suggested doctors")
    st.write(f"Based on your result, see a **{specialist}**.")
    try:
        found = find_position()
        if not found:
            return
        lat, lon, label = found
        places = nearby(lat, lon)
    except Exception:
        st.warning("The map service is busy. Please try again in a minute.")
        return
    st.caption(f"Showing results near {label}.")
    if not places:
        st.info("No listed doctors within 15 km. Visit your nearest government hospital.")
        return
    word = specialist.split()[0].lower()[:6]  # e.g. "dermat", "cardio"
    top = sorted(places, key=lambda p: word not in p["speciality"].lower())[:8]
    st.caption("Call first to confirm one is available. Source: OpenStreetMap, which may be incomplete.")
    pin_map(top)
    for p in top:
        phone = f" · 📞 {p['phone']}" if p["phone"] else ""
        st.markdown(f"**{p['name']}**  \n{p['type'].title()} · {p['km']:.1f} km{phone}")
    directions((lat, lon), top)
    st.caption("In an emergency, call 108.")
