from odoo import fields, models, tools


class UserObsWizard(models.TransientModel):
    _name = 'user.obs.wizard'
    _rec_name = 'body'
    _description = 'Observaciones para registro de Usuario.'

    body = fields.Html('Observación', default='', sanitize_style=True, required=True)
    user_id = fields.Many2one('res.users', string='Usuario', ondelete='set null')

    def action_sent(self):
        self.ensure_one()
        self.user_id.write({
            'is_observed': True,
            'obs_date': fields.Datetime.now(),
            'update_date': False
        })
        template_id = self.env.ref('seguimiento_salud.email_template_send_obs_mail')
        ctx = dict(self.env.context, obs_body=self.body)
        email_values = {
            'email_to': tools.email_normalize(self.user_id.email)
        }
        template_id.with_context(ctx).send_mail(self.user_id.id, force_send=True, email_values=email_values)
