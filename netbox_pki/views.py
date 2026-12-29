# SPDX-License-Identifier: AGPL-3.0-or-later
from __future__ import annotations

from typing import TYPE_CHECKING

from netbox.views import generic

from . import filtersets, forms, models, tables
from .detail import GenericDetailView

if TYPE_CHECKING:
    from django.db.models import QuerySet


class PkiCertificateAuthorityView(GenericDetailView):
    queryset: QuerySet[models.PkiCertificateAuthority] = models.PkiCertificateAuthority.objects.all()


class PkiCertificateAuthorityListView(generic.ObjectListView):
    queryset: QuerySet[models.PkiCertificateAuthority] = models.PkiCertificateAuthority.objects.all()
    table = tables.PkiCertificateAuthorityTable
    filterset = filtersets.PkiCertificateAuthorityFilterSet
    filterset_form = forms.PkiCertificateAuthorityFilterForm


class PkiCertificateAuthorityEditView(generic.ObjectEditView):
    queryset: QuerySet[models.PkiCertificateAuthority] = models.PkiCertificateAuthority.objects.all()
    form = forms.PkiCertificateAuthorityForm


class PkiCertificateAuthorityDeleteView(generic.ObjectDeleteView):
    queryset: QuerySet[models.PkiCertificateAuthority] = models.PkiCertificateAuthority.objects.all()


class PkiCertificateAuthorityBulkDeleteView(generic.BulkDeleteView):
    queryset: QuerySet[models.PkiCertificateAuthority] = models.PkiCertificateAuthority.objects.all()
    table = tables.PkiCertificateAuthorityTable


class ACMEAccountView(GenericDetailView):
    queryset: QuerySet[models.ACMEAccount] = models.ACMEAccount.objects.all()


class ACMEAccountListView(generic.ObjectListView):
    queryset: QuerySet[models.ACMEAccount] = models.ACMEAccount.objects.all()
    table = tables.ACMEAccountTable
    filterset = filtersets.ACMEAccountFilterSet
    filterset_form = forms.ACMEAccountFilterForm


class ACMEAccountEditView(generic.ObjectEditView):
    queryset: QuerySet[models.ACMEAccount] = models.ACMEAccount.objects.all()
    form = forms.ACMEAccountForm


class ACMEAccountDeleteView(generic.ObjectDeleteView):
    queryset: QuerySet[models.ACMEAccount] = models.ACMEAccount.objects.all()


class ACMEAccountBulkDeleteView(generic.BulkDeleteView):
    queryset: QuerySet[models.ACMEAccount] = models.ACMEAccount.objects.all()
    table = tables.ACMEAccountTable


class PkiCertificateView(GenericDetailView):
    queryset: QuerySet[models.PkiCertificate] = models.PkiCertificate.objects.all()


class PkiCertificateListView(generic.ObjectListView):
    queryset: QuerySet[models.PkiCertificate] = models.PkiCertificate.objects.all()
    table = tables.PkiCertificateTable
    filterset = filtersets.PkiCertificateFilterSet
    filterset_form = forms.PkiCertificateFilterForm


class PkiCertificateEditView(generic.ObjectEditView):
    queryset: QuerySet[models.PkiCertificate] = models.PkiCertificate.objects.all()
    form = forms.PkiCertificateForm


class PkiCertificateDeleteView(generic.ObjectDeleteView):
    queryset: QuerySet[models.PkiCertificate] = models.PkiCertificate.objects.all()


class PkiCertificateBulkDeleteView(generic.BulkDeleteView):
    queryset: QuerySet[models.PkiCertificate] = models.PkiCertificate.objects.all()
    table = tables.PkiCertificateTable


class PkiCertificateAssignmentView(GenericDetailView):
    queryset: QuerySet[models.PkiCertificateAssignment] = models.PkiCertificateAssignment.objects.all()


class PkiCertificateAssignmentListView(generic.ObjectListView):
    queryset: QuerySet[models.PkiCertificateAssignment] = models.PkiCertificateAssignment.objects.all()
    table = tables.PkiCertificateAssignmentTable
    filterset = filtersets.PkiCertificateAssignmentFilterSet
    filterset_form = forms.PkiCertificateAssignmentFilterForm


class PkiCertificateAssignmentEditView(generic.ObjectEditView):
    queryset: QuerySet[models.PkiCertificateAssignment] = models.PkiCertificateAssignment.objects.all()
    form = forms.PkiCertificateAssignmentForm


class PkiCertificateAssignmentDeleteView(generic.ObjectDeleteView):
    queryset: QuerySet[models.PkiCertificateAssignment] = models.PkiCertificateAssignment.objects.all()


class PkiCertificateAssignmentBulkDeleteView(generic.BulkDeleteView):
    queryset: QuerySet[models.PkiCertificateAssignment] = models.PkiCertificateAssignment.objects.all()
    table = tables.PkiCertificateAssignmentTable
