import random
import string
from django.db import models
from django.utils import timezone
from datetime import timedelta
from .models import User


class OTP(models.Model):
    """
    One-Time Password for phone number verification.
    Expires after 10 minutes. Max 5 attempts before lockout.
    """

    user       = models.ForeignKey(User, on_delete=models.CASCADE, related_name="otps")
    code       = models.CharField(max_length=6)
    is_used    = models.BooleanField(default=False)
    attempts   = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    EXPIRY_MINUTES = 10
    MAX_ATTEMPTS   = 5

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"OTP for {self.user.phone} — {'used' if self.is_used else 'active'}"

    @classmethod
    def generate(cls, user):
        """Invalidate old OTPs and create a fresh one."""
        cls.objects.filter(user=user, is_used=False).update(is_used=True)
        code = "".join(random.choices(string.digits, k=6))
        return cls.objects.create(user=user, code=code)

    @property
    def is_expired(self):
        return timezone.now() > self.created_at + timedelta(minutes=self.EXPIRY_MINUTES)

    @property
    def is_locked(self):
        return self.attempts >= self.MAX_ATTEMPTS

    def verify(self, submitted_code):
        """
        Returns (success: bool, error_message: str | None)
        """
        if self.is_used:
            return False, "This OTP has already been used."
        if self.is_expired:
            return False, "OTP expired. Request a new one."
        if self.is_locked:
            return False, "Too many attempts. Request a new OTP."

        self.attempts += 1
        self.save(update_fields=["attempts"])

        if self.code != submitted_code:
            remaining = self.MAX_ATTEMPTS - self.attempts
            return False, f"Wrong code. {remaining} attempt(s) left."

        self.is_used = True
        self.save(update_fields=["is_used"])
        return True, None