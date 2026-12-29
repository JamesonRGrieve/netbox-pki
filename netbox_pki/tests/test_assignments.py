# SPDX-License-Identifier: AGPL-3.0-or-later
"""PkiCertificateAssignment (N2, card 593) against a real DB (no mocks): the model's rules, the filters, the edit
form, the UI pages and the REST API."""

from __future__ import annotations

import unittest
from importlib import import_module
from typing import TYPE_CHECKING, Any, ClassVar

from dcim.models import Device, DeviceRole, DeviceType, Manufacturer, Site
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.utils import IntegrityError
from django.test import TestCase
from django.urls import reverse
from utilities.testing import APIViewTestCases
from virtualization.models import VirtualMachine

from netbox_pki.choices import AssignmentRoleChoices, CATypeChoices, DnsProviderChoices
from netbox_pki.filtersets import PkiCertificateAssignmentFilterSet
from netbox_pki.forms import PkiCertificateAssignmentForm
from netbox_pki.models import PkiCertificate, PkiCertificateAssignment, PkiCertificateAuthority

if TYPE_CHECKING:
    from django.db.models import Model

ISSUER = AssignmentRoleChoices.ISSUER
RECIPIENT = AssignmentRoleChoices.RECIPIENT


def make_device(name: str) -> Device:
    site = Site.objects.get_or_create(name="pki-site", slug="pki-site")[0]
    maker = Manufacturer.objects.get_or_create(name="pki-maker", slug="pki-maker")[0]
    model = DeviceType.objects.get_or_create(manufacturer=maker, model="pki-router", slug="pki-router")[0]
    role = DeviceRole.objects.get_or_create(name="pki-role", slug="pki-role")[0]
    return Device.objects.create(name=name, site=site, device_type=model, role=role)


def make_vm(name: str) -> VirtualMachine:
    site = Site.objects.get_or_create(name="pki-site", slug="pki-site")[0]
    return VirtualMachine.objects.create(name=name, site=site)


def make_cert(name: str) -> PkiCertificate:
    ca = PkiCertificateAuthority.objects.get_or_create(name="pki-internal", ca_type=CATypeChoices.INTERNAL)[0]
    return PkiCertificate.objects.create(common_name=name, ca=ca, key_ref=f"pki/certs/{name}")


def assign(cert: PkiCertificate, target: Model, role: str = ISSUER, **kwargs: Any) -> PkiCertificateAssignment:
    row = PkiCertificateAssignment(certificate=cert, assigned_object=target, role=role, **kwargs)
    row.full_clean()
    row.save()
    return row


class AssignmentModelTest(TestCase):
    def test_issuer_on_a_device(self) -> None:
        router = make_device("edge-1")
        row = assign(
            make_cert("a.example.com"),
            router,
            fully_managed=True,
            dns_provider=DnsProviderChoices.CLOUDFLARE,
            acme_email="ops@example.com",
        )
        self.assertEqual(row.assigned_object, router)
        self.assertEqual(str(row), "a.example.com: edge-1 (issuer)")
        self.assertEqual(row.get_absolute_url(), reverse("plugins:netbox_pki:pkicertificateassignment", args=[row.pk]))
        self.assertEqual(row.get_role_color(), "green")

    def test_issuer_fields_stay_blank_by_default(self) -> None:
        row = assign(make_cert("b.example.com"), make_device("edge-2"))
        self.assertEqual((row.fully_managed, row.dns_provider, row.acme_email), (False, "", ""))

    def test_recipient_on_a_virtual_machine(self) -> None:
        row = assign(make_cert("c.example.com"), make_vm("pbx"), role=RECIPIENT)
        self.assertEqual(row.get_role_color(), "blue")

    def test_recipient_carries_no_issuer_field(self) -> None:
        cert, vm = make_cert("d.example.com"), make_vm("pbx-2")
        for field, value in (("fully_managed", True), ("dns_provider", "cloudflare"), ("acme_email", "x@example.com")):
            with self.subTest(field=field), self.assertRaisesMessage(ValidationError, "Only an issuer"):
                assign(cert, vm, role=RECIPIENT, **{field: value})

    def test_only_a_device_or_virtual_machine(self) -> None:
        site = Site.objects.get_or_create(name="pki-site", slug="pki-site")[0]
        with self.assertRaisesMessage(ValidationError, "device or a virtual machine"):
            assign(make_cert("e.example.com"), site)

    def test_no_target(self) -> None:
        row = PkiCertificateAssignment(certificate=make_cert("f.example.com"), role=ISSUER)
        with self.assertRaisesMessage(ValidationError, "device or a virtual machine"):
            row.clean()

    def test_missing_object_type(self) -> None:  # NetBoxModel.clean() names the field
        row = PkiCertificateAssignment(certificate=make_cert("f2.example.com"), assigned_object_id=1, role=ISSUER)
        with self.assertRaisesMessage(ValidationError, "cannot be null"):
            row.clean()

    def test_missing_object(self) -> None:
        row = PkiCertificateAssignment(
            certificate=make_cert("g.example.com"),
            assigned_object_type=ContentType.objects.get_for_model(Device),
            assigned_object_id=999999,
            role=ISSUER,
        )
        with self.assertRaisesMessage(ValidationError, "Related object not found"):
            row.clean()

    def test_one_row_per_certificate_object_and_role(self) -> None:
        cert, router = make_cert("h.example.com"), make_device("edge-3")
        assign(cert, router)
        assign(cert, router, role=RECIPIENT)
        with transaction.atomic(), self.assertRaises(IntegrityError):
            PkiCertificateAssignment.objects.create(certificate=cert, assigned_object=router, role=ISSUER)

    def test_deleting_the_certificate_removes_its_assignments(self) -> None:
        cert = make_cert("i.example.com")
        assign(cert, make_device("edge-4"))
        cert.delete()
        self.assertFalse(PkiCertificateAssignment.objects.exists())


