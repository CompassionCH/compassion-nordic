from odoo import models
from odoo.osv import expression


class AccountMove(models.Model):
    _inherit = "account.move"

    def _my2_bank_donation_domain(self):
        # Nordic books the revenue of every paid invoice in its bank entry
        # (invoices are off-balance): listing those entries doubled each payment.
        return expression.FALSE_DOMAIN
