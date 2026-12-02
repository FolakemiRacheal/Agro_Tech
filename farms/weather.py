import logging
from datetime import timedelta

import requests
from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.db.models import Q
from django.utils import timezone

logger = logging.getLogger(__name__)


def get_weather_risk(location, date):
    latitude = location.y
    longitude = location.x
    date_str = date.strftime("%Y-%m-%d")
    tomorrow_score = _check_tomorrow_io(latitude, longitude, date_str)
    nimet_score = _check_nimet(latitude, longitude, date_str)
    openweather_score = None
    if nimet_score is None and tomorrow_score is None:
        openweather_score = _check_openweathermap(latitude, longitude, date_str)
    farmer_score = _check_farmer_reports(latitude, longitude)

    sources = {
        "tomorrow_io": tomorrow_score,
        "nimet": nimet_score,
        "openweathermap": openweather_score,
        "farmer_reports": farmer_score,
    }
    observed = [
        (score, weight)
        for score, weight in (
            (tomorrow_score, 0.45),
            (nimet_score, 0.45),
            (openweather_score, 0.45),
            (farmer_score, 0.10),
        )
        if score is not None
    ]
    score = round(sum(value * weight for value, weight in observed) /
                  sum(weight for _, weight in observed)) if observed else None
    if score is not None and any(value >= 60 for value, _ in observed):
        score = max(score, 60)

    risk_level = _classify_risk(score)
    return {
        "risk_score": score,
        "risk_level": risk_level,
        "message": _build_weather_message(risk_level, score, date_str),
        "recommendation": _build_recommendation(risk_level),
        "sources": sources,
        "data_available": score is not None,
    }


def _check_tomorrow_io(lat, lon, date_str):
    api_key = getattr(settings, "TOMORROW_IO_API_KEY", "")
    if not api_key:
        return None

    params = {
        "apikey": api_key,
        "location": f"{lat},{lon}",
        "fields": ["precipitationProbability", "rainIntensity"],
        "timesteps": "1d",
        "startTime": f"{date_str}T00:00:00Z",
        "endTime": f"{date_str}T23:59:59Z",
        "units": "metric",
    }
    try:
        response = requests.get(
            "https://api.tomorrow.io/v4/timelines", params=params, timeout=10
        )
        response.raise_for_status()
        timelines = response.json()["data"]["timelines"]
        intervals = timelines[0]["intervals"] if timelines else []
        if not intervals:
            return None
        values = intervals[0]["values"]
        probability = float(values.get("precipitationProbability") or 0)
        intensity = float(values.get("rainIntensity") or 0)
        return max(0, min(100, round(max(probability, intensity * 10))))
    except (requests.RequestException, KeyError, IndexError, TypeError, ValueError):
        logger.exception("Could not retrieve Tomorrow.io forecast for %s", date_str)
        return None


def _check_nimet(lat, lon, date_str):
    api_key = getattr(settings, "NIMET_API_KEY", "")
    api_url = getattr(settings, "NIMET_API_URL", "")
    if not api_key or not api_url:
        return None

    try:
        response = requests.get(
            api_url,
            params={"api_key": api_key, "lon": lon, "lat": lat, "date": date_str},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        value = data.get("rain_probability")
        return max(0, min(100, round(float(value)))) if value is not None else None
    except (requests.RequestException, ValueError, TypeError):
        logger.exception("Could not retrieve NiMet forecast for %s", date_str)
        return None


def _check_openweathermap(lat, lon, date_str):
    api_key = getattr(settings, "OPENWEATHER_API_KEY", "")
    if not api_key:
        return None

    try:
        response = requests.get(
            "https://api.openweathermap.org/data/2.5/forecast",
            params={"lon": lon, "lat": lat, "appid": api_key, "units": "metric"},
            timeout=10,
        )
        response.raise_for_status()
        forecasts = response.json().get("list", [])
        risks = []
        for forecast in forecasts:
            forecast_date = forecast.get("dt_txt", "")[:10]
            if forecast_date != date_str:
                continue
            rain_mm = float(forecast.get("rain", {}).get("3h", 0))
            weather_id = forecast.get("weather", [{}])[0].get("id", 800)
            rain_score = min(rain_mm * 10, 100)
            if 200 <= weather_id <= 531:
                rain_score = max(rain_score, 60)
            risks.append(rain_score)
        return round(max(risks)) if risks else None
    except (requests.RequestException, ValueError, TypeError, IndexError):
        logger.exception("Could not retrieve OpenWeatherMap forecast for %s", date_str)
        return None


def _check_farmer_reports(lat, lon):
    from .models import WeatherReport

    point = Point(lon, lat, srid=4326)
    cutoff = timezone.now() - timedelta(hours=6)
    reports = WeatherReport.objects.annotate(
        distance=Distance("location", point)
    ).filter(
        distance__lte=D(km=50),
        reported_at__gte=cutoff,
    ).filter(Q(weather__in=["rain", "storm", "flood"]) | Q(road_status="blocked"))
    count = reports.values("farmer_id").distinct().count()
    if count == 0:
        return None
    if count >= 5:
        return 80
    return min(count * 15, 59)


def _classify_risk(score):
    if score is None:
        return "Unavailable"
    if score >= 60:
        return "High"
    if score >= 40:
        return "Medium"
    return "Low"


def _build_weather_message(risk_level, score, date_str):
    if score is None:
        return f"No weather provider has returned a forecast for {date_str}."
    messages = {
        "High": f"High weather risk ({score}/100) on {date_str}. Rescheduling is recommended.",
        "Medium": f"Moderate weather risk ({score}/100) on {date_str}. Monitor conditions.",
        "Low": f"Low weather risk ({score}/100) on {date_str}.",
    }
    return messages.get(risk_level, messages["Low"])


def _build_recommendation(risk_level):
    recommendations = {
        "High": "Check for an earlier safe pickup window and confirm with your transporter.",
        "Medium": "Keep the schedule under review and stay in contact with your transporter.",
        "Low": "Proceed as planned and continue monitoring local conditions.",
        "Unavailable": "Forecast data is unavailable; confirm conditions locally before dispatch.",
    }
    return recommendations[risk_level]
