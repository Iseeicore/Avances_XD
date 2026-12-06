import requests

from odoo import api, fields, models, exceptions, _
from odoo.exceptions import ValidationError

from ..utils.constants import SELECTION_TIPO_DOCUMENTO

ACTIVIDAD_ECONOMICA_CIIU = {
    (111, 322): "A",
    (510, 990): "B",
    (1010, 3320): "C",
    (3510, 3530): "D",
    (3600, 3900): "E",
    (4100, 4390): "F",
    (4510, 4799): "G",
    (4911, 5320): "H",
    (5510, 5630): "I",
    (5811, 6399): "J",
    (6411, 6630): "K",
    (6810, 6820): "L",
    (6910, 7500): "M",
    (7710, 8299): "N",
    (8411, 8430): "O",
    (8510, 8550): "P",
    (8610, 8890): "Q",
    (9000, 9329): "R",
    (9411, 9609): "S",
    (9700, 9820): "T",
    (9900, 10000): "U",
}

ESSALUD_RUC = '20131257750'


class ResUsers(models.Model):
    _inherit = 'res.users'

    ruc = fields.Char(string="RUC", size=11)
    nombre = fields.Char(string="Razón social")
    ciuu = fields.Char(string="CIIU")
    direccion = fields.Char(string="Dirección")
    departamento_id = fields.Many2one(
        comodel_name="res.country.state",
        string="Departamento",
        domain="[('country_id.code', '=', 'PE')]",
    )
    provincia_id = fields.Many2one(
        comodel_name="res.city",
        string="Provincia",
        domain="[('state_id', '=', departamento_id)]",
    )
    distrito_id = fields.Many2one(
        comodel_name="l10n_pe.res.city.district",
        string="Distrito",
        domain="[('city_id', '=', provincia_id)]",
    )
    responsable_id = fields.Many2one(
        comodel_name="seguimiento.salud.medico", string="Responsable"
    )

    informe_ids = fields.One2many(
        comodel_name="seguimiento.salud.informe",
        inverse_name="entidad_id",
        string="Informes declaradas",
        readonly=True,
    )
    historico_medico_ids = fields.One2many(
        comodel_name="historico.medico",
        inverse_name="entidad_id",
        string="Responsables",
    )
    actividad_economica_ciiu = fields.Char(
        compute="_compute_actividad_economica_ciiu",
        string="Sección de la actividad económica según el CIIU",
        store=True,
    )
    seguimiento_rol = fields.Char(string="Rol", compute="_compute_seguimiento_rol")
    tipo_documento = fields.Selection(
        selection=SELECTION_TIPO_DOCUMENTO,
        string="Tipo documento",
    )
    nro_documento = fields.Char(string="Número de documento")
    nombre_responsable = fields.Char(string="Nombre del responsable")
    declaracion_jurada_file = fields.Binary(string='Declaración jurada')
    declaracion_jurada_filename = fields.Char(string='Nombre Declaración jurada')
    approved = fields.Boolean(string="Aprobado", default=False)

    is_observed = fields.Boolean(string='Está Observado', help='Su registro de Usuario tiene Observaciones.')
    obs_date = fields.Datetime(
        string='Fecha de Observación', help='Fecha en la que se enviaron las Observaciones.'
    )
    update_date = fields.Datetime(
        string='Fecha de Actualización', help='Fecha en la que se enviaron las Correcciones a las Observaciones.'
    )

    diresa_id = fields.Many2one(
        'renipress.diresa',
        string='Diresa',
        help='Utilizado para filtrar los registros según la Diresa. '
             'Se utiliza solo en conjunto con el Rol DIRESA/GERESA. '
             'Dejar en blanco para que pueda acceder a todos registros.'
    )
    establecimiento_id = fields.Many2one(
        'renipress.eess',
        string='Establecimiento'
    )
    ejecutor_salud = fields.Boolean(string="¿Es ejecutor salud?", default=False)

    _sql_constraints = [('ruc_unique', 'check(1=1)', 'No Error')]

    @api.constrains('ruc')
    def _check_ruc(self):
        for rec in self:
            if rec.ruc and self.search([('ruc', '!=', ESSALUD_RUC), ('ruc', '=', rec.ruc), ('id', '!=', rec.id)]):
                raise ValidationError('Ya existe un RUC registrado')

    def _check_credentials(self, password, env):
        super(ResUsers, self)._check_credentials(password, env)
        if (not self.approved and
            not self.has_group('base.group_system') and
            not self.has_group('seguimiento_salud.group_seguimiento_salud_manager') and
            not self.has_group('seguimiento_salud.group_seguimiento_salud_digeresa') and
            not self.has_group('seguimiento_salud.group_seguimiento_salud_diresa')):
            raise exceptions.AccessDenied(_("!Felicidades estas registrado! \n"
                                            "Solo falta que tu cuenta sea aprobada por un administrador."))

    def reset_password(self, login):
        users = self.search(self._get_login_domain(login))
        if not users:
            users = self.search(self._get_email_domain(login))
        if not users:
            raise Exception(_('No se encontró ninguna cuenta para este usuario.'))
        if len(users) > 1:
            raise Exception(_('Se encontraron varias cuentas para este usuario.'))
        if (not users.approved and
            not users.has_group('base.group_system') and
            not users.has_group('seguimiento_salud.group_seguimiento_salud_manager') and
            not users.has_group('seguimiento_salud.group_seguimiento_salud_digeresa') and
            not users.has_group('seguimiento_salud.group_seguimiento_salud_diresa')):
            raise exceptions.AccessDenied(_("!Felicidades estas registrado! \n"
                                            "Solo falta que tu cuenta sea aprobada por un administrador."))
        return users.action_reset_password()

    def set_approved(self):
        for r in self:
            r.write({
                'groups_id': [(6, 0, [
                        self.env.ref('base.group_user').id,
                        self.env.ref('seguimiento_salud.group_seguimiento_salud_ejecutor').id
                    ]
                )],
                'is_observed': False
            })
            r.approved = True
            template = self.env.ref("seguimiento_salud.user_approved_template")
            template.send_mail(self.id, force_send=True)

    def _compute_seguimiento_rol(self):
        for record in self:
            roles = {
                "DIGESA": record.es_diresa(record),
                "EJECUTOR": record.es_ejecutor(record),
                "VISOR": record.es_visor(record),
                "ADMIN": record.es_admin(record),
            }
            for key, value in roles.items():
                record.update({"seguimiento_rol": value and key or ""})
                if value:
                    break

    def es_diresa(self, user=None):
        user = user or self.env.user
        return user.has_group("seguimiento_salud.group_seguimiento_salud_diresa")

    def es_ejecutor(self, user=None):
        user = user or self.env.user
        return user.has_group("seguimiento_salud.group_seguimiento_salud_ejecutor")

    def es_visor(self, user=None):
        user = user or self.env.user
        return user.has_group("seguimiento_salud.group_seguimiento_salud_digeresa")

    def es_admin(self, user=None):
        user = user or self.env.user
        return user.has_group("seguimiento_salud.group_seguimiento_salud_manager")

    def write(self, vals):
        res = super().write(vals)
        for record in self:
            roles = [
                record.es_diresa(record),
                record.es_ejecutor(record),
                record.es_visor(record),
                record.es_admin(record),
            ]
            if sum(roles) > 1:
                raise ValidationError("EL usuario solo puede tener un rol")
        return res

    @api.depends("ciuu")
    def _compute_actividad_economica_ciiu(self):
        for record in self:
            ciiu = (
                record.ciuu
                and len(record.ciuu) >= 4
                and record.ciuu.isdigit()
                and int(record.ciuu[:4])
            )
            ae_ciuu = None
            for key, value in ACTIVIDAD_ECONOMICA_CIIU.items():
                if key[0] <= ciiu <= key[1]:
                    ae_ciuu = value
                    break
            record.update({"actividad_economica_ciiu": ae_ciuu})

    @api.onchange("ruc")
    def obtener_datos_entidad(self):
        if not self.ruc or (self.ruc and not len(self.ruc) == 11):
            return
        base_url = self.env["ir.config_parameter"].sudo().get_param("pidesalud.minsa")
        url = f"{base_url}/pide/sunat/consulta/ruc/v1.0/consultaruc?numRuc={self.ruc}"

        response = requests.get(url=url)
        if response.ok:
            data = response.json()
            domain = [("code", "=", data.get("coUbigeo"))]
            ditrito_id = self.env["l10n_pe.res.city.district"].search(domain, limit=1)

            self.update(
                {
                    "nombre": data.get("noEmpresa"),
                    "direccion": data.get("domicilioLegal"),
                    "departamento_id": ditrito_id.city_id.state_id.id,
                    "provincia_id": ditrito_id.city_id.id,
                    "distrito_id": ditrito_id.id,
                }
            )

    def unlink(self):
        for record in self:
            domain = [("entidad_id", "=", record.id)]
            informe = self.env["seguimiento.salud.informe"].search(domain)
            if informe:
                raise ValidationError(
                    "El usuario que intenta eliminar tiene data comprometida"
                )
        return super().unlink()

    def action_send_obs_mail(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("seguimiento_salud.user_obs_wizard_action")
        action['context'] = {'default_user_id': self.id}
        return action


class L10nPeResCityDistrict(models.Model):
    _name = "l10n_pe.res.city.district"
    _description = "District"
    _order = "name"

    name = fields.Char(translate=True)
    city_id = fields.Many2one(comodel_name="res.city", string="Ciudad")
    code = fields.Char(
        help="This code will help with the identification of each district " "in Peru."
    )


class ResCity(models.Model):
    _inherit = "res.city"

    l10n_pe_code = fields.Char(
        "Code",
        help="This code will help with the " "identification of each city in Peru.",
    )
