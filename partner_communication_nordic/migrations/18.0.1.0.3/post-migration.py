from ast import literal_eval

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """The birthday thank you is only for automatic gifts: add the condition
    to the existing automation domain (it was edited in database)."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    automation = env.ref(
        "partner_communication_nordic.automation_birthday_thankyou",
        raise_if_not_found=False,
    )
    if not automation:
        return
    domain = literal_eval(automation.filter_domain or "[]")
    condition = ("contract_id.birthday_invoice", ">", 0)
    if condition not in domain and list(condition) not in domain:
        automation.filter_domain = str(["&"] + domain + [condition])
