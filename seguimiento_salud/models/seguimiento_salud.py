import requests
import json
from lxml import etree

from datetime import datetime
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.osv import expression

from ..utils.constants import (
    SELECTION_TIPO_DOCUMENTO, SELECCION_ESPECIALIDAD, SELECCION_MAESTRIAS,
    MAESTRIA_SALUD_OCUPACIONAL_AMBIENTAL, TIPODOC_DNI, TIPODOC_CE, TAMANIO_DNI,
    TAMANIO_CE_MIN, TAMANIO_CE_MAX, FIELDS_PARAMS, PARAM_RENIPRESS
)

ANIO_ACTUAL = datetime.now().year
ANIO_PIVOT = 2025  # Año de inicio de declaración
ANIO_SELECTION = [(str(i), i) for i in range(ANIO_PIVOT, ANIO_ACTUAL + 1)]

ACCIDENTES = "accidentes_trabajos"
PREPATOLOGICO = "prepatologicos"
GENERAL = "general"
GRUPO_1 = "grupo_1"
GRUPO_2 = "grupo_2"
GRUPO_3 = "grupo_3"
GRUPO_4 = "grupo_4"
GRUPO_5 = "grupo_5"
GRUPO_6 = "grupo_6"
EMERGENCIA_SANITARIA = "emergencia_sanitaria"
TODOS = "todos"

PENDIENTE = "pendiente"
ENVIADO = "enviado"
OBSERVADO = "observado"
RECIBIDO = "recibido"


class SeguimientoSaludData(models.Model):
    _name = "seguimiento.salud.data"
    _description = "Seguimiento Salud (Datos)"
    _rec_name = "nombre"

    codigo = fields.Char(string="Código")
    nombre = fields.Char(
        string="Nombre",
        required=True,
    )
    tipo = fields.Selection(
        selection=[
            (ACCIDENTES, "Estados Accidentes de trabajos"),
            (PREPATOLOGICO, "Estados Prepatológicos"),
            (GENERAL, "Enfermedades en General"),
            (GRUPO_1, "Grupo 1"),
            (GRUPO_2, "Grupo 2"),
            (GRUPO_3, "Grupo 3"),
            (GRUPO_4, "Grupo 4"),
            (GRUPO_5, "Grupo 5"),
            (GRUPO_6, "Grupo 6"),
            (EMERGENCIA_SANITARIA, "Emergencia sanitaria"),
        ],
        string="Tipo",
        required=True,
    )


