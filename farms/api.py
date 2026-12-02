import logging
import re
from datetime import datetime, time, timedelta
from decimal import Decimal

import requests
from django.conf import settings
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from logistics.models import Trip, Vehicle
from ums.models import Profile
from .models import Alert, Cooperative, Farm, LaborRequest, Order
from .notifications import notify_profile
from .serializers import (
    AlertSerializer,
    CooperativeSerializer,
    FarmDetailSerializer,
    FarmSerializer,
    LaborRequestSerializer,
    OrderSerializer,
)
from .weather import get_weather_risk

logger = logging.getLogger(__name__)
ACTIVE_TRIP_STATUSES = ["PENDING", "EN_ROUTE", "LOADING", "IN_TRANSIT", "WEATHER_DELAY"]


def _profile_for(user):
    try:
        return user.profile
    except ObjectDoesNotExist:
        return None


def _error(message, code=status.HTTP_400_BAD_REQUEST):
    return Response({"success": False, "message": message}, status=code)


def _farm_accessible_to(profile, farm):
    if farm.farmer_id == profile.pk:
        return True
    return profile.owned_cooperatives.filter(members=farm.farmer_id).exists()


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def harvest_collection(request):
    profile = _profile_for(request.user)
    if profile is None:
        return _error("Complete your profile before using harvest services.", status.HTTP_403_FORBIDDEN)

    if request.method == "POST":
        if profile.role not in [Profile.FARMER, Profile.COOPERATIVE]:
            return _error("Only farmers or cooperatives can post harvests.", status.HTTP_403_FORBIDDEN)
        farmer = profile
        member_id = request.data.get("farmer_profile_id")
        if profile.role == Profile.COOPERATIVE:
            if not member_id:
                return _error("farmer_profile_id is required for cooperative harvests.")
            is_member = Cooperative.objects.filter(
                owner=profile, members__pk=member_id
            ).exists()
            farmer = Profile.objects.filter(pk=member_id).first() if is_member else None
            if farmer is None or farmer.role != Profile.FARMER:
                return _error("That farmer is not a member of your cooperative.", status.HTTP_403_FORBIDDEN)
        serializer = FarmSerializer(
            data=request.data, context={"farmer": farmer, "request": request}
        )
        serializer.is_valid(raise_exception=True)
        farm = serializer.save()
        weather = get_weather_risk(farm.location, farm.harvest_date)
        return Response(
            {
                "success": True,
                "farm": FarmDetailSerializer(farm).data,
                "weather": weather,
            },
            status=status.HTTP_201_CREATED,
        )

    farms = Farm.objects.select_related("farmer__user").prefetch_related("trips")
    if profile.role == Profile.FARMER:
        farms = farms.filter(farmer=profile)
    elif profile.role == Profile.COOPERATIVE:
        member_ids = profile.owned_cooperatives.values_list("members__pk", flat=True)
        farms = farms.filter(farmer__in=member_ids)
    else:
        return _error("Only farmers and cooperatives can list harvests.", status.HTTP_403_FORBIDDEN)
    requested_farmer = request.query_params.get("farmer_id")
    if requested_farmer:
        farms = farms.filter(farmer_id=requested_farmer)
    requested_status = request.query_params.get("status")
    if requested_status:
        farms = farms.filter(status=requested_status)
    return Response({"success": True, "farms": FarmDetailSerializer(farms, many=True).data})


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def harvest_detail(request, pk):
    profile = _profile_for(request.user)
    farm = Farm.objects.select_related("farmer__user").filter(pk=pk).first()
    if farm is None or profile is None or not _farm_accessible_to(profile, farm):
        return _error("Harvest not found.", status.HTTP_404_NOT_FOUND)
    if request.method == "GET":
        return Response({"success": True, "farm": FarmDetailSerializer(farm).data})
    if farm.farmer_id != profile.pk and profile.role != Profile.COOPERATIVE:
        return _error("You cannot update this harvest.", status.HTTP_403_FORBIDDEN)
    serializer = FarmSerializer(
        farm, data=request.data, partial=True, context={"farmer": farm.farmer}
    )
    serializer.is_valid(raise_exception=True)
    farm = serializer.save()
    weather = get_weather_risk(farm.location, farm.harvest_date) if (
        "pickup_time" in request.data or "harvest_date" in request.data
    ) else None
    return Response({"success": True, "farm": FarmDetailSerializer(farm).data, "weather": weather})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def weather_check(request):
    lat, lon = request.query_params.get("lat"), request.query_params.get("lon")
    if not lat or not lon:
        location = request.query_params.get("location", "")
        match = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*", location)
        if not match:
            return _error("Provide lat and lon, or location as 'latitude,longitude'.")
        lat, lon = match.groups()
    try:
        latitude, longitude = float(lat), float(lon)
    except (TypeError, ValueError):
        return _error("Latitude and longitude must be numbers.")
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        return _error("Coordinates are outside valid latitude/longitude ranges.")
    forecast_date = parse_date(request.query_params.get("date", ""))
    if forecast_date is None:
        return _error("Provide date in YYYY-MM-DD format.")
    report = get_weather_risk(Point(longitude, latitude, srid=4326), forecast_date)
    return Response({"success": True, "date": forecast_date, "weather": report})


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def update_driver_location(request, pk):
    profile = _profile_for(request.user)
    if profile is None or profile.role != Profile.TRANSPORTER:
        return _error("Only transporters can update vehicle locations.", status.HTTP_403_FORBIDDEN)
    vehicle = Vehicle.objects.filter(pk=pk, owner=profile).first()
    if vehicle is None:
        return _error("Vehicle not found.", status.HTTP_404_NOT_FOUND)
    try:
        lat, lon = float(request.data["lat"]), float(request.data["lon"])
    except (KeyError, TypeError, ValueError):
        return _error("Provide numeric lat and lon.")
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        return _error("Coordinates are outside valid latitude/longitude ranges.")
    vehicle.current_location = Point(lon, lat, srid=4326)
    vehicle.save(update_fields=["current_location", "last_updated"])
    return Response({"success": True, "vehicle_id": vehicle.pk, "lat": lat, "lon": lon})


