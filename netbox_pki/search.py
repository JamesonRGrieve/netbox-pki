# SPDX-License-Identifier: AGPL-3.0-or-later
"""Global search: NetBox's search box finds these records by name first, then by their other text."""

from __future__ import annotations

from netbox.search import SearchIndex

from .models import ACMEAccount, PkiCertificate, PkiCertificateAssignment, PkiCertificateAuthority


class ACMEAccountIndex(SearchIndex):
    model = ACMEAccount
    fields: tuple[tuple[str, int], ...] = (("contact_email", 100), ("directory_url", 300))
    display_attrs: tuple[str, ...] = ()


class PkiCertificateIndex(SearchIndex):
    model = PkiCertificate
    fields: tuple[tuple[str, int], ...] = (("common_name", 100),)
    display_attrs: tuple[str, ...] = ()


class PkiCertificateAssignmentIndex(SearchIndex):
    model = PkiCertificateAssignment
    fields: tuple[tuple[str, int], ...] = (("acme_email", 150),)
    display_attrs: tuple[str, ...] = ()


class PkiCertificateAuthorityIndex(SearchIndex):
    model = PkiCertificateAuthority
    fields: tuple[tuple[str, int], ...] = (("name", 100),)
    display_attrs: tuple[str, ...] = ()


indexes: tuple[type[SearchIndex], ...] = (
    ACMEAccountIndex,
    PkiCertificateIndex,
    PkiCertificateAssignmentIndex,
    PkiCertificateAuthorityIndex,
)
