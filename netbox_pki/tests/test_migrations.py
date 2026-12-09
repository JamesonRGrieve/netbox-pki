# SPDX-License-Identifier: AGPL-3.0-or-later
"""The migration graph as sqlmigrate loads it: without squash replacement, so a dependency on a core
migration NetBox has squashed away (dcim/extras 0001_initial) is a missing node."""

from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.test import TestCase


class MigrationGraphTest(TestCase):
    def test_initial_loads_without_squash_replacement(self):
        loader = MigrationLoader(connection, replace_migrations=False)
        key = ("netbox_pki", "0001_initial")
        self.assertIn(key, loader.graph.nodes)
        sql = loader.collect_sql([(loader.graph.nodes[key], False)])
        self.assertTrue(any("netbox_pki_pkicertificate" in line for line in sql))

    def test_core_dependencies_name_first(self):
        deps = MigrationLoader(connection).graph.nodes[("netbox_pki", "0001_initial")].dependencies
        core = {app: name for app, name in deps if app in ("dcim", "extras")}
        self.assertEqual(core, {"dcim": "__first__", "extras": "__first__"})
