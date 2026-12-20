# SPDX-License-Identifier: AGPL-3.0-or-later
"""FilterSet tests against a real DB (no mocks): FK-id scoping, choice filters, and search()."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.test import TestCase
from netbox_services.orm import all_of, manager

from netbox_pki.choices import (
    CATypeChoices,
    CertStatusChoices,
    ChallengeTypeChoices,
    DnsProviderChoices,
    KeyAlgorithmChoices,
)
from netbox_pki.filtersets import (
    ACMEAccountFilterSet,
    PkiCertificateAuthorityFilterSet,
    PkiCertificateFilterSet,
)
from netbox_pki.models import ACMEAccount, PkiCertificate, PkiCertificateAuthority

if TYPE_CHECKING:
    from django.db.models import QuerySet


class PkiCertificateAuthorityFilterSetTest(TestCase):
    ca1: PkiCertificateAuthority
    ca2: PkiCertificateAuthority

    queryset: QuerySet[PkiCertificateAuthority] = all_of(PkiCertificateAuthority)

    @classmethod
    def setUpTestData(cls) -> None:
        cls.ca1 = manager(PkiCertificateAuthority).create(
            name="le", ca_type=CATypeChoices.ACME, acme_directory_url="https://acme.le/dir"
        )
        cls.ca2 = manager(PkiCertificateAuthority).create(
            name="corp-root", ca_type=CATypeChoices.INTERNAL, trust_refid="0e2133fa11ca0"
        )

    def test_trust_refid(self) -> None:
        qs = PkiCertificateAuthorityFilterSet({"trust_refid": ["0e2133fa11ca0"]}, self.queryset).qs
        self.assertEqual(list(qs), [self.ca2])

    def test_ca_type(self) -> None:
        self.assertEqual(PkiCertificateAuthorityFilterSet({"ca_type": ["acme"]}, self.queryset).qs.count(), 1)

    def test_search(self) -> None:
        self.assertEqual(PkiCertificateAuthorityFilterSet({"q": "corp"}, self.queryset).qs.count(), 1)


class ACMEAccountFilterSetTest(TestCase):
    ca1: PkiCertificateAuthority
    ca2: PkiCertificateAuthority

    @classmethod
    def setUpTestData(cls) -> None:
        cls.ca1 = manager(PkiCertificateAuthority).create(name="acme1", ca_type=CATypeChoices.ACME)
        cls.ca2 = manager(PkiCertificateAuthority).create(name="acme2", ca_type=CATypeChoices.ACME)
        manager(ACMEAccount).bulk_create(
            [
                ACMEAccount(ca=cls.ca1, contact_email="a@example.com", account_key_ref="pki/a"),
                ACMEAccount(ca=cls.ca1, contact_email="b@example.com", account_key_ref="pki/b"),
                ACMEAccount(ca=cls.ca2, contact_email="c@example.com", account_key_ref="pki/c"),
            ]
        )

    def test_ca_scope(self) -> None:
        qs = all_of(ACMEAccount)
        self.assertEqual(ACMEAccountFilterSet({"ca_id": [self.ca1.pk]}, qs).qs.count(), 2)

    def test_search(self) -> None:
        self.assertEqual(ACMEAccountFilterSet({"q": "c@example.com"}, all_of(ACMEAccount)).qs.count(), 1)


class PkiCertificateFilterSetTest(TestCase):
    ca: PkiCertificateAuthority

    @classmethod
    def setUpTestData(cls) -> None:
        cls.ca = manager(PkiCertificateAuthority).create(name="int", ca_type=CATypeChoices.INTERNAL)
        manager(PkiCertificate).bulk_create(
            [
                PkiCertificate(
                    common_name="alpha.example.com",
                    ca=cls.ca,
                    key_ref="pki/1",
                    status=CertStatusChoices.ACTIVE,
                    key_algorithm=KeyAlgorithmChoices.RSA2048,
                ),
                PkiCertificate(
                    common_name="beta.example.com",
                    ca=cls.ca,
                    key_ref="pki/2",
                    status=CertStatusChoices.EXPIRED,
                    sans=["www.beta.example.com"],
                ),
                PkiCertificate(
                    common_name="gamma.example.com",
                    ca=cls.ca,
                    key_ref="pki/3",
                    status=CertStatusChoices.ACTIVE,
                    challenge_type=ChallengeTypeChoices.DNS01,
                    dns_provider=DnsProviderChoices.CLOUDFLARE,
                ),
            ]
        )

    def test_ca_scope(self) -> None:
        self.assertEqual(
            PkiCertificateFilterSet({"ca_id": [self.ca.pk]}, all_of(PkiCertificate)).qs.count(),
            3,
        )

    def test_status(self) -> None:
        self.assertEqual(
            PkiCertificateFilterSet({"status": ["active"]}, all_of(PkiCertificate)).qs.count(),
            2,
        )

    def test_dns_provider(self) -> None:
        qs = PkiCertificateFilterSet({"dns_provider": ["cloudflare"]}, all_of(PkiCertificate)).qs
        self.assertEqual([c.common_name for c in qs], ["gamma.example.com"])

    def test_key_algorithm(self) -> None:
        self.assertEqual(
            PkiCertificateFilterSet({"key_algorithm": ["rsa2048"]}, all_of(PkiCertificate)).qs.count(),
            1,
        )

    def test_search_common_name(self) -> None:
        self.assertEqual(PkiCertificateFilterSet({"q": "gamma"}, all_of(PkiCertificate)).qs.count(), 1)

    def test_search_san(self) -> None:
        self.assertEqual(PkiCertificateFilterSet({"q": "www.beta"}, all_of(PkiCertificate)).qs.count(), 1)
