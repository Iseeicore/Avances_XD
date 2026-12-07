import base64
import binascii
import io
import logging
import struct
import zipfile
from zlib import error as ZlibError
from xml.etree.ElementTree import ParseError

from lxml.etree import XMLParser, XMLSyntaxError, parse
from odoo import fields, models
from odoo.exceptions import AccessError, MissingError, UserError
from odoo.addons.seguimiento_salud.models.seguimiento_salud import (
    PENDIENTE, OBSERVADO, PREPATOLOGICO, GENERAL, GRUPO_1, GRUPO_2,
    GRUPO_3, GRUPO_4, GRUPO_5, GRUPO_6, EMERGENCIA_SANITARIA,
)

try:
    import xlrd
except ImportError:
    xlrd = None

_logger = logging.getLogger(__name__)

VERSION_PLANTILLA = 1
HOJA_CABECERA = 'EPIDEMIOLOGÍA LABORAL'
HOJA_TEXTOS = 'CONCLUSIONES Y RECOMENDACIONES'
HOJA_META = '_meta'
GRUPOS_PROFESIONALES = (GRUPO_1, GRUPO_2, GRUPO_3, GRUPO_4, GRUPO_5, GRUPO_6)
CAMPOS_CABECERA = (
    'cant_trab_masc', 'cant_trab_fem', 'cant_trab_eval_masc', 'cant_trab_eval_fem',
    'cant_trab_aptos', 'cant_trab_aptos_con_rest', 'cant_trab_no_aptos',
    'cant_trab_emo_ingreso', 'cant_trab_emo_periodico', 'cant_trab_emo_retiro',
)
GRUPOS_CABECERA = (
    ('N° TOTAL DE TRABAJADORES', 0, 1), ('N° TOTAL DE EVALUADOS', 2, 3),
    ('APTITUD MÉDICA OCUPACIONAL', 4, 6), ('TIPO DE EXAMEN MÉDICO REALIZADO', 7, 9),
)
SUBTITULOS_CABECERA = ('M', 'F', 'M', 'F', 'APTO', 'APTO CON RESTR.', 'NO APTO', 'INGRESO', 'PERIÓDICO', 'RETIRO')
ROTULOS_CABECERA = {
    CAMPOS_CABECERA[columna]: f'{titulo} - {SUBTITULOS_CABECERA[columna]}'
    for titulo, inicio, fin in GRUPOS_CABECERA
    for columna in range(inicio, fin + 1)
}
CAMPOS_EDADES = ('m_14_17', 'f_14_17', 'm_18_25', 'f_18_25', 'm_30_59', 'f_30_59', 'm_60', 'f_60')
COLUMNAS_DETALLE = ('id', 'numero', 'motivo') + CAMPOS_EDADES
COLUMNAS_PROFESIONALES = ('id', 'numero', 'grupo', 'motivo', 'casos_expuestos') + CAMPOS_EDADES
HOJAS_DETALLE = (
    ('ESTADOS PREPATOLÓGICOS', 'detalle_prepatologico_ids', (PREPATOLOGICO,), COLUMNAS_DETALLE),
    ('ENFERMEDADES EN GENERAL', 'detalle_enfermedad_general_ids', (GENERAL,), COLUMNAS_DETALLE),
    ('POSIBLES ENFERMEDADES PROFESION', 'detalle_enfermedad_profesional_ids', GRUPOS_PROFESIONALES, COLUMNAS_PROFESIONALES),
    ('ENFERMEDADES EN CASO DE EMERGEN', 'detalle_emergencia_sanitaria_ids', (EMERGENCIA_SANITARIA,), COLUMNAS_DETALLE),
)
ROTULOS_COLUMNAS = dict(zip(CAMPOS_EDADES, ('M (14-17)', 'F (14-17)', 'M (18-29)', 'F (18-29)', 'M (30-59)', 'F (30-59)', 'M (60+)', 'F (60+)')))
ROTULOS_COLUMNAS.update({'id': 'ID', 'numero': 'N°', 'grupo': 'GRUPO', 'motivo': 'ENFERMEDADES Y PROBLEMAS RELACIONADOS A LA SALUD', 'casos_expuestos': 'N° DE TRABAJADORES EXPUESTOS AL AGENTE'})
ROTULOS_MOTIVO = {nombre: 'AGENTE' if tipos == GRUPOS_PROFESIONALES else ROTULOS_COLUMNAS['motivo'] for nombre, campo, tipos, columnas in HOJAS_DETALLE}
FILA_GRUPOS_CABECERA = 0
FILA_SUBTITULOS_CABECERA = 1
FILA_DATOS_CABECERA = 2
FILA_ENCABEZADOS_DETALLE = 0
FILA_DATOS_DETALLE = 1
CELDAS_TEXTOS = (('conclusiones', 'CONCLUSIONES', 0, 1), ('recomendaciones', 'RECOMENDACIONES', 2, 3))
COLUMNA_TEXTO = 0
CLAVES_META = ('version', 'informe_id', 'anio', 'ruc')
FILA_DATOS_META = 0
COLUMNA_CLAVE_META = 0
COLUMNA_VALOR_META = 1
COLUMNA_ID = 0
ANCHO_COLUMNA_NUMERICA = 16
ANCHO_COLUMNA_TEXTO = 65
ANCHO_COLUMNA_NUMERO = 6
ALTO_FILA_TEXTO = 90
LONGITUD_MAXIMA_TEXTO = 32767
TAMANIO_MAXIMO_ARCHIVO = 2 * 1024 * 1024
TAMANIO_MAXIMO_CODIFICADO = 4 * ((TAMANIO_MAXIMO_ARCHIVO + 2) // 3)
TAMANIO_MAXIMO_DESCOMPRIMIDO = 20 * 1024 * 1024
MAXIMO_ENTRADAS_ZIP = 100
FILAS_MAXIMAS_HOJA = 2000
COLUMNAS_MAXIMAS_HOJA = 32
VALOR_MAXIMO = 2147483647
MAXIMO_ERRORES = 20
FIRMA_ZIP = b'PK\x03\x04'
MENSAJE_PLANTILLA = 'Descargue una nueva plantilla desde este informe'


class InformeImportWizard(models.TransientModel):
    _name = 'informe.import.wizard'
    _description = 'Importación de informe de vigilancia de salud'

    informe_id = fields.Many2one('seguimiento.salud.informe', string='Informe', required=True)
    archivo = fields.Binary(string='Archivo Excel', required=True, attachment=False)
    archivo_nombre = fields.Char(string='Nombre del archivo')

    def _validar_acceso(self):
        informe = self.informe_id.exists()
        try:
            permitido = (
                self.env.user.has_group('seguimiento_salud.group_seguimiento_salud_ejecutor')
                and informe and informe.create_uid == self.env.user
                and informe.state in (PENDIENTE, OBSERVADO)
            )
        except (AccessError, MissingError):
            permitido = False
        if not permitido:
            _logger.warning('Importación no autorizada: informe=%s usuario=%s', self.informe_id.id, self.env.uid)
            raise UserError('Solo puede importar sus informes pendientes u observados.')
        return informe

    def _abrir_archivo(self):
        if not (self.archivo_nombre or '').lower().endswith('.xlsx'):
            raise UserError('Seleccione un archivo con extensión .xlsx.')
        if len(self.archivo or b'') > TAMANIO_MAXIMO_CODIFICADO:
            raise UserError(f'El archivo supera el límite de {TAMANIO_MAXIMO_ARCHIVO / (1024 * 1024):g} MB.')
        try:
            contenido = base64.b64decode(self.archivo or b'', validate=True)
        except (binascii.Error, ValueError):
            _logger.warning('Contenido base64 inválido en importación de informe.')
            raise UserError('No se pudo leer el archivo subido.')
        if len(contenido) > TAMANIO_MAXIMO_ARCHIVO:
            raise UserError(f'El archivo supera el límite de {TAMANIO_MAXIMO_ARCHIVO / (1024 * 1024):g} MB.')
        if not contenido.startswith(FIRMA_ZIP):
            raise UserError('El contenido no corresponde a un archivo .xlsx válido.')
        try:
            with zipfile.ZipFile(io.BytesIO(contenido)) as paquete:
                self._validar_contenido_zip(paquete)
        except (zipfile.BadZipFile, XMLSyntaxError, RuntimeError, NotImplementedError, ZlibError, OSError) as error:
            _logger.warning('Contenedor XLSX inválido: %s', type(error).__name__)
            raise UserError('El archivo .xlsx está dañado o contiene XML no válido.')
        if xlrd is None or not xlrd.__version__.startswith('1.'):
            raise UserError('El servidor necesita xlrd 1.x para importar archivos .xlsx. Contacte al administrador.')
        try:
            return xlrd.open_workbook(file_contents=contenido)
        except (xlrd.XLRDError, zipfile.BadZipFile, ParseError, XMLSyntaxError, struct.error, ZlibError, ValueError, KeyError, IndexError, EOFError, RuntimeError, NotImplementedError, AssertionError, TypeError, OSError) as error:
            _logger.warning('No se pudo leer la plantilla: %s', type(error).__name__)
            raise UserError('No se pudo leer la plantilla. Compruebe que sea un archivo .xlsx válido.')

    def _validar_contenido_zip(self, paquete):
        entradas = paquete.infolist()
        if len(entradas) > MAXIMO_ENTRADAS_ZIP or sum(e.file_size for e in entradas) > TAMANIO_MAXIMO_DESCOMPRIMIDO:
            raise UserError('El archivo supera los límites de contenido permitidos.')
        parser = XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
        for entrada in entradas:
            if not entrada.filename.lower().endswith(('.xml', '.rels')):
                continue
            with paquete.open(entrada) as contenido_xml:
                documento = parse(contenido_xml, parser)
            if documento.docinfo.doctype:
                _logger.warning('La plantilla contiene una declaración XML no permitida.')
                raise UserError('La plantilla contiene una declaración XML no permitida.')

    def _validar_plantilla(self, libro, informe):
        esperadas = (HOJA_CABECERA,) + tuple(h[0] for h in HOJAS_DETALLE) + (HOJA_TEXTOS, HOJA_META)
        if any(nombre not in libro.sheet_names() for nombre in esperadas):
            raise UserError(MENSAJE_PLANTILLA)
        if any(h.nrows > FILAS_MAXIMAS_HOJA or h.ncols > COLUMNAS_MAXIMAS_HOJA for h in libro.sheets()):
            raise UserError('Una hoja supera los límites de filas o columnas permitidos.')
        hoja = libro.sheet_by_name(HOJA_META)
        if hoja.nrows != len(CLAVES_META) or hoja.ncols != COLUMNA_VALOR_META + 1:
            raise UserError(MENSAJE_PLANTILLA)
        if any(hoja.cell(f, COLUMNA_VALOR_META).ctype == xlrd.XL_CELL_BOOLEAN for f in range(FILA_DATOS_META, hoja.nrows)):
            raise UserError(MENSAJE_PLANTILLA)
        valores = {hoja.cell_value(f, COLUMNA_CLAVE_META): hoja.cell_value(f, COLUMNA_VALOR_META) for f in range(FILA_DATOS_META, hoja.nrows)}
        esperados = dict(zip(CLAVES_META, (VERSION_PLANTILLA, informe.id, informe.anio, informe.entidad_id.ruc or '')))
        if valores != esperados:
            raise UserError(MENSAJE_PLANTILLA)

    def _leer_entero(self, celda):
        if celda is None:
            raise ValueError
        valor = celda.value
        if celda.ctype == xlrd.XL_CELL_NUMBER and float(valor).is_integer():
            valor = int(valor)
        elif celda.ctype == xlrd.XL_CELL_TEXT and valor.isascii() and valor.isdigit() and len(valor.lstrip('0')) <= len(str(VALOR_MAXIMO)):
            valor = int(valor.lstrip('0') or '0')
        else:
            raise ValueError
        if not 0 <= valor <= VALOR_MAXIMO:
            raise ValueError
        return valor

    def _leer_celdas(self, hoja, fila, columnas, errores):
        rotulos = ROTULOS_CABECERA if hoja.name == HOJA_CABECERA else ROTULOS_COLUMNAS
        valores = {}
        for columna, campo in columnas:
            celda = hoja.cell(fila, columna) if fila < hoja.nrows and columna < hoja.ncols else None
            try:
                valores[campo] = self._leer_entero(celda)
            except ValueError:
                errores.append(f'Hoja {hoja.name}, fila {fila + 1}, columna {rotulos[campo]}: debe ser un número entero mayor o igual a 0.')
        return valores

    def _leer_detalles(self, hoja, tipos, columnas, lineas, vistos, errores):
        comandos = []
        ultimo = hoja.nrows
        while ultimo > FILA_DATOS_DETALLE and all(valor == '' for valor in hoja.row_values(ultimo - 1)):
            ultimo -= 1
        campos = [(columna, campo) for columna, campo in enumerate(columnas) if campo in ('id', 'casos_expuestos') + CAMPOS_EDADES]
        for fila in range(FILA_DATOS_DETALLE, ultimo):
            valores = self._leer_celdas(hoja, fila, campos, errores)
            linea_id = valores.pop('id', None)
            if linea_id is None:
                continue
            if linea_id not in lineas or lineas[linea_id].tipo not in tipos or linea_id in vistos:
                errores.append(f'Hoja {hoja.name}, fila {fila + 1}: el id no pertenece a esta sección del informe o está repetido.')
                continue
            vistos.add(linea_id)
            comandos.append((1, linea_id, valores))
        esperados = {linea.id for linea in lineas.values() if linea.tipo in tipos}
        if esperados - vistos:
            errores.append(f'Hoja {hoja.name}, fila {FILA_DATOS_DETALLE + 1}: faltan filas. {MENSAJE_PLANTILLA}.')
        return comandos

    def _leer_textos(self, hoja, errores):
        valores = {}
        for campo, rotulo, _, fila in CELDAS_TEXTOS:
            celda = hoja.cell(fila, COLUMNA_TEXTO) if fila < hoja.nrows and COLUMNA_TEXTO < hoja.ncols else None
            if celda is not None and celda.ctype not in (xlrd.XL_CELL_TEXT, xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                errores.append(f'Hoja {hoja.name}, fila {fila + 1}: {rotulo} debe contener texto.')
            valores[campo] = (celda.value or False) if celda is not None and celda.ctype == xlrd.XL_CELL_TEXT else False
        return valores

    def action_importar(self):
        self.ensure_one()
        informe = self._validar_acceso()
        libro = self._abrir_archivo()
        errores, vistos = [], set()
        try:
            self._validar_plantilla(libro, informe)
            valores = self._leer_celdas(libro.sheet_by_name(HOJA_CABECERA), FILA_DATOS_CABECERA, enumerate(CAMPOS_CABECERA), errores)
            lineas = self.env['informe.detalle'].with_context(active_test=False).search([('informe_id', '=', informe.id)])
            lineas = {linea.id: linea for linea in lineas}
            for nombre, campo, tipos, columnas in HOJAS_DETALLE:
                valores[campo] = self._leer_detalles(libro.sheet_by_name(nombre), tipos, columnas, lineas, vistos, errores)
            valores.update(self._leer_textos(libro.sheet_by_name(HOJA_TEXTOS), errores))
        finally:
            libro.release_resources()
        if errores:
            mensaje = '\n'.join(errores[:MAXIMO_ERRORES])
            if len(errores) > MAXIMO_ERRORES:
                mensaje += f'\ny {len(errores) - MAXIMO_ERRORES} errores más'
            raise UserError(mensaje)
        informe.invalidate_recordset(['state'])
        self._validar_acceso()
        informe.write(valores)
        informe.message_post(body='Informe actualizado desde plantilla Excel.')
        _logger.info('Informe importado: informe=%s usuario=%s lineas=%s', informe.id, self.env.uid, len(vistos))
        self.unlink()
        return {'type': 'ir.actions.act_window_close'}