class SeguimientoSaludMedico(models.Model):
    _name = "seguimiento.salud.medico"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Médico"
    _rec_name = "nombre"

    medico_cmp = fields.Char(string="N° de CMP")
    tipo_documento = fields.Selection(
        selection=SELECTION_TIPO_DOCUMENTO,
        string="Tipo documento",
    )
    nro_documento = fields.Char(string="Número de documento", size=12)
    nombre = fields.Char(string="Nombres", required=True)
    medico_rne = fields.Char(string="N° de RNE")
    medico_rnm = fields.Char(string="N° de RNM")

    tiene_especialidad = fields.Boolean(string="¿Tiene especialidad?")
    especialidad = fields.Selection(
        selection=SELECCION_ESPECIALIDAD,
        string="Especialidad",
    )
    tiene_maestria = fields.Boolean(string="¿Tiene maestria?")
    maetria = fields.Selection(
        selection=SELECCION_MAESTRIAS,
        ondelete={MAESTRIA_SALUD_OCUPACIONAL_AMBIENTAL: 'set default'},
        string="Maestría",
    )
    tiene_otros_estudios = fields.Boolean(string="¿Tiene otros estudios?")
    otros_estudios = fields.Char(string="Otros estudios", size=200)
    is_found = fields.Boolean(default=False, string='Encontrado')
    user_id = fields.Many2one('res.users', string='Usuario', required=True, default=lambda self: self.env.user)

    _sql_constraints = [
        ('uniq_medico_cmp', 'check(1=1)', 'No error'),
        ('uniq_nro_documento', 'check(1=1)', 'No error'),
        ('uniq_medico_cmp_user_id', 'UNIQUE(medico_cmp, user_id)', 'N° de CMP existente.'),
        ('uniq_nro_documento_user_id', 'UNIQUE(nro_documento, user_id)', 'Número de documento existente.'),
    ]

    @api.onchange('tipo_documento')
    def _onchange_tipo_documento(self):
        self.nro_documento = False
        self.nombre = False

    @api.onchange('nro_documento')
    def _onchange_nro_documento(self):
        if not self.nro_documento or not self.tipo_documento:
            self.is_found = False
            return
        if not self.nro_documento.isdigit():
            raise ValidationError("El número de documento debe ser números")
        if self.tipo_documento == TIPODOC_DNI and len(self.nro_documento) != TAMANIO_DNI:
            raise ValidationError(f"El dni debe tener {TAMANIO_DNI} dígitos")
        if self.tipo_documento == TIPODOC_CE and not (TAMANIO_CE_MIN <= len(self.nro_documento) <= TAMANIO_CE_MAX):
            raise ValidationError(f"El carnet de extranjería debe tener entre {TAMANIO_CE_MIN} y {TAMANIO_CE_MAX} dígitos")
        if self.tipo_documento == TIPODOC_CE:
            return {'value': {'is_found': False}}
        elif self.tipo_documento == TIPODOC_DNI:
            param_obj = self.env["ir.config_parameter"].sudo()
            url_consulta_vigilancia = param_obj.get_param("url_consulta_vigilancia") or False
            if not url_consulta_vigilancia:
                raise ValidationError("Configure la URL de consulta de datos")

            payload = dict()
            for param_ in FIELDS_PARAMS:
                value_aux = param_obj.get_param(param_)
                if not value_aux and param_ != PARAM_RENIPRESS:
                    raise ValidationError(f"Configure el valor del parámetro: {param_}")
                payload[param_] = param_obj.get_param(param_) or ""

            payload.update({
                "tipDocumento": self.tipo_documento,
                "nroDocumento": self.nro_documento,
                "usuarioConsulta": self.env.user.login
            })
            headers = {"Content-Type": "application/json"}
            data_json = json.dumps(payload)
            try:
                response = requests.post(url_consulta_vigilancia, headers=headers, data=data_json, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data.get("codigo") != "0000":
                        raise ValidationError(data.get("desRespuesta"))
                    datos = data.get("datos", {})
                    apePadre = datos.get('apellidoPaterno', "")
                    apeMadre = datos.get('apellidoMaterno', "")
                    preNombres = datos.get('nombres', "")
                    self.nombre = f'{apePadre} {apeMadre} {preNombres}'
                    self.is_found = True
                else:
                    return {
                        'value': {'is_found': False},
                        'warning': {
                            'title': 'Error desconocido', 'message': response.status_code
                        }
                    }
            except requests.exceptions.Timeout:
                return {
                    'value': {'is_found': False},
                    'warning': {
                        'title': 'Error', 'message': 'Tiempo de espera excedido.'
                    }
                }
            except requests.exceptions.ConnectionError:
                return {
                    'value': {'is_found': False},
                    'warning': {
                        'title': 'Error', 'message': 'No se pudo conectar al servidor.'
                    }
                }
            except Exception as err:
                return {
                    'value': {'is_found': False},
                    'warning': {
                        'title': 'Error', 'message': f'Error inesperado: {err}'
                    }
                }


class SeguimientoSaludServicioSST(models.Model):
    _name = "seguimiento.salud.servicio.sst"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Servicio SSST"
    _rec_name = "entidad_id"

    entidad_id = fields.Many2one(
        comodel_name="res.users",
        string="Lugar de trabajo",
        default=lambda self: self.env.user.id,
        required=True,
    )
    anio = fields.Selection(
        selection=ANIO_SELECTION,
        default=str(ANIO_ACTUAL),
        string="Año de declaración",
        required=True,
    )
    tiene_sst = fields.Boolean(string="¿Tiene SSST?")
    identificacion_evaluacion = fields.Boolean()
    vigilancia_factores = fields.Boolean()
    asesoramiento_planificacion = fields.Boolean()
    participacion_desarrollo = fields.Boolean()
    asesoramiento_materia_salud = fields.Boolean()
    vigilacia_salud = fields.Boolean()
    fomento_adaptacion = fields.Boolean()
    asistencia_pro_adopcion = fields.Boolean()
    colaboracion_difusion = fields.Boolean()
    organizacion_primeros_auxilios = fields.Boolean()

    es_medico = fields.Boolean()
    cantidad_medico = fields.Integer(string="Cantidad de médicos")
    es_licenciado_enfermeria = fields.Boolean()
    cantidad_licenciados_enfermeria = fields.Integer(string="Cantidad de licenciados enfermería")
    es_licenciado_psicologia = fields.Boolean()
    cantidad_licenciados_psicologia = fields.Integer(string="Cantidad de licenciados psicología")
    es_ingeniero = fields.Boolean()
    cantidad_ingeniero = fields.Integer(string="Cantidad de ingenieros")
    es_otro_profesional = fields.Boolean()
    otro_profesional_ids = fields.One2many(
        comodel_name="seguimiento.salud.servicio.otro.profesional",
        inverse_name="servicio_id",
        string="Otros profesionales",
    )

    _sql_constraints = [
        ("anio_entidad_id_unique", "check(1=1)", "No error"),
        ("anio_entidad_unique", "UNIQUE(anio, entidad_id)", "Entidad y año deben ser únicos, ya existe un registro")
    ]


class SeguimientoSaludFactoresRiesgosPsicosociales(models.Model):
    _name = "seguimiento.salud.factores.riesgos.psicosociales"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _description = "Factores de Riesgos Psicosociales"
    _rec_name = "entidad_id"

    entidad_id = fields.Many2one(
        comodel_name="res.users",
        string="Lugar de trabajo",
        default=lambda self: self.env.user.id,
        required=True,
    )
    anio = fields.Selection(
        selection=ANIO_SELECTION,
        default=str(ANIO_ACTUAL),
        string="Año de declaración",
        required=True,
    )
    nota = fields.Text(string='Nota')
    contenido_tarea_frec_absoluta_bajo = fields.Integer(string="Contenido de la tarea FA Bajo")
    contenido_tarea_frec_absoluta_medio = fields.Integer(string="Contenido de la tarea FA Medio")
    contenido_tarea_frec_absoluta_alto = fields.Integer(string="Contenido de la tarea FA Alto")
    contenido_tarea_frec_relativa_bajo = fields.Integer(string="Contenido de la tarea FR Bajo")
    contenido_tarea_frec_relativa_medio = fields.Integer(string="Contenido de la tarea FR Medio")
    contenido_tarea_frec_relativa_alto = fields.Integer(string="Contenido de la tarea FR Alto")

    carga_trabajo_frec_absoluta_bajo = fields.Integer(string="Carga de trabajo FA Bajo")
    carga_trabajo_frec_absoluta_medio = fields.Integer(string="Carga de trabajo FA Medio")
    carga_trabajo_frec_absoluta_alto = fields.Integer(string="Carga de trabajo FA Alto")
    carga_trabajo_frec_relativa_bajo = fields.Integer(string="Carga de trabajo FR Bajo")
    carga_trabajo_frec_relativa_medio = fields.Integer(string="Carga de trabajo FR Medio")
    carga_trabajo_frec_relativa_alto = fields.Integer(string="Carga de trabajo FR Alto")

    jornada_trabajo_frec_absoluta_bajo = fields.Integer(string="Jornada del Trabajo FA Bajo")
    jornada_trabajo_frec_absoluta_medio = fields.Integer(string="Jornada del Trabajo FA Medio")
    jornada_trabajo_frec_absoluta_alto = fields.Integer(string="Jornada del Trabajo FA Alto")
    jornada_trabajo_frec_relativa_bajo = fields.Integer(string="Jornada del Trabajo FR Bajo")
    jornada_trabajo_frec_relativa_medio = fields.Integer(string="Jornada del Trabajo FR Medio")
    jornada_trabajo_frec_relativa_alto = fields.Integer(string="Jornada del Trabajo FR Alto")

    soporte_apoyo_frec_absoluta_bajo = fields.Integer(string="Soporte y Apoyo FA Bajo")
    soporte_apoyo_frec_absoluta_medio = fields.Integer(string="Soporte y Apoyo FA Medio")
    soporte_apoyo_frec_absoluta_alto = fields.Integer(string="Soporte y Apoyo FA Alto")
    soporte_apoyo_frec_relativa_bajo = fields.Integer(string="Soporte y Apoyo FR Bajo")
    soporte_apoyo_frec_relativa_medio = fields.Integer(string="Soporte y Apoyo FR Medio")
    soporte_apoyo_frec_relativa_alto = fields.Integer(string="Soporte y Apoyo FR Alto")

    condiciones_trabajo_frec_absoluta_bajo = fields.Integer(string="Condiciones de Trabajo FA Bajo")
    condiciones_trabajo_frec_absoluta_medio = fields.Integer(string="Condiciones de Trabajo FA Medio")
    condiciones_trabajo_frec_absoluta_alto = fields.Integer(string="Condiciones de Trabajo FA Alto")
    condiciones_trabajo_frec_relativa_bajo = fields.Integer(string="Condiciones de Trabajo FR Bajo")
    condiciones_trabajo_frec_relativa_medio = fields.Integer(string="Condiciones de Trabajo FR Medio")
    condiciones_trabajo_frec_relativa_alto = fields.Integer(string="Condiciones de Trabajo FR Alto")

    liderazgo_frec_absoluta_bajo = fields.Integer(string="Liderazgo FA Bajo")
    liderazgo_frec_absoluta_medio = fields.Integer(string="Liderazgo FA Medio")
    liderazgo_frec_absoluta_alto = fields.Integer(string="Liderazgo FA Alto")
    liderazgo_frec_relativa_bajo = fields.Integer(string="Liderazgo FR Bajo")
    liderazgo_frec_relativa_medio = fields.Integer(string="Liderazgo FR Medio")
    liderazgo_frec_relativa_alto = fields.Integer(string="Liderazgo FR Alto")

    organizacion_trabajo_frec_absoluta_bajo = fields.Integer(string="Organización del Trabajo FA Bajo")
    organizacion_trabajo_frec_absoluta_medio = fields.Integer(string="Organización del Trabajo FA Medio")
    organizacion_trabajo_frec_absoluta_alto = fields.Integer(string="Organización del Trabajo FA Alto")
    organizacion_trabajo_frec_relativa_bajo = fields.Integer(string="Organización del Trabajo FR Bajo")
    organizacion_trabajo_frec_relativa_medio = fields.Integer(string="Organización del Trabajo FR Medio")
    organizacion_trabajo_frec_relativa_alto = fields.Integer(string="Organización del Trabajo FR Alto")

    igualdad_frec_absoluta_bajo = fields.Integer(string="Igualdad FA Bajo")
    igualdad_frec_absoluta_medio = fields.Integer(string="Igualdad FA Medio")
    igualdad_frec_absoluta_alto = fields.Integer(string="Igualdad FA Alto")
    igualdad_frec_relativa_bajo = fields.Integer(string="Igualdad FR Bajo")
    igualdad_frec_relativa_medio = fields.Integer(string="Igualdad FR Medio")
    igualdad_frec_relativa_alto = fields.Integer(string="Igualdad FR Alto")

    relaciones_interpersonales_frec_absoluta_bajo = fields.Integer(string="Relaciones Interpersonales FA Bajo")
    relaciones_interpersonales_frec_absoluta_medio = fields.Integer(string="Relaciones Interpersonales FA Medio")
    relaciones_interpersonales_frec_absoluta_alto = fields.Integer(string="Relaciones Interpersonales FA Alto")
    relaciones_interpersonales_frec_relativa_bajo = fields.Integer(string="Relaciones Interpersonales FR Bajo")
    relaciones_interpersonales_frec_relativa_medio = fields.Integer(string="Relaciones Interpersonales FR Medio")
    relaciones_interpersonales_frec_relativa_alto = fields.Integer(string="Relaciones Interpersonales FR Alto")

    desarrollo_competencias_frec_absoluta_bajo = fields.Integer(string="Desarrollo de Competencias FA Bajo")
    desarrollo_competencias_frec_absoluta_medio = fields.Integer(string="Desarrollo de Competencias FA Medio")
    desarrollo_competencias_frec_absoluta_alto = fields.Integer(string="Desarrollo de Competencias FA Alto")
    desarrollo_competencias_frec_relativa_bajo = fields.Integer(string="Desarrollo de Competencias FR Bajo")
    desarrollo_competencias_frec_relativa_medio = fields.Integer(string="Desarrollo de Competencias FR Medio")
    desarrollo_competencias_frec_relativa_alto = fields.Integer(string="Desarrollo de Competencias FR Alto")

    estabilidad_laboral_frec_absoluta_bajo = fields.Integer(string="Estabilidad laboral FA Bajo")
    estabilidad_laboral_frec_absoluta_medio = fields.Integer(string="Estabilidad laboral FA Medio")
    estabilidad_laboral_frec_absoluta_alto = fields.Integer(string="Estabilidad laboral FA Alto")
    estabilidad_laboral_frec_relativa_bajo = fields.Integer(string="Estabilidad laboral FR Bajo")
    estabilidad_laboral_frec_relativa_medio = fields.Integer(string="Estabilidad laboral FR Medio")
    estabilidad_laboral_frec_relativa_alto = fields.Integer(string="Estabilidad laboral FR Alto")

    reconocimiento_frec_absoluta_bajo = fields.Integer(string="Reconocimiento FA Bajo")
    reconocimiento_frec_absoluta_medio = fields.Integer(string="Reconocimiento FA Medio")
    reconocimiento_frec_absoluta_alto = fields.Integer(string="Reconocimiento FA Alto")
    reconocimiento_frec_relativa_bajo = fields.Integer(string="Reconocimiento FR Bajo")
    reconocimiento_frec_relativa_medio = fields.Integer(string="Reconocimiento FR Medio")
    reconocimiento_frec_relativa_alto = fields.Integer(string="Reconocimiento FR Alto")

    equilibrio_laboral_familiar_frec_absoluta_bajo = fields.Integer(string="Equilibrio laboral/familiar FA Bajo")
    equilibrio_laboral_familiar_frec_absoluta_medio = fields.Integer(string="Equilibrio laboral/familiar FA Medio")
    equilibrio_laboral_familiar_frec_absoluta_alto = fields.Integer(string="Equilibrio laboral/familiar FA Alto")
    equilibrio_laboral_familiar_frec_relativa_bajo = fields.Integer(string="Equilibrio laboral/familiar FR Bajo")
    equilibrio_laboral_familiar_frec_relativa_medio = fields.Integer(string="Equilibrio laboral/familiar FR Medio")
    equilibrio_laboral_familiar_frec_relativa_alto = fields.Integer(string="Equilibrio laboral/familiar FR Alto")

    _sql_constraints = [
        ("anio_entidad_id_unique", "check(1=1)", "No error"),
        ("anio_entidad_unique", "UNIQUE(anio, entidad_id)", "Entidad y año deben ser únicos, ya existe un registro")
    ]

    campos_a_validar = [
        'contenido_tarea_frec_relativa_bajo', 'contenido_tarea_frec_relativa_medio', 'contenido_tarea_frec_relativa_alto',
        'carga_trabajo_frec_relativa_bajo', 'carga_trabajo_frec_relativa_medio', 'carga_trabajo_frec_relativa_alto',
        'jornada_trabajo_frec_relativa_bajo', 'jornada_trabajo_frec_relativa_medio', 'jornada_trabajo_frec_relativa_alto',
        'soporte_apoyo_frec_relativa_bajo', 'soporte_apoyo_frec_relativa_medio', 'soporte_apoyo_frec_relativa_alto',
        'condiciones_trabajo_frec_relativa_bajo', 'condiciones_trabajo_frec_relativa_medio', 'condiciones_trabajo_frec_relativa_alto',
        'liderazgo_frec_relativa_bajo', 'liderazgo_frec_relativa_medio', 'liderazgo_frec_relativa_alto',
        'organizacion_trabajo_frec_relativa_bajo', 'organizacion_trabajo_frec_relativa_medio', 'organizacion_trabajo_frec_relativa_alto',
        'igualdad_frec_relativa_bajo', 'igualdad_frec_relativa_medio', 'igualdad_frec_relativa_alto',
        'relaciones_interpersonales_frec_relativa_bajo', 'relaciones_interpersonales_frec_relativa_medio', 'relaciones_interpersonales_frec_relativa_alto',
        'desarrollo_competencias_frec_relativa_bajo', 'desarrollo_competencias_frec_relativa_medio', 'desarrollo_competencias_frec_relativa_alto',
        'estabilidad_laboral_frec_relativa_bajo', 'estabilidad_laboral_frec_relativa_medio', 'estabilidad_laboral_frec_relativa_alto',
        'reconocimiento_frec_relativa_bajo', 'reconocimiento_frec_relativa_medio', 'reconocimiento_frec_relativa_alto',
        'equilibrio_laboral_familiar_frec_relativa_bajo', 'equilibrio_laboral_familiar_frec_relativa_medio', 'equilibrio_laboral_familiar_frec_relativa_alto'
    ]

    @api.constrains(*campos_a_validar)
    def _check_valores_rango(self):
        for record in self:
            for campo in self.campos_a_validar:
                valor = record[campo]
                if valor and (valor < 0 or valor > 100):
                    raise ValidationError("El valor de {} debe estar entre 0 y 100.".format(campo))

    @api.constrains('nota')
    def _check_nota(self):
        for record in self:
            if record.nota and len(record.nota) > 200:
                raise ValidationError("El valor de la Nota no debe exceder los 200 caracteres.")


class SeguimientoSaludServicioOtroProfesional(models.Model):
    _name = "seguimiento.salud.servicio.otro.profesional"
    _description = "Otro Profesional"
    _rec_name = "nombre_profesion"

    servicio_id = fields.Many2one(
        comodel_name="seguimiento.salud.servicio.sst",
        string="Servicio SSST",
        required=True,
    )
    nombre_profesion = fields.Char(string="Nombre de la profesión")
    cantidad = fields.Integer(string="Cantidad")


class HistoricoMedico(models.Model):
    _name = "historico.medico"
    _description = "Historico médico"

    anio = fields.Selection(
        selection=ANIO_SELECTION,
        default=str(ANIO_ACTUAL),
        string="Año de declaración",
        required=True,
    )

    medico_id = fields.Many2one(
        comodel_name="seguimiento.salud.medico",
        string="Profesional de salud",
        required=True,
    )

    entidad_id = fields.Many2one(
        comodel_name="res.users",
        string="Lugar de trabajo",
        default=lambda self: self.env.user.id,
        required=True,
    )


class InformeDetalle(models.Model):
    _name = "informe.detalle"
    _inherit = 'minsa.base.unlink'
    _description = "Informe Detalle"

    motivo_id = fields.Many2one(
        comodel_name="seguimiento.salud.data", string="Estado prepatogénico"
    )

    m_14_17 = fields.Integer(string="M (14-17)")
    f_14_17 = fields.Integer(string="F (14-17)")

    m_18_25 = fields.Integer(string="M (18-29)")
    f_18_25 = fields.Integer(string="F (18-29)")

    m_30_59 = fields.Integer(string="M (30-59)")
    f_30_59 = fields.Integer(string="F (30-59)")

    m_60 = fields.Integer(string="M (60+)")
    f_60 = fields.Integer(string="F (60+)")

    total = fields.Integer(
        string="Total detectados", compute="_compute_total", store=True
    )
    casos_detectados = fields.Integer(string="Casos detectados")
    casos_expuestos = fields.Integer(string="Trabj. expuestos al agente")

    informe_id = fields.Many2one(
        comodel_name="seguimiento.salud.informe", string="Informe"
    )

    tipo = fields.Selection(related="motivo_id.tipo", store=1)
    anio = fields.Selection(related="informe_id.anio", store=1)
    entidad_id = fields.Many2one(related="informe_id.entidad_id", store=1)
    medico_id = fields.Many2one(related="informe_id.medico_id", store=1)
    state = fields.Selection(related="informe_id.state", store=1)
    active = fields.Boolean(default=True)
    actividad_economica_ciiu = fields.Char(
        related="entidad_id.actividad_economica_ciiu", store=1
    )

    @api.depends(
        "m_14_17", "f_14_17", "m_18_25", "f_18_25", "m_30_59", "f_30_59", "m_60", "f_60"
    )
    def _compute_total(self):

        for record in self:
            record.update(
                {
                    "total": record.m_14_17
                    + record.f_14_17
                    + record.m_18_25
                    + record.f_18_25
                    + record.m_30_59
                    + record.f_30_59
                    + record.m_60
                    + record.f_60
                }
            )

    @api.constrains(
        "m_14_17",
        "f_14_17",
        "m_18_25",
        "f_18_25",
        "m_30_59",
        "f_30_59",
        "m_60",
        "f_60",
        "informe_id",
    )
    def _constraint_cantidad(self):
        for record in self.filtered(
            lambda rec: rec.motivo_id.tipo
            in [PREPATOLOGICO, GENERAL]
        ):
            if record.informe_id.cant_trab_eval_fem < sum(
                [record.f_14_17, record.f_18_25, record.f_30_59, record.f_60]
            ):
                mensaje = f"[{record.motivo_id.nombre}] El total de casos femeninos detectados "
                mensaje += "debe ser menor o igual a la cantidad de trabajadores femeninos evaluados."
                raise ValidationError(mensaje)

            if record.informe_id.cant_trab_eval_masc < sum(
                [record.m_14_17, record.m_18_25, record.m_30_59, record.m_60]
            ):
                mensaje = f"[{record.motivo_id.nombre}] El total de casos masculinos detectados "
                mensaje += "debe ser menor o igual a la cantidad de trabajadores masculinos evaluados."
                raise ValidationError(mensaje)

            cant_trab_total = (
                record.informe_id.cant_trab_eval_masc
                + record.informe_id.cant_trab_eval_fem
            )
            if cant_trab_total < record.total:
                raise ValidationError(
                    f"[{record.motivo_id.nombre}] El total por fila debe ser mayor o igual a la cantidad de trabajadores evaluados."
                )

    @api.constrains(
        "m_14_17",
        "f_14_17",
        "m_18_25",
        "f_18_25",
        "m_30_59",
        "f_30_59",
        "m_60",
        "f_60",
        "informe_id",
    )
    def _constraint_enfermedades_sospechosas(self):
        for record in self.filtered(
            lambda rec: rec.motivo_id.tipo
            in [GRUPO_1, GRUPO_2, GRUPO_3, GRUPO_4, GRUPO_5, GRUPO_6]
        ):
            if record.informe_id.cant_trab_eval_fem < sum(
                [record.f_14_17, record.f_18_25, record.f_30_59, record.f_60]
            ):
                mensaje = f"[{record.motivo_id.nombre}] El total de casos femeninos detectados "
                mensaje += "debe ser menor o igual a la cantidad de trabajadores femeninos expuestos al agente."
                raise ValidationError(mensaje)

            if record.informe_id.cant_trab_eval_masc < sum(
                [record.m_14_17, record.m_18_25, record.m_30_59, record.m_60]
            ):
                mensaje = f"[{record.motivo_id.nombre}] El total de casos masculinos detectados "
                mensaje += "debe ser menor o igual a la cantidad de trabajadores masculinos expuestos al agente."
                raise ValidationError(mensaje)

            cant_trab_eval_total = (
                record.informe_id.cant_trab_eval_masc
                + record.informe_id.cant_trab_eval_fem
            )
            if (
                record.total > record.casos_expuestos
                or record.casos_expuestos > cant_trab_eval_total
            ):
                raise ValidationError(
                    f"[{record.motivo_id.nombre}] La 'cantidad de casos expuestos' debe ser mayor a la 'cantidad de casos detectados' pero menor al 'Total de evaluados'"
                )

            if cant_trab_eval_total < record.total:
                raise ValidationError(
                    f"[{record.motivo_id.nombre}] El total por fila debe ser mayor o igual a la cantidad de trabajadores evaluados"
                )

    @api.constrains(
        "m_14_17",
        "f_14_17",
        "m_18_25",
        "f_18_25",
        "m_30_59",
        "f_30_59",
        "m_60",
        "f_60",
        "informe_id",
    )
    def _constraint_emergencia_sanitaria(self):
        for record in self.filtered(
            lambda rec: rec.motivo_id.tipo in [EMERGENCIA_SANITARIA]
        ):
            if record.informe_id.cant_trab_fem < sum(
                [record.f_14_17, record.f_18_25, record.f_30_59, record.f_60]
            ):
                mensaje = f"[{record.motivo_id.nombre}] El total de casos femeninos detectados "
                mensaje += (
                    "debe ser menor o igual a la cantidad de trabajadores femeninos."
                )
                raise ValidationError(mensaje)

            if record.informe_id.cant_trab_masc < sum(
                [record.m_14_17, record.m_18_25, record.m_30_59, record.m_60]
            ):
                mensaje = f"[{record.motivo_id.nombre}] El total de casos masculinos detectados "
                mensaje += (
                    "debe ser menor o igual a la cantidad de trabajadores masculinos."
                )
                raise ValidationError(mensaje)

            cant_trab_total = (
                record.informe_id.cant_trab_masc + record.informe_id.cant_trab_fem
            )
            if cant_trab_total < record.total:
                raise ValidationError(
                    f"[{record.motivo_id.nombre}] El total por fila debe ser mayor o igual a la cantidad de trabajadores."
                )


class SeguimientoSaludInforme(models.Model):
    _name = "seguimiento.salud.informe"
    _inherit = ['minsa.base.unlink', 'mail.thread', 'mail.activity.mixin']
    _description = "Informe Seguimiento Salud"
    _rec_name = "anio"

    name = fields.Char(
        string="Correlativo", 
        copy=False, 
        readonly=True
    )
    anio = fields.Selection(
        selection=ANIO_SELECTION,
        default=str(ANIO_ACTUAL - 1),
        string="Año de declaración",
        required=True,
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]},
    )
    entidad_id = fields.Many2one(
        comodel_name="res.users",
        string="Lugar de trabajo",
        default=lambda self: self.env.user.id,
        required=True,
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]},
    )
    entidad_ruc = fields.Char(
        related="entidad_id.ruc",
        string="Nro. RUC",
    )
    entidad_ciiu = fields.Char(
        related="entidad_id.ciuu",
        string="Código CIIU",
    )
    actividad_economica_ciiu = fields.Char(
        related="entidad_id.actividad_economica_ciiu",
        string="Sección de la actividad económica",
    )
    medico_id = fields.Many2one(
        comodel_name="seguimiento.salud.medico",
        string="Profesional de salud",
        required=True,
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]},
    )

    state = fields.Selection(
        selection=[
            (PENDIENTE, "Pendiente"),
            (ENVIADO, "Enviado"),
            (OBSERVADO, "Observado"),
            (RECIBIDO, "Recibido"),
        ],
        default=PENDIENTE,
        string="Estado",
    )
    cant_trab_masc = fields.Integer(
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]}
    )
    cant_trab_fem = fields.Integer(
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]}
    )
    cant_trab_total = fields.Integer(compute="_compute_total")
    cant_trab_eval_masc = fields.Integer(
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]}
    )
    cant_trab_eval_fem = fields.Integer(
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]}
    )
    cant_trab_eval_total = fields.Integer(compute="_compute_total")
    cant_trab_aptos = fields.Integer(
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]}
    )
    cant_trab_aptos_con_rest = fields.Integer(
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]}
    )
    cant_trab_no_aptos = fields.Integer(
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]}
    )
    cant_trab_emo_ingreso = fields.Integer(
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]}
    )
    cant_trab_emo_periodico = fields.Integer(
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]}
    )
    cant_trab_emo_retiro = fields.Integer(
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]}
    )

    grupos = fields.Selection(
        selection=[
            (TODOS, "Todos los grupos"),
            (GRUPO_1, "Grupo 1"),
            (GRUPO_2, "Grupo 2"),
            (GRUPO_3, "Grupo 3"),
            (GRUPO_4, "Grupo 4"),
            (GRUPO_5, "Grupo 5"),
            (GRUPO_6, "Grupo 6"),
        ],
        default=TODOS,
        string="Grupos",
    )

    detalle_prepatologico_ids = fields.One2many(
        comodel_name="informe.detalle",
        inverse_name="informe_id",
        string="Estados prepatológicos",
        domain=[("motivo_id.tipo", "=", PREPATOLOGICO)],
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]},
    )
    detalle_enfermedad_general_ids = fields.One2many(
        comodel_name="informe.detalle",
        inverse_name="informe_id",
        string="Enfermedades generales",
        domain=[("motivo_id.tipo", "=", GENERAL)],
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]},
    )
    detalle_enfermedad_profesional_ids = fields.One2many(
        comodel_name="informe.detalle",
        inverse_name="informe_id",
        string="Enfermedades profesionales",
        domain=[
            (
                "motivo_id.tipo",
                "in",
                [GRUPO_1, GRUPO_2, GRUPO_3, GRUPO_4, GRUPO_5, GRUPO_6],
            ),
            ("active", "=", True),
        ],
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]},
    )

    detalle_emergencia_sanitaria_ids = fields.One2many(
        comodel_name="informe.detalle",
        inverse_name="informe_id",
        string="Emergencia sanitaria",
        domain=[("motivo_id.tipo", "=", EMERGENCIA_SANITARIA)],
        states={RECIBIDO: [("readonly", True)], ENVIADO: [("readonly", True)]},
    )
    observacion_is_readonly = fields.Boolean(compute='_compute_field_is_readonly')
    observacion_is_hide = fields.Boolean(compute='_compute_field_is_readonly')
    was_observed = fields.Boolean()
    observacion = fields.Text(string="Observación")
    conclusiones_recomendaciones_is_readonly = fields.Boolean(compute='_compute_field_is_readonly')
    conclusiones = fields.Text(string="Conclusiones")
    recomendaciones = fields.Text(string="Recomendaciones")
    mostrar_botones_diresa = fields.Boolean(compute="_compute_mostrar_botones_diresa")

    recibido_date = fields.Date('Fecha de Recibido')
    nro_expediente = fields.Char('N° Expediente')

    is_without_eval = fields.Boolean(
        string='Sin Evaluación',
        compute='_compute_is_without_eval'
    )
    diresa_id = fields.Many2one(related='create_uid.diresa_id', store=True)

    def _get_domain(self, domain):
        if self.env.user.diresa_id:
            domain = expression.AND([domain, [('diresa_id', '=', self.env.user.diresa_id.id)]])
        return domain

    @api.model
    def _search(self, domain, offset=0, limit=None, order=None, count=False, access_rights_uid=None):
        if self.env.user.has_group('seguimiento_salud.group_seguimiento_salud_digeresa'):
            domain = self._get_domain(domain)
        return super(SeguimientoSaludInforme, self)._search(
            domain, offset=offset, limit=limit, order=order, count=count, access_rights_uid=access_rights_uid
        )

    @api.model
    def _web_read_group(
            self, domain, fields, groupby, limit=None, offset=0, orderby=False,
            lazy=True, expand=False, expand_limit=None, expand_orderby=False):
        if self.env.user.has_group('seguimiento_salud.group_seguimiento_salud_digeresa'):
            domain = self._get_domain(domain)
        return super(SeguimientoSaludInforme, self)._web_read_group(
            domain, fields, groupby, limit=limit, offset=offset, orderby=orderby,
            lazy=lazy, expand=expand, expand_limit=expand_limit, expand_orderby=expand_orderby
        )

    @api.depends('state')
    def _compute_is_without_eval(self):
        without_eval = self.env['ir.config_parameter'].sudo().get_param('seguimiento_salud.without_eval', False)
        for rec in self:
            rec.is_without_eval = without_eval

    _sql_constraints = [
        ("anio_entidad_id_unique", "check(1=1)", "No error"),
        ("anio_entidad_unique", "check(1=1)", "No error"),
        ("anio_entidad_active_unique", "UNIQUE(anio, entidad_id, active)", "Entidad y año deben ser únicos, ya existe un registro"),
    ]

    @api.depends('state')
    def _compute_field_is_readonly(self):
        for rec in self:
            if self.env.user.has_group('seguimiento_salud.group_seguimiento_salud_diresa'):
                rec.observacion_is_readonly = False if rec.state == ENVIADO else True
                rec.observacion_is_hide = False
            else:
                rec.observacion_is_readonly = True
                if rec.state == OBSERVADO or rec.was_observed:
                    rec.observacion_is_hide = False
                else:
                    rec.observacion_is_hide = True
            if self.env.user.has_group('seguimiento_salud.group_seguimiento_salud_ejecutor'):
                rec.conclusiones_recomendaciones_is_readonly = False if rec.state in [PENDIENTE, OBSERVADO] else True
            else:
                rec.conclusiones_recomendaciones_is_readonly = True

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        data = self.env["seguimiento.salud.data"].search([])
        res.update(
            {
                "detalle_prepatologico_ids": [
                    (0, 0, {"motivo_id": record.id})
                    for record in data.filtered(lambda rec: rec.tipo == PREPATOLOGICO)
                ],
                "detalle_enfermedad_general_ids": [
                    (0, 0, {"motivo_id": record.id})
                    for record in data.filtered(lambda rec: rec.tipo == GENERAL)
                ],
                "detalle_enfermedad_profesional_ids": [
                    (0, 0, {"motivo_id": record.id})
                    for record in data.filtered(
                        lambda rec: rec.tipo
                        in [GRUPO_1, GRUPO_2, GRUPO_3, GRUPO_4, GRUPO_5, GRUPO_6]
                    )
                ],
                "detalle_emergencia_sanitaria_ids": [
                    (0, 0, {"motivo_id": record.id})
                    for record in data.filtered(
                        lambda rec: rec.tipo == EMERGENCIA_SANITARIA
                    )
                ],
            }
        )
        return res

    @api.depends("state")
    def _compute_mostrar_botones_diresa(self):
        for record in self:
            record.update(
                {
                    "mostrar_botones_diresa": record.state == ENVIADO
                    and self.env.user.has_group(
                        "seguimiento_salud.group_seguimiento_salud_diresa"
                    )
                    and not self.env.user.has_group(
                        "seguimiento_salud.group_seguimiento_salud_ejecutor"
                    )
                }
            )

    @api.depends(
        "cant_trab_masc", "cant_trab_fem", "cant_trab_eval_masc", "cant_trab_eval_fem"
    )
    def _compute_total(self):
        for record in self:
            record.update(
                {
                    "cant_trab_total": record.cant_trab_masc + record.cant_trab_fem,
                    "cant_trab_eval_total": record.cant_trab_eval_masc
                    + record.cant_trab_eval_fem,
                }
            )

    def write(self, vals):
        mensaje_revisor = "Este informe se encuentra en revisión por DIGESA. "
        mensaje_revisor += "En caso sea observado podrá editar la información cuando sea devuelto por el revisor."

        mensaje_diresa = "El mensaje mostrado no corresponde al usuario logueado. "
        mensaje_diresa += "Mensaje: Los datos del informe no son editables. Indique las sugerencias desde el campo “Observaciones"
        if 'active' in vals and self.env.user.es_admin():
            return super(SeguimientoSaludInforme, self).write(vals)
        if self.env.user.es_diresa():
            if 'nro_expediente' in vals:
                pass
            elif (
                "state" not in vals and "observacion" not in vals and "grupos" not in vals
            ):
                raise ValidationError(mensaje_diresa)
        for record in self:
            if (
                record.state == ENVIADO
                and self.env.user.es_ejecutor()
                and "grupos" not in vals
            ):
                raise ValidationError(mensaje_revisor)
            if 'observacion' in vals and not vals.get('observacion'):
                vals.update({'was_observed': False})
        return super(SeguimientoSaludInforme, self).write(vals)

    def accion_enviar(self):
        self.ensure_one()
        self._constraint_detalle()
        if sum(self.detalle_enfermedad_profesional_ids.mapped("casos_expuestos")) < sum(
            self.detalle_enfermedad_profesional_ids.mapped("total")
        ):
            raise ValidationError(
                "El total de casos expuesto debe ser mayor al total detectados en la sección “Enfermedades profesionales sospechosas”"
            )

        if not self.name:
            if self.create_uid.sudo().ejecutor_salud:
                seq_code = "seguimiento.salud.informe.vst.s"
            else:
                seq_code = "seguimiento.salud.informe.vst.o"
            correlativo = self.env["ir.sequence"].sudo().next_by_code(seq_code)
            self.update({"name": correlativo})

        # Informes SIN evaluación de usuario DIGESA.
        if self.is_without_eval:
            self.accion_recibir()
        else:
            template = self.env.ref(
                "seguimiento_salud.email_template_seguimiento_salud_informe_send"
            )
            template.send_mail(self.id, force_send=True)
            self.update({"state": ENVIADO})

    def accion_observar(self):
        self.ensure_one()
        # SI NO es Informes SIN evaluación de usuario DIGESA.
        if not self.is_without_eval:
            if not self.nro_expediente:
                raise ValidationError("Debe de ingresar el N° Expediente.")
        if not self.observacion:
            raise ValidationError("Debe de ingresar la observación.")

        self.write({'state': OBSERVADO, 'was_observed': True})

    def accion_recibir(self):
        self.ensure_one()
        # SI NO es Informes SIN evaluación de usuario DIGESA.
        if not self.is_without_eval:
            if not self.nro_expediente:
                raise ValidationError('Debe de ingresar el N° Expediente.')
        self.write({'state': RECIBIDO, 'recibido_date': fields.Date.context_today(self)})
        self.action_send_mail()

    def action_print(self):
        self.ensure_one()
        return self.env.ref('seguimiento_salud.action_report_seguimiento_salud_informe').report_action(self)

    def action_pendiente(self):
        self.ensure_one()
        self.write({'state': PENDIENTE})

    def unlink(self):
        if not self.env.user.es_admin():
            for record in self:
                if record.state not in PENDIENTE:
                    raise ValidationError("Solo es posible eliminar en estado Pendiente")
        return super(SeguimientoSaludInforme, self).unlink()

    @api.onchange("grupos")
    def aplicar_filtro(self):
        if not self.grupos or not self.ids:
            return

        domain = [
            ("tipo", "=", self.grupos),
            ("active", "=", False),
            ("informe_id", "in", self.ids),
        ]
        if self.grupos == TODOS:
            domain = [("active", "=", False), ("informe_id", "in", self.ids)]

        self.env["informe.detalle"].search(
            [
                ("informe_id", "in", self.ids),
                (
                    "tipo",
                    "in",
                    [GRUPO_1, GRUPO_2, GRUPO_3, GRUPO_4, GRUPO_5, GRUPO_6],
                ),
            ]
        ).write({"active": False})
        self.env["informe.detalle"].search(domain).write({"active": True})

    @api.constrains(
        "cant_trab_aptos",
        "cant_trab_aptos_con_rest",
        "cant_trab_no_aptos",
        "cant_trab_emo_ingreso",
        "cant_trab_emo_periodico",
        "cant_trab_emo_retiro",
        "cant_trab_eval_masc",
        "cant_trab_eval_fem",
    )
    def _constraint_cant_trabajadores(self):
        for record in self:
            if record.cant_trab_eval_total != sum(
                [
                    record.cant_trab_aptos,
                    record.cant_trab_aptos_con_rest,
                    record.cant_trab_no_aptos,
                ]
            ):
                raise ValidationError(
                    "La suma de Aptos, Apto con restricciones y No aptos debe ser igual a la cantidad total de trabajadores evaluados"
                )

            if record.cant_trab_eval_total != sum(
                [
                    record.cant_trab_emo_ingreso,
                    record.cant_trab_emo_periodico,
                    record.cant_trab_emo_retiro,
                ]
            ):
                raise ValidationError(
                    "La suma de Ingreso, Periodico y Retiro debe ser igual a la cantidad total de trabajadores evaluados"
                )

            if record.cant_trab_eval_fem > record.cant_trab_fem:
                raise ValidationError(
                    "La cantidad de femeninos evaluados debe ser menor o igual a la cantidad de trabajadores femeninos"
                )
            if record.cant_trab_eval_masc > record.cant_trab_masc:
                raise ValidationError(
                    "La cantidad de masculinos evaluados debe ser menor o igual a la cantidad de trabajadores masculinos"
                )

    @api.constrains(
        "detalle_prepatologico_ids",
        "detalle_enfermedad_general_ids",
        "detalle_enfermedad_profesional_ids",
        "detalle_emergencia_sanitaria_ids",
        "cant_trab_eval_masc",
        "cant_trab_eval_fem",
    )
    def _constraint_detalle(self):
        def validar_casos_detectados(detalle, cant_trab_eval_total, page):
            total_casos_detectados = detalle.mapped("total")
            if any(total_line > cant_trab_eval_total for total_line in total_casos_detectados):
                raise ValidationError(
                    f"[{page}] El total de casos detectados debe ser menor o igual al total de trabajadores evaluados"
                )

        for record in self:
            record.detalle_prepatologico_ids.mapped(
                lambda rec: rec._constraint_cantidad()
            )
            record.detalle_enfermedad_general_ids.mapped(
                lambda rec: rec._constraint_cantidad()
            )

            record.detalle_enfermedad_profesional_ids.mapped(
                lambda rec: rec._constraint_enfermedades_sospechosas()
            )
            record.detalle_emergencia_sanitaria_ids.mapped(
                lambda rec: rec._constraint_cantidad()
            )
            cant_trab_eval_total = (
                record.cant_trab_eval_fem + record.cant_trab_eval_masc
            )

            """
            validar_casos_detectados(
                record.detalle_prepatologico_ids,
                cant_trab_eval_total,
                "Estados prepatológicos",
            )
            """

            validar_casos_detectados(
                record.detalle_enfermedad_general_ids,
                cant_trab_eval_total,
                "Enfermadades en general",
            )
            """
            validar_casos_detectados(
                record.detalle_enfermedad_profesional_ids,
                cant_trab_eval_total,
                "Enfermedades profesionales sospechosas",
            )
            """

            """
            validar_casos_detectados(
                record.detalle_emergencia_sanitaria_ids,
                cant_trab_eval_total,
                "Enfermedades en caso de emergencia sanitaria",
            )
            """

    def _get_report_base_filename(self):
        self.ensure_one()
        return 'Constancia-%s' % self.anio

    def action_send_mail(self):
        template = self.env.ref(
            "seguimiento_salud.email_template_seguimiento_salud_informe"
        )
        template.send_mail(self.id, force_send=True)

    @api.model
    def get_view(self, view_id=None, view_type='form', **options):
        res = super(SeguimientoSaludInforme, self).get_view(view_id, view_type, **options)
        doc = etree.XML(res['arch'])
        if view_type == 'form':
            if not self.env.user.has_group('seguimiento_salud.group_seguimiento_salud_diresa'):
                for field in res['models'][self._name]:
                    if field == 'nro_expediente':
                        for node in doc.xpath("//field[@name='%s']" % field):
                            node.set('readonly', '1')
                            modifiers = json.loads(node.get('modifiers', '{}'))
                            modifiers['readonly'] = True
                            node.set("modifiers", json.dumps(modifiers))

        res['arch'] = etree.tostring(doc, encoding='unicode')
        return res

    def action_descargar_informe(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "url": f"/seguimiento/salud/informe/excel/{self.id}",
            "target": "self",
        }

    def action_descargar_plantilla(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "url": f"/seguimiento/salud/informe/plantilla/{self.id}",
            "target": "self",
        }

    def action_importar_excel(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Importar informe Excel",
            "res_model": "informe.import.wizard",
            "views": [(self.env.ref('seguimiento_salud.informe_import_wizard_view_form').id, 'form')],
            "target": "new",
            "context": {'default_informe_id': self.id},
        }
