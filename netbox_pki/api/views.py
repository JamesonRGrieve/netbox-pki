# SPDX-License-Identifier: AGPL-3.0-or-later
from __future__ import annotations

from typing import TYPE_CHECKING

from netbox.api.viewsets import NetBoxModelViewSet

from .. import filtersets
from ..models import ACMEAccount, PkiCertificate, PkiCertificateAssignment, PkiCertificateAuthority
from .serializers import (
    ACMEAccountSerializer,
    PkiCertificateAssignmentSerializer,
    PkiCertificateAuthoritySerializer,
    PkiCertificateSerializer,
)

if TYPE_CHECKING:
    from django.db.models import QuerySet
    from rest_framework.serializers import BaseSerializer


class PkiCertificateAuthorityViewSet(NetBoxModelViewSet):
    queryset: QuerySet[PkiCertificateAuthority] = PkiCertificateAuthority.objects.prefetch_related("tags")
    serializer_class: type[BaseSerializer] | None = PkiCertificateAuthoritySerializer
    filterset_class = filtersets.PkiCertificateAuthorityFilterSet


class ACMEAccountViewSet(NetBoxModelViewSet):
    queryset: QuerySet[ACMEAccount] = ACMEAccount.objects.prefetch_related("ca", "tags")
    serializer_class: type[BaseSerializer] | None = ACMEAccountSerializer
    filterset_class = filtersets.ACMEAccountFilterSet


class PkiCertificateViewSet(NetBoxModelViewSet):
    queryset: QuerySet[PkiCertificate] = PkiCertificate.objects.prefetch_related(
        "ca", "acme_account", "service_instance", "tags"
    )
    serializer_class: type[BaseSerializer] | None = PkiCertificateSerializer
    filterset_class = filtersets.PkiCertificateFilterSet


class PkiCertificateAssignmentViewSet(NetBoxModelViewSet):
    queryset: QuerySet[PkiCertificateAssignment] = PkiCertificateAssignment.objects.prefetch_related(
        "certificate", "assigned_object_type", "assigned_object", "tags"
    )
    serializer_class: type[BaseSerializer] | None = PkiCertificateAssignmentSerializer
    filterset_class = filtersets.PkiCertificateAssignmentFilterSet
