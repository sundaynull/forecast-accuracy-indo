import csv
import os
from datetime import datetime, timezone, timedelta
import requests

WIB = timezone(timedelta(hours=7))
NOW_WIB = datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S")

LOCATIONS = [
    {
        "city": "Maroedja Sports Park (Jakbar)",
        "adm4": "31.73.08.1002",
        "lat": -6.198018393642517,
        "lon": 106.73394136085362,
    },
    {
        "city": "GWW IPB University (Bogor)",
        "adm4": "32.01.30.2008",
        "lat": -6.560244271766169,
        "lon": 106.73090367726309,
    },
]

RAIN_WMO_CODES = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99}


def append_rows(filename, headers, rows):
    file_exists = os.path.isfile(filename)
    with open(filename, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(headers)
        writer.writerows(rows)


def fetch_bmkg(loc):
    url = f"https://api.bmkg.go.id/publik/prakiraan-cuaca?adm4={loc['adm4']}"
    res = requests.get(url, timeout=15)
    res.raise_for_status()
    data = res.json()

    rows = []
    for day_group in data["data"][0]["cuaca"]:
        for item in day_group:
            desc = item.get("weather_desc", "")
            is_rain = 1 if "hujan" in desc.lower() else 0
            rows.append([
                NOW_WIB,
                loc["city"],
                "BMKG",
                item.get("local_datetime"),
                item.get("t"),
                item.get("hu"),
                desc,
                is_rain,
            ])
    return rows


def fetch_open_meteo(loc):
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": loc["lat"],
        "longitude": loc["lon"],
        "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code",
        "hourly": "temperature_2m,relative_humidity_2m,weather_code",
        "timezone": "Asia/Jakarta",
        "forecast_days": 2,
    }
    res = requests.get(url, params=params, timeout=15)
    res.raise_for_status()
    data = res.json()

    curr = data["current"]
    curr_code = curr.get("weather_code", 0)
    curr_rain = 1 if (curr_code in RAIN_WMO_CODES or curr.get("precipitation", 0) > 0) else 0
    actual_row = [
        NOW_WIB,
        loc["city"],
        curr.get("time").replace("T", " "),
        curr.get("temperature_2m"),
        curr.get("relative_humidity_2m"),
        curr.get("precipitation"),
        curr_code,
        curr_rain,
    ]

    forecast_rows = []
    hourly = data["hourly"]
    for i in range(len(hourly["time"])):
        w_code = hourly["weather_code"][i]
        is_rain = 1 if w_code in RAIN_WMO_CODES else 0
        forecast_rows.append([
            NOW_WIB,
            loc["city"],
            "Open-Meteo",
            hourly["time"][i].replace("T", " ") + ":00",
            hourly["temperature_2m"][i],
            hourly["relative_humidity_2m"][i],
            f"WMO_{w_code}",
            is_rain,
        ])

    return actual_row, forecast_rows


def main():
    forecast_headers = [
        "fetched_at", "city", "source", "target_time",
        "temp_c", "humidity", "weather_desc", "is_rain"
    ]
    actual_headers = [
        "fetched_at", "city", "observed_time", "temp_c",
        "humidity", "precipitation_mm", "weather_code", "is_rain"
    ]

    all_forecasts = []
    all_actuals = []

    for loc in LOCATIONS:
        try:
            all_forecasts.extend(fetch_bmkg(loc))
            actual_row, om_forecasts = fetch_open_meteo(loc)
            all_actuals.append(actual_row)
            all_forecasts.extend(om_forecasts)
            print(f"[OK] Berhasil ambil data {loc['city']}")
        except Exception as e:
            print(f"[ERROR] Gagal ambil data {loc['city']}: {e}")

    if all_forecasts:
        append_rows("data_forecast.csv", forecast_headers, all_forecasts)
    if all_actuals:
        append_rows("data_actual.csv", actual_headers, all_actuals)


if __name__ == "__main__":
    main()