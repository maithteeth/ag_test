import streamlit as st
import pandas as pd
import requests
import plotly.express as px
from datetime import datetime
import pytz

# Page configuration
st.set_page_config(
    page_title="Gamagori Fishing Weather Dashboard",
    page_icon="🎣",
    layout="wide"
)

# Gamagori Coordinates
LAT = 34.8263
LON = 137.2198

import openmeteo_requests
import requests_cache
from retry_requests import retry

# Setup the Open-Meteo API client with cache and retry on error
cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
retry_session = retry(cache_session, retries = 5, backoff_factor = 0.2)
openmeteo = openmeteo_requests.Client(session = retry_session)

def fetch_weather_data(lat, lon):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ["temperature_2m", "rain", "wind_speed_10m", "wind_direction_10m"],
        "timezone": "Asia/Tokyo"
    }
    responses = openmeteo.weather_api(url, params=params)
    response = responses[0]
    
    # Process hourly data
    hourly = response.Hourly()
    hourly_temperature_2m = hourly.Variables(0).ValuesAsNumpy()
    hourly_rain = hourly.Variables(1).ValuesAsNumpy()
    hourly_wind_speed_10m = hourly.Variables(2).ValuesAsNumpy()
    hourly_wind_direction_10m = hourly.Variables(3).ValuesAsNumpy()
    
    hourly_data = {"date": pd.date_range(
        start = pd.to_datetime(hourly.Time(), unit = "s", utc = True),
        end = pd.to_datetime(hourly.TimeEnd(), unit = "s", utc = True),
        freq = pd.Timedelta(seconds = hourly.Interval()),
        inclusive = "left"
    )}
    hourly_data["temperature_2m"] = hourly_temperature_2m
    hourly_data["rain"] = hourly_rain
    hourly_data["wind_speed_10m"] = hourly_wind_speed_10m
    hourly_data["wind_direction_10m"] = hourly_wind_direction_10m
    
    df = pd.DataFrame(data = hourly_data)
    # Convert UTC to JST
    df["date"] = df["date"].dt.tz_convert("Asia/Tokyo")
    return df

def calculate_fishing_score(wind_speed, rain, temperature):
    """
    釣りのしやすさを10段階で評価する
    1: 全く向いていない
    10: 最高
    """
    score = 10
    
    # 風速による減点 (風は釣りの大敵)
    if wind_speed < 2.0:
        score -= 0
    elif wind_speed < 4.0:
        score -= 1
    elif wind_speed < 6.0:
        score -= 3
    elif wind_speed < 9.0:
        score -= 6
    else:
        score -= 9
        
    # 雨量による減点
    if rain < 0.1:
        score -= 0
    elif rain < 2.0:
        score -= 2
    elif rain < 5.0:
        score -= 4
    else:
        score -= 7
        
    # 気温による減点 (極端な暑さ・寒さ)
    if temperature < 0 or temperature > 35:
        score -= 2
    elif temperature < 5 or temperature > 30:
        score -= 1
        
    return max(1, min(10, score))

def main():
    st.title("🐟 蒲郡市 釣り人向け気象ダッシュボード")
    st.write(f"現在の位置: 蒲郡市 (Lat: {LAT}, Lon: {LON})")

    with st.spinner('データを取得中...'):
        try:
            df = fetch_weather_data(LAT, LON)
            
            # Current Weather (Latest data point)
            current_weather = df.iloc[0] 
            
            # Calculate Score
            fishing_score = calculate_fishing_score(
                current_weather['wind_speed_10m'], 
                current_weather['rain'], 
                current_weather['temperature_2m']
            )
            
            st.subheader("現在の釣り指数")
            
            # Score display with color
            score_color = "red"
            if fishing_score >= 8:
                score_color = "green"
            elif fishing_score >= 5:
                score_color = "orange"
                
            st.markdown(f"""
            <div style="text-align: center; border: 2px solid {score_color}; padding: 20px; border-radius: 10px; margin-bottom: 20px;">
                <h2 style="color: {score_color}; margin: 0;">釣り指数: {fishing_score} / 10</h2>
                <p>目安: {
                    '最高！行きましょう！' if fishing_score >= 8 else 
                    '条件は悪くないです' if fishing_score >= 5 else 
                    '少し厳しいかもしれません' if fishing_score >= 3 else 
                    'やめておいた方が無難です'
                }</p>
            </div>
            """, unsafe_allow_html=True)
            
            st.subheader("現在の天気予報")
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("気温", f"{current_weather['temperature_2m']:.1f} °C")
            with col2:
                st.metric("風速", f"{current_weather['wind_speed_10m']:.1f} m/s")
            with col3:
                st.metric("雨量", f"{current_weather['rain']:.1f} mm")

            st.subheader("今後の予報 (グラフ)")
            tab1, tab2 = st.tabs(["気温 & 雨量", "風速"])
            
            with tab1:
                fig_temp = px.line(df, x='date', y='temperature_2m', title='気温推移')
                st.plotly_chart(fig_temp, use_container_width=True)
                
            with tab2:
                fig_wind = px.line(df, x='date', y='wind_speed_10m', title='風速推移')
                st.plotly_chart(fig_wind, use_container_width=True)
                
            st.subheader("詳細データ")
            st.dataframe(df)

        except Exception as e:
            st.error(f"データ取得エラー: {e}")

if __name__ == "__main__":
    main()
