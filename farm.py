import json, os
from datetime import date, timedelta
import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image

NAN = float("nan")  # rule-based results have no model confidence
CROPS = {  # crop: (Kc mid, root depth mm, typical t/ha, days, N kg/ha)
    "Rice": (1.20, 500, 4.2, 120, 120), "Wheat": (1.15, 900, 3.5, 120, 120), "Maize": (1.20, 900, 5.0, 110, 135),
    "Tomato": (1.15, 700, 30, 130, 120), "Cotton": (1.15, 1000, 2.2, 170, 100), "Sugarcane": (1.25, 1200, 70, 360, 250),
    "Potato": (1.15, 500, 22, 100, 120), "Brinjal": (1.05, 700, 28, 140, 100), "Chilli": (1.05, 700, 10, 150, 100),
    "Okra": (1.00, 600, 11, 100, 80), "Onion": (1.05, 400, 17, 120, 90), "Cabbage": (1.05, 500, 28, 100, 120),
    "Cauliflower": (1.05, 500, 22, 110, 120), "Cucumber": (1.00, 600, 18, 90, 90),
    "Bean": (1.05, 600, 8, 90, 50), "Radish": (0.90, 300, 20, 50, 70), "Bitter Gourd": (1.00, 700, 12, 120, 90),
    "Bottle Gourd": (1.00, 700, 25, 130, 90), "Ridge Gourd": (1.00, 700, 12, 120, 90), "Snake Gourd": (1.00, 700, 15, 140, 90),
}
SIGNS = {  # sign: (likely problem, what to do)
    "Brown or black spots": ("Fungal or bacterial leaf spot", "Remove infected leaves, avoid wetting foliage, improve spacing."),
    "White powder on leaves": ("Powdery mildew", "Improve airflow, remove badly affected leaves, ask about a suitable fungicide."),
    "Yellow mosaic or curled leaves": ("Possible virus spread by insects", "Uproot affected plants and control whitefly and aphids."),
    "Sudden wilting": ("Wilt disease or root rot", "Improve drainage, remove wilted plants, rotate crops."),
    "Holes or chewed leaves": ("Caterpillar or beetle damage", "Hand-pick pests, use pheromone traps or neem spray."),
    "Sticky leaves or tiny insects": ("Sucking pests such as aphids", "Use yellow sticky traps and neem-based spray."),
    "Holes in fruit or shoots": ("Fruit or shoot borer", "Destroy damaged parts and set pheromone traps."),
    "Uniform yellowing": ("Possible nutrient shortage or waterlogging", "Test the soil and check drainage."),
}

def hero(title, text):
    st.markdown(f"<div style='background:linear-gradient(135deg,#0f4a34,#0a2a3d);border:1px solid #22c55e;border-radius:14px;padding:20px;margin-bottom:12px'><h2>{title}</h2><p>{text}</p></div>", unsafe_allow_html=True)

EXTRA = ["Bean", "Radish", "Bitter Gourd", "Bottle Gourd", "Ridge Gourd", "Snake Gourd"]
ALIASES = {"Brinjal": ["brinjal", "eggplant"], "Okra": ["okra", "lady", "bhindi"], "Chilli": ["chilli", "chili"],
           "Cucumber": ["cucumber"], "Maize": ["corn", "maize"]}

@st.cache_resource
def veg_model():
    if not os.path.exists("models/veg_model.keras"):
        return None
    import tensorflow as tf
    try:
        with open("models/veg_classes.json") as f:
            return tf.keras.models.load_model("models/veg_model.keras"), json.load(f)
    except Exception as error:
        st.warning(f"Your vegetable model could not be loaded: {error}")
        return None

def veg_predict(img, crop):
    """Best (class, confidence) for the chosen crop from your own model, or None."""
    loaded = veg_model()
    if not loaded:
        return None
    model, classes = loaded
    probs = model.predict(np.array(img.resize((224, 224)), dtype="float32")[None], verbose=0)[0]
    words = ALIASES.get(crop, [crop.lower()])
    mine = [(float(p) * 100, c) for p, c in zip(probs, classes) if any(w in c.lower() for w in words)]
    best = max(mine, default=(0, ""))
    return (best[1], best[0]) if best[0] >= 50 else None

def crop_page(screen_leaf, add_history):
    hero("Diagnose your crop in minutes", "Choose the crop, add a leaf photo and note the signs.")
    crop = st.selectbox("Crop", list(CROPS) + EXTRA)
    photo = st.file_uploader("Leaf photo (JPG/PNG)", type=["jpg", "jpeg", "png"])
    signs = st.multiselect("What do you see on the plant?", list(SIGNS))
    if not st.button("Detect crop problem", type="primary"):
        return
    own = veg_predict(Image.open(photo).convert("RGB"), crop) if photo else None
    if own:
        st.success(f"**Photo result:** {own[0].replace('_', ' ')} ({own[1]:.1f}%)")
        st.caption("From your vegetable model. Confirm with your agriculture officer before treating.")
        add_history("Crop Disease Detection", own[0], own[1])
    elif photo:
        cond, conf, treatment, prevention = screen_leaf(Image.open(photo).convert("RGB"))
        name = "corn" if crop == "Maize" else crop.lower()
        if conf > 0 and name in cond.lower():
            st.success(f"**Photo result:** {cond} ({conf:.1f}%)")
            st.write("**Treatment:**", treatment)
            st.write("**Prevention:**", prevention)
            add_history("Crop Disease Detection", cond, conf)
        else:
            st.warning(f"The photo model could not identify this as {crop}. It does not cover every crop, so use the signs below.")
    for s in signs:
        problem, action = SIGNS[s]
        st.info(f"**{problem}**: {action}")
        add_history("Crop Disease Detection", f"{crop}: {problem}", NAN)
    if signs:
        st.caption("Sign-based guidance, not a confirmed diagnosis. Ask your agriculture officer before spraying.")
    elif not photo:
        st.warning("Add a photo or choose at least one sign.")

