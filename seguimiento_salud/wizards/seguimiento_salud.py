import base64
from collections import defaultdict
from datetime import datetime
import io
import string

import xlwt
from odoo import api, fields, models

ANIO_ACTUAL = datetime.now().year
ANIO_SELECTION = [(str(i), i) for i in range(ANIO_ACTUAL - 1, ANIO_ACTUAL + 3)]

TRABAJADORES_ANIO = "trabajadores_anio"
EMO = "emo"
APTITUD = "aptitud"

TIPO = [
    (TRABAJADORES_ANIO, "Sexo de trabajadores por año"),
    (EMO, "EMOs (Ingreso, Periódico y de retiro)"),
    (APTITUD, "Valoreación de la aptitud médico ocupacional"),
]


class SeguimientoSaludIndicador(models.TransientModel):
    _name = "seguimiento.salud.indicador"
    _description = "Seguimiento Salud Indicador"

    anio = fields.Selection(
        selection=ANIO_SELECTION,
        default=str(ANIO_ACTUAL),
        string="Año de declaración",
        required=True,
    )
    # tipo = fields.Selection(selection=TIPO, string="Tipo")
    detalle_ids = fields.Many2many(
        comodel_name="indicador.detalle",
        relation="indicador_detalle_eval",
        column1="indicador_id",
        column2="detalle_id",
        readonly=True,
    )
    detalle_emo_ids = fields.Many2many(
        comodel_name="indicador.detalle",
        relation="indicador_detalle_emo",
        column1="indicador_id",
        column2="detalle_id",
        readonly=True,
    )
    detalle_aptitud_ids = fields.Many2many(
        comodel_name="indicador.detalle",
        relation="indicador_detalle_aptitud",
        column1="indicador_id",
        column2="detalle_id",
        readonly=True,
    )

    generate_xls_file = fields.Binary(
        "Generated file",
        help="Technical field used to temporarily hold the generated XLS file before its downloaded.",
    )

    @api.onchange("anio")
    def _onchange_anio(self):
        if not self.anio:
            return

        informes = self.env["seguimiento.salud.informe"].search(
            [("anio", "=", self.anio), ("state", "=", "recibido")]
        )
        self.update(
            {
                "detalle_ids": [(6, 0, [])],
                "detalle_emo_ids": [(6, 0, [])],
                "detalle_aptitud_ids": [(6, 0, [])],
            }
        )
        total_trab_eval_masc = sum(informes.mapped("cant_trab_eval_masc"))
        total_trab_eval_fem = sum(informes.mapped("cant_trab_eval_fem"))
        total_trab_eval = total_trab_eval_masc + total_trab_eval_fem

        total_trab_aptos = sum(informes.mapped("cant_trab_aptos"))
        total_trab_aptos_con_rest = sum(informes.mapped("cant_trab_aptos_con_rest"))
        total_trab_no_aptos = sum(informes.mapped("cant_trab_no_aptos"))
        total_trab_apto = (
            total_trab_aptos + total_trab_aptos_con_rest + total_trab_no_aptos
        )

        total_trab_emo_ingreso = sum(informes.mapped("cant_trab_emo_ingreso"))
        total_trab_emo_periodico = sum(informes.mapped("cant_trab_emo_periodico"))
        total_trab_emo_retiro = sum(informes.mapped("cant_trab_emo_retiro"))
        total_trab_emo = (
            total_trab_emo_ingreso + total_trab_emo_periodico + total_trab_emo_retiro
        )

        for caracter in list(string.ascii_uppercase):
            informes_ciiu = informes.filtered(
                lambda rec: rec.entidad_id.actividad_economica_ciiu == caracter
            )

            cant_trab_masc = sum(informes_ciiu.mapped("cant_trab_masc"))
            cant_trab_fem = sum(informes_ciiu.mapped("cant_trab_masc"))
            cant_trab = cant_trab_masc + cant_trab_fem

            if not cant_trab:
                self.update(
                    {
                        "detalle_ids": [(0, 0, {"ciiu": caracter})],
                        "detalle_emo_ids": [(0, 0, {"ciiu": caracter})],
                        "detalle_aptitud_ids": [(0, 0, {"ciiu": caracter})],
                    }
                )

                continue

            cant_trab_eval_masc = sum(informes_ciiu.mapped("cant_trab_eval_masc"))
            cant_trab_eval_fem = sum(informes_ciiu.mapped("cant_trab_eval_fem"))
            cant_trab_eval = cant_trab_eval_masc + cant_trab_eval_fem

            cant_trab_aptos = sum(informes_ciiu.mapped("cant_trab_aptos"))
            cant_trab_aptos_con_rest = sum(
                informes_ciiu.mapped("cant_trab_aptos_con_rest")
            )
            cant_trab_no_aptos = sum(informes_ciiu.mapped("cant_trab_no_aptos"))
            cant_trab_apt_total = (
                cant_trab_aptos + cant_trab_aptos_con_rest + cant_trab_no_aptos
            )

            cant_trab_emo_ingreso = sum(informes_ciiu.mapped("cant_trab_emo_ingreso"))
            cant_trab_emo_periodico = sum(
                informes_ciiu.mapped("cant_trab_emo_periodico")
            )
            cant_trab_emo_retiro = sum(informes_ciiu.mapped("cant_trab_emo_retiro"))
            cant_trab_emo_total = (
                cant_trab_emo_ingreso + cant_trab_emo_periodico + cant_trab_emo_retiro
            )
            porc_trab_eval_masc = total_trab_eval_masc > 0 and (cant_trab_eval_masc / total_trab_eval_masc)*100 or 0
            porc_trab_eval_fem = total_trab_eval_fem > 0 and (cant_trab_eval_fem / total_trab_eval_fem) * 100 or 0
            porc_trab_eval_total = total_trab_eval > 0 and (cant_trab_eval / total_trab_eval) * 100 or 0
            porc_trab_aptos = total_trab_aptos and (cant_trab_aptos / total_trab_aptos) * 100 or 0
            porc_trab_aptos_con_rest = total_trab_aptos_con_rest > 0 and (cant_trab_aptos_con_rest / total_trab_aptos_con_rest)*100 or 0
            porc_trab_no_aptos = total_trab_no_aptos > 0 and (cant_trab_no_aptos / total_trab_no_aptos) * 100 or 0
            porc_trab_apt_total = total_trab_apto > 0 and (cant_trab_apt_total / total_trab_apto) * 100 or 0
            porc_trab_emo_ingreso = total_trab_emo_ingreso and (cant_trab_emo_ingreso / total_trab_emo_ingreso)*100 or 0
            porc_trab_emo_periodico = total_trab_emo_periodico > 0 and (cant_trab_emo_periodico / total_trab_emo_periodico)*100 or 0
            porc_trab_emo_retiro = total_trab_emo_retiro > 0 and (cant_trab_emo_retiro / total_trab_emo_retiro)*100 or 0
            porc_trab_emo_total = total_trab_emo > 0 and (cant_trab_emo_total / total_trab_emo) * 100 or 0

            valor = {
                "ciiu": caracter,
                "cant_trab_eval_masc": cant_trab_eval_masc,
                "cant_trab_eval_fem": cant_trab_eval_fem,
                "cant_trab_eval_total": cant_trab_eval,
                "porc_trab_eval_masc": porc_trab_eval_masc,
                "porc_trab_eval_fem": porc_trab_eval_fem,
                "porc_trab_eval_total": porc_trab_eval_total,
                "cant_trab_aptos": cant_trab_aptos,
                "cant_trab_aptos_con_rest": cant_trab_aptos_con_rest,
                "cant_trab_no_aptos": cant_trab_no_aptos,
                "porc_trab_aptos": porc_trab_aptos,
                "porc_trab_aptos_con_rest": porc_trab_aptos_con_rest,
                "porc_trab_no_aptos": porc_trab_no_aptos,
                "cant_trab_apt_total": cant_trab_apt_total,
                "porc_trab_apt_total": porc_trab_apt_total,
                "cant_trab_emo_ingreso": cant_trab_emo_ingreso,
                "cant_trab_emo_periodico": cant_trab_emo_periodico,
                "cant_trab_emo_retiro": cant_trab_emo_retiro,
                "cant_trab_emo_total": cant_trab_emo_total,
                "porc_trab_emo_ingreso": porc_trab_emo_ingreso,
                "porc_trab_emo_periodico": porc_trab_emo_periodico,
                "porc_trab_emo_retiro": porc_trab_emo_retiro,
                "porc_trab_emo_total": porc_trab_emo_total,
            }

            self.update(
                {
                    "detalle_ids": [(0, 0, valor)],
                    "detalle_emo_ids": [(0, 0, valor)],
                    "detalle_aptitud_ids": [(0, 0, valor)],
                }
            )

    def action_generate(self):
        self.ensure_one()

        file_data = io.BytesIO()
        filename = "Indicadores.xls"
        workbook = xlwt.Workbook(encoding="utf-8")
        self.generar_excel_detalle(workbook)
        self.generar_excel_detalle_emo(workbook)
        self.generar_excel_detalle_aptitud(workbook)

        workbook.save(file_data)
        file_data.seek(0)
        self.generate_xls_file = base64.b64encode(file_data.read())

        return {
            "type": "ir.actions.act_url",
            "target": "self",
            "url": f"/web/content?model={self._name}&download=true&field=generate_xls_file&filename={filename}&id={self.id}",
        }

    def generar_excel_detalle(self, workbook):
        worksheet = workbook.add_sheet("Sexo de trabajadores por año")
        row_index = 0

        worksheet.write_merge(
            row_index, row_index + 1, 0, 0, "ACTIVIDAD ECONÓNICA SEGÚN EL CIIU"
        )
        worksheet.write_merge(row_index, row_index, 1, 2, "MASCULINO")
        worksheet.write_merge(row_index, row_index, 3, 4, "FEMENINO")
        worksheet.write_merge(row_index, row_index, 5, 6, "TOTAL")

        row_index += 1
        worksheet.write(row_index, 1, label="CANTIDAD")
        worksheet.write(row_index, 2, label="PORCENTAJE")
        worksheet.write(row_index, 3, label="CANTIDAD")
        worksheet.write(row_index, 4, label="PORCENTAJE")
        worksheet.write(row_index, 5, label="CANTIDAD")
        worksheet.write(row_index, 6, label="PORCENTAJE")

        row_index += 1
        totales = defaultdict(int)
        for item in self.detalle_ids:
            worksheet.write(row_index, 0, label=item.ciiu)
            worksheet.write(row_index, 1, label=item.cant_trab_eval_masc)
            worksheet.write(row_index, 2, label=item.porc_trab_eval_masc)
            worksheet.write(row_index, 3, label=item.cant_trab_eval_fem)
            worksheet.write(row_index, 4, label=item.porc_trab_eval_fem)
            worksheet.write(row_index, 5, label=item.cant_trab_eval_total)
            worksheet.write(row_index, 6, label=item.porc_trab_eval_total)
            row_index += 1
            totales["cant_trab_eval_masc"] = item.cant_trab_eval_masc
            totales["porc_trab_eval_masc"] = item.porc_trab_eval_masc
            totales["cant_trab_eval_fem"] = item.cant_trab_eval_fem
            totales["porc_trab_eval_fem"] = item.porc_trab_eval_fem
            totales["cant_trab_eval_total"] = item.cant_trab_eval_total
            totales["porc_trab_eval_total"] = item.porc_trab_eval_total

        col_index = 1
        for value in totales.values():
            worksheet.write(row_index, col_index, label=value)
            col_index += 1

    def generar_excel_detalle_emo(self, workbook):
        worksheet = workbook.add_sheet("EMOS(Ingreso, Periódico y de retiro)")
        row_index = 0

        worksheet.write_merge(
            row_index, row_index + 1, 0, 0, "ACTIVIDAD ECONÓNICA SEGÚN EL CIIU"
        )
        worksheet.write_merge(row_index, row_index, 1, 2, "INGRESO")
        worksheet.write_merge(row_index, row_index, 3, 4, "PERIÓDICO")
        worksheet.write_merge(row_index, row_index, 5, 6, "RETIRO")
        worksheet.write_merge(row_index, row_index, 7, 8, "TOTAL")

        row_index += 1
        worksheet.write(row_index, 1, label="CANTIDAD")
        worksheet.write(row_index, 2, label="PORCENTAJE")
        worksheet.write(row_index, 3, label="CANTIDAD")
        worksheet.write(row_index, 4, label="PORCENTAJE")
        worksheet.write(row_index, 5, label="CANTIDAD")
        worksheet.write(row_index, 6, label="PORCENTAJE")
        worksheet.write(row_index, 7, label="CANTIDAD")
        worksheet.write(row_index, 8, label="PORCENTAJE")

        row_index += 1
        totales = defaultdict(int)
        for item in self.detalle_ids:
            worksheet.write(row_index, 0, label=item.ciiu)
            worksheet.write(row_index, 1, label=item.cant_trab_emo_ingreso)
            worksheet.write(row_index, 2, label=item.porc_trab_emo_ingreso)
            worksheet.write(row_index, 3, label=item.cant_trab_emo_periodico)
            worksheet.write(row_index, 4, label=item.porc_trab_emo_periodico)
            worksheet.write(row_index, 5, label=item.cant_trab_emo_retiro)
            worksheet.write(row_index, 6, label=item.porc_trab_emo_retiro)
            worksheet.write(row_index, 7, label=item.cant_trab_emo_total)
            worksheet.write(row_index, 8, label=item.porc_trab_emo_total)
            row_index += 1
            totales["cant_trab_emo_ingreso"] = item.cant_trab_emo_ingreso
            totales["porc_trab_emo_ingreso"] = item.porc_trab_emo_ingreso
            totales["cant_trab_emo_periodico"] = item.cant_trab_emo_periodico
            totales["porc_trab_emo_periodico"] = item.porc_trab_emo_periodico
            totales["cant_trab_emo_retiro"] = item.cant_trab_emo_retiro
            totales["porc_trab_emo_retiro"] = item.porc_trab_emo_retiro
            totales["cant_trab_emo_total"] = item.cant_trab_emo_total
            totales["porc_trab_emo_total"] = item.porc_trab_emo_total

        col_index = 1
        for value in totales.values():
            worksheet.write(row_index, col_index, label=value)
            col_index += 1

    def generar_excel_detalle_aptitud(self, workbook):
        worksheet = workbook.add_sheet("Valoración de la aptitud médico ocupacional")
        row_index = 0

        worksheet.write_merge(
            row_index, row_index + 1, 0, 0, "ACTIVIDAD ECONÓNICA SEGÚN EL CIIU"
        )
        worksheet.write_merge(row_index, row_index, 1, 2, "APTO")
        worksheet.write_merge(row_index, row_index, 3, 4, "APTO CON REST")
        worksheet.write_merge(row_index, row_index, 5, 6, "NO APTO")
        worksheet.write_merge(row_index, row_index, 7, 8, "TOTAL")

        row_index += 1
        worksheet.write(row_index, 1, label="CANTIDAD")
        worksheet.write(row_index, 2, label="PORCENTAJE")
        worksheet.write(row_index, 3, label="CANTIDAD")
        worksheet.write(row_index, 4, label="PORCENTAJE")
        worksheet.write(row_index, 5, label="CANTIDAD")
        worksheet.write(row_index, 6, label="PORCENTAJE")
        worksheet.write(row_index, 7, label="CANTIDAD")
        worksheet.write(row_index, 8, label="PORCENTAJE")

        row_index += 1
        totales = defaultdict(int)
        for item in self.detalle_ids:
            worksheet.write(row_index, 0, label=item.ciiu)
            worksheet.write(row_index, 1, label=item.cant_trab_aptos)
            worksheet.write(row_index, 2, label=item.porc_trab_aptos)
            worksheet.write(row_index, 3, label=item.cant_trab_aptos_con_rest)
            worksheet.write(row_index, 4, label=item.porc_trab_aptos_con_rest)
            worksheet.write(row_index, 5, label=item.cant_trab_no_aptos)
            worksheet.write(row_index, 6, label=item.porc_trab_no_aptos)
            worksheet.write(row_index, 7, label=item.cant_trab_apt_total)
            worksheet.write(row_index, 8, label=item.porc_trab_apt_total)
            row_index += 1
            totales["cant_trab_aptos"] = item.cant_trab_aptos
            totales["porc_trab_aptos"] = item.porc_trab_aptos
            totales["cant_trab_aptos_con_rest"] = item.cant_trab_aptos_con_rest
            totales["porc_trab_aptos_con_rest"] = item.porc_trab_aptos_con_rest
            totales["cant_trab_no_aptos"] = item.cant_trab_no_aptos
            totales["porc_trab_no_aptos"] = item.porc_trab_no_aptos
            totales["cant_trab_apt_total"] = item.cant_trab_apt_total
            totales["porc_trab_apt_total"] = item.porc_trab_apt_total

        col_index = 1
        for value in totales.values():
            worksheet.write(row_index, col_index, label=value)
            col_index += 1


