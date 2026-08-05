# weather.py — Weather Risk Engine
# This is the core "brain" of HarvestLink.
# It pulls data from 3 sources, combines them into one risk score (0-100),
# and tells the farmer/driver whether it's safe to proceed.
import requests
import logging
from django.conf import settings
logger = logging.getLogger(__name__)




def get_weather_risk(location, date):
    longitude =location.x
    latitude = location.y

    date_str = date.strftime("%Y-%m-%d")
    tomorrow_score = _check_tomorrow_io(latitude, longitude, date_str)
    nimet_score = _check_nimet(latitude, longitude, date_str)
    farmer_score = _check_farmer_reports(latitude, longitude. date_str)

    combine_score = (
        tomorrow_score * 0.45 +
        nimet_score  * 0.45 +
        farmer_score  * 0.15 
    )

    combine_score = round(combine_score)

    risk_level = _classify_risk(combine_score)

    message = _build_weather_message(risk_level, combine_score, date_str)
    recommendation = _build_recommendation(risk_level)

    return{
        "risk_score": combine_score,
        "risk_level": risk_level,
        "message": message,
        "recommendation": recommendation,
        "sources": {
            "tomorrow_io":      tomorrow_score,
            "nimet":            nimet_score,
            "farmer_reports":   farmer_score,
        }
    }


def _check_tomorrow_io(lat, lon, date_str):

    url = "https://api.tomorrow.io/v4/timelines"

    params = {
        "apikey": settings.TOMORROW_IO_API_KEY,
        "location": f"{lat}, {lon}",
        "fields":["precipitationProbability", "rainIntensity"],
        "timesteps":"1d",
        "startTime":f"{date_str}T00:00:00Z",
        "endTime": f"{date_str}T23:59:59Z",
        "units": "metric",
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        intervals = data["data"]["timeslines"][0]["interval"]
        values = intervals[0]["values"]
        precipitation_probability = values.get("precipitationProbability", 0)
        logger.info(f"Tomorrow.io:{precipitation_probability}% rain problability for {date_str}")

        return precipitation_probability

    except requests.exceptions.Timeout:
        logger.warning("Tomorrow.io ApI time out - using 0 as a fallback score")
        return 0
    
    except requests.exceptions.RequestException as e:
        logger.error(f"Tomorrow.io Api error:{e}") 
        return 0

    except (KeyError, ValueError):
        logger.error(f"Unexpected response structure: {e}")


def _check_Nimet(lat, lon, date_str):
    nimet_key = getattr(settings, "NIMET_API_KEY", None)
    if not nimet_key:
        logger.info("Nimet key is not set- fall back to openWeathrMap")
        return _check_openweathermap(lat, lon, date_str)
            
    url = "https://api.nimet.gov.ng/v1/forest"

    params = {
        "api_key":nimet_key,
        "lon":lon,
        "lat":lat,
        "date":date_str,
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        date = response.json()

        rain_probability = data.get("rain_probability", 0)
        logger.info(f"Nimet:{rain_probability}% rain probability for {date_str}")
        return rain_probability

    except Exception as e:
        logger.info(f"Nimet Api error: {e} - fall back to openWeatherMap")
        return _check_openweathermap(lat,lon, date_str)


def _check_openweathermap(lat, lon, date_str):
    openweather_key = getattr(settings, "OPENWEATHERMAP", None)

    if not openweather_key:
        logger.warning("Openweathermap key is not set returning 0")
        return 0

    url = "https://api.openweathermap.org/data/2.5/forecast"

    params = {
        "lon":lon,
        "lat":lat,
        "date":date_str,
        "appid":openweather_key,
        "units":"metric",
        "cnt":8

    }

    try:
        response = requests.get(url, prarams=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        forecasts = data.get("list", [])
        max_rain_probability = 0

        for forecast in forecasts:
            forecast_date = forecast.get("date_txt","")[:10]

            if forecast_date == date_str:
                rain_mm = forecast.get("rain", {}).get("3h", 0)
                rain_score = min(rain_mm *10, 100)
                weather_id = forecast.get("weather", [{}])[0].get("id", 800)

                if 200 <= weather_id <= 531:
                    rain_score = max(rain_score, 60)
                    max_rain_probability = max(max_rain_probability, rain_score)

            logger.info(f"OpenWeatherMap: risk score {max_rain_probability} for {date_str}")
            return max_rain_probability
        
    except Exception as e:
        logger.error(f"OpenWeatherMap error: {e}")
        return 0


def  _check_farmer_reports(lat, lon, date_str):

    try:
        from django.contrib.gis.geos import Point
        from django.contrib.gis.db.models.functions import Distance
        from django.contrib.gis.measure import D
        from django.utils import timezone
        import datetime
        from .models import WeatherReport

        farm_point = Point(lon, lat, srid=4326)

        today = timezone.now().date()

        recent_reports = WeatherReport.objects.annotate(
            distance = Distance("location", farm_point)
        ).filter(
            distance__lte = D(km=50),
            report_date = today,
            created_at__gte = today - datetime.timedelta(days=7)
        ).order_by("-created_at")

        report_count = recent_reports.count()

        farmer_risk = min(report_count * 10, 50)

        logger.info(f"Farmer reports:{report_count} reports near farm{farmer_risk}")
        return farmer_risk

    except Exception as e:
            logger.error(f"Farmer report error: {e}")
            return 0


def _classify_risk(score):

    if score >= 60:
        return "High Risk, I Recommend Rescheduling"
    elif score >= 40:
        return "Medium Risk, Proceed with Caution"
    else:
        return "you are good to go"


def _build_weather_message(risk_level, score, date_str):
    """
    Returns a farmer-friendly message describing the weather risk.
    """
    messages = {
        "High": (
            f"⛈️ High rain risk ({score}/100) on {date_str}. "
            "Roads may be impassable. We strongly recommend rescheduling "
            "your pickup to an earlier date."
        ),
        "Medium": (
            f"🌥️ Moderate rain risk ({score}/100) on {date_str}. "
            "Conditions are uncertain. Monitor weather updates and "
            "be ready to reschedule at short notice."
        ),
        "Low": (
            f"☀️ Low rain risk ({score}/100) on {date_str}. "
            "Conditions look good. Drivers are being notified."
        ),
    }
    return messages.get(risk_level, messages["Low"])


def _build_recommendation(risk_level):
    """
    Returns a specific action recommendation based on risk level.
    """
    recommendations = {
        "High": (
            "Reschedule pickup to at least 24 hours earlier, or wait for "
            "a clear weather window. Contact your driver immediately."
        ),
        "Medium": (
            "Keep your original schedule but stay in contact with your driver. "
            "Be ready to move pickup time if conditions worsen."
        ),
        "Low": (
            "Proceed as planned. Your pickup is scheduled and weather is clear."
        ),
    }
    return recommendations.get(risk_level, recommendations["Low"])






       



    