def irrigation_page(add_history):
    hero("Water only when the field needs it", "Enter soil, weather and crop details to get a water plan.")
    a, b, c = st.columns(3)
    crop = a.selectbox("Crop", list(CROPS))
    stage = b.selectbox("Growth stage", ["Initial", "Development", "Mid-season", "Late season"], index=2)
    soil = c.selectbox("Soil type", ["Sandy", "Loam", "Clay"], index=1)
    moisture = a.number_input("Soil moisture (%)", 0, 60, 22)
    temp = b.number_input("Temperature (°C)", 10, 48, 32)
    hum = c.number_input("Humidity (%)", 10, 100, 45)
    rain = a.number_input("Rain forecast (mm, 48 h)", 0, 300, 0)
    area = b.number_input("Field area (hectares)", 0.1, 100.0, 1.0)
    method = c.selectbox("Irrigation method", ["Flood / furrow", "Sprinkler", "Drip"])
    flow = a.number_input("Pump flow (litres per minute)", 50, 5000, 500)
    if not st.button("Plan irrigation", type="primary"):
        return
    kc, root = CROPS[crop][:2]
    kc *= {"Initial": 0.5, "Development": 0.8, "Mid-season": 1.0, "Late season": 0.75}[stage]
    full, dry = {"Sandy": (12, 5), "Loam": (27, 12), "Clay": (38, 22)}[soil]
    use = 0.109 * (temp + 17.8) * (1 + (50 - hum) / 200) * kc  # mm per day, approximate
    limit = full - (full - dry) * (0.2 if crop == "Rice" else 0.5)
    net = max(0, (full - moisture) / 100 * root - 0.8 * rain) if moisture <= limit else 0
    gross = net / {"Flood / furrow": 0.6, "Sprinkler": 0.75, "Drip": 0.9}[method]
    litres = gross * area * 10000
    x, y, z = st.columns(3)
    x.metric("Water to apply", f"{gross:.1f} mm")
    y.metric("Total volume", f"{litres:,.0f} L")
    z.metric("Pump time", f"{litres / flow / 60:.1f} h")
    if net:
        st.warning("Irrigate today, early morning or evening.")
    else:
        days = max(1, int((moisture - limit) / 100 * root / use))
        st.success(f"No irrigation needed today. Check again in about {days} day(s).")
    st.write(f"Daily crop water use: about **{use:.1f} mm**.")
    if method != "Drip" and net:
        st.info(f"Drip irrigation would save about {litres - net / 0.9 * area * 10000:,.0f} L this time.")
    st.caption("Estimate from standard crop factors. Check the soil in the field before watering.")
    add_history("Smart Irrigation", f"{gross:.1f} mm needed", NAN)

def yield_page(add_history):
    hero("See your harvest before it happens", "Forecast yield and find what is holding it back.")
    a, b = st.columns(2)
    crop = a.selectbox("Crop", list(CROPS))
    area = b.number_input("Area (hectares)", 0.1, 100.0, 2.0)
    rain = a.number_input("Season rainfall (mm)", 0, 3000, 500)
    temp = b.number_input("Average temperature (°C)", 10, 45, 26)
    nitrogen = a.number_input("Nitrogen applied (kg/ha)", 0, 400, 80)
    quality = b.number_input("Soil quality (1–5)", 1, 5, 3)
    irrigated = a.selectbox("Irrigation available", ["Yes", "No"])
    pest = b.selectbox("Pest and disease pressure", ["Low", "Medium", "High"], index=1)
    sown = a.date_input("Sowing date", date.today())
    price = b.number_input("Market price (₹ per quintal)", 0, 100000, 0)
    cost = a.number_input("Farming cost (₹ per hectare)", 0, 1000000, 0)
    if not st.button("Predict yield", type="primary"):
        return
    base, days, need = CROPS[crop][2:]
    factors = [  # name, score (1 = ideal), fix
        ("Water", 1.0 if irrigated == "Yes" else min(1.0, 0.4 + rain / 1500), "Add irrigation at flowering and filling stages."),
        ("Temperature", max(0.6, 1 - max(0, abs(temp - 26) - 4) * 0.03), "Adjust the sowing date or use a tolerant variety."),
        ("Nitrogen", min(1.0, 0.6 + 0.4 * nitrogen / need), "Do a soil test and apply nitrogen in split doses."),
        ("Soil quality", 0.7 + 0.1 * min(quality, 3), "Add compost or green manure."),
        ("Pests", {"Low": 1.0, "Medium": 0.88, "High": 0.7}[pest], "Scout weekly and use integrated pest management."),
    ]
    total = base * area
    for _, score, _ in factors:
        total *= score
    x, y = st.columns(2)
    x.metric("Expected harvest", f"{total:.1f} tonnes")
    y.metric("Expected harvest date", f"{sown + timedelta(days=days):%d %b %Y}")
    if price:
        income = total * 10 * price
        x.metric("Expected income", f"₹{income:,.0f}")
        if cost:
            y.metric("Expected profit", f"₹{income - cost * area:,.0f}")
    st.bar_chart(pd.DataFrame({"Score (%)": [f[1] * 100 for f in factors]}, index=[f[0] for f in factors]))
    for name, score, fix in factors:
        if score < 0.99:
            st.info(f"**{name}** is costing about {(1 - score) * 100:.0f}%: {fix}")
    st.caption("A rule-based estimate, not a trained model. Real yields vary with variety and weather.")
    add_history("Crop Yield Prediction", f"{crop}: {total:.2f} tons", NAN)