class IndicadorDetalle(models.TransientModel):
    _name = "indicador.detalle"
    _description = "Indicador detalle"

    ciiu = fields.Char(string="AES del CIIU")
    cant_trab_masc = fields.Float(string="Cantidad de trabajadores masculino")
    cant_trab_fem = fields.Float(string="Cantidad de trabajadores femeninos")
    cant_trab_total = fields.Float(string="Total de trabajadores")

    cant_trab_eval_masc = fields.Float(string="Masc. Cant.")
    cant_trab_eval_fem = fields.Float(string="Fem. Cant.")
    cant_trab_eval_total = fields.Float(string="Total. Cant.")

    porc_trab_eval_masc = fields.Float(string="Masc. %")
    porc_trab_eval_fem = fields.Float(string="Fem. %")
    porc_trab_eval_total = fields.Float(string="Total. %")

    cant_trab_aptos = fields.Float(string="Apto Cant.")
    cant_trab_aptos_con_rest = fields.Float(string="Apto con rest Cant.")
    cant_trab_no_aptos = fields.Float(string="Retiro Cant.")
    cant_trab_apt_total = fields.Float(string="Total Cant.")

    porc_trab_aptos = fields.Float(string="Apto %")
    porc_trab_aptos_con_rest = fields.Float(string="Apto con rest %")
    porc_trab_no_aptos = fields.Float(string="No apto %")
    porc_trab_apt_total = fields.Float(string="Total %")

    cant_trab_emo_ingreso = fields.Float(string="Ingreso Cant.")
    cant_trab_emo_periodico = fields.Float(string="Periódicos Cant.")
    cant_trab_emo_retiro = fields.Float(string="Retiro Cant.")
    cant_trab_emo_total = fields.Float(string="Total %")

    porc_trab_emo_ingreso = fields.Float(string="Ingreso %")
    porc_trab_emo_periodico = fields.Float(string="Periódicos %")
    porc_trab_emo_retiro = fields.Float(string="Retiro %")
    porc_trab_emo_total = fields.Float(string="Total %")
