# SPDX-License-Identifier: AGPL-3.0-or-later
"""The migration graph as sqlmigrate loads it: without squash replacement, so a dependency on a core
migration NetBox has squashed away (dcim/extras 0001_initial) is a missing node."""

from __future__ import annotations

from django.db import connection
from django.db.migrations.exceptions import NodeNotFoundError
from django.db.migrations.loader import MigrationLoader
from django.test import TestCase


class MigrationGraphTest(TestCase):
    def test_initial_loads_without_squash_replacement(self) -> None:
        try:
            loader = MigrationLoader(connection, replace_migrations=False)
        except NodeNotFoundError as exc:
            # Without squash replacement the whole graph fails if any installed app depends on a
            # squashed-away core migration (netbox_inventory 2.6.0's 0005 on tenancy 0010, nbgate20).
            # Only this plugin's own migrations are this test's business.
            self.assertNotEqual(getattr(exc.origin, "app_label", None), "netbox_pki", str(exc))
            self.skipTest(f"another installed app needs squash replacement: {exc}")
        key = ("netbox_pki", "0001_initial")
        self.assertIn(key, loader.graph.nodes)
        sql = loader.collect_sql([(loader.graph.nodes[key], False)])
        self.assertTrue(any("netbox_pki_pkicertificate" in line for line in sql))

    def test_core_dependencies_name_first(self) -> None:
        deps = MigrationLoader(connection).graph.nodes[("netbox_pki", "0001_initial")].dependencies
        core = {app: name for app, name in deps if app in ("dcim", "extras")}
        self.assertEqual(core, {"dcim": "__first__", "extras": "__first__"})