def _driver_vehicle(profile):
    return Vehicle.objects.filter(owner=profile, is_available=True).order_by("-last_updated").first()


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def available_jobs(request):
    profile = _profile_for(request.user)
    if profile is None or profile.role != Profile.TRANSPORTER:
        return _error("Only transporters can view available jobs.", status.HTTP_403_FORBIDDEN)
    lat, lon = request.query_params.get("driver_lat"), request.query_params.get("driver_lng")
    vehicle = _driver_vehicle(profile)
    if lat is None or lon is None:
        if vehicle is None:
            return _error("Register an available vehicle or provide driver_lat and driver_lng.")
        center = vehicle.current_location
    else:
        try:
            longitude, latitude = float(lon), float(lat)
        except (TypeError, ValueError):
            return _error("Driver coordinates must be numbers.")
        if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
            return _error("Coordinates are outside valid latitude/longitude ranges.")
        center = Point(longitude, latitude, srid=4326)
    try:
        radius = float(request.query_params.get("radius_km", "50"))
    except ValueError:
        return _error("radius_km must be a number.")
    if radius <= 0 or radius > 500:
        return _error("radius_km must be greater than 0 and no more than 500.")

    active_farm_ids = Trip.objects.filter(
        status__in=ACTIVE_TRIP_STATUSES
    ).values("farm_id")
    jobs = Farm.objects.filter(status="posted").exclude(
        pk__in=active_farm_ids
    ).annotate(distance=Distance("location", center)).filter(
        distance__lte=D(km=radius)
    ).select_related("farmer__user").order_by("distance")
    return Response({
        "success": True,
        "jobs": [
            {
                **FarmDetailSerializer(farm).data,
                "distance_km": round(farm.distance.km, 2),
            }
            for farm in jobs
        ],
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def accept_job(request, pk):
    profile = _profile_for(request.user)
    if profile is None or profile.role != Profile.TRANSPORTER:
        return _error("Only transporters can accept jobs.", status.HTTP_403_FORBIDDEN)
    vehicle_id = request.data.get("vehicle_id")
    vehicle = Vehicle.objects.filter(owner=profile, is_available=True, pk=vehicle_id).first() if vehicle_id else _driver_vehicle(profile)
    if vehicle is None:
        return _error("No available vehicle was found. Register a vehicle or provide vehicle_id.")
    with transaction.atomic():
        vehicle = Vehicle.objects.select_for_update().filter(
            pk=vehicle.pk, owner=profile, is_available=True
        ).first()
        if vehicle is None:
            return _error("Vehicle is no longer available.", status.HTTP_409_CONFLICT)
        farm = Farm.objects.select_for_update().filter(pk=pk, status="posted").first()
        if farm is None:
            return _error("Harvest is unavailable or already assigned.", status.HTTP_409_CONFLICT)
        if vehicle.max_capacity < farm.harvest_quantity:
            return _error("Vehicle capacity is below the posted harvest quantity.", status.HTTP_400_BAD_REQUEST)
        if Trip.objects.select_for_update().filter(
            farm=farm, status__in=ACTIVE_TRIP_STATUSES
        ).exists():
            return _error("Harvest has already been accepted.", status.HTTP_409_CONFLICT)
        risk = get_weather_risk(farm.location, farm.harvest_date)
        scheduled_at = farm.pickup_time or timezone.make_aware(
            datetime.combine(farm.harvest_date, time(hour=8))
        )
        distance = Farm.objects.annotate(
            route_distance=Distance("location", vehicle.current_location)
        ).get(pk=farm.pk).route_distance
        distance_km = Decimal(str(distance.km)) if distance is not None else None
        trip = Trip.objects.create(
            farm=farm,
            vehicle=vehicle,
            status="PENDING",
            weather_risk_score=risk["risk_score"] or 0,
            scheduled_at=scheduled_at,
            estimated_distance_km=distance_km,
        )
        farm.status = "matched"
        farm.save(update_fields=["status", "updated_at"])
        vehicle.is_available = False
        vehicle.save(update_fields=["is_available", "last_updated"])
    notify_profile(
        farm.farmer, "Transporter accepted harvest",
        f"{profile.user.full_name} accepted your {farm.crop_name} harvest. Pickup: {scheduled_at}.",
        severity="success", farm=farm,
    )
    if risk["risk_score"] is not None and risk["risk_score"] >= 60:
        notify_profile(
            profile,
            "High weather risk on accepted job",
            f"The {farm.crop_name} harvest has a weather risk score of {risk['risk_score']}/100. "
            "Coordinate a safe pickup time with the farmer.",
            severity="high",
            farm=farm,
        )
    return Response(
        {"success": True, "trip_id": trip.pk, "trip_status": trip.get_status_display(), "weather": risk},
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def shipment_tracking(request, pk):
    trip = Trip.objects.select_related(
        "farm__farmer__user", "vehicle__owner__user"
    ).filter(pk=pk).first()
    profile = _profile_for(request.user)
    if trip is None or profile is None or not (
        trip.farm.farmer_id == profile.pk
        or (trip.vehicle_id and trip.vehicle.owner_id == profile.pk)
        or trip.farm.orders.filter(buyer=profile).exists()
    ):
        return _error("Shipment not found.", status.HTTP_404_NOT_FOUND)
    location = trip.vehicle.current_location if trip.vehicle_id else None
    return Response({
        "success": True,
        "trip_id": trip.pk,
        "status": trip.status,
        "status_display": trip.get_status_display(),
        "scheduled_at": trip.scheduled_at,
        "estimated_distance_km": trip.estimated_distance_km,
        "vehicle_location": {
            "lat": location.y, "lon": location.x,
        } if location else None,
        "farm": FarmDetailSerializer(trip.farm).data,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def market_listings(request):
    profile = _profile_for(request.user)
    if profile is None or profile.role != Profile.BUYER:
        return _error("Only buyer accounts can view market listings.", status.HTTP_403_FORBIDDEN)
    trips = Trip.objects.filter(
        status__in=["EN_ROUTE", "LOADING", "IN_TRANSIT"]
    ).select_related("farm__farmer__user", "vehicle")
    requested_status = request.query_params.get("status")
    if requested_status:
        normalized_status = requested_status.upper()
        if normalized_status not in ["EN_ROUTE", "LOADING", "IN_TRANSIT"]:
            return _error("status must be one of en_route, loading, or in_transit.")
        trips = trips.filter(status=normalized_status)
    city = request.query_params.get("city")
    if city:
        trips = trips.filter(farm__destination__icontains=city)
    return Response({
        "success": True,
        "listings": [
            {
                "trip_id": trip.pk,
                "farm": FarmDetailSerializer(trip.farm).data,
                "status": trip.status,
                "scheduled_at": trip.scheduled_at,
                "available_quantity": max(
                    Decimal("0"),
                    trip.farm.harvest_quantity
                    - (
                        trip.farm.orders.filter(
                            status__in=["placed", "confirmed", "fulfilled"]
                        ).aggregate(total=Sum("quantity"))["total"]
                        or Decimal("0")
                    ),
                ),
                "unit_price": None,
                "price_note": "No price has been published for this harvest.",
            }
            for trip in trips
        ],
    })


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def orders(request):
    profile = _profile_for(request.user)
    if profile is None or profile.role != Profile.BUYER:
        return _error("Only buyer accounts can access orders.", status.HTTP_403_FORBIDDEN)
    if request.method == "GET":
        return Response({"success": True, "orders": OrderSerializer(
            Order.objects.filter(buyer=profile).select_related("farm"), many=True
        ).data})
    serializer = OrderSerializer(data=request.data, context={"buyer": profile})
    serializer.is_valid(raise_exception=True)
    farm_id = serializer.validated_data["farm"].pk
    with transaction.atomic():
        farm = Farm.objects.select_for_update().get(pk=farm_id)
        if not farm.trips.filter(status__in=["EN_ROUTE", "LOADING", "IN_TRANSIT"]).exists():
            return _error("This harvest is not currently listed for sale.", status.HTTP_400_BAD_REQUEST)
        already_ordered = farm.orders.filter(
            status__in=["placed", "confirmed", "fulfilled"]
        ).aggregate(total=Sum("quantity"))["total"] or Decimal("0")
        if already_ordered + serializer.validated_data["quantity"] > farm.harvest_quantity:
            return _error("Requested amount exceeds the remaining listed quantity.", status.HTTP_400_BAD_REQUEST)
        order = serializer.save(farm=farm)
    notify_profile(
        order.farm.farmer, "Pre-order received",
        f"A buyer ordered {order.quantity} of your {order.farm.crop_name} harvest.",
        severity="success", farm=order.farm,
    )
    return Response({"success": True, "order": OrderSerializer(order).data}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def alerts(request):
    profile = _profile_for(request.user)
    if profile is None:
        return _error("Complete your profile before viewing alerts.", status.HTTP_403_FORBIDDEN)
    queryset = Alert.objects.filter(recipient=profile)
    unread_only = request.query_params.get("unread")
    if unread_only == "true":
        queryset = queryset.filter(is_read=False)
    return Response({"success": True, "alerts": AlertSerializer(queryset[:100], many=True).data})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def labor_requests(request):
    profile = _profile_for(request.user)
    if profile is None:
        return _error("Complete your profile before using labor services.", status.HTTP_403_FORBIDDEN)
    if request.method == "GET":
        if profile.role == Profile.FARMER:
            queryset = LaborRequest.objects.filter(farmer=profile)
        elif profile.role == Profile.LABORER:
            queryset = LaborRequest.objects.filter(status="open", start_date__gte=timezone.localdate())
        else:
            return _error("Only farmers and laborers can access labor requests.", status.HTTP_403_FORBIDDEN)
        return Response({"success": True, "labor_requests": LaborRequestSerializer(queryset, many=True).data})
    if profile.role != Profile.FARMER:
        return _error("Only farmers can post labor requests.", status.HTTP_403_FORBIDDEN)
    serializer = LaborRequestSerializer(data=request.data, context={"farmer": profile})
    serializer.is_valid(raise_exception=True)
    farm = serializer.validated_data.get("farm")
    if farm is not None and farm.farmer_id != profile.pk:
        return _error("You can only request labor for your own farm.", status.HTTP_403_FORBIDDEN)
    if serializer.validated_data["start_date"] < timezone.localdate():
        return _error("Labor start date cannot be in the past.")
    start_at = timezone.make_aware(datetime.combine(
        serializer.validated_data["start_date"],
        serializer.validated_data["start_time"],
    ))
    with transaction.atomic():
        request_obj = serializer.save()
        from .tasks import notify_laborers_before_harvest
        notify_laborers_before_harvest.apply_async(
            args=[request_obj.pk],
            eta=max(start_at - timedelta(hours=24), timezone.now()),
        )
    return Response(
        {"success": True, "labor_request": LaborRequestSerializer(request_obj).data},
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def accept_labor_request(request, pk):
    profile = _profile_for(request.user)
    if profile is None or profile.role != Profile.LABORER:
        return _error("Only laborer accounts can accept work.", status.HTTP_403_FORBIDDEN)
    with transaction.atomic():
        labor = LaborRequest.objects.select_for_update().filter(pk=pk, status="open").first()
        if labor is None:
            return _error("This labor request is no longer available.", status.HTTP_404_NOT_FOUND)
        if labor.accepted_workers.filter(pk=profile.pk).exists():
            return _error("You already accepted this request.", status.HTTP_409_CONFLICT)
        if labor.accepted_workers.count() >= labor.workers_needed:
            labor.status = "filled"
            labor.save(update_fields=["status"])
            return _error("This labor request has already been filled.", status.HTTP_409_CONFLICT)
        labor.accepted_workers.add(profile)
        if labor.accepted_workers.count() >= labor.workers_needed:
            labor.status = "filled"
            labor.save(update_fields=["status"])
    notify_profile(
        labor.farmer, "Laborer confirmed",
        f"{profile.user.full_name} accepted your labor request for {labor.start_date}.",
        severity="success", farm=labor.farm,
    )
    start_at = timezone.make_aware(datetime.combine(labor.start_date, labor.start_time))
    if start_at <= timezone.now() + timedelta(hours=24):
        notify_profile(
            profile,
            "Harvest work reminder",
            f"Your harvest work starts at {start_at:%Y-%m-%d %H:%M}.",
            severity="info",
            farm=labor.farm,
        )
    return Response({"success": True, "labor_request": LaborRequestSerializer(labor).data})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def voice_transcribe(request):
    api_key = getattr(settings, "OPENAI_API_KEY", "")
    audio = request.FILES.get("audio")
    if audio is None:
        return _error("Upload an audio file using the 'audio' field.")
    if audio.size > 25 * 1024 * 1024:
        return _error("Audio file must be no larger than 25 MB.")
    if not api_key:
        return _error("Voice transcription is not configured. Set OPENAI_API_KEY.", status.HTTP_503_SERVICE_UNAVAILABLE)
    try:
        response = requests.post(
            "https://api.openai.com/v1/audio/transcriptions",
            headers={"Authorization": f"Bearer {api_key}"},
            files={"file": (audio.name, audio, audio.content_type or "application/octet-stream")},
            data={"model": "whisper-1"},
            timeout=60,
        )
        response.raise_for_status()
        transcript = response.json()["text"]
    except (requests.RequestException, KeyError, ValueError):
        logger.exception("OpenAI audio transcription request failed")
        return _error("Voice transcription provider failed. Please try again.", status.HTTP_502_BAD_GATEWAY)
    parsed = _parse_harvest_transcript(transcript)
    return Response({"success": True, "text": transcript, "parsed": parsed})


def _parse_harvest_transcript(text):
    lowered = text.lower()
    crops = [
        "tomatoes", "tomato", "maize", "corn", "yam", "cassava",
        "pepper", "plantain", "groundnut", "rice", "beans",
    ]
    crop = next((name for name in crops if re.search(rf"\b{re.escape(name)}\b", lowered)), None)
    place_match = re.search(r"\b(?:at|in|from)\s+([A-Za-z][A-Za-z .'-]{1,60})", text, re.I)
    harvest_date = None
    if "tomorrow" in lowered:
        harvest_date = timezone.localdate() + timedelta(days=1)
    elif "today" in lowered:
        harvest_date = timezone.localdate()
    days_match = re.search(r"\bin\s+(\d{1,2})\s+days?\b", lowered)
    if days_match:
        harvest_date = timezone.localdate() + timedelta(days=int(days_match.group(1)))
    weekdays = {
        "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
        "friday": 4, "saturday": 5, "sunday": 6,
    }
    for day_name, weekday in weekdays.items():
        if day_name in lowered:
            offset = (weekday - timezone.localdate().weekday()) % 7 or 7
            harvest_date = timezone.localdate() + timedelta(days=offset)
            break
    date_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if date_match:
        harvest_date = parse_date(date_match.group(1))
    quantity_match = re.search(r"\b(\d+(?:\.\d+)?)\s*(bags?|baskets?|tonnes?|tons?|crates?)\b", lowered)
    return {
        "crop_name": crop.title() if crop else None,
        "location_name": place_match.group(1).strip(" .") if place_match else None,
        "harvest_date": harvest_date.isoformat() if harvest_date else None,
        "quantity": quantity_match.group(1) if quantity_match else None,
        "quantity_unit": quantity_match.group(2) if quantity_match else None,
    }


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def cooperatives(request):
    profile = _profile_for(request.user)
    if profile is None:
        return _error("Complete your profile before using cooperative services.", status.HTTP_403_FORBIDDEN)
    if request.method == "GET":
        queryset = Cooperative.objects.filter(owner=profile) | Cooperative.objects.filter(members=profile)
        return Response({"success": True, "cooperatives": CooperativeSerializer(queryset.distinct(), many=True).data})
    if profile.role != Profile.COOPERATIVE:
        return _error("Only cooperative accounts can create a cooperative.", status.HTTP_403_FORBIDDEN)
    serializer = CooperativeSerializer(data=request.data, context={"owner": profile})
    serializer.is_valid(raise_exception=True)
    cooperative = serializer.save()
    return Response({"success": True, "cooperative": CooperativeSerializer(cooperative).data}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def join_cooperative(request, pk):
    profile = _profile_for(request.user)
    if profile is None or profile.role != Profile.FARMER:
        return _error("Only farmer accounts can join cooperatives.", status.HTTP_403_FORBIDDEN)
    cooperative = Cooperative.objects.filter(pk=pk).first()
    if cooperative is None:
        return _error("Cooperative not found.", status.HTTP_404_NOT_FOUND)
    cooperative.members.add(profile)
    return Response({"success": True, "message": "You joined the cooperative."})


@api_view(["POST"])
@permission_classes([])
def ussd_callback(request):
    expected_token = getattr(settings, "USSD_CALLBACK_TOKEN", "")
    if not expected_token or request.headers.get("X-USSD-Token") != expected_token:
        return HttpResponse("END USSD service is not configured.", status=503, content_type="text/plain")
    text = request.data.get("text", "")
    segments = text.split("*") if text else []
    phone = request.data.get("phoneNumber") or request.data.get("phone_number")
    if not phone:
        return HttpResponse("END Phone number is required.", content_type="text/plain")
    normalized_phone = phone.strip().replace(" ", "")
    if normalized_phone.startswith("0"):
        normalized_phone = "+234" + normalized_phone[1:]
    profile = Profile.objects.filter(phone=normalized_phone).select_related("user").first()
    if profile is None:
        profile = Profile.objects.filter(user__phone=normalized_phone).select_related("user").first()
    if profile is None or profile.role != Profile.TRANSPORTER:
        return HttpResponse(
            "END Register a transporter account with this phone number first.",
            content_type="text/plain",
        )

    vehicle = _driver_vehicle(profile)
    if not segments:
        response = "CON HarvestLink Driver\n1. Nearby harvest jobs\n2. Update location (lat*lon)"
    elif segments[0] == "1":
        if vehicle is None:
            response = "END Register an available truck in the app before using USSD matching."
        elif len(segments) == 1:
            jobs = Farm.objects.filter(status="posted").annotate(
                distance=Distance("location", vehicle.current_location)
            ).filter(distance__lte=D(km=50)).order_by("distance")[:3]
            if not jobs:
                response = "END No harvest jobs within 50 km."
            else:
                lines = ["CON Nearby jobs (reply 1*n to accept):"]
                for index, farm in enumerate(jobs, start=1):
                    lines.append(f"{index}. {farm.crop_name} {farm.harvest_quantity} {farm.destination}")
                response = "\n".join(lines)
        elif len(segments) == 2 and segments[1].isdigit():
            jobs = list(Farm.objects.filter(status="posted").annotate(
                distance=Distance("location", vehicle.current_location)
            ).filter(distance__lte=D(km=50)).order_by("distance")[:3])
            index = int(segments[1]) - 1
            if index < 0 or index >= len(jobs):
                response = "END Invalid job selection."
            elif vehicle.max_capacity < jobs[index].harvest_quantity:
                response = "END Your truck capacity is too small for this harvest."
            else:
                farm = jobs[index]
                risk = get_weather_risk(farm.location, farm.harvest_date)
                scheduled_at = farm.pickup_time or timezone.make_aware(
                    datetime.combine(farm.harvest_date, time(hour=8))
                )
                with transaction.atomic():
                    locked_farm = Farm.objects.select_for_update().filter(
                        pk=farm.pk, status="posted"
                    ).first()
                    locked_vehicle = Vehicle.objects.select_for_update().filter(
                        pk=vehicle.pk, is_available=True
                    ).first()
                    if locked_farm is None or locked_vehicle is None:
                        response = "END Job or truck is no longer available."
                    else:
                        Trip.objects.create(
                            farm=locked_farm,
                            vehicle=locked_vehicle,
                            weather_risk_score=risk["risk_score"] or 0,
                            scheduled_at=scheduled_at,
                        )
                        locked_farm.status = "matched"
                        locked_farm.save(update_fields=["status", "updated_at"])
                        locked_vehicle.is_available = False
                        locked_vehicle.save(update_fields=["is_available", "last_updated"])
                        response = f"END Accepted {locked_farm.crop_name}. Farmer will be notified."
                if response.startswith("END Accepted"):
                    notify_profile(
                        farm.farmer, "Transporter accepted harvest",
                        f"{profile.user.full_name} accepted your {farm.crop_name} harvest. Pickup: {scheduled_at}.",
                        severity="success", farm=farm,
                    )
        else:
            response = "END Enter a valid job number."
    elif segments[0] == "2":
        if len(segments) == 1:
            response = "CON Enter your location as latitude*longitude."
        elif len(segments) == 3:
            try:
                lat, lon = float(segments[1]), float(segments[2])
            except ValueError:
                response = "END Coordinates must be numbers."
            else:
                if not -90 <= lat <= 90 or not -180 <= lon <= 180:
                    response = "END Coordinates are outside valid ranges."
                elif vehicle is None:
                    response = "END Register an available truck in the app first."
                else:
                    vehicle.current_location = Point(lon, lat, srid=4326)
                    vehicle.save(update_fields=["current_location", "last_updated"])
                    response = "END Truck location updated."
        else:
            response = "END Invalid location input."
    else:
        response = "END Thank you for using HarvestLink."
    return HttpResponse(response, content_type="text/plain")
