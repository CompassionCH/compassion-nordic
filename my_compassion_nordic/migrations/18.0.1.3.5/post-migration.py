import json
from pathlib import Path

from odoo import SUPERUSER_ID, api

from odoo.addons.my_compassion.tools.translations import reapply_translations


def migrate(cr, version):
    """An upgrade keeps the translations a database already stores, so write
    the ones this version corrected over them."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    terms = json.loads(
        (Path(__file__).parent / "corrected_terms.json").read_text(encoding="utf-8")
    )
    reapply_translations(env, "my_compassion_nordic", terms)
