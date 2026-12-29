# SPDX-License-Identifier: AGPL-3.0-or-later
"""Native PKI source-of-truth models. ``PkiCertificateAuthority`` is the trust anchor (an ACME
directory, an internal/external CA, or a self-signed root); ``ACMEAccount`` registers against an
ACME CA; ``PkiCertificate`` is an issued leaf certificate — its subject, SANs, key algorithm,
validity window, renewal policy, and status — optionally linked to the
``netbox_services.ServiceInstance`` that terminates TLS with it.

The models are ``Pki``-prefixed (with clean ``verbose_name`` UI labels) so their inherited ``tags``
reverse accessors do not collide with the pre-installed ``netbox_ssl`` plugin's own
``Certificate`` / ``CertificateAuthority`` models (Django system check E304).

FKs to sibling models use STRING labels ("netbox_services.ServiceInstance") — never import those
into this module.

SECRET POLICY: private key material and ACME account keys are NEVER fields here. The ``*_ref``
CharFields (``ca_cert_ref``, ``account_key_ref``, ``eab_hmac_ref``, ``key_ref``, ``cert_ref``) are
OpenBao path references (the netbox-services convention); the key/secret value stays in OpenBao.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, ClassVar

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _
from netbox.models import NetBoxModel

from .choices import (
    AssignmentRoleChoices,
    CATypeChoices,
    CertStatusChoices,
    ChallengeTypeChoices,
    DnsProviderChoices,
    KeyAlgorithmChoices,
)


class PkiCertificateAuthority(NetBoxModel):
    """A certificate authority the estate trusts or issues from. For ``ca_type=acme`` the
    ``acme_directory_url`` names the directory endpoint (Let's Encrypt / ZeroSSL / an internal
    step-ca). ``ca_cert_ref`` is an OpenBao path to the CA chain — never the key material."""

    name: models.CharField[str] = models.CharField(max_length=100, unique=True)
    ca_type: models.CharField[str] = models.CharField(max_length=16, choices=CATypeChoices)
    acme_directory_url: models.URLField[str] = models.URLField(
        blank=True, help_text="ACME directory endpoint (ca_type=acme) — LE/ZeroSSL/step-ca."
    )
    contact_email: models.EmailField[str] = models.EmailField(blank=True)
    ca_cert_ref: models.CharField[str] = models.CharField(
        max_length=255, blank=True, help_text="OpenBao path to the CA chain — NEVER the key."
    )
    trust_refid: models.CharField[str] = models.CharField(
        max_length=13,
        blank=True,
        default="",
        validators=[RegexValidator(r"^[0-9a-f]{13}$", "13 lowercase hex characters (OPNsense refid).")],
        help_text="Fixed trust-store reference id an appliance keys this CA by (OPNsense refid), so a "
        "frontend's client-auth CA list can reference it deterministically. Blank = not in a store.",
    )

    class Meta:
        ordering: ClassVar[list[str]] = ["name"]
        verbose_name = "Certificate Authority"
        verbose_name_plural = "Certificate Authorities"
        constraints: tuple[models.UniqueConstraint, ...] = (
            models.UniqueConstraint(
                fields=["trust_refid"],
                condition=~models.Q(trust_refid=""),
                name="netbox_pki_ca_unique_trust_refid",
            ),
        )

    def __str__(self) -> str:
        return f"{self.name} ({self.ca_type})"

    def get_absolute_url(self) -> str:
        return reverse("plugins:netbox_pki:pkicertificateauthority", args=[self.pk])

    def get_ca_type_color(self) -> str | None:
        return CATypeChoices.colors.get(self.ca_type)


class ACMEAccount(NetBoxModel):
    """A registered ACME account against an ACME :class:`PkiCertificateAuthority`.
    ``account_key_ref`` is an OpenBao path to the account key (never the key value). ``eab_kid`` /
    ``eab_hmac_ref`` carry External Account Binding for CAs that require it (e.g. ZeroSSL, an
    internal step-ca)."""

    ca: models.ForeignKey[PkiCertificateAuthority] = models.ForeignKey(
        PkiCertificateAuthority, on_delete=models.CASCADE, related_name="acme_accounts"
    )
    contact_email: models.EmailField[str] = models.EmailField(
        blank=True, help_text="Blank: the account was registered without a contact address."
    )
    account_key_ref: models.CharField[str] = models.CharField(
        max_length=255,
        blank=True,
        help_text="OpenBao path to the ACME account key — NEVER the key. Blank: the key stays on the device that "
        "registered the account.",
    )
    eab_kid: models.CharField[str] = models.CharField(
        max_length=255,
        blank=True,
        help_text="External Account Binding key id (if the CA requires).",
    )
    eab_hmac_ref: models.CharField[str] = models.CharField(
        max_length=255, blank=True, help_text="OpenBao path to the EAB HMAC key — NEVER the secret."
    )
    directory_url: models.URLField[str] = models.URLField(
        blank=True, help_text="Directory endpoint override (blank = the CA's acme_directory_url)."
    )

    ca_id: int

    class Meta:
        ordering: ClassVar[list[str]] = ["ca", "contact_email"]
        verbose_name = "ACME Account"
        constraints: tuple[models.UniqueConstraint, ...] = (
            models.UniqueConstraint(
                fields=["ca", "contact_email"],
                name="netbox_pki_acmeaccount_unique_ca_contact_email",
            ),
        )

    def __str__(self) -> str:
        return f"{self.contact_email} @ {self.ca.name}"

    def get_absolute_url(self) -> str:
        return reverse("plugins:netbox_pki:acmeaccount", args=[self.pk])


class PkiCertificate(NetBoxModel):
    """An issued leaf certificate. ``common_name`` + ``sans`` are the subject and subject-alt names;
    ``ca`` is the issuing authority (PROTECT — a CA with live certificates cannot be deleted out from
    under them); ``acme_account`` is the account used when the CA is ACME. ``key_algorithm`` /
    ``challenge_type`` drive issuance; ``status`` + ``not_before`` / ``not_after`` + ``auto_renew`` /
    ``renew_before_days`` drive the renewal loop. ``key_ref`` / ``cert_ref`` are OpenBao paths to the
    private key and the issued cert/fullchain — never the material itself."""

    common_name: models.CharField[str] = models.CharField(max_length=255)
    sans: ArrayField[list[str]] = ArrayField(
        models.CharField(max_length=255),
        default=list,
        blank=True,
        help_text="Subject alternative names.",
    )
    ca: models.ForeignKey[PkiCertificateAuthority] = models.ForeignKey(
        PkiCertificateAuthority, on_delete=models.PROTECT, related_name="certificates"
    )
    acme_account: models.ForeignKey[ACMEAccount | None] = models.ForeignKey(
        ACMEAccount, on_delete=models.SET_NULL, null=True, blank=True, related_name="certificates"
    )
    key_algorithm: models.CharField[str] = models.CharField(
        max_length=16,
        choices=KeyAlgorithmChoices,
        default=KeyAlgorithmChoices.ECDSA_P256,
        blank=True,
        help_text="Blank: the issuing device's ACME client chooses the key.",
    )
    challenge_type: models.CharField[str] = models.CharField(
        max_length=16, choices=ChallengeTypeChoices, default=ChallengeTypeChoices.HTTP01
    )
    dns_provider: models.CharField[str] = models.CharField(
        max_length=32,
        choices=DnsProviderChoices,
        blank=True,
        default="",
        help_text="The DNS service answering the DNS-01 challenge; only for DNS-01. Blank: chosen outside NetBox.",
    )
    status: models.CharField[str] = models.CharField(
        max_length=16, choices=CertStatusChoices, default=CertStatusChoices.PENDING
    )
    not_before: models.DateTimeField[datetime | None] = models.DateTimeField(null=True, blank=True)
    not_after: models.DateTimeField[datetime | None] = models.DateTimeField(null=True, blank=True)
    auto_renew: models.BooleanField[bool] = models.BooleanField(default=True)
    renew_before_days: models.PositiveIntegerField[int] = models.PositiveIntegerField(
        default=30, help_text="Renew this many days before not_after."
    )
    key_ref: models.CharField[str] = models.CharField(
        max_length=255,
        blank=True,
        help_text="OpenBao path to the private key — NEVER the key. Blank: the key never leaves the device that "
        "issues the certificate.",
    )
    cert_ref: models.CharField[str] = models.CharField(
        max_length=255, blank=True, help_text="OpenBao path to the issued cert/fullchain."
    )
    service_instance: models.ForeignKey[Any | None] = models.ForeignKey(
        "netbox_services.ServiceInstance",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="certificates",
        help_text="The netbox-services instance that terminates TLS with this cert (composition link).",
    )
    service_instance_id: int | None

    ca_id: int
    acme_account_id: int | None

    class Meta:
        ordering: ClassVar[list[str]] = ["common_name", "ca"]
        verbose_name = "Certificate"
        constraints: tuple[models.UniqueConstraint, ...] = (
            models.UniqueConstraint(
                fields=["common_name", "ca"],
                name="netbox_pki_certificate_unique_common_name_ca",
            ),
        )

    def __str__(self) -> str:
        return f"{self.common_name} [{self.ca.name}]"

    def get_absolute_url(self) -> str:
        return reverse("plugins:netbox_pki:pkicertificate", args=[self.pk])

    def get_status_color(self) -> str | None:
        return CertStatusChoices.colors.get(self.status)

    def get_key_algorithm_color(self) -> str | None:
        return KeyAlgorithmChoices.colors.get(self.key_algorithm)

    def get_challenge_type_color(self) -> str | None:
        return ChallengeTypeChoices.colors.get(self.challenge_type)

    @property
    def is_expiring(self) -> bool:
        """Computed (not stored): True when the cert is inside its renewal window — either flagged
        ``expiring`` outright, or ``not_after`` is within ``renew_before_days`` of now. Returns
        False when ``not_after`` is unknown (a pending cert has no validity window yet)."""
        if self.status == CertStatusChoices.EXPIRING:
            return True
        if self.not_after is None:
            return False
        return timezone.now() >= self.not_after - timedelta(days=self.renew_before_days)

    def clean(self) -> None:
        super().clean()
        account = self.acme_account
        if account is not None and account.ca_id != self.ca_id:
            raise ValidationError("The ACME account must belong to the issuing CA.")
        if self.ca_id and self.ca.ca_type == CATypeChoices.ACME and not self.acme_account_id:
            raise ValidationError("An ACME-issued certificate requires an ACME account.")
        if self.dns_provider and self.challenge_type != ChallengeTypeChoices.DNS01:
            raise ValidationError({"dns_provider": "Only a DNS-01 certificate has a DNS provider."})


ASSIGNABLE_MODELS: tuple[tuple[str, str], ...] = (("dcim", "device"), ("virtualization", "virtualmachine"))


class PkiCertificateAssignment(NetBoxModel):
    """A certificate on a device or virtual machine (N2, card 593; netbox_ssl's assignments move here). An
    ``issuer`` runs the ACME client that obtains the certificate: ``fully_managed`` says the pipeline sets it up
    end to end, ``dns_provider`` names the DNS-01 service (blank: the reader decides) and ``acme_email`` is the
    address its ACME account is given, written as is. A ``recipient`` is sent the issued certificate and carries
    none of the three."""

    certificate: models.ForeignKey[PkiCertificate] = models.ForeignKey(
        PkiCertificate, on_delete=models.CASCADE, related_name="assignments", verbose_name=_("certificate")
    )
    certificate_id: int
    assigned_object_type: models.ForeignKey[Any] = models.ForeignKey(
        "contenttypes.ContentType", on_delete=models.PROTECT, related_name="+", verbose_name=_("object type")
    )
    assigned_object_type_id: int
    assigned_object_id: models.PositiveBigIntegerField[int] = models.PositiveBigIntegerField(
        verbose_name=_("object ID")
    )
    assigned_object: GenericForeignKey = GenericForeignKey("assigned_object_type", "assigned_object_id")
    role: models.CharField[str] = models.CharField(max_length=16, choices=AssignmentRoleChoices, verbose_name=_("role"))
    fully_managed: models.BooleanField[bool] = models.BooleanField(
        default=False,
        verbose_name=_("fully managed"),
        help_text=_("Issuer only: the pipeline creates the certificate on the issuer end to end."),
    )
    dns_provider: models.CharField[str] = models.CharField(
        max_length=32,
        choices=DnsProviderChoices,
        blank=True,
        default="",
        verbose_name=_("DNS provider"),
        help_text=_("Issuer only: the DNS service answering its DNS-01 challenge. Blank: the reader decides."),
    )
    acme_email: models.EmailField[str] = models.EmailField(
        blank=True,
        default="",
        verbose_name=_("ACME email"),
        help_text=_("Issuer only: the address the issuer's ACME account is given, as written."),
    )

    class Meta:
        ordering: ClassVar[list[str]] = ["certificate", "role", "assigned_object_type", "assigned_object_id"]
        verbose_name: Promise = _("certificate assignment")
        verbose_name_plural: Promise = _("certificate assignments")
        indexes: tuple[models.Index, ...] = (
            models.Index(fields=["assigned_object_type", "assigned_object_id"], name="netbox_pki_assign_obj_idx"),
        )
        constraints: tuple[models.UniqueConstraint, ...] = (
            models.UniqueConstraint(
                fields=["certificate", "assigned_object_type", "assigned_object_id", "role"],
                name="netbox_pki_assignment_unique_certificate_object_role",
            ),
        )

    def __str__(self) -> str:
        return f"{self.certificate.common_name}: {self.assigned_object} ({self.role})"

    def get_absolute_url(self) -> str:
        return reverse("plugins:netbox_pki:pkicertificateassignment", args=[self.pk])

    def get_role_color(self) -> str | None:
        return AssignmentRoleChoices.colors.get(self.role)

    def clean(self) -> None:
        super().clean()
        object_type = self.assigned_object_type if self.assigned_object_type_id else None
        if object_type is None or (object_type.app_label, object_type.model) not in ASSIGNABLE_MODELS:
            raise ValidationError(_("A certificate goes on a device or a virtual machine."))
        if self.assigned_object is None:
            raise ValidationError(_("No such device or virtual machine."))
        if self.role == AssignmentRoleChoices.RECIPIENT and (
            self.fully_managed or self.dns_provider or self.acme_email
        ):
            raise ValidationError(_("Only an issuer has fully managed, a DNS provider or an ACME email."))
