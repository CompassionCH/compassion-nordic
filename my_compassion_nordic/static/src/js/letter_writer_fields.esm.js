/** @odoo-module */

import publicWidget from "@web/legacy/js/public/public_widget";

/**
 * Show the letter writer's fields of the post-payment details form while the
 * box is ticked. Disabled otherwise, so they are neither required nor posted.
 */
publicWidget.registry.MyCompassionLetterWriterFields =
  publicWidget.Widget.extend({
    selector: ".new-sponsorship-details-form",
    events: { "change #details_separate_writer": "_toggleFields" },

    start() {
      // The browser may restore the box on its own when coming back
      this._toggleFields();
      return this._super(...arguments);
    },

    _toggleFields() {
      const box = this.el.querySelector("#details_separate_writer");
      const fields = this.el.querySelector("#details_writer_fields");
      if (box && fields) {
        fields.disabled = !box.checked;
        fields.classList.toggle("d-none", !box.checked);
      }
    },
  });
