from odoo import api, fields, models


class MinsaBaseUnlink(models.AbstractModel):
    _name = 'minsa.base.unlink'
    _description = 'Modelo base que impide eliminar registros.'

    active = fields.Boolean(default=True)

    def unlink(self):
        self.write({'active': False})
