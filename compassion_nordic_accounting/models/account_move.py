from dateutil.relativedelta import relativedelta

from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    is_late_payment = fields.Boolean(compute="_compute_is_late_payment", store=True)

    def _compute_is_late_payment(self):
        for record in self:
            if record.last_payment:
                one_month_from_date = record.date + relativedelta(months=1)
                record.is_late_payment = (
                    one_month_from_date.replace(day=1) <= record.last_payment
                )

    def _get_accounting_date(self, invoice_date, has_tax, lock_dates=None):
        """Vendor bills: the accounting date always copies the bill date.

        Core moves it to today or to the end of the period to keep the
        sequence increasing. We keep core's behavior only when a lock date
        is violated.
        """
        self.ensure_one()
        if not self.is_sale_document(include_receipts=True):
            lock_dates = lock_dates or self._get_violated_lock_dates(
                invoice_date, has_tax
            )
            if not lock_dates:
                return invoice_date
        return super()._get_accounting_date(invoice_date, has_tax, lock_dates)