class AssignmentFilterSetTest(TestCase):
    queryset: ClassVar[Any]
    certs: ClassVar[list[PkiCertificate]]
    router: ClassVar[Device]
    vm: ClassVar[VirtualMachine]

    @classmethod
    def setUpTestData(cls) -> None:
        cls.queryset = PkiCertificateAssignment.objects.all()
        cls.certs = [make_cert("one.example.com"), make_cert("two.example.com")]
        cls.router, cls.vm = make_device("house-edge"), make_vm("voice")
        assign(cls.certs[0], cls.router, fully_managed=True, dns_provider="cloudflare", acme_email="a@example.com")
        assign(cls.certs[1], cls.router)
        assign(cls.certs[0], cls.vm, role=RECIPIENT)

    def count(self, params: dict[str, Any]) -> int:
        return PkiCertificateAssignmentFilterSet(params, self.queryset).qs.count()

    def test_role(self) -> None:
        self.assertEqual(self.count({"role": [ISSUER]}), 2)
        self.assertEqual(self.count({"role": [RECIPIENT]}), 1)

    def test_certificate(self) -> None:
        self.assertEqual(self.count({"certificate_id": [self.certs[0].pk]}), 2)

    def test_device_and_virtual_machine(self) -> None:
        self.assertEqual(self.count({"device_id": [self.router.pk]}), 2)
        self.assertEqual(self.count({"virtual_machine_id": [self.vm.pk]}), 1)

    def test_object_type_and_id(self) -> None:
        self.assertEqual(self.count({"assigned_object_type": "dcim.device"}), 2)
        vm_params = {"assigned_object_id": [self.vm.pk], "assigned_object_type": "virtualization.virtualmachine"}
        self.assertEqual(self.count(vm_params), 1)

    def test_issuer_fields(self) -> None:
        self.assertEqual(self.count({"fully_managed": True}), 1)
        self.assertEqual(self.count({"dns_provider": ["cloudflare"]}), 1)
        self.assertEqual(self.count({"acme_email": ["a@example.com"]}), 1)

    def test_search(self) -> None:
        self.assertEqual(self.count({"q": "two.example"}), 1)
        self.assertEqual(self.count({"q": "a@example"}), 1)


class AssignmentFormTest(TestCase):
    def test_device(self) -> None:
        cert, router = make_cert("form.example.com"), make_device("form-edge")
        form = PkiCertificateAssignmentForm(
            data={"certificate": cert.pk, "role": ISSUER, "device": router.pk, "fully_managed": True}
        )
        self.assertTrue(form.is_valid(), form.errors)
        row = form.save()
        self.assertEqual(row.assigned_object, router)
        self.assertEqual(PkiCertificateAssignmentForm(instance=row).fields["device"].initial, router.pk)

    def test_virtual_machine(self) -> None:
        cert, vm = make_cert("form-vm.example.com"), make_vm("form-vm")
        form = PkiCertificateAssignmentForm(data={"certificate": cert.pk, "role": RECIPIENT, "virtual_machine": vm.pk})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().assigned_object, vm)

    def test_exactly_one_target(self) -> None:
        cert = make_cert("form-none.example.com")
        router, vm = make_device("form-edge-2"), make_vm("form-vm-2")
        for data in ({}, {"device": router.pk, "virtual_machine": vm.pk}):
            with self.subTest(data=data):
                form = PkiCertificateAssignmentForm(data={"certificate": cert.pk, "role": ISSUER, **data})
                self.assertFalse(form.is_valid())
                self.assertIn("Set exactly one", str(form.non_field_errors()))


