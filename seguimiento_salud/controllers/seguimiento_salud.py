import io

from odoo import http
from odoo.http import request
from odoo.tools.misc import xlsxwriter
from odoo.osv import expression

from odoo.addons.seguimiento_salud.models.seguimiento_salud import (
    GRUPO_1, GRUPO_2, GRUPO_3, GRUPO_4, GRUPO_5, GRUPO_6
)


class SeguimientoSaludInformeController(http.Controller):

    @http.route(
        '/seguimiento/salud/informe/excel/<int:record_id>',
        type='http',
        auth='user'
    )
    def descargar_excel(self, record_id, **kwargs):
        record = request.env["seguimiento.salud.informe"].browse(record_id)
        if not record.exists():
            return request.not_found()

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        self.generar_demograficas_epidemiologicas(record, workbook)
        self.generar_estados_prepatologicos(record, workbook)
        self.generar_enfermedades_general(record, workbook)
        self.generar_posibles_enfermedades_profesionales(record, workbook)
        self.generar_enfermedades_emergencia_sanitaria(record, workbook)
        self.generar_conclusiones_recomendaciones(record, workbook)

        workbook.close()
        xlsx_data = output.getvalue()
        filename = f"Seguimiento_salud_{record.anio}.xls"

        return request.make_response(
            xlsx_data,
            headers=[
                ('Content-Type', 'application/vnd.ms-excel'),
                ('Content-Disposition', f'attachment; filename="{filename}"'),
            ]
        )

    def generar_demograficas_epidemiologicas(self, record, workbook):

        style_highlight_blue = workbook.add_format({
            'bold': True, 'bg_color': '#B8CCE4', 'font_color': 'black', 'border': 1,
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True
        })
        style_normal = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})

        worksheet = workbook.add_worksheet('EPIDEMIOLOGÍA LABORAL')

        worksheet.set_column(0, 0, 4.86)
        worksheet.set_column(1, 1, 78)
        worksheet.set_column(2, 4, 13)
        worksheet.set_column(5, 5, 50)
        worksheet.set_column(6, 10, 13)

        row_index = 0

        worksheet.merge_range(row_index, 0, row_index + 1, 0, 'N°', style_highlight_blue)
        worksheet.merge_range(row_index, 1, row_index + 1, 1, 'RAZÓN SOCIAL DE LA EMPRESA', style_highlight_blue)
        worksheet.merge_range(row_index, 2, row_index + 1, 2, 'RUC', style_highlight_blue)
        worksheet.merge_range(row_index, 3, row_index + 1, 3, 'ACTIVIDAD ECONOMICA (CODIGO CIIU)', style_highlight_blue)
        worksheet.merge_range(row_index, 4, row_index + 1, 4, 'CORREO', style_highlight_blue)
        worksheet.merge_range(row_index, 5, row_index + 1, 5, 'DIRECCIÓN', style_highlight_blue)
        worksheet.merge_range(row_index, 6, row_index + 1, 6, "DISTRITO", style_highlight_blue)
        worksheet.merge_range(row_index, 7, row_index + 1, 7, "PROVINCIA", style_highlight_blue)
        worksheet.merge_range(row_index, 8, row_index + 1, 8, "DEPARTAMENTO", style_highlight_blue)
        worksheet.merge_range(row_index, 9, row_index + 1, 9, "MEDICO RESPONSABLE DE LA VST", style_highlight_blue)
        worksheet.merge_range(row_index, 10, row_index + 1, 10, "CMP", style_highlight_blue)
        worksheet.merge_range(row_index, 11, row_index, 13, "N°  TOTAL DE TRABAJADORES", style_highlight_blue)
        worksheet.write(row_index + 1, 11, "M", style_highlight_blue)
        worksheet.write(row_index + 1, 12, "F", style_highlight_blue)
        worksheet.write(row_index + 1, 13, "TOTAL", style_highlight_blue)
        worksheet.merge_range(row_index, 14, row_index, 16, "N°  TOTAL DE EVALUADOS", style_highlight_blue)
        worksheet.write(row_index + 1, 14, "M", style_highlight_blue)
        worksheet.write(row_index + 1, 15, "F", style_highlight_blue)
        worksheet.write(row_index + 1, 16, "TOTAL", style_highlight_blue)
        worksheet.merge_range(row_index, 17, row_index, 20, "APTITUD MEDICA OCUPACIONAL", style_highlight_blue)
        worksheet.write(row_index + 1, 17, "APTO", style_highlight_blue)
        worksheet.write(row_index + 1, 18, "APTO CON RESTR.", style_highlight_blue)
        worksheet.write(row_index + 1, 19, "NO APTO", style_highlight_blue)
        worksheet.write(row_index + 1, 20, "TOTAL APTITUD", style_highlight_blue)
        worksheet.merge_range(row_index, 21, row_index, 24, "TIPO DE EXAMEN MEDICO REALIZADO", style_highlight_blue)
        worksheet.write(row_index + 1, 21, "APTO", style_highlight_blue)
        worksheet.write(row_index + 1, 22, "APTO CON RESTR.", style_highlight_blue)
        worksheet.write(row_index + 1, 23, "NO APTO", style_highlight_blue)
        worksheet.write(row_index + 1, 24, "TOTAL APTITUD", style_highlight_blue)

        row_index += 2

        worksheet.write(row_index, 0, 1, style_normal)
        worksheet.write(row_index, 1, record.entidad_id.nombre, style_normal)
        worksheet.write(row_index, 2, record.entidad_id.ruc, style_normal)
        worksheet.write(row_index, 3, record.entidad_id.ciuu, style_normal)
        worksheet.write(row_index, 4, record.entidad_id.email, style_normal)
        worksheet.write(row_index, 5, record.entidad_id.direccion, style_normal)
        worksheet.write(row_index, 6, record.entidad_id.distrito_id.name, style_normal)
        worksheet.write(row_index, 7, record.entidad_id.provincia_id.name, style_normal)
        worksheet.write(row_index, 8, record.entidad_id.departamento_id.name, style_normal)
        worksheet.write(row_index, 9, record.medico_id.nombre, style_normal)
        worksheet.write(row_index, 10, record.medico_id.medico_cmp, style_normal)

        # N°  TOTAL DE TRABAJADORES
        worksheet.write(row_index, 11, record.cant_trab_masc, style_normal)
        worksheet.write(row_index, 12, record.cant_trab_fem, style_normal)
        worksheet.write(row_index, 13, record.cant_trab_total, style_normal)
        # N°  TOTAL DE EVALUADOS
        worksheet.write(row_index, 14, record.cant_trab_eval_masc, style_normal)
        worksheet.write(row_index, 15, record.cant_trab_eval_fem, style_normal)
        worksheet.write(row_index, 16, record.cant_trab_eval_total, style_normal)
        # APTITUD MEDICA OCUPACIONAL
        worksheet.write(row_index, 17, record.cant_trab_aptos, style_normal)
        worksheet.write(row_index, 18, record.cant_trab_aptos_con_rest, style_normal)
        worksheet.write(row_index, 19, record.cant_trab_no_aptos, style_normal)
        worksheet.write(
            row_index, 20, record.cant_trab_aptos + record.cant_trab_aptos_con_rest + record.cant_trab_no_aptos, style_normal
        )
        # TIPO DE EXAMEN MEDICO REALIZADO
        worksheet.write(row_index, 21, record.cant_trab_emo_ingreso, style_normal)
        worksheet.write(row_index, 22, record.cant_trab_emo_periodico, style_normal)
        worksheet.write(row_index, 23, record.cant_trab_emo_retiro, style_normal)
        worksheet.write(
            row_index, 24, record.cant_trab_emo_ingreso + record.cant_trab_emo_periodico + record.cant_trab_emo_retiro, style_normal
        )

    def generar_estados_prepatologicos(self, record, workbook):
        style_highlight_blue = workbook.add_format({
            'bold': True, 'bg_color': '#B8CCE4', 'font_color': 'black', 'border': 1,
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True
        })
        style_normal = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})
        style_normal_left = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})
        style_normal_right = workbook.add_format({'align': 'right', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})

        worksheet = workbook.add_worksheet('ESTADOS PREPATOLÓGICOS')
        row_index = 0

        worksheet.set_column(0, 0, 10.27)
        worksheet.set_column(1, 1, 104)
        worksheet.set_column(2, 10, 10.27)

        worksheet.merge_range(row_index, 0, row_index + 2, 0, 'N°', style_highlight_blue)
        worksheet.merge_range(
            row_index, 1, row_index + 2, 1, 'ENFERMEDADES Y PROBLEMAS RELACIONADOS A LA SALUD',
            style_highlight_blue
        )
        worksheet.merge_range(row_index, 2, row_index, 9, 'N° DE CASOS DETECTADOS', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 2, row_index + 1, 3, '14-17 AÑOS', style_highlight_blue)
        worksheet.write(row_index + 2, 2, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 3, 'F', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 4, row_index + 1, 5, '18-29 AÑOS', style_highlight_blue)
        worksheet.write(row_index + 2, 4, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 5, 'F', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 6, row_index + 1, 7, '30-59 AÑOS', style_highlight_blue)
        worksheet.write(row_index + 2, 6, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 7, 'F', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 8, row_index + 1, 9, '60 AÑOS A MAS', style_highlight_blue)
        worksheet.write(row_index + 2, 8, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 9, 'F', style_highlight_blue)
        worksheet.merge_range(row_index, 10, row_index + 2, 10, 'N° TOTAL DE CASOS DETECTADOS', style_highlight_blue)

        row_index += 3

        idx = 1
        m_14_17_total = 0
        f_14_17_total = 0
        m_18_25_total = 0
        f_18_25_total = 0
        m_30_59_total = 0
        f_30_59_total = 0
        m_60_total = 0
        f_60_total = 0
        total_total = 0
        for item in record.detalle_prepatologico_ids:
            worksheet.write(row_index, 0, idx, style_normal_right)
            worksheet.write(row_index, 1, item.motivo_id.nombre, style_normal_left)
            worksheet.write(row_index, 2, item.m_14_17, style_normal)
            m_14_17_total += item.m_14_17
            worksheet.write(row_index, 3, item.f_14_17, style_normal)
            f_14_17_total += item.f_14_17
            worksheet.write(row_index, 4, item.m_18_25, style_normal)
            m_18_25_total += item.m_18_25
            worksheet.write(row_index, 5, item.f_18_25, style_normal)
            f_18_25_total += item.f_18_25
            worksheet.write(row_index, 6, item.m_30_59, style_normal)
            m_30_59_total += item.m_30_59
            worksheet.write(row_index, 7, item.f_30_59, style_normal)
            f_30_59_total += item.f_30_59
            worksheet.write(row_index, 8, item.m_60, style_normal)
            m_60_total += item.m_60
            worksheet.write(row_index, 9, item.f_60, style_normal)
            f_60_total += item.f_60
            worksheet.write(row_index, 10, item.total, style_normal)
            total_total += item.total
            row_index += 1
            idx += 1

        worksheet.merge_range(
            row_index, 0, row_index, 1, 'TOTAL', style_highlight_blue
        )
        worksheet.write(row_index, 2, m_14_17_total, style_normal)
        worksheet.write(row_index, 3, f_14_17_total, style_normal)
        worksheet.write(row_index, 4, m_18_25_total, style_normal)
        worksheet.write(row_index, 5, f_18_25_total, style_normal)
        worksheet.write(row_index, 6, m_30_59_total, style_normal)
        worksheet.write(row_index, 7, f_30_59_total, style_normal)
        worksheet.write(row_index, 8, m_60_total, style_normal)
        worksheet.write(row_index, 9, f_60_total, style_normal)
        worksheet.write(row_index, 10, total_total, style_normal)

    def generar_enfermedades_general(self, record, workbook):
        style_highlight_blue = workbook.add_format({
            'bold': True, 'bg_color': '#B8CCE4', 'font_color': 'black', 'border': 1,
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True
        })
        style_normal = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})
        style_normal_left = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})
        style_normal_right = workbook.add_format({'align': 'right', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})

        worksheet = workbook.add_worksheet("ENFERMEDADES EN GENERAL")
        row_index = 0

        worksheet.set_column(0, 0, 4.57)
        worksheet.set_column(1, 1, 65)
        worksheet.set_column(2, 9, 11.43)
        worksheet.set_column(10, 10, 14.29)

        worksheet.merge_range(row_index, row_index, row_index + 2, row_index, 'N°', style_highlight_blue)
        worksheet.merge_range(
            row_index, row_index + 1, row_index + 2, row_index + 1, 'ENFERMEDADES Y PROBLEMAS RELACIONADOS A LA SALUD',
            style_highlight_blue
        )
        worksheet.merge_range(
            row_index, row_index + 2, row_index, row_index + 9, 'N° DE CASOS DETECTADOS',
            style_highlight_blue
        )
        worksheet.merge_range(
            row_index + 1, row_index + 2, row_index + 1, row_index + 3, '14-17 AÑOS',
            style_highlight_blue
        )
        worksheet.write(row_index + 2, row_index + 2, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, row_index + 3, 'F', style_highlight_blue)
        worksheet.merge_range(
            row_index + 1, row_index + 4, row_index + 1, row_index + 5, '18-29 AÑOS',
            style_highlight_blue
        )
        worksheet.write(row_index + 2, row_index + 4, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, row_index + 5, 'F', style_highlight_blue)
        worksheet.merge_range(
            row_index + 1, row_index + 6, row_index + 1, row_index + 7, '30-59 AÑOS',
            style_highlight_blue
        )
        worksheet.write(row_index + 2, row_index + 6, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, row_index + 7, 'F', style_highlight_blue)
        worksheet.merge_range(
            row_index + 1, row_index + 8, row_index + 1, row_index + 9, '60 AÑOS A MAS',
            style_highlight_blue
        )
        worksheet.write(row_index + 2, row_index + 8, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, row_index + 9, 'F', style_highlight_blue)
        worksheet.merge_range(
            row_index, row_index + 10, row_index + 2, row_index + 10, 'N° TOTAL DE CASOS DETECTADOS',
            style_highlight_blue
        )

        row_index += 3

        idx = 1
        m_14_17_total = 0
        f_14_17_total = 0
        m_18_25_total = 0
        f_18_25_total = 0
        m_30_59_total = 0
        f_30_59_total = 0
        m_60_total = 0
        f_60_total = 0
        total_total = 0
        for item in record.detalle_enfermedad_general_ids:
            worksheet.write(row_index, 0, idx, style_normal_right)
            worksheet.write(row_index, 1, item.motivo_id.nombre, style_normal_left)
            worksheet.write(row_index, 2, item.m_14_17, style_normal)
            m_14_17_total += item.m_14_17
            worksheet.write(row_index, 3, item.f_14_17, style_normal)
            f_14_17_total += item.f_14_17
            worksheet.write(row_index, 4, item.m_18_25, style_normal)
            m_18_25_total += item.m_18_25
            worksheet.write(row_index, 5, item.f_18_25, style_normal)
            f_18_25_total += item.f_18_25
            worksheet.write(row_index, 6, item.m_30_59, style_normal)
            m_30_59_total += item.m_30_59
            worksheet.write(row_index, 7, item.f_30_59, style_normal)
            f_30_59_total += item.f_30_59
            worksheet.write(row_index, 8, item.m_60, style_normal)
            m_60_total += item.m_60
            worksheet.write(row_index, 9, item.f_60, style_normal)
            f_60_total += item.f_60
            worksheet.write(row_index, 10, item.total, style_normal)
            total_total += item.total
            row_index += 1
            idx += 1

        worksheet.merge_range(
            row_index, 0, row_index, 1, 'TOTAL', style_highlight_blue
        )
        worksheet.write(row_index, 2, m_14_17_total, style_normal)
        worksheet.write(row_index, 3, f_14_17_total, style_normal)
        worksheet.write(row_index, 4, m_18_25_total, style_normal)
        worksheet.write(row_index, 5, f_18_25_total, style_normal)
        worksheet.write(row_index, 6, m_30_59_total, style_normal)
        worksheet.write(row_index, 7, f_30_59_total, style_normal)
        worksheet.write(row_index, 8, m_60_total, style_normal)
        worksheet.write(row_index, 9, f_60_total, style_normal)
        worksheet.write(row_index, 10, total_total, style_normal)

    def generar_posibles_enfermedades_profesionales(self, record, workbook):
        style_highlight_blue = workbook.add_format({
            'bold': True, 'bg_color': '#B8CCE4', 'font_color': 'black', 'border': 1,
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True
        })
        style_normal = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})
        style_normal_left = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})
        style_normal_right = workbook.add_format({'align': 'right', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})

        worksheet = workbook.add_worksheet('POSIBLES ENFERMEDADES PROFESION')
        row_index = 0

        worksheet.set_column(0, 0, 3.29)
        worksheet.set_column(1, 1, 47.86)
        worksheet.set_column(2, 2, 106.71)
        worksheet.set_column(3, 3, 20.43)
        worksheet.set_column(4, 11, 11.43)
        worksheet.set_column(12, 12, 14.29)

        worksheet.merge_range(row_index, row_index, row_index + 2, row_index, 'N°', style_highlight_blue)
        worksheet.merge_range(row_index, 1, row_index + 2, 1, 'GRUPO', style_highlight_blue)
        worksheet.merge_range(row_index, 2, row_index + 2, 2, 'AGENTE', style_highlight_blue)
        worksheet.merge_range(
            row_index, 3, row_index + 2, 3, 'N° DE TRABAJADORES EXPUESTOS AL AGENTE',
            style_highlight_blue
        )
        worksheet.merge_range(row_index, 4, row_index, 11, 'N° DE CASOS DETECTADOS', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 4, row_index + 1, 5, '14-17 AÑOS', style_highlight_blue)
        worksheet.write(row_index + 2, 4, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 5, 'F', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 6, row_index + 1, 7, '18-29 AÑOS', style_highlight_blue)
        worksheet.write(row_index + 2, 6, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 7, 'F', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 8, row_index + 1, 9, '30-59 AÑOS', style_highlight_blue)
        worksheet.write(row_index + 2, 8, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 9, 'F', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 10, row_index + 1, 11, '60 AÑOS A MAS', style_highlight_blue)
        worksheet.write(row_index + 2, 10, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 11, 'F', style_highlight_blue)
        worksheet.merge_range(row_index, 12, row_index + 2, 12, 'N° TOTAL DE CASOS DETECTADOS', style_highlight_blue)

        row_index += 3

        idx = 1
        casos_expuestos_total = 0
        m_14_17_total = 0
        f_14_17_total = 0
        m_18_25_total = 0
        f_18_25_total = 0
        m_30_59_total = 0
        f_30_59_total = 0
        m_60_total = 0
        f_60_total = 0
        total_total = 0

        informe_detalle_model = request.env['informe.detalle']
        groups = [GRUPO_1, GRUPO_2, GRUPO_3, GRUPO_4, GRUPO_5, GRUPO_6]
        domain = [('informe_id', '=', record.id), ('active', 'in', [True, False])]
        description_selection_dict = dict(informe_detalle_model._fields['tipo']._description_selection(informe_detalle_model.env))

        for group in groups:
            domain_group = expression.AND([domain, [('tipo', '=', group)]])
            detalle_enfermedad_profesional_ids = informe_detalle_model.search(domain_group)
            group_len = len(detalle_enfermedad_profesional_ids)
            if group_len:
                tipo_label = description_selection_dict.get(group)
                if group_len > 1:
                    worksheet.merge_range(row_index, 1, row_index + group_len - 1, 1, tipo_label, style_normal)
                else:
                    worksheet.write(row_index, 1, tipo_label, style_normal)

                for item in detalle_enfermedad_profesional_ids:
                    worksheet.write(row_index, 0, idx, style_normal_right)
                    nombre = item.motivo_id.nombre and item.motivo_id.nombre.strip() or ''
                    worksheet.write(row_index, 2, nombre, style_normal_left)
                    worksheet.write(row_index, 3, item.casos_expuestos, style_normal)
                    casos_expuestos_total += item.casos_expuestos
                    worksheet.write(row_index, 4, item.m_14_17, style_normal)
                    m_14_17_total += item.m_14_17
                    worksheet.write(row_index, 5, item.f_14_17, style_normal)
                    f_14_17_total += item.f_14_17
                    worksheet.write(row_index, 6, item.m_18_25, style_normal)
                    m_18_25_total += item.m_18_25
                    worksheet.write(row_index, 7, item.f_18_25, style_normal)
                    f_18_25_total += item.f_18_25
                    worksheet.write(row_index, 8, item.m_30_59, style_normal)
                    m_30_59_total += item.m_30_59
                    worksheet.write(row_index, 9, item.f_30_59, style_normal)
                    f_30_59_total += item.f_30_59
                    worksheet.write(row_index, 10, item.m_60, style_normal)
                    m_60_total += item.m_60
                    worksheet.write(row_index, 11, item.f_60, style_normal)
                    f_60_total += item.f_60
                    worksheet.write(row_index, 12, item.total, style_normal)
                    total_total += item.total
                    row_index += 1
                    idx += 1

        worksheet.merge_range(
            row_index, 0, row_index, 2, 'TOTAL', style_highlight_blue
        )
        worksheet.write(row_index, 3, casos_expuestos_total, style_normal)
        worksheet.write(row_index, 4, m_14_17_total, style_normal)
        worksheet.write(row_index, 5, f_14_17_total, style_normal)
        worksheet.write(row_index, 6, m_18_25_total, style_normal)
        worksheet.write(row_index, 7, f_18_25_total, style_normal)
        worksheet.write(row_index, 8, m_30_59_total, style_normal)
        worksheet.write(row_index, 9, f_30_59_total, style_normal)
        worksheet.write(row_index, 10, m_60_total, style_normal)
        worksheet.write(row_index, 11, f_60_total, style_normal)
        worksheet.write(row_index, 12, total_total, style_normal)

    def generar_enfermedades_emergencia_sanitaria(self, record, workbook):
        style_highlight_blue = workbook.add_format({
            'bold': True, 'bg_color': '#B8CCE4', 'font_color': 'black', 'border': 1,
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True
        })
        style_normal = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})
        style_normal_left = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})
        style_normal_right = workbook.add_format(
            {'align': 'right', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})

        worksheet = workbook.add_worksheet('ENFERMEDADES EN CASO DE EMERGEN')
        row_index = 0

        worksheet.set_column(0, 0, 10.27)
        worksheet.set_column(1, 1, 104)
        worksheet.set_column(2, 10, 10.27)

        worksheet.merge_range(row_index, 0, row_index + 2, 0, 'N°', style_highlight_blue)
        worksheet.merge_range(
            row_index, 1, row_index + 2, 1, 'ENFERMEDADES Y PROBLEMAS RELACIONADOS A LA SALUD',
            style_highlight_blue
        )
        worksheet.merge_range(row_index, 2, row_index, 9, 'N° DE CASOS DETECTADOS', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 2, row_index + 1, 3, '14-17 AÑOS', style_highlight_blue)
        worksheet.write(row_index + 2, 2, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 3, 'F', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 4, row_index + 1, 5, '18-29 AÑOS', style_highlight_blue)
        worksheet.write(row_index + 2, 4, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 5, 'F', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 6, row_index + 1, 7, '30-59 AÑOS', style_highlight_blue)
        worksheet.write(row_index + 2, 6, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 7, 'F', style_highlight_blue)
        worksheet.merge_range(row_index + 1, 8, row_index + 1, 9, '60 AÑOS A MAS', style_highlight_blue)
        worksheet.write(row_index + 2, 8, 'M', style_highlight_blue)
        worksheet.write(row_index + 2, 9, 'F', style_highlight_blue)
        worksheet.merge_range(row_index, 10, row_index + 2, 10, 'N° TOTAL DE CASOS DETECTADOS', style_highlight_blue)

        row_index += 3

        idx = 1
        m_14_17_total = 0
        f_14_17_total = 0
        m_18_25_total = 0
        f_18_25_total = 0
        m_30_59_total = 0
        f_30_59_total = 0
        m_60_total = 0
        f_60_total = 0
        total_total = 0
        for item in record.detalle_emergencia_sanitaria_ids:
            worksheet.write(row_index, 0, idx, style_normal_right)
            worksheet.write(row_index, 1, item.motivo_id.nombre, style_normal_left)
            worksheet.write(row_index, 2, item.m_14_17, style_normal)
            m_14_17_total += item.m_14_17
            worksheet.write(row_index, 3, item.f_14_17, style_normal)
            f_14_17_total += item.f_14_17
            worksheet.write(row_index, 4, item.m_18_25, style_normal)
            m_18_25_total += item.m_18_25
            worksheet.write(row_index, 5, item.f_18_25, style_normal)
            f_18_25_total += item.f_18_25
            worksheet.write(row_index, 6, item.m_30_59, style_normal)
            m_30_59_total += item.m_30_59
            worksheet.write(row_index, 7, item.f_30_59, style_normal)
            f_30_59_total += item.f_30_59
            worksheet.write(row_index, 8, item.m_60, style_normal)
            m_60_total += item.m_60
            worksheet.write(row_index, 9, item.f_60, style_normal)
            f_60_total += item.f_60
            worksheet.write(row_index, 10, item.total, style_normal)
            total_total += item.total
            row_index += 1
            idx += 1

        worksheet.merge_range(
            row_index, 0, row_index, 1, 'TOTAL', style_highlight_blue
        )
        worksheet.write(row_index, 2, m_14_17_total, style_normal)
        worksheet.write(row_index, 3, f_14_17_total, style_normal)
        worksheet.write(row_index, 4, m_18_25_total, style_normal)
        worksheet.write(row_index, 5, f_18_25_total, style_normal)
        worksheet.write(row_index, 6, m_30_59_total, style_normal)
        worksheet.write(row_index, 7, f_30_59_total, style_normal)
        worksheet.write(row_index, 8, m_60_total, style_normal)
        worksheet.write(row_index, 9, f_60_total, style_normal)
        worksheet.write(row_index, 10, total_total, style_normal)

    def generar_conclusiones_recomendaciones(self, record, workbook):
        style_highlight_blue = workbook.add_format({
            'bold': True, 'bg_color': '#B8CCE4', 'font_color': 'black', 'border': 1,
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True
        })
        style_normal_left = workbook.add_format({'align': 'left', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})
        style_normal_right = workbook.add_format(
            {'align': 'right', 'valign': 'vcenter', 'border': 1, 'text_wrap': True})

        worksheet = workbook.add_worksheet('CONCLUSIONES Y RECOMENDACIONES')
        row_index = 0

        worksheet.set_column(0, 0, 3.29)
        worksheet.set_column(1, 1, 155.86)

        worksheet.write(row_index, 0, 'N°', style_highlight_blue)
        worksheet.write(row_index, 1, 'CONCLUSIONES', style_highlight_blue)
        worksheet.write(row_index + 1, 0, 1, style_normal_right)
        worksheet.write(row_index + 1, 1, record.conclusiones or '', style_normal_left)

        worksheet.write(row_index + 2, 0, 'N°', style_highlight_blue)
        worksheet.write(row_index + 2, 1, 'RECOMENDACIONES', style_highlight_blue)
        worksheet.write(row_index + 3, 0, 1, style_normal_right)
        worksheet.write(row_index + 3, 1, record.recomendaciones or '', style_normal_left)
