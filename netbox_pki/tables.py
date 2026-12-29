# SPDX-License-Identifier: AGPL-3.0-or-later
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

import django_tables2 as tables
from django.utils.translation import gettext_lazy as _
from netbox.tables import NetBoxTable, columns

from .models import ACMEAccount, PkiCertificate, PkiCertificateAssignment, PkiCertificateAuthority

if TYPE_CHECKING:
    from django.db.models import Model


class PkiCertificateAuthorityTable(NetBoxTable):
    name: tables.Column = tables.Column(linkify=True)
    ca_type: columns.ChoiceFieldColumn = columns.ChoiceFieldColumn()
    tags: columns.TagColumn = columns.TagColumn(url_name="plugins:netbox_pki:pkicertificateauthority_list")

    class Meta(NetBoxTable.Meta):
        model: type[Model] = PkiCertificateAuthority
        fields: Sequence[str] = (
            "pk",
            "id",
            "name",
            "ca_type",
            "acme_directory_url",
            "contact_email",
            "ca_cert_ref",
            "trust_refid",
            "tags",
            "created",
            "last_updated",
        )
        default_columns: Sequence[str] = ("name", "ca_type", "acme_directory_url", "contact_email")


class ACMEAccountTable(NetBoxTable):
    ca: tables.Column = tables.Column(linkify=True)
    contact_email: tables.Column = tables.Column(linkify=True)
    tags: columns.TagColumn = columns.TagColumn(url_name="plugins:netbox_pki:acmeaccount_list")

    class Meta(NetBoxTable.Meta):
        model: type[Model] = ACMEAccount
        fields: Sequence[str] = (
            "pk",
            "id",
            "ca",
            "contact_email",
            "account_key_ref",
            "eab_kid",
            "directory_url",
            "tags",
            "created",
            "last_updated",
        )
        default_columns: Sequence[str] = ("ca", "contact_email", "eab_kid")


class PkiCertificateTable(NetBoxTable):
    common_name: tables.Column = tables.Column(linkify=True)
    ca: tables.Column = tables.Column(linkify=True)
    acme_account: tables.Column = tables.Column(linkify=True)
    service_instance: tables.Column = tables.Column(linkify=True)
    key_algorithm: columns.ChoiceFieldColumn = columns.ChoiceFieldColumn()
    challenge_type: columns.ChoiceFieldColumn = columns.ChoiceFieldColumn()
    dns_provider: columns.ChoiceFieldColumn = columns.ChoiceFieldColumn()
    status: columns.ChoiceFieldColumn = columns.ChoiceFieldColumn()
    auto_renew: columns.BooleanColumn = columns.BooleanColumn()
    is_expiring: columns.BooleanColumn = columns.BooleanColumn(verbose_name="Expiring")
    tags: columns.TagColumn = columns.TagColumn(url_name="plugins:netbox_pki:pkicertificate_list")

    class Meta(NetBoxTable.Meta):
        model: type[Model] = PkiCertificate
        fields: Sequence[str] = (
            "pk",
            "id",
            "common_name",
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
            "created",
            "last_updated",
        )
        default_columns: Sequence[str] = ("common_name", "ca", "status", "not_after", "auto_renew", "is_expiring")


class PkiCertificateAssignmentTable(NetBoxTable):
    certificate: tables.Column = tables.Column(linkify=True, verbose_name=_("Certificate"))
    assigned_object: tables.Column = tables.Column(linkify=True, orderable=False, verbose_name=_("Object"))
    role: columns.ChoiceFieldColumn = columns.ChoiceFieldColumn(verbose_name=_("Role"))
    fully_managed: columns.BooleanColumn = columns.BooleanColumn(verbose_name=_("Fully managed"))
    dns_provider: columns.ChoiceFieldColumn = columns.ChoiceFieldColumn(verbose_name=_("DNS provider"))
    tags: columns.TagColumn = columns.TagColumn(url_name="plugins:netbox_pki:pkicertificateassignment_list")

    class Meta(NetBoxTable.Meta):
        model: type[Model] = PkiCertificateAssignment
        fields: Sequence[str] = (
            "pk",
            "id",
            "certificate",
            "assigned_object",
            "role",
            "fully_managed",
            "dns_provider",
            "acme_email",
            "tags",
            "created",
            "last_updated",
        )
        default_columns: Sequence[str] = ("id", "certificate", "assigned_object", "role", "fully_managed")
