import logging

from psycopg2 import OperationalError

from odoo import SUPERUSER_ID, models
from odoo.service.model import PG_CONCURRENCY_ERRORS_TO_RETRY

from odoo.addons.payment import utils as payment_utils

from .res_partner import SSN_FORMATS

_logger = logging.getLogger(__name__)


class LetterWriterNotRegistered(Exception):
    """GMC did not register the letter writer. The message is its reason."""


class RecurringContract(models.Model):
    _inherit = "recurring.contract"

    def _my2_fixit_configs(self):
        """Supply the Nordic charge-failure emails to the generic engine."""
        first = self.env.ref(
            "my_compassion_nordic.config_digital_payment_fixit_first",
            raise_if_not_found=False,
        )
        final = self.env.ref(
            "my_compassion_nordic.config_digital_payment_fixit_final",
            raise_if_not_found=False,
        )
        if not first or not final:
            return super()._my2_fixit_configs()
        return {"first": first, "final": final}

    def _my2_portal_invitation_config(self):
        config = self.env.ref(
            "my_compassion_nordic.config_portal_invitation",
            raise_if_not_found=False,
        )
        return config or super()._my2_portal_invitation_config()

    def _my2_joins_existing_autogiro(self):
        """Whether this sponsorship is collected through an Autogiro the
        sponsor already has. Without a valid mandate there is none yet."""
        self.ensure_one()
        sponsorship = self.sudo()
        partner = sponsorship.partner_id.with_company(sponsorship.company_id)
        # the method belongs to compassion_sweden_payment, not a dependency
        return bool(
            sponsorship.payment_mode_id.payment_method_id.code == "sweden_direct_debit"
            and partner.valid_mandate_id
        )

    # === Post-payment details form ===

    def _my2_details_mandatory(self):
        """The details form is a required step on the Nordic sites: it stays
        due after Stripe supplied the payer's name, so the sponsor still
        says who writes to the child and gives their national identity
        number, and it has no "do this later"."""
        self.ensure_one()
        return True

    def _my2_collects_ssn(self):
        """Whether this signup's company asks its sponsors for their SSN.

        Its flag, and a country whose number the form knows how to check
        (SSN_FORMATS), so the flag switched on for any other country cannot
        make the field refuse every value.
        """
        self.ensure_one()
        company = self.company_id.sudo()
        return bool(company.my2_collect_ssn and company.country_id.code in SSN_FORMATS)

    def _my2_ssn_country_code(self):
        """The country whose tax report this signup's gift goes into."""
        self.ensure_one()
        return self.company_id.sudo().country_id.code or ""

    def _my2_details_extra_partner_vals(self, values):
        """Save the payer's national identity number.

        Only what the company actually collects, in the form its tax report
        uses. The controller has already refused a number that is not valid
        for the company's country, so anything arriving here normalises. An
        empty value is left out rather than written: the field is optional,
        and blanking a number already on file would lose it.
        """
        vals = super()._my2_details_extra_partner_vals(values)
        ssn = values.get("social_sec_nr")
        if ssn and self._my2_collects_ssn():
            normalized = self.env["res.partner"]._my2_normalize_ssn(
                ssn, self._my2_ssn_country_code()
            )
            if normalized:
                vals["social_sec_nr"] = normalized
        return vals

    def _my2_known_payer_name(self):
        """The payer's (firstname, lastname), or two empty strings while
        either is unknown: an Autogiro signup, or a card name of one word."""
        self.ensure_one()
        payer = self.partner_id.sudo()
        if payer.my2_name_placeholder:
            cardholder = self._my2_cardholder_name()
            names = payment_utils.split_partner_name(cardholder) if cardholder else ()
        else:
            names = (payer.firstname, payer.lastname)
        return tuple(names) if names and all(names) else ("", "")

    def _my2_apply_details(self, values):
        """Save the details form, keeping the payer and the letter writer apart.

        The payer (partner_id) is who was charged, and whose name the tax
        report carries: a name already known is never replaced by the form's.

        The letter writer, when the sponsor ticked that someone else writes,
        becomes the correspondent. The payer still sees the sponsorship and
        its letters in their portal ("all_info"). That change syncs with GMC,
        so it runs as a queue job: a GMC failure must never turn the
        sponsor's submission into an error page.
        """
        self.ensure_one()
        payer = self.partner_id.sudo()
        firstname, lastname = self._my2_known_payer_name()
        if not firstname:
            firstname = values.get("firstname") or ""
            lastname = values.get("lastname") or ""
            if not payer.my2_name_placeholder and firstname and lastname:
                # a card name of one word, which the sponsor completed
                payer.write({"firstname": firstname, "lastname": lastname})
        if values.get("separate_writer"):
            letter_writer = self._my2_create_letter_writer(values)
            payer.portal_sponsorships = "all_info"
            self.sudo().with_delay_sh(
                "_my2_assign_letter_writer",
                letter_writer.id,
                description="Assign the letter writer of a MyCompassion signup",
                identity_key=f"{self._name}._my2_assign_letter_writer.{self.id}",
            )
        return super()._my2_apply_details(
            {**values, "firstname": firstname, "lastname": lastname}
        )

    def _my2_assign_letter_writer(self, letter_writer_id):
        """Make the letter writer the correspondent of this sponsorship.

        Through the ordinary write, which updates the commitment at GMC once
        the sponsorship has one. Before that, GMC still has to know the
        letter writer when the pending sponsorship upsert names them, hence
        the constituent upsert first. A failed upsert does not raise, so the
        job checks it got a GMC id.

        Whatever stops it, a GMC refusal or a call that fails on the way,
        leaves the correspondent as it was and tells staff on the sponsorship
        (_my2_flag_letter_writer). The job then ends normally rather than
        failing: a failed job is rolled back, what tells staff included, and
        staff do not watch the job queue. A concurrent update is raised only
        when OCA queue_job runs the job, because it tries the job again. The
        replacement job runner does not, so staff hear of that one too.

        Elevated: queued from the public details form, so the job runs as
        the public user.
        """
        self.ensure_one()
        sponsorship = self.sudo()
        letter_writer = self.env["res.partner"].sudo().browse(letter_writer_id).exists()
        if not letter_writer:
            # Staff merged or deleted the contact before the job ran.
            return "The letter writer no longer exists."
        try:
            with self.env.cr.savepoint():
                if not sponsorship.gmc_commitment_id and not letter_writer.global_id:
                    messages = letter_writer.upsert_constituent()
                    messages.process_messages()
                    if not letter_writer.global_id:
                        raise LetterWriterNotRegistered(
                            "; ".join(filter(None, messages.mapped("failure_reason")))
                        )
                sponsorship.correspondent_id = letter_writer
        except Exception as error:
            if (
                isinstance(error, OperationalError)
                and error.pgcode in PG_CONCURRENCY_ERRORS_TO_RETRY
                and "queue.job" in self.env
            ):
                raise
            _logger.warning(
                "Letter writer %s is not the correspondent of sponsorship %s.",
                letter_writer.id,
                sponsorship.id,
                exc_info=True,
            )
            sponsorship._my2_flag_letter_writer(letter_writer, error)
            return f"Not assigned: {error!r}"
        return True

    def _my2_flag_letter_writer(self, letter_writer, error):
        """Tell staff on this sponsorship that its letter writer could not be
        made its correspondent, so letters still go to the payer.

        A to-do for the letter responsible of the Compassion settings, in
        their language. With no active one, the note goes in the
        sponsorship's chatter with a line naming the setting, in the language
        of the sponsorship's company, and an error is logged. No one else
        gets the to-do: the administrators are not the staff who handle
        sponsorships.

        Written as OdooBot, like the to-dos of scheduled actions: the job
        runs as the public user, who would otherwise sign the to-do's email
        or author the note.
        """
        self.ensure_one()
        responsible = self._my2_letter_writer_responsible()
        # an inactive language gives False: the text is then in English
        lang = self.env["res.lang"]._get_code(
            responsible.lang or self.company_id.sudo().partner_id.lang
        )
        flag = self.with_user(SUPERUSER_ID).with_context(lang=lang or "en_US")
        if isinstance(error, LetterWriterNotRegistered):
            reason = flag.env._(
                "GMC did not register the letter writer. %(reason)s",
                reason=str(error),
            )
        else:
            reason = str(error) or type(error).__name__
        note = flag.env._(
            "%(letter_writer)s, named on the signup form as the person who"
            " writes to the child, could not be made the correspondent of"
            " this sponsorship. The payer stays its correspondent until"
            " you make the change. %(reason)s",
            letter_writer=letter_writer._get_html_link(),
            reason=reason,
        )
        if responsible:
            flag.activity_schedule(
                "mail.mail_activity_data_todo",
                summary=flag.env._("Letter writer not assigned"),
                note=note,
                user_id=responsible.id,
            )
            return
        _logger.error(
            "No active letter responsible (sbc_compassion.letter_responsible):"
            " the letter writer of sponsorship %s is noted in its chatter, and"
            " no one has a to-do.",
            self.id,
        )
        flag.message_post(
            body=flag.env._(
                "%(note)s No one was given a to-do: set the user under"
                ' "Letter translation check unsuccessful" in the Compassion'
                " settings.",
                note=note,
            ),
            subtype_xmlid="mail.mt_note",
        )

    def _my2_letter_writer_responsible(self):
        """Who gets the to-do about a letter writer GMC did not take: the
        letter responsible of the Compassion settings, when one is set and
        active. No user otherwise."""
        responsible_id = (
            self.env["ir.config_parameter"]
            .sudo()
            .get_param("sbc_compassion.letter_responsible")
            or ""
        )
        responsible = (
            self.env["res.users"]
            .sudo()
            .browse(int(responsible_id) if responsible_id.isdigit() else 0)
            .exists()
        )
        return responsible.filtered("active")

    def _my2_create_letter_writer(self, values):
        """The correspondent the details form names, as a new contact.

        Never matched against existing partners: the form is public, and
        matching would let whoever holds the token make someone else's
        record the correspondent of this sponsorship. Staff merge real
        duplicates. The letter writer speaks the payer's languages and lives
        in the payer's country until told otherwise.
        """
        self.ensure_one()
        payer = self.partner_id.sudo()
        return (
            self.env["res.partner"]
            .sudo()
            .create(
                {
                    "firstname": values["writer_firstname"],
                    "lastname": values["writer_lastname"],
                    "email": values["writer_email"],
                    # typed by the payer: signup must not link an account to it
                    "my2_email_unverified": True,
                    "lang": payer.lang,
                    "country_id": payer.country_id.id,
                    "spoken_lang_ids": [(6, 0, payer.spoken_lang_ids.ids)],
                }
            )
        )
