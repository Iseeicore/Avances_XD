import io

from odoo import http
from odoo.exceptions import UserError
from odoo.http import content_disposition, request
from odoo.tools.misc import xlsxwriter

from odoo.addons.seguimiento_salud.models.seguimiento_salud import PENDIENTE, OBSERVADO
from odoo.addons.seguimiento_salud.wizards.informe_import import (
    VERSION_PLANTILLA, HOJA_CABECERA, HOJA_TEXTOS, HOJA_META, HOJAS_DETALLE,
    CAMPOS_CABECERA, CAMPOS_EDADES, GRUPOS_CABECERA, SUBTITULOS_CABECERA,
    GRUPOS_PROFESIONALES, ROTULOS_COLUMNAS, ROTULOS_MOTIVO, FILA_GRUPOS_CABECERA,
    FILA_SUBTITULOS_CABECERA, FILA_DATOS_CABECERA, FILA_ENCABEZADOS_DETALLE,
    FILA_DATOS_DETALLE, CELDAS_TEXTOS, COLUMNA_TEXTO, CLAVES_META,
    FILA_DATOS_META, COLUMNA_CLAVE_META, COLUMNA_VALOR_META, COLUMNA_ID,
    VALOR_MAXIMO, ANCHO_COLUMNA_NUMERICA, ANCHO_COLUMNA_TEXTO,
    ANCHO_COLUMNA_NUMERO, ALTO_FILA_TEXTO, LONGITUD_MAXIMA_TEXTO,
)


