import logging

import requests
from django.conf import settings

from .models import Alert

logger = logging.getLogger(__name__)


def notify_profile(profile, title, message, severity="info", farm=None):
    alert = Alert.objects.create(
        recipient=profile,
        title=title,
        message=message,
        severity=severity,
        related_farm=farm,
    )
    api_key = getattr(settings, "TERMII_API_KEY", "")
    sender_id = getattr(settings, "TERMII_SENDER_ID", "")
    if not api_key or not profile.phone:
        return alert

    try:
        response = requests.post(
            "https://api.ng.termii.com/api/sms/send",
            json={
                "api_key": api_key,
                "to": profile.phone,
                "from": sender_id or "HarvestLink",
                "sms": message[:480],
                "type": "plain",
                "channel": "generic",
            },
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException:
        logger.exception("Could not send SMS alert to profile %s", profile.pk)
    return alert
