import joblib
import pandas as pd
import streamlit as st

model = joblib.load("aqi_model_24h.pkl")
feats = joblib.load("features.pkl")

st.title("Lahore AQI: 24-hour prediction")
st.write("Sliders hila kar dekho ke kal isi waqt AQI kitna hoga.")

hour = st.slider("Abhi ka ghanta (0-23)", 0, 23, 18)
pm25 = st.slider("PM2.5", 0, 400, 120)
pm10 = st.slider("PM10", 0, 500, 150)
lag1 = st.slider("1 ghante pehle ka AQI", 0, 500, 180)
lag24 = st.slider("Kal isi waqt ka AQI", 0, 500, 170)

if st.button("Predict"):
    X = pd.DataFrame([{"hour": hour, "pm2_5": pm25, "pm10": pm10,
                       "aqi_lag1": lag1, "aqi_lag24": lag24}])[feats]
    pred = float(model.predict(X)[0])
    st.metric("24 ghante baad ka AQI", round(pred, 1))
    if pred > 200:
        st.error("Very Unhealthy: bahar jana avoid karo, mask pehno")
    elif pred > 150:
        st.warning("Unhealthy")
    else:
        st.success("Moderate ya behtar")