class InformePlantillaController(http.Controller):

    @http.route('/seguimiento/salud/informe/plantilla/<int:record_id>',
                type='http', auth='user', methods=['GET'])
    def descargar_plantilla(self, record_id, **kwargs):
        if not request.env.user.has_group('seguimiento_salud.group_seguimiento_salud_ejecutor'):
            return request.not_found()
        informe = request.env['seguimiento.salud.informe'].search([
            ('id', '=', record_id), ('create_uid', '=', request.env.uid),
            ('state', 'in', [PENDIENTE, OBSERVADO]),
        ], limit=1)
        if not informe:
            return request.not_found()
        if any(len(informe[campo] or '') > LONGITUD_MAXIMA_TEXTO for campo, titulo, fila_titulo, fila_valor in CELDAS_TEXTOS):
            raise UserError('Las conclusiones o recomendaciones superan el límite de texto permitido por Excel.')
        salida = io.BytesIO()
        libro = xlsxwriter.Workbook(salida, {'in_memory': True})
        formatos = {
            'encabezado': libro.add_format({'bold': True, 'bg_color': '#B8CCE4', 'border': 1, 'text_wrap': True}),
            'bloqueado': libro.add_format({'bg_color': '#E7E6E6', 'border': 1, 'text_wrap': True}),
            'entrada': libro.add_format({'locked': False, 'bg_color': '#FFF2CC', 'border': 1, 'text_wrap': True}),
        }
        self._generar_cabecera(libro, informe, formatos)
        lineas = request.env['informe.detalle'].with_context(active_test=False).search([
            ('informe_id', '=', informe.id),
        ])
        for nombre, campo, tipos, columnas in HOJAS_DETALLE:
            self._generar_detalle(libro, nombre, tipos, columnas, lineas, formatos)
        self._generar_textos(libro, informe, formatos)
        self._generar_metadatos(libro, informe)
        libro.close()
        return request.make_response(salida.getvalue(), headers=[
            ('Content-Type', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
            ('Content-Disposition', content_disposition(f'Plantilla_informe_{informe.anio}.xlsx')),
        ])

    def _generar_cabecera(self, libro, informe, formatos):
        hoja = libro.add_worksheet(HOJA_CABECERA)
        hoja.set_column(COLUMNA_ID, len(CAMPOS_CABECERA) - 1, ANCHO_COLUMNA_NUMERICA)
        hoja.freeze_panes(FILA_DATOS_CABECERA, COLUMNA_ID)
        hoja.protect()
        for titulo, inicio, fin in GRUPOS_CABECERA:
            hoja.merge_range(FILA_GRUPOS_CABECERA, inicio, FILA_GRUPOS_CABECERA, fin, '', formatos['encabezado'])
            hoja.write_string(FILA_GRUPOS_CABECERA, inicio, titulo, formatos['encabezado'])
        for columna, subtitulo in enumerate(SUBTITULOS_CABECERA):
            hoja.write_string(FILA_SUBTITULOS_CABECERA, columna, subtitulo, formatos['encabezado'])
        for columna, campo in enumerate(CAMPOS_CABECERA):
            self._escribir_numero(hoja, FILA_DATOS_CABECERA, columna, informe[campo], formatos['entrada'])

    def _generar_detalle(self, libro, nombre, tipos, columnas, lineas, formatos):
        hoja = libro.add_worksheet(nombre)
        hoja.set_column(COLUMNA_ID, len(columnas) - 1, ANCHO_COLUMNA_NUMERICA)
        hoja.set_column(COLUMNA_ID, COLUMNA_ID, None, None, {'hidden': True})
        hoja.set_column(columnas.index('numero'), columnas.index('numero'), ANCHO_COLUMNA_NUMERO)
        hoja.set_column(columnas.index('motivo'), columnas.index('motivo'), ANCHO_COLUMNA_TEXTO)
        hoja.freeze_panes(FILA_DATOS_DETALLE, COLUMNA_ID)
        hoja.protect()
        for columna, campo in enumerate(columnas):
            rotulo = ROTULOS_MOTIVO[nombre] if campo == 'motivo' else ROTULOS_COLUMNAS[campo]
            hoja.write_string(FILA_ENCABEZADOS_DETALLE, columna, rotulo, formatos['encabezado'])
        grupos = {grupo: indice for indice, grupo in enumerate(GRUPOS_PROFESIONALES)}
        seleccionadas = lineas.filtered(lambda linea: linea.tipo in tipos).sorted(
            key=lambda linea: (grupos.get(linea.tipo, len(grupos)), linea.id))
        etiquetas = dict(lineas._fields['tipo']._description_selection(request.env))
        for numero, linea in enumerate(seleccionadas, start=1):
            fila = FILA_DATOS_DETALLE + numero - 1
            self._escribir_linea(hoja, fila, numero, linea, columnas, etiquetas, formatos)

    def _escribir_linea(self, hoja, fila, numero, linea, columnas, etiquetas, formatos):
        referencias = {
            'id': linea.id, 'numero': numero, 'grupo': etiquetas.get(linea.tipo, ''),
            'motivo': linea.motivo_id.nombre or '',
        }
        for columna, campo in enumerate(columnas):
            if campo in CAMPOS_EDADES or campo == 'casos_expuestos':
                self._escribir_numero(hoja, fila, columna, linea[campo], formatos['entrada'])
                continue
            self._escribir_celda(hoja, fila, columna, referencias[campo], formatos['bloqueado'])

    def _generar_textos(self, libro, informe, formatos):
        hoja = libro.add_worksheet(HOJA_TEXTOS)
        hoja.set_column(COLUMNA_TEXTO, COLUMNA_TEXTO, ANCHO_COLUMNA_TEXTO)
        hoja.freeze_panes(CELDAS_TEXTOS[0][3], COLUMNA_TEXTO)
        hoja.protect()
        for campo, titulo, fila_titulo, fila_valor in CELDAS_TEXTOS:
            hoja.write_string(fila_titulo, COLUMNA_TEXTO, titulo, formatos['encabezado'])
            hoja.write_string(fila_valor, COLUMNA_TEXTO, informe[campo] or '', formatos['entrada'])
            hoja.set_row(fila_valor, ALTO_FILA_TEXTO)

    def _generar_metadatos(self, libro, informe):
        hoja = libro.add_worksheet(HOJA_META)
        hoja.hide()
        hoja.protect()
        valores = (VERSION_PLANTILLA, informe.id, informe.anio, informe.entidad_id.ruc or '')
        for desplazamiento, (clave, valor) in enumerate(zip(CLAVES_META, valores)):
            fila = FILA_DATOS_META + desplazamiento
            hoja.write_string(fila, COLUMNA_CLAVE_META, clave)
            self._escribir_celda(hoja, fila, COLUMNA_VALOR_META, valor, None)

    def _escribir_celda(self, hoja, fila, columna, valor, formato):
        if isinstance(valor, str):
            hoja.write_string(fila, columna, valor, formato)
            return
        hoja.write_number(fila, columna, valor, formato)

    def _escribir_numero(self, hoja, fila, columna, valor, formato):
        hoja.write_number(fila, columna, valor, formato)
        hoja.data_validation(fila, columna, fila, columna, {
            'validate': 'integer', 'criteria': 'between', 'minimum': 0,
            'maximum': VALOR_MAXIMO, 'ignore_blank': False,
        })
