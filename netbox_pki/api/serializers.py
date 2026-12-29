# SPDX-License-Identifier: AGPL-3.0-or-later
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from django.contrib.contenttypes.models import ContentType
from drf_spectacular.utils import extend_schema_field
from netbox.api.fields import ContentTypeField
from netbox.api.serializers import NetBoxModelSerializer
from netbox_services.api.serializers import ServiceInstanceSerializer
from rest_framework import serializers

from ..models import ACMEAccount, PkiCertificate, PkiCertificateAssignment, PkiCertificateAuthority

if TYPE_CHECKING:
    from rest_framework.fields import Field


class PkiCertificateAuthoritySerializer(NetBoxModelSerializer):
    url: Any = serializers.HyperlinkedIdentityField(
        view_name="plugins-api:netbox_pki-api:pkicertificateauthority-detail"
    )

    class Meta:
        model = PkiCertificateAuthority
        fields: tuple[str, ...] = (
            "id",
            "url",
            "display",
            "name",
            "ca_type",
            "acme_directory_url",
            "contact_email",
            "ca_cert_ref",
            "trust_refid",
            "tags",
            "custom_fields",
            "created",
            "last_updated",
        )
        brief_fields: tuple[str, ...] = ("id", "url", "display", "name", "ca_type")


class ACMEAccountSerializer(NetBoxModelSerializer):
    url: Any = serializers.HyperlinkedIdentityField(view_name="plugins-api:netbox_pki-api:acmeaccount-detail")
    ca: PkiCertificateAuthoritySerializer = PkiCertificateAuthoritySerializer(nested=True)

    class Meta:
        model = ACMEAccount
        fields: tuple[str, ...] = (
            "id",
            "url",
            "display",
            "ca",
            "contact_email",
            "account_key_ref",
            "eab_kid",
            "eab_hmac_ref",
            "directory_url",
            "tags",
            "custom_fields",
            "created",
            "last_updated",
        )
        brief_fields: tuple[str, ...] = ("id", "url", "display", "ca", "contact_email")


class PkiCertificateSerializer(NetBoxModelSerializer):
    url: Any = serializers.HyperlinkedIdentityField(view_name="plugins-api:netbox_pki-api:pkicertificate-detail")
    ca: PkiCertificateAuthoritySerializer = PkiCertificateAuthoritySerializer(nested=True)
    acme_account: ACMEAccountSerializer = ACMEAccountSerializer(nested=True, required=False, allow_null=True)
    service_instance: ServiceInstanceSerializer = ServiceInstanceSerializer(
        nested=True, required=False, allow_null=True
    )
    is_expiring: serializers.Field[Any, Any, Any, Any] = serializers.BooleanField(read_only=True)

    class Meta:
        model = PkiCertificate
        fields: tuple[str, ...] = (
            "id",
            "url",
            "display",
            "common_name",
            "sans",
            "ca",
            "acme_account",
            "key_algorithm",
            "challenge_type",
            "dns_provider",
            "status",
            "not_before",
            "not_after",
            "auto_renew",
            "renew_before_days",
            "is_expiring",
            "key_ref",
            "cert_ref",
            "service_instance",
            "tags",
            "custom_fields",
            "created",
            "last_updated",
        )
        brief_fields: tuple[str, ...] = ("id", "url", "display", "common_name", "ca", "status")


class PkiCertificateAssignmentSerializer(NetBoxModelSerializer):
    url: Any = serializers.HyperlinkedIdentityField(
        view_name="plugins-api:netbox_pki-api:pkicertificateassignment-detail"
    )
    certificate: PkiCertificateSerializer = PkiCertificateSerializer(nested=True)
    assigned_object_type: ContentTypeField = ContentTypeField(queryset=ContentType.objects.all())
    assigned_object: Field[Any, Any, Any, Any] = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = PkiCertificateAssignment
        fields: tuple[str, ...] = (
            "id",
            "url",
            "display",
            "certificate",
            "assigned_object_type",
            "assigned_object_id",
            "assigned_object",
            "role",
            "fully_managed",
            "dns_provider",
            "acme_email",
            "tags",
            "custom_fields",
            "created",
            "last_updated",
        )
        brief_fields: tuple[str, ...] = ("id", "url", "display", "certificate", "role")

    @extend_schema_field(serializers.JSONField(allow_null=True))
    def get_assigned_object(self, obj: PkiCertificateAssignment) -> dict[str, Any] | None:
        target: Any = obj.assigned_object
        if target is None:
            return None
        url, request = target.get_absolute_url(), self.context.get("request")
        if request is not None:  # NetBox serializes a deleted row for its events without a request
            url = request.build_absolute_uri(url)
        return {"id": target.pk, "display": str(target), "url": url}
