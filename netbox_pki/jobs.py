# SPDX-License-Identifier: AGPL-3.0-or-later
"""Daily notice for certificates that weren't renewed in time, in three stages: renewal due (``renew_before_days``
before ``not_after``), seven days left, expired. Each stage notifies once; a renewed certificate has a later
``not_after`` and drops out. Notices go to netbox-services' notice group."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

from core.choices import JobIntervalChoices
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from netbox.events import EVENT_TYPE_KIND_DANGER, EVENT_TYPE_KIND_WARNING, EventType
from netbox.jobs import JobRunner, system_job
from netbox_services.notices import notify_once

from .choices import CertStatusChoices
from .models import PkiCertificate

if TYPE_CHECKING:
    from datetime import datetime

RENEWAL_DUE = "netbox_pki.certificate_renewal_due"
EXPIRES_SOON = "netbox_pki.certificate_expires_soon"
EXPIRED = "netbox_pki.certificate_expired"
LAST_WEEK = timedelta(days=7)


def register_event_types() -> None:
    EventType(RENEWAL_DUE, _("Certificate renewal due"), EVENT_TYPE_KIND_WARNING).register()
    EventType(EXPIRES_SOON, _("Certificate expires within 7 days"), EVENT_TYPE_KIND_DANGER).register()
    EventType(EXPIRED, _("Certificate expired"), EVENT_TYPE_KIND_DANGER).register()


def stage(certificate: PkiCertificate, now: datetime) -> tuple[str, datetime] | None:
    """The certificate's notice stage at ``now`` and when that stage began, or None when nothing is due."""
    end = certificate.not_after
    if end is None:
        return None
    for event, begins in (
        (EXPIRED, end),
        (EXPIRES_SOON, end - LAST_WEEK),
        (RENEWAL_DUE, end - timedelta(days=certificate.renew_before_days)),
    ):
        if now >= begins:
            return event, begins
    return None


def notify_expiring_certificates(now: datetime) -> int:
    """Notify about every certificate, revoked ones aside, that is in a stage at ``now``. Returns notifications sent."""
    sent = 0
    certificates = PkiCertificate.objects.filter(not_after__isnull=False).exclude(status=CertStatusChoices.REVOKED)
    for certificate in certificates:
        if found := stage(certificate, now):
            sent += notify_once(certificate, *found)
    return sent


@system_job(interval=JobIntervalChoices.INTERVAL_DAILY)
class CertificateNoticeJob(JobRunner):
    class Meta:
        name = "Certificate expiry notices"

    def run(self, *args: Any, **kwargs: Any) -> None:
        del args, kwargs
        self.logger.info("Sent %d notifications", notify_expiring_certificates(timezone.now()))
