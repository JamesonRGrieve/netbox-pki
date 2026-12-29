# SPDX-License-Identifier: AGPL-3.0-or-later
# Hand-authored migration (NetBox disables makemigrations in production). Verify with:
#   python manage.py makemigrations netbox_pki --check --dry-run   (on a dev/ephemeral NetBox)
# PkiCertificateAssignment (N2, card 593): a certificate on a device or virtual machine, as issuer or recipient;
# netbox_ssl's assignments move here. Additive.
from __future__ import annotations

from typing import TYPE_CHECKING

import django.db.models.deletion
import netbox.models.deletion
import taggit.managers
import utilities.json
from django.db import migrations, models

if TYPE_CHECKING:
    from django.db.migrations.operations.base import Operation


class Migration(migrations.Migration):
    dependencies: list[tuple[str, str]] = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("extras", "__first__"),
        ("netbox_pki", "0003_pkicertificate_dns_provider"),
    ]

    operations: list[Operation] = [
        # A certificate or ACME account a device holds itself keeps its key there, and may have no contact address
        # or DNS provider NetBox knows of (the 9 house router certificates, N2): blank says so.
        migrations.AlterField(
            model_name="acmeaccount",
            name="contact_email",
            field=models.EmailField(
                blank=True, help_text="Blank: the account was registered without a contact address.", max_length=254
            ),
        ),
        migrations.AlterField(
            model_name="acmeaccount",
            name="account_key_ref",
            field=models.CharField(
                blank=True,
                help_text="OpenBao path to the ACME account key — NEVER the key. Blank: the key stays on the device "
                "that registered the account.",
                max_length=255,
            ),
        ),
        migrations.AlterField(
            model_name="pkicertificate",
            name="key_ref",
            field=models.CharField(
                blank=True,
                help_text="OpenBao path to the private key — NEVER the key. Blank: the key never leaves the device "
                "that issues the certificate.",
                max_length=255,
            ),
        ),
        migrations.AlterField(
            model_name="pkicertificate",
            name="key_algorithm",
            field=models.CharField(
                blank=True,
                default="ecdsa_p256",
                help_text="Blank: the issuing device's ACME client chooses the key.",
                max_length=16,
            ),
        ),
        migrations.AlterField(
            model_name="pkicertificate",
            name="dns_provider",
            field=models.CharField(
                blank=True,
                default="",
                help_text="The DNS service answering the DNS-01 challenge; only for DNS-01. Blank: chosen outside "
                "NetBox.",
                max_length=32,
            ),
        ),
        migrations.CreateModel(
            name="PkiCertificateAssignment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False)),
                ("created", models.DateTimeField(auto_now_add=True, blank=True, null=True)),
                ("last_updated", models.DateTimeField(auto_now=True, blank=True, null=True)),
                (
                    "custom_field_data",
                    models.JSONField(blank=True, default=dict, encoder=utilities.json.CustomFieldJSONEncoder),
                ),
                ("assigned_object_id", models.PositiveBigIntegerField(verbose_name="object ID")),
                ("role", models.CharField(max_length=16, verbose_name="role")),
                (
                    "fully_managed",
                    models.BooleanField(
                        default=False,
                        help_text="Issuer only: the pipeline creates the certificate on the issuer end to end.",
                        verbose_name="fully managed",
                    ),
                ),
                (
                    "dns_provider",
                    models.CharField(
                        blank=True,
                        default="",
                        help_text="Issuer only: the DNS service answering its DNS-01 challenge. Blank: the reader decides.",
                        max_length=32,
                        verbose_name="DNS provider",
                    ),
                ),
                (
                    "acme_email",
                    models.EmailField(
                        blank=True,
                        default="",
                        help_text="Issuer only: the address the issuer's ACME account is given, as written.",
                        max_length=254,
                        verbose_name="ACME email",
                    ),
                ),
                (
                    "assigned_object_type",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="contenttypes.contenttype",
                        verbose_name="object type",
                    ),
                ),
                (
                    "certificate",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="assignments",
                        to="netbox_pki.pkicertificate",
                        verbose_name="certificate",
                    ),
                ),
                ("tags", taggit.managers.TaggableManager(through="extras.TaggedItem", to="extras.Tag")),
            ],
            options={
                "verbose_name": "certificate assignment",
                "verbose_name_plural": "certificate assignments",
                "ordering": ["certificate", "role", "assigned_object_type", "assigned_object_id"],
                "indexes": [
                    models.Index(fields=["assigned_object_type", "assigned_object_id"], name="netbox_pki_assign_obj_idx")
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("certificate", "assigned_object_type", "assigned_object_id", "role"),
                        name="netbox_pki_assignment_unique_certificate_object_role",
                    )
                ],
            },
            bases=(netbox.models.deletion.DeleteMixin, models.Model),
        ),
    ]
