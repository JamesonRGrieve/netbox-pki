# SPDX-License-Identifier: AGPL-3.0-or-later
"""PkiCertificate.dns_provider: the DNS service answering a DNS-01 challenge, typed home of the netbox_ssl
certificate custom field dns_provider (N1/N2, card 593). Schema only; values move with the certificates."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("netbox_pki", "0002_pkicertificateauthority_trust_refid"),
    ]

    operations = [
        migrations.AddField(
            model_name="pkicertificate",
            name="dns_provider",
            field=models.CharField(
                blank=True,
                default="",
                help_text="The DNS service answering the DNS-01 challenge. Required for, and only for, DNS-01.",
                max_length=32,
            ),
        ),
    ]
