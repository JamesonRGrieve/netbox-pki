# SPDX-License-Identifier: AGPL-3.0-or-later
from __future__ import annotations

from datetime import timedelta
from typing import Any

import django_filters
from dcim.models import Device
from django.contrib.contenttypes.models import ContentType
from django.db.models import DateTimeField, ExpressionWrapper, F, Q, QuerySet
from django.utils import timezone
from netbox.filtersets import NetBoxModelFilterSet
from utilities.filters import ContentTypeFilter
from virtualization.models import VirtualMachine

from .choices import (
    AssignmentRoleChoices,
    CATypeChoices,
    CertStatusChoices,
    ChallengeTypeChoices,
    DnsProviderChoices,
    KeyAlgorithmChoices,
)
from .models import ACMEAccount, PkiCertificate, PkiCertificateAssignment, PkiCertificateAuthority

# Explicit FK filters: django-filter does NOT derive `<fk>_id` from a bare FK in Meta.fields, so
# `?ca_id=` would be silently ignored. NetBox convention is `<fk>_id` (by PK) + `<fk>` (name).


class PkiCertificateAuthorityFilterSet(NetBoxModelFilterSet):
    ca_type: django_filters.MultipleChoiceFilter = django_filters.MultipleChoiceFilter(choices=CATypeChoices)

    class Meta:
        model = PkiCertificateAuthority
        fields: tuple[str, ...] = ("id", "name", "acme_directory_url", "contact_email", "ca_cert_ref", "trust_refid")

    def search(
        self, queryset: QuerySet[PkiCertificateAuthority], name: str, value: str
    ) -> QuerySet[PkiCertificateAuthority]:
        return queryset.filter(
            Q(name__icontains=value) | Q(contact_email__icontains=value) | Q(acme_directory_url__icontains=value)
        )


class ACMEAccountFilterSet(NetBoxModelFilterSet):
    ca_id: django_filters.ModelMultipleChoiceFilter = django_filters.ModelMultipleChoiceFilter(
        field_name="ca", queryset=PkiCertificateAuthority.objects.all(), label="CA (ID)"
    )
    ca: django_filters.ModelMultipleChoiceFilter = django_filters.ModelMultipleChoiceFilter(
        field_name="ca__name",
        to_field_name="name",
        queryset=PkiCertificateAuthority.objects.all(),
        label="CA (name)",
    )

    class Meta:
        model = ACMEAccount
        fields: tuple[str, ...] = ("id", "contact_email", "account_key_ref", "eab_kid", "directory_url")

    def search(self, queryset: QuerySet[ACMEAccount], name: str, value: str) -> QuerySet[ACMEAccount]:
        return queryset.filter(
            Q(contact_email__icontains=value) | Q(ca__name__icontains=value) | Q(eab_kid__icontains=value)
        )


class PkiCertificateFilterSet(NetBoxModelFilterSet):
    ca_id: django_filters.ModelMultipleChoiceFilter = django_filters.ModelMultipleChoiceFilter(
        field_name="ca", queryset=PkiCertificateAuthority.objects.all(), label="CA (ID)"
    )
    ca: django_filters.ModelMultipleChoiceFilter = django_filters.ModelMultipleChoiceFilter(
        field_name="ca__name",
        to_field_name="name",
        queryset=PkiCertificateAuthority.objects.all(),
        label="CA (name)",
    )
    acme_account_id: django_filters.ModelMultipleChoiceFilter = django_filters.ModelMultipleChoiceFilter(
        field_name="acme_account", queryset=ACMEAccount.objects.all(), label="ACME account (ID)"
    )
    key_algorithm: django_filters.MultipleChoiceFilter = django_filters.MultipleChoiceFilter(
        choices=KeyAlgorithmChoices
    )
    challenge_type: django_filters.MultipleChoiceFilter = django_filters.MultipleChoiceFilter(
        choices=ChallengeTypeChoices
    )
    dns_provider: django_filters.MultipleChoiceFilter = django_filters.MultipleChoiceFilter(choices=DnsProviderChoices)
    status: django_filters.MultipleChoiceFilter = django_filters.MultipleChoiceFilter(choices=CertStatusChoices)
    renewal_due: django_filters.BooleanFilter = django_filters.BooleanFilter(
        method="filter_renewal_due", label="Renewal due"
    )

    class Meta:
        model = PkiCertificate
        fields: tuple[str, ...] = (
            "id",
            "common_name",
            "auto_renew",
            "renew_before_days",
            "key_ref",
            "cert_ref",
            "service_instance_id",
        )

    def search(self, queryset: QuerySet[PkiCertificate], name: str, value: str) -> QuerySet[PkiCertificate]:
        return queryset.filter(
            Q(common_name__icontains=value) | Q(sans__icontains=value) | Q(ca__name__icontains=value)
        )

    def filter_renewal_due(
        self, queryset: QuerySet[PkiCertificate], name: str, value: bool
    ) -> QuerySet[PkiCertificate]:
        """Yes: certificates the daily notice warns about (inside their renewal window or expired, revoked ones
        aside). No: the rest."""
        renew_from = ExpressionWrapper(
            F("not_after") - F("renew_before_days") * timedelta(days=1), output_field=DateTimeField()
        )
        due = queryset.exclude(status=CertStatusChoices.REVOKED).alias(renew_from=renew_from)
        due = due.filter(not_after__isnull=False, renew_from__lte=timezone.now())
        return due if value else queryset.exclude(pk__in=due.values("pk"))


class PkiCertificateAssignmentFilterSet(NetBoxModelFilterSet):
    certificate_id: django_filters.ModelMultipleChoiceFilter = django_filters.ModelMultipleChoiceFilter(
        field_name="certificate", queryset=PkiCertificate.objects.all(), label="Certificate (ID)"
    )
    assigned_object_type: ContentTypeFilter = ContentTypeFilter()
    device_id: django_filters.ModelMultipleChoiceFilter = django_filters.ModelMultipleChoiceFilter(
        method="filter_object", queryset=Device.objects.all(), label="Device (ID)"
    )
    virtual_machine_id: django_filters.ModelMultipleChoiceFilter = django_filters.ModelMultipleChoiceFilter(
        method="filter_object", queryset=VirtualMachine.objects.all(), label="Virtual machine (ID)"
    )
    role: django_filters.MultipleChoiceFilter = django_filters.MultipleChoiceFilter(choices=AssignmentRoleChoices)
    dns_provider: django_filters.MultipleChoiceFilter = django_filters.MultipleChoiceFilter(choices=DnsProviderChoices)

    class Meta:
        model = PkiCertificateAssignment
        fields: tuple[str, ...] = ("id", "assigned_object_id", "fully_managed", "acme_email")

    def filter_object(
        self, queryset: QuerySet[PkiCertificateAssignment], name: str, value: list[Any]
    ) -> QuerySet[PkiCertificateAssignment]:
        if not value:
            return queryset
        object_type = ContentType.objects.get_for_model(value[0])
        return queryset.filter(assigned_object_type=object_type, assigned_object_id__in=[o.pk for o in value])

    def search(
        self, queryset: QuerySet[PkiCertificateAssignment], name: str, value: str
    ) -> QuerySet[PkiCertificateAssignment]:
        return queryset.filter(Q(certificate__common_name__icontains=value) | Q(acme_email__icontains=value))
