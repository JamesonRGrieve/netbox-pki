# SPDX-License-Identifier: AGPL-3.0-or-later
from __future__ import annotations

from typing import Any

from dcim.models import Device
from django import forms
from django.utils.translation import gettext_lazy as _
from netbox.forms import NetBoxModelFilterSetForm, NetBoxModelForm
from utilities.forms.fields import (
    DynamicModelChoiceField,
    DynamicModelMultipleChoiceField,
    TagFilterField,
)
from utilities.forms.rendering import FieldSet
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


class PkiCertificateAuthorityForm(NetBoxModelForm):
    fieldsets: tuple[FieldSet, ...] = (
        FieldSet("name", "ca_type", "contact_email", name="Certificate Authority"),
        FieldSet("acme_directory_url", "ca_cert_ref", "trust_refid", name="ACME / chain"),
    )

    class Meta:
        model = PkiCertificateAuthority
        fields: tuple[str, ...] = (
            "name",
            "ca_type",
            "acme_directory_url",
            "contact_email",
            "ca_cert_ref",
            "trust_refid",
            "tags",
        )


class ACMEAccountForm(NetBoxModelForm):
    ca: DynamicModelChoiceField = DynamicModelChoiceField(queryset=PkiCertificateAuthority.objects.all())

    fieldsets: tuple[FieldSet, ...] = (
        FieldSet("ca", "contact_email", "account_key_ref", "directory_url", name="ACME Account"),
        FieldSet("eab_kid", "eab_hmac_ref", name="External Account Binding"),
    )

    class Meta:
        model = ACMEAccount
        fields: tuple[str, ...] = (
            "ca",
            "contact_email",
            "account_key_ref",
            "eab_kid",
            "eab_hmac_ref",
            "directory_url",
            "tags",
        )


class PkiCertificateForm(NetBoxModelForm):
    ca: DynamicModelChoiceField = DynamicModelChoiceField(queryset=PkiCertificateAuthority.objects.all())
    acme_account: DynamicModelChoiceField = DynamicModelChoiceField(queryset=ACMEAccount.objects.all(), required=False)

    fieldsets: tuple[FieldSet, ...] = (
        FieldSet("common_name", "sans", "ca", "acme_account", name="Subject / issuer"),
        FieldSet("key_algorithm", "challenge_type", "dns_provider", "status", name="Issuance"),
        FieldSet("not_before", "not_after", "auto_renew", "renew_before_days", name="Validity / renewal"),
        FieldSet("key_ref", "cert_ref", "service_instance", name="Storage / binding"),
    )

    class Meta:
        model = PkiCertificate
        fields: tuple[str, ...] = (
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
            "key_ref",
            "cert_ref",
            "service_instance",
            "tags",
        )


class PkiCertificateAuthorityFilterForm(NetBoxModelFilterSetForm):
    model = PkiCertificateAuthority
    ca_type: forms.MultipleChoiceField = forms.MultipleChoiceField(choices=CATypeChoices, required=False)
    tag: TagFilterField = TagFilterField(PkiCertificateAuthority)


class ACMEAccountFilterForm(NetBoxModelFilterSetForm):
    model = ACMEAccount
    ca_id: DynamicModelMultipleChoiceField = DynamicModelMultipleChoiceField(
        queryset=PkiCertificateAuthority.objects.all(), required=False, label="CA"
    )
    tag: TagFilterField = TagFilterField(ACMEAccount)


class PkiCertificateFilterForm(NetBoxModelFilterSetForm):
    model = PkiCertificate
    ca_id: DynamicModelMultipleChoiceField = DynamicModelMultipleChoiceField(
        queryset=PkiCertificateAuthority.objects.all(), required=False, label="CA"
    )
    acme_account_id: DynamicModelMultipleChoiceField = DynamicModelMultipleChoiceField(
        queryset=ACMEAccount.objects.all(), required=False, label="ACME account"
    )
    key_algorithm: forms.MultipleChoiceField = forms.MultipleChoiceField(choices=KeyAlgorithmChoices, required=False)
    challenge_type: forms.MultipleChoiceField = forms.MultipleChoiceField(choices=ChallengeTypeChoices, required=False)
    dns_provider: forms.MultipleChoiceField = forms.MultipleChoiceField(choices=DnsProviderChoices, required=False)
    status: forms.MultipleChoiceField = forms.MultipleChoiceField(choices=CertStatusChoices, required=False)
    auto_renew: forms.NullBooleanField = forms.NullBooleanField(required=False)
    tag: TagFilterField = TagFilterField(PkiCertificate)


_ASSIGNMENT_TARGETS: tuple[str, ...] = ("device", "virtual_machine")


class PkiCertificateAssignmentForm(NetBoxModelForm):
    certificate: DynamicModelChoiceField = DynamicModelChoiceField(
        queryset=PkiCertificate.objects.all(), label=_("Certificate")
    )
    device: DynamicModelChoiceField = DynamicModelChoiceField(
        queryset=Device.objects.all(), required=False, label=_("Device")
    )
    virtual_machine: DynamicModelChoiceField = DynamicModelChoiceField(
        queryset=VirtualMachine.objects.all(), required=False, label=_("Virtual machine")
    )

    fieldsets: tuple[FieldSet, ...] = (
        FieldSet("certificate", "role", name=_("Certificate")),
        FieldSet(*_ASSIGNMENT_TARGETS, name=_("Device or virtual machine (set one)")),
        FieldSet("fully_managed", "dns_provider", "acme_email", name=_("Issuer")),
    )

    class Meta:
        model = PkiCertificateAssignment
        fields: tuple[str, ...] = ("certificate", "role", "fully_managed", "dns_provider", "acme_email", "tags")

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        target: Any = self.instance.assigned_object if self.instance.assigned_object_type_id else None
        for name in _ASSIGNMENT_TARGETS:
            field: Any = self.fields[name]
            if target is not None and isinstance(target, field.queryset.model):
                field.initial = target.pk

    def clean(self) -> dict[str, Any]:
        super().clean()
        chosen = [self.cleaned_data[n] for n in _ASSIGNMENT_TARGETS if self.cleaned_data.get(n)]
        if len(chosen) != 1:
            raise forms.ValidationError(_("Set exactly one: a device or a virtual machine."))
        self.instance.assigned_object = chosen[0]
        return self.cleaned_data


class PkiCertificateAssignmentFilterForm(NetBoxModelFilterSetForm):
    model = PkiCertificateAssignment
    certificate_id: DynamicModelMultipleChoiceField = DynamicModelMultipleChoiceField(
        queryset=PkiCertificate.objects.all(), required=False, label=_("Certificate")
    )
    device_id: DynamicModelMultipleChoiceField = DynamicModelMultipleChoiceField(
        queryset=Device.objects.all(), required=False, label=_("Device")
    )
    virtual_machine_id: DynamicModelMultipleChoiceField = DynamicModelMultipleChoiceField(
        queryset=VirtualMachine.objects.all(), required=False, label=_("Virtual machine")
    )
    role: forms.MultipleChoiceField = forms.MultipleChoiceField(
        choices=AssignmentRoleChoices, required=False, label=_("Role")
    )
    fully_managed: forms.NullBooleanField = forms.NullBooleanField(required=False, label=_("Fully managed"))
    tag: TagFilterField = TagFilterField(PkiCertificateAssignment)
