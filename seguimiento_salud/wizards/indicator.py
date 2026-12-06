from datetime import datetime

from odoo import fields, models

ANIO_ACTUAL = datetime.now().year
ANIO_SELECTION = [(str(i), i) for i in range(ANIO_ACTUAL - 1, ANIO_ACTUAL + 3)]


class IndicatorWizard(models.TransientModel):
    _name = 'indicator.wizard'
    _rec_name = 'period'
    _description = 'Wizard de Indicadores'

    period = fields.Selection(
        selection=ANIO_SELECTION,
        default=str(ANIO_ACTUAL),
        string="Año de declaración",
        required=True,
    )

    def action_download(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': f'/seguimiento/salud/indicator/{self.period}',
            'target': 'new',
        }
