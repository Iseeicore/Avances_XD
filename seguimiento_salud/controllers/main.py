import io

from odoo import http
from odoo.http import content_disposition, request
from odoo.tools.misc import xlsxwriter


class IndicatorReportController(http.Controller):

    @http.route('/seguimiento/salud/indicator/<string:period>', type='http', auth='user')
    def export_xls(self, period, **kw):
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        style_highlight_blue = workbook.add_format({
            'bold': True, 'bg_color': 'Blue', 'font_color': 'white',
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True
        })
        style_highlight_orange = workbook.add_format({
            'bold': True, 'bg_color': '#FFC000', 'font_color': 'white',
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True
        })
        style_highlight_lblue = workbook.add_format({
            'bold': True, 'bg_color': '#00B0F0', 'font_color': 'white',
            'align': 'center', 'valign': 'vcenter', 'text_wrap': True
        })
        style_highlight_blue_bb_white = workbook.add_format({
            'bold': True, 'bg_color': 'Blue', 'font_color': 'white',
            'align': 'center', 'valign': 'vcenter',
            'bottom': 1, 'bottom_color': 'white'
        })
        style_highlight_orange_bb_white = workbook.add_format({
            'bold': True, 'bg_color': '#FFC000', 'font_color': 'white',
            'align': 'center', 'valign': 'vcenter',
            'bottom': 1, 'bottom_color': 'white'
        })
        style_highlight_lblue_bb_white = workbook.add_format({
            'bold': True, 'bg_color': '#00B0F0', 'font_color': 'white',
            'align': 'center', 'valign': 'vcenter',
            'bottom': 1, 'bottom_color': 'white'
        })
        style_normal = workbook.add_format({'align': 'center', 'valign': 'vcenter', 'bottom': 1, 'text_wrap': True})

        records = request.env['seguimiento.salud.informe'].search([('anio', '=', period)])

        genero_eval_masc_total = 0
        genero_eval_fem_total = 0
        genero_eval_total = 0
        genero_masc_total = 0
        genero_fem_total = 0
        genero_total = 0
        emo_in_total = 0
        emo_period_total = 0
        emo_out_total = 0
        apto_total = 0
        restrict_total = 0
        napto_total = 0
        genero_dict = dict()
        genero_list = list()
        for record in records.filtered(lambda r: r.actividad_economica_ciiu):
            ciiu = record.actividad_economica_ciiu
            if ciiu in genero_dict:
                # Empresas según CIIU y género
                # Evaluados
                genero_dict[ciiu]['eval_masc'] = genero_dict[ciiu]['eval_masc'] + record.cant_trab_eval_masc
                genero_dict[ciiu]['eval_fem'] = genero_dict[ciiu]['eval_fem'] + record.cant_trab_eval_fem
                genero_dict[ciiu]['eval_total'] = genero_dict[ciiu]['eval_masc'] + genero_dict[ciiu]['eval_fem']
                genero_eval_masc_total += genero_dict[ciiu]['eval_masc']
                genero_eval_fem_total += genero_dict[ciiu]['eval_fem']
                genero_eval_total += genero_dict[ciiu]['eval_total']
                # Total
                genero_dict[ciiu]['masc'] = genero_dict[ciiu]['masc'] + record.cant_trab_masc
                genero_dict[ciiu]['fem'] = genero_dict[ciiu]['fem'] + record.cant_trab_fem
                genero_dict[ciiu]['total'] = genero_dict[ciiu]['masc'] + genero_dict[ciiu]['fem']
                genero_masc_total += genero_dict[ciiu]['masc']
                genero_fem_total += genero_dict[ciiu]['fem']
                genero_total += genero_dict[ciiu]['total']
                # Empresas según CIIU y evaluación médico ocupacional
                genero_dict[ciiu]['in'] = genero_dict[ciiu]['in'] + record.cant_trab_emo_ingreso
                genero_dict[ciiu]['period'] = genero_dict[ciiu]['period'] + record.cant_trab_emo_periodico
                genero_dict[ciiu]['out'] = genero_dict[ciiu]['out'] + record.cant_trab_emo_retiro
                emo_in_total += genero_dict[ciiu]['in']
                emo_period_total += genero_dict[ciiu]['period']
                emo_out_total += genero_dict[ciiu]['out']
                # Empresas según CIIU y aptitud médico ocupacional
                genero_dict[ciiu]['apto'] = genero_dict[ciiu]['apto'] + record.cant_trab_aptos
                genero_dict[ciiu]['restrict'] = genero_dict[ciiu]['restrict'] + record.cant_trab_aptos_con_rest
                genero_dict[ciiu]['napto'] = genero_dict[ciiu]['napto'] + record.cant_trab_no_aptos
                apto_total += genero_dict[ciiu]['apto']
                restrict_total += genero_dict[ciiu]['restrict']
                napto_total += genero_dict[ciiu]['napto']
            else:
                genero_list.append(ciiu)
                genero_dict[ciiu] = {
                    'eval_masc': record.cant_trab_eval_masc,
                    'eval_fem': record.cant_trab_eval_fem,
                    'eval_total': record.cant_trab_eval_masc + record.cant_trab_eval_fem,
                    'masc': record.cant_trab_masc,
                    'fem': record.cant_trab_fem,
                    'total': record.cant_trab_masc + record.cant_trab_fem,
                    'in': record.cant_trab_emo_ingreso,
                    'period': record.cant_trab_emo_periodico,
                    'out': record.cant_trab_emo_retiro,
                    'apto': record.cant_trab_aptos,
                    'restrict': record.cant_trab_aptos_con_rest,
                    'napto': record.cant_trab_no_aptos,
                }
                genero_eval_masc_total += genero_dict[ciiu]['eval_masc']
                genero_eval_fem_total += genero_dict[ciiu]['eval_fem']
                genero_eval_total += genero_dict[ciiu]['eval_total']
                genero_masc_total += genero_dict[ciiu]['masc']
                genero_fem_total += genero_dict[ciiu]['fem']
                genero_total += genero_dict[ciiu]['total']

                emo_in_total += genero_dict[ciiu]['in']
                emo_period_total += genero_dict[ciiu]['period']
                emo_out_total += genero_dict[ciiu]['out']

                apto_total += genero_dict[ciiu]['apto']
                restrict_total += genero_dict[ciiu]['restrict']
                napto_total += genero_dict[ciiu]['napto']

        # =========== Empresas según CIIU y género =========== #
        sheet_name = 'Empresas según CIIU y género'
        worksheet = workbook.add_worksheet(sheet_name)

        worksheet.set_column(0, 5, 20)
        worksheet.freeze_panes(2, 0)
        # Header
        worksheet.merge_range(0, 0, 1, 0, 'Actividad Económica por Secciones del CIIU', style_highlight_blue)
        worksheet.merge_range(0, 1, 0, 2, 'Sexo Masculino', style_highlight_blue_bb_white)
        worksheet.write(1, 1, 'Evaluados', style_highlight_blue)
        worksheet.write(1, 2, 'Total', style_highlight_blue)
        worksheet.merge_range(0, 3, 0, 4, 'Sexo Femenino', style_highlight_blue_bb_white)
        worksheet.write(1, 3, 'Evaluados', style_highlight_blue)
        worksheet.write(1, 4, 'Total', style_highlight_blue)
        worksheet.merge_range(0, 5, 0, 6, 'Trabajadores', style_highlight_blue_bb_white)
        worksheet.write(1, 5, 'Evaluados', style_highlight_blue)
        worksheet.write(1, 6, 'Total', style_highlight_blue)

        # Body
        row = 2
        col = 0
        genero_list.sort()  # Ordenar los CIIU
        for ciiu in genero_list:
            worksheet.write(row, col, ciiu, style_normal)
            worksheet.write(row, col + 1, genero_dict[ciiu]['eval_masc'], style_normal)
            worksheet.write(row, col + 2, genero_dict[ciiu]['masc'], style_normal)
            worksheet.write(row, col + 3, genero_dict[ciiu]['eval_fem'], style_normal)
            worksheet.write(row, col + 4, genero_dict[ciiu]['fem'], style_normal)
            worksheet.write(row, col + 5, genero_dict[ciiu]['eval_total'], style_normal)
            worksheet.write(row, col + 6, genero_dict[ciiu]['total'], style_normal)
            row += 1

        # footer
        worksheet.write(row, col, 'TOTAL', style_highlight_blue)
        worksheet.write(row, col + 1, genero_eval_masc_total, style_highlight_blue)
        worksheet.write(row, col + 2, genero_masc_total, style_highlight_blue)
        worksheet.write(row, col + 3, genero_eval_fem_total, style_highlight_blue)
        worksheet.write(row, col + 4, genero_fem_total, style_highlight_blue)
        worksheet.write(row, col + 5, genero_eval_total, style_highlight_blue)
        worksheet.write(row, col + 6, genero_total, style_highlight_blue)

        # =========== Empresas según CIIU y evaluación médico ocupacional =========== #
        sheet_name = 'Empresas según CIIU y evaluación médico ocupacional'
        worksheet = workbook.add_worksheet(sheet_name)

        worksheet.set_column(0, 6, 20)
        worksheet.freeze_panes(2, 0)

        # Header
        worksheet.merge_range(0, 0, 1, 0, 'Actividad Económica por Secciones del CIIU', style_highlight_orange)
        worksheet.merge_range(0, 1, 0, 3, 'Evaluación Médico Ocupacional (EMO)', style_highlight_orange_bb_white)
        worksheet.write(1, 1, 'Ingreso', style_highlight_orange)
        worksheet.write(1, 2, 'Periódicos', style_highlight_orange)
        worksheet.write(1, 3, 'Retiro', style_highlight_orange)
        worksheet.merge_range(0, 4, 0, 5, 'Trabajadores', style_highlight_orange_bb_white)
        worksheet.write(1, 4, 'Evaluados', style_highlight_orange)
        worksheet.write(1, 5, 'Total', style_highlight_orange)

        # Body
        row = 2
        col = 0
        for ciiu in genero_list:
            worksheet.write(row, col, ciiu, style_normal)
            worksheet.write(row, col + 1, genero_dict[ciiu]['in'], style_normal)
            worksheet.write(row, col + 2, genero_dict[ciiu]['period'], style_normal)
            worksheet.write(row, col + 3, genero_dict[ciiu]['out'], style_normal)
            worksheet.write(row, col + 4, genero_dict[ciiu]['eval_total'], style_normal)
            worksheet.write(row, col + 5, genero_dict[ciiu]['total'], style_normal)
            row += 1

        # footer
        worksheet.write(row, col, 'TOTAL', style_highlight_orange)
        worksheet.write(row, col + 1, emo_in_total, style_highlight_orange)
        worksheet.write(row, col + 2, emo_period_total, style_highlight_orange)
        worksheet.write(row, col + 3, emo_out_total, style_highlight_orange)
        worksheet.write(row, col + 4, genero_eval_total, style_highlight_orange)
        worksheet.write(row, col + 5, genero_total, style_highlight_orange)

        # =========== Empresas según CIIU y aptitud médico ocupacional =========== #
        sheet_name = 'Empresas según CIIU y aptitud médico ocupacional'
        worksheet = workbook.add_worksheet(sheet_name)

        worksheet.set_column(0, 5, 20)
        worksheet.freeze_panes(2, 0)

        # Header
        worksheet.merge_range(0, 0, 1, 0, 'Actividad Económica por Secciones del CIIU', style_highlight_lblue)
        worksheet.merge_range(0, 1, 0, 3, 'Valoración de Aptitud Médica (VAM)', style_highlight_lblue_bb_white)
        worksheet.write(1, 1, 'Apto', style_highlight_lblue)
        worksheet.write(1, 2, 'Apto con restricciones', style_highlight_lblue)
        worksheet.write(1, 3, 'No apto', style_highlight_lblue)
        worksheet.merge_range(0, 4, 0, 5, 'Trabajadores', style_highlight_lblue_bb_white)
        worksheet.write(1, 4, 'Evaluados', style_highlight_lblue)
        worksheet.write(1, 5, 'Total', style_highlight_lblue)

        # Body
        row = 2
        col = 0
        for ciiu in genero_list:
            worksheet.write(row, col, ciiu, style_normal)
            worksheet.write(row, col + 1, genero_dict[ciiu]['apto'], style_normal)
            worksheet.write(row, col + 2, genero_dict[ciiu]['restrict'], style_normal)
            worksheet.write(row, col + 3, genero_dict[ciiu]['napto'], style_normal)
            worksheet.write(row, col + 4, genero_dict[ciiu]['eval_total'], style_normal)
            worksheet.write(row, col + 5, genero_dict[ciiu]['total'], style_normal)
            row += 1

        # footer
        worksheet.write(row, col, 'TOTAL', style_highlight_lblue)
        worksheet.write(row, col + 1, apto_total, style_highlight_lblue)
        worksheet.write(row, col + 2, restrict_total, style_highlight_lblue)
        worksheet.write(row, col + 3, napto_total, style_highlight_lblue)
        worksheet.write(row, col + 4, genero_eval_total, style_highlight_lblue)
        worksheet.write(row, col + 5, genero_total, style_highlight_lblue)

        workbook.close()
        xlsx_data = output.getvalue()
        filename = f'Indicadores_{period}.xlsx'
        response = request.make_response(
            xlsx_data,
            headers=[
                ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
                ('Content-Disposition', content_disposition(filename))
            ],
        )
        return response
