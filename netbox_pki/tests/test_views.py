# SPDX-License-Identifier: AGPL-3.0-or-later
"""UI view tests (list, add, detail, edit, delete) against real DB rows (no mocks)."""

from __future__ import annotations

from importlib import import_module
from typing import Any

from netbox_services.orm import manager

from netbox_pki.models import ACMEAccount, PkiCertificate, PkiCertificateAuthority


_django_test: Any = import_module("django.test")
_django_urls: Any = import_module("django.urls")
_TestCase: Any = _django_test.TestCase
_reverse: Any = _django_urls.reverse


class PkiViewsTest(_TestCase):
    user: Any
    objects: dict[str, Any]

    @classmethod
    def setUpTestData(cls) -> None:
        users_mod: Any = import_module("users.models")
        cls.user = users_mod.User.objects.create_superuser("pki-viewer", "pki@example.com", "pass")
        ca = manager(PkiCertificateAuthority).create(name="view-ca", ca_type="external")
        acct = manager(ACMEAccount).create(
            ca=ca, contact_email="ops@example.com", account_key_ref="prod/example/pki/acme"
        )
        cert = manager(PkiCertificate).create(
            common_name="view.example.com", ca=ca, acme_account=acct, key_ref="prod/example/pki/view"
        )
        cls.objects = {"pkicertificateauthority": ca, "acmeaccount": acct, "pkicertificate": cert}

    def setUp(self) -> None:
        self.client.force_login(self.user)

    def test_all_crud_views_render(self) -> None:
        for name, obj in self.objects.items():
            for route, kwargs in (
                (f"plugins:netbox_pki:{name}_list", {}),
                (f"plugins:netbox_pki:{name}_add", {}),
                (f"plugins:netbox_pki:{name}", {"pk": obj.pk}),
                (f"plugins:netbox_pki:{name}_edit", {"pk": obj.pk}),
                (f"plugins:netbox_pki:{name}_delete", {"pk": obj.pk}),
            ):
                with self.subTest(route=route):
                    resp = self.client.get(_reverse(route, kwargs=kwargs))
                    expected = (200, 302) if route.endswith("_delete") else (200,)
                    self.assertIn(resp.status_code, expected)
