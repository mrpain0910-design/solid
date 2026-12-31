import html
import streamlit as st
import doctors

CSS = """<style>
.rhero,.rcard{background:linear-gradient(160deg,#0d2152,#08163a);border:1px solid #2451a6;border-radius:14px;padding:18px}
.rhero{display:flex;justify-content:space-between;align-items:center;gap:16px;margin:10px 0}
.score{flex:none;width:120px;height:120px;border-radius:50%;display:flex;align-items:center;justify-content:center}
.score b{width:96px;height:96px;border-radius:50%;background:#08163a;display:flex;align-items:center;justify-content:center;font-size:22px}
.rgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-bottom:12px}
.note{background:#3a2a0c;border:1px solid #a16207;border-radius:10px;padding:10px 14px}
</style>"""

def items(values):
    values = [values] if isinstance(values, str) else values
    return "<ul>" + "".join(f"<li>{html.escape(str(v))}</li>" for v in values) + "</ul>"

def show(title, condition, conf, causes, care, explanation, specialist):
    st.markdown(CSS + f"<h2>{title}</h2><div class='note'>This is a screening aid, not a medical diagnosis. Consult a qualified doctor.</div>"
        f"<div class='rhero'><div><small style='color:#4cc3ff'>MODEL OUTPUT</small><h3>Possible condition: {html.escape(str(condition))}</h3><p>A model score is not the probability of having the condition.</p></div>"
        f"<div class='score' style='background:conic-gradient(#22e58a {conf * 3.6}deg,#1d3a75 0)'><b>{conf:.1f}%</b></div></div>"
        f"<div class='rgrid'><div class='rcard'><h4>◉ Possible contributing factors</h4>{items(causes)}</div>"
        f"<div class='rcard'><h4>♡ General care guidance</h4>{items(care)}</div>"
        f"<div class='rcard'><h4>ⓘ Understanding the result</h4><p>{html.escape(str(explanation))}</p></div></div>", unsafe_allow_html=True)
    doctors.show(specialist)
    st.markdown("<div class='note'>Emergency or severe symptoms? Call 108 or go to the nearest hospital.</div><p style='text-align:center;border-top:1px solid #2451a6;padding-top:12px;margin-top:12px'>AI SmartCare · Educational prototype · English / தமிழ்</p>", unsafe_allow_html=True)
