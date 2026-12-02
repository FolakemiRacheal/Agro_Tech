from datetime import date, datetime
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .serializers import FarmSerializer
from .api import _parse_harvest_transcript
from .weather import _classify_risk, get_weather_risk


class FarmSerializerTests(SimpleTestCase):
    @patch("farms.serializers.Farm.objects.create")
    def test_create_uses_farmer_passed_to_save(self, create_mock):
        farmer = object()
        created_farm = object()
        create_mock.return_value = created_farm
        serializer = FarmSerializer()

        result = serializer.create({"farmer": farmer, "crop_name": "Maize"})

        self.assertIs(result, created_farm)
        create_mock.assert_called_once_with(farmer=farmer, crop_name="Maize")

    @patch("farms.serializers.Farm.objects.create")
    def test_create_uses_farmer_from_context(self, create_mock):
        farmer = object()
        serializer = FarmSerializer(context={"farmer": farmer})

        serializer.create({"crop_name": "Maize"})

        create_mock.assert_called_once_with(farmer=farmer, crop_name="Maize")

    def test_partial_update_checks_existing_harvest_date(self):
        instance = SimpleNamespace(
            harvest_date=date(2026, 11, 12),
            pickup_time=None,
        )
        serializer = FarmSerializer(instance=instance)

        with self.assertRaises(ValidationError):
            serializer.validate({"pickup_time": datetime(2026, 11, 11, 8, 0)})

    def test_pickup_validation_uses_local_calendar_date(self):
        instance = SimpleNamespace(
            harvest_date=date(2026, 1, 1),
            pickup_time=None,
        )
        serializer = FarmSerializer(instance=instance)
        pickup_time = datetime.fromisoformat("2025-12-31T23:30:00+00:00")

        with timezone.override("Africa/Lagos"):
            self.assertEqual(serializer.validate({"pickup_time": pickup_time}), {
                "pickup_time": pickup_time,
            })


class AdaptiveSchedulingTests(SimpleTestCase):
    def test_weather_risk_uses_available_provider_scores(self):
        point = SimpleNamespace(x=3.0, y=6.0)
        with patch("farms.weather._check_tomorrow_io", return_value=80), patch(
            "farms.weather._check_nimet", return_value=None
        ), patch("farms.weather._check_openweathermap", return_value=None), patch(
            "farms.weather._check_farmer_reports", return_value=40
        ):
            result = get_weather_risk(point, date(2026, 11, 13))

        self.assertEqual(result["risk_score"], 73)
        self.assertEqual(result["risk_level"], "High")
        self.assertTrue(result["data_available"])
        self.assertIsNone(result["sources"]["nimet"])
        self.assertIsNone(result["sources"]["openweathermap"])

    def test_any_source_at_sixty_percent_causes_high_risk(self):
        point = SimpleNamespace(x=3.0, y=6.0)
        with patch("farms.weather._check_tomorrow_io", return_value=60), patch(
            "farms.weather._check_nimet", return_value=None
        ), patch("farms.weather._check_openweathermap", return_value=None), patch(
            "farms.weather._check_farmer_reports", return_value=40
        ):
            result = get_weather_risk(point, date(2026, 11, 13))

        self.assertEqual(result["risk_score"], 60)
        self.assertEqual(result["risk_level"], "High")

    def test_weather_with_no_sources_is_reported_as_unavailable(self):
        point = SimpleNamespace(x=3.0, y=6.0)
        with patch("farms.weather._check_tomorrow_io", return_value=None), patch(
            "farms.weather._check_nimet", return_value=None
        ), patch("farms.weather._check_openweathermap", return_value=None), patch(
            "farms.weather._check_farmer_reports", return_value=None
        ):
            result = get_weather_risk(point, date(2026, 11, 13))

        self.assertIsNone(result["risk_score"])
        self.assertEqual(result["risk_level"], "Unavailable")
        self.assertFalse(result["data_available"])

    def test_voice_parser_extracts_crop_place_date_and_quantity(self):
        parsed = _parse_harvest_transcript("I have 20 baskets of tomatoes in Ogbomosho tomorrow")

        self.assertEqual(parsed["crop_name"], "Tomatoes")
        self.assertIn("Ogbomosho", parsed["location_name"])
        self.assertEqual(parsed["quantity"], "20")
        self.assertEqual(parsed["quantity_unit"], "baskets")
        self.assertIsNotNone(parsed["harvest_date"])

    def test_weather_risk_thresholds(self):
        self.assertEqual(_classify_risk(60), "High")
        self.assertEqual(_classify_risk(40), "Medium")
        self.assertEqual(_classify_risk(39), "Low")
        self.assertEqual(_classify_risk(None), "Unavailable")
