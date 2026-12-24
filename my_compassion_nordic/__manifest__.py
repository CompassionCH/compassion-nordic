##############################################################################
#
#       ______ Releasing children from poverty      _
#      / ____/___  ____ ___  ____  ____ ___________(_)___  ____
#     / /   / __ \/ __ `__ \/ __ \/ __ `/ ___/ ___/ / __ \/ __ \
#    / /___/ /_/ / / / / / / /_/ / /_/ (__  |__  ) / /_/ / / / /
#    \____/\____/_/ /_/ /_/ .___/\__,_/____/____/_/\____/_/ /_/
#                        /_/
#                            in Jesus' name
#
#    Copyright (C) 2018-2023 Compassion CH (http://www.compassion.ch)
#    @author: Noé Berdoz <nberdoz@compassion.ch>
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    along with this program. If not, see <http://www.gnu.org/licenses/>.
#
##############################################################################
{
    "name": "MyCompassion Nordic",
    "summary": "Nordic data & customisation for the my_compassion sponsor portal",
    "version": "18.0.1.3.5",
    "license": "AGPL-3",
    "author": "Compassion Switzerland",
    "website": "https://github.com/CompassionCH/compassion-nordic",
    "category": "Website",
    "depends": [
        "my_compassion",
        "payment_adyen",
        "payment_stripe",
        "partner_communication",
        "sponsorship_compassion",
        # res.partner.social_sec_nr and its stdnum validators
        "compassion_nordic_accounting",
    ],
    "data": [
        "data/digital_fixit_communication.xml",
        "data/portal_invitation.xml",
        "views/payment_provider_view.xml",
        "views/res_company_view.xml",
        "views/my2_giving_limits.xml",
        "views/my2_new_sponsorship_details.xml",
        "views/my2_new_sponsorship_plan.xml",
        "views/my2_sponsor_child_links.xml",
        "views/res_config_settings_view.xml",
        "views/sponsorship_contract_view.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "my_compassion_nordic/static/src/js/stripe_payment_form.esm.js",
            "my_compassion_nordic/static/src/js/sponsorship_plan_choice.esm.js",
            "my_compassion_nordic/static/src/js/letter_writer_fields.esm.js",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
}
