# SPDX-License-Identifier: AGPL-3.0-or-later
"""Certificate expiry notices against a real database (no mocks): the three stages, once each, and the daily job."""

from __future__ import annotations

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone
from extras.models import Notification, NotificationGroup
from netbox.events import get_event_type
from netbox_services.notices import DEFAULT_GROUP
from users.models import User

from netbox_pki.choices import CATypeChoices, CertStatusChoices
from netbox_pki.jobs import (
    EXPIRED,
    EXPIRES_SOON,
    RENEWAL_DUE,
    CertificateNoticeJob,
    notify_expiring_certificates,
    stage,
)
from netbox_pki.models import PkiCertificate

from .test_models import make_ca, make_cert


class CertificateNoticeTest(TestCase):
    user: User
    cert: PkiCertificate

    @classmethod
    def setUpTestData(cls) -> None:
        cls.user = User.objects.create_user(username="ops")
        NotificationGroup.objects.create(name=DEFAULT_GROUP).users.add(cls.user)
        cls.cert = make_cert(make_ca("internal", CATypeChoices.INTERNAL), renew_before_days=30)

    def ends_in(self, days: float) -> None:
        PkiCertificate.objects.filter(pk=self.cert.pk).update(not_after=timezone.now() + timedelta(days=days))
        self.cert.refresh_from_db()

    def held(self) -> list[str]:
        return list(Notification.objects.filter(user=self.user).values_list("event_type", flat=True))

    def test_stages(self) -> None:
        now = timezone.now()
        self.assertIsNone(stage(self.cert, now))
        self.ends_in(40)
        self.assertIsNone(stage(self.cert, timezone.now()))
        for days, event in ((20, RENEWAL_DUE), (3, EXPIRES_SOON), (-1, EXPIRED)):
            self.ends_in(days)
            found = stage(self.cert, timezone.now())
            assert found is not None
            self.assertEqual(found[0], event)

    def test_a_short_renewal_window_goes_straight_to_the_last_week(self) -> None:
        PkiCertificate.objects.filter(pk=self.cert.pk).update(renew_before_days=5)
        self.ends_in(6)
        found = stage(self.cert, timezone.now())
        assert found is not None
        self.assertEqual(found[0], EXPIRES_SOON)

    def test_each_stage_notifies_once_and_replaces_the_last(self) -> None:
        self.ends_in(20)
        self.assertEqual(notify_expiring_certificates(timezone.now()), 1)
        self.assertEqual(notify_expiring_certificates(timezone.now()), 0)
        self.assertEqual(self.held(), [RENEWAL_DUE])
        self.ends_in(3)
        self.assertEqual(notify_expiring_certificates(timezone.now()), 1)
        self.assertEqual(self.held(), [EXPIRES_SOON])
        self.ends_in(-1)
        self.assertEqual(notify_expiring_certificates(timezone.now()), 1)
        self.assertEqual(self.held(), [EXPIRED])

    def test_renewed_and_revoked_certificates_are_quiet(self) -> None:
        self.ends_in(90)
        self.assertEqual(notify_expiring_certificates(timezone.now()), 0)
        self.ends_in(-1)
        PkiCertificate.objects.filter(pk=self.cert.pk).update(status=CertStatusChoices.REVOKED)
        self.assertEqual(notify_expiring_certificates(timezone.now()), 0)
        self.assertEqual(self.held(), [])

    def test_event_types_and_daily_job_are_registered(self) -> None:
        for name, kind in ((RENEWAL_DUE, "warning"), (EXPIRES_SOON, "danger"), (EXPIRED, "danger")):
            event = get_event_type(name)
            assert event is not None
            self.assertEqual(event.kind, kind)
        self.assertEqual(CertificateNoticeJob.name, "Certificate expiry notices")

    def test_job_run_sends_the_notices(self) -> None:
        self.ends_in(-1)
        job = CertificateNoticeJob.enqueue(immediate=True)
        job.refresh_from_db()
        self.assertEqual(job.status, "completed")
        self.assertEqual(self.held(), [EXPIRED])
