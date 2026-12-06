from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    is_without_eval = fields.Boolean(
        string='Sin Evaluación',
        config_parameter='seguimiento_salud.without_eval'
    )