class AssignmentViewsTest(TestCase):
    user: ClassVar[Any]
    row: ClassVar[PkiCertificateAssignment]

    @classmethod
    def setUpTestData(cls) -> None:
        users_mod: Any = import_module("users.models")
        cls.user = users_mod.User.objects.create_superuser("pki-assign", "assign@example.com", "pass")
        cls.row = assign(make_cert("view.example.com"), make_device("view-edge"))

    def setUp(self) -> None:
        self.client.force_login(self.user)

    def test_pages_render(self) -> None:
        name = "plugins:netbox_pki:pkicertificateassignment"
        for route, kwargs in (
            (f"{name}_list", {}),
            (f"{name}_add", {}),
            (name, {"pk": self.row.pk}),
            (f"{name}_edit", {"pk": self.row.pk}),
            (f"{name}_delete", {"pk": self.row.pk}),
        ):
            with self.subTest(route=route):
                self.assertEqual(self.client.get(reverse(route, kwargs=kwargs)).status_code, 200)


class _CRUD(
    APIViewTestCases.GetObjectViewTestCase,
    APIViewTestCases.ListObjectsViewTestCase,
    APIViewTestCases.CreateObjectViewTestCase,
    APIViewTestCases.UpdateObjectViewTestCase,
    APIViewTestCases.DeleteObjectViewTestCase,
):
    view_namespace: ClassVar[str] = "plugins-api:netbox_pki"

    @classmethod
    def setUpClass(cls) -> None:
        if cls is _CRUD:
            raise unittest.SkipTest("abstract API test base")
        super().setUpClass()


class PkiCertificateAssignmentAPITest(_CRUD):
    model: type[Model] = PkiCertificateAssignment
    create_data: ClassVar[list[dict[str, Any]]]
    brief_fields: ClassVar[Any] = ["certificate", "display", "id", "role", "url"]
    bulk_update_data: ClassVar[Any] = {"fully_managed": True}

    @classmethod
    def setUpTestData(cls) -> None:
        routers = [make_device(f"api-edge-{i}") for i in range(3)]
        vm = make_vm("api-vm")
        cert = make_cert("api.example.com")
        for router in routers:
            assign(cert, router)
        device_type, vm_type = "dcim.device", "virtualization.virtualmachine"
        cls.create_data = [
            {"certificate": cert.pk, "assigned_object_type": vm_type, "assigned_object_id": vm.pk, "role": RECIPIENT},
            {
                "certificate": cert.pk,
                "assigned_object_type": device_type,
                "assigned_object_id": routers[0].pk,
                "role": RECIPIENT,
            },
            {
                "certificate": make_cert("api2.example.com").pk,
                "assigned_object_type": device_type,
                "assigned_object_id": routers[1].pk,
                "role": ISSUER,
                "fully_managed": True,
                "dns_provider": "cloudflare",
                "acme_email": "ops@example.com",
            },
        ]

    def test_assigned_object_is_served(self) -> None:
        self.add_permissions("netbox_pki.view_pkicertificateassignment")
        row = PkiCertificateAssignment.objects.first()
        assert row is not None
        url = reverse("plugins-api:netbox_pki-api:pkicertificateassignment-detail", args=[row.pk])
        body: Any = self.client.get(url, **self.header).data
        self.assertEqual(body["assigned_object"]["id"], row.assigned_object_id)
        self.assertEqual(body["assigned_object_type"], "dcim.device")
        self.assertEqual(body["certificate"]["common_name"], "api.example.com")

    def test_dangling_object_is_served_as_null(self) -> None:
        self.add_permissions("netbox_pki.view_pkicertificateassignment")
        row = PkiCertificateAssignment.objects.first()
        assert row is not None
        PkiCertificateAssignment.objects.filter(pk=row.pk).update(assigned_object_id=999999)
        url = reverse("plugins-api:netbox_pki-api:pkicertificateassignment-detail", args=[row.pk])
        self.assertIsNone(self.client.get(url, **self.header).data["assigned_object"])
