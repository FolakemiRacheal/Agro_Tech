from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from logistics.models import Trip
from .models import Alert, Farm, LaborRequest
from .notifications import notify_profile
from .weather import get_weather_risk

@shared_task
def refresh_active_harvest_weather():
    active_farms = Farm.objects.filter(status__in=["posted", "matched", "in_transit"])
    updated = 0
    for farm in active_farms.iterator():
        weather = get_weather_risk(farm.location, farm.harvest_date)
        score = weather["risk_score"]
        if score is None:
            continue
        Trip.objects.filter(
            farm=farm, status__in=["PENDING", "EN_ROUTE", "LOADING", "IN_TRANSIT"]
        ).update(weather_risk_score=score, updated_at=timezone.now())
        updated += 1
        recent_alert = Alert.objects.filter(
            recipient=farm.farmer,
            related_farm=farm,
            title="High weather risk",
            created_at__gte=timezone.now() - timedelta(hours=6),
        ).exists()
        if score >= 60 and not recent_alert:
            notify_profile(
                farm.farmer,
                "High weather risk",
                f"Weather risk for your {farm.crop_name} harvest is {score}/100. "
                "Check the HarvestLink app and contact your transporter.",
                severity="high",
                farm=farm,
            )
    return {"updated_farms": updated}


@shared_task
def notify_laborers_before_harvest(labor_request_id):
    labor_request = LaborRequest.objects.filter(
        pk=labor_request_id, status__in=["open", "filled"]
    ).prefetch_related("accepted_workers__user").first()
    if labor_request is None:
        return {"workers_notified": 0}
    notified = 0
    for worker in labor_request.accepted_workers.all():
        message = (
            f"Reminder: your harvest work starts tomorrow ({labor_request.start_date}) in "
            f"{labor_request.farmer.lga or labor_request.farmer.state or 'your area'}."
        )
        if Alert.objects.filter(
            recipient=worker,
            title="Harvest work tomorrow",
            related_farm=labor_request.farm,
            message=message,
        ).exists():
            continue
        notify_profile(worker, "Harvest work tomorrow", message, severity="info", farm=labor_request.farm)
        notified += 1
    return {"workers_notified": notified}
