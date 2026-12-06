import logging
import werkzeug
import requests
import json

import odoo
from odoo.http import request
from odoo import _, http, tools, fields
from odoo.exceptions import UserError, AccessDenied
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.addons.auth_signup.models.res_users import SignupError
from odoo.addons.web.controllers.home import SIGN_UP_REQUEST_PARAMS
from odoo.addons.login_background.controllers.main import ensure_db, Home as WebHome
from werkzeug.urls import url_encode

from ..utils.constants import SELECTION_TIPO_DOCUMENTO, FIELDS_PARAMS, PARAM_RENIPRESS
from ..models.res import ACTIVIDAD_ECONOMICA_CIIU

_logger = logging.getLogger(__name__)
lang_default = 'es_PE'


class Home2(WebHome):
    @http.route('/web/update/<int:user_id>', type='http', auth='public', website=True, sitemap=False)
    def web_update(self, *args, **kw):
        user_sudo = request.env["res.users"].sudo().search([
            ('id', '=', kw['user_id']),
            ('is_observed', '=', True)
        ])
        values = {'tipos_documentos': SELECTION_TIPO_DOCUMENTO}
        get_param = request.env['ir.config_parameter'].sudo().get_param
        captcha_enabled = get_param('vcaptcha-enabled') in ('1', 'True')
        captcha_sitekey = get_param('vcaptcha-sitekey')
        captcha_sitekey = captcha_sitekey or '6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI'

        values.update({'captcha_enabled': captcha_enabled, 'captcha_sitekey': captcha_sitekey})
        if request.httprequest.method == 'POST':
            try:

                url_consulta_vigilancia = get_param('url_consulta_vigilancia') or False
                if not url_consulta_vigilancia:
                    raise SignupError("Configure la url de consulta de datos")

                uvalues = {
                    'ciuu': kw['ciuu'],
                    'tipo_documento': kw['tipo_documento'],
                    'nro_documento': kw['nro_documento'],
                    'declaracion_jurada_file': kw['declaracion_jurada_file'],
                    'declaracion_jurada_filename': kw['declaracion_jurada_filename'],
                    'update_date': fields.Datetime.now()
                }

                payload = dict()
                for param_ in FIELDS_PARAMS:
                    value_aux = get_param(param_)
                    if not value_aux and param_ != PARAM_RENIPRESS:
                        raise SignupError(f"Configure el valor del parámetro: {param_}")
                    payload[param_] = get_param(param_) or ""
                if kw.get('tipo_documento') == "1":
                    payload.update({
                        "tipDocumento": kw.get('tipo_documento'),
                        "nroDocumento": kw.get('nro_documento'),
                        "usuarioConsulta": request.env.user.login
                    })
                    headers = {"Content-Type": "application/json"}
                    data_json = json.dumps(payload)
                    try:
                        response = requests.post(url_consulta_vigilancia, headers=headers, data=data_json, timeout=10)
                        if response.status_code == 200:
                            data = response.json()
                            if data.get('codigo') != '0000':
                                raise SignupError(data.get('desRespuesta'))
                            datos = data.get("datos", {})
                            apePadre = datos.get('apellidoPaterno', '')
                            apeMadre = datos.get('apellidoMaterno', '')
                            preNombres = datos.get('nombres', '')
                            uvalues["nombre_responsable"] = f'{apePadre} {apeMadre} {preNombres}'
                        else:
                            raise SignupError(f"Error desconocido {response.status_code}")
                    except requests.exceptions.Timeout:
                        raise SignupError("Error: Tiempo de espera excedido.")
                    except requests.exceptions.ConnectionError:
                        raise SignupError("Error: No se pudo conectar al servidor.")
                    except Exception as err:
                        raise SignupError(f"Error inesperado: {err}")
                else:
                    # Carnet de Extranjeria
                    uvalues["nombre_responsable"] = kw['nombre_responsable'].upper()
                user_sudo.write(uvalues)
                values['message'] = 'Usuario actualizado con éxito.'
            except Exception as exc:
                values['error'] = exc.args[0]
        if user_sudo:
            values.update({
                'login': user_sudo.email,
                'ruc': user_sudo.ruc,
            })
        return request.render('seguimiento_salud.update', values)

    # override
    @http.route('/web/login', type='http', auth="none")
    def web_login(self, redirect=None, **kw):
        ensure_db()
        request.params['login_success'] = False
        if request.httprequest.method == 'GET' and redirect and request.session.uid:
            return request.redirect(redirect)

        # simulate hybrid auth=user/auth=public, despite using auth=none to be able
        # to redirect users when no db is selected - cfr ensure_db()
        if request.env.uid is None:
            if request.session.uid is None:
                # no user -> auth=public with specific website public user
                request.env["ir.http"]._auth_method_public()
            else:
                # auth=user
                request.update_env(user=request.session.uid)

        values = request.params.copy()
        try:
            values['databases'] = http.db_list()
        except odoo.exceptions.AccessDenied:
            values['databases'] = None

        if request.httprequest.method == 'POST':
            old_uid = request.uid
            try:
                uid = request.session.authenticate(request.session.db, request.params['login'],
                                                   request.params['password'])
                request.params['login_success'] = True
                return request.redirect(self._login_redirect(uid, redirect=redirect))
            except odoo.exceptions.AccessDenied as e:
                # request.uid = old_uid
                if e.args == odoo.exceptions.AccessDenied().args:
                    values['error'] = _("Error en usuario/contraseña")
                else:
                    user_sudo = request.env["res.users"].sudo().search([
                        ('login', '=', request.params['login']),
                        ('is_observed', '=', True)
                    ])
                    if user_sudo and not user_sudo.update_date:
                        # REDIRIGIR A PANTALLA DE ACTUALIZACIÓN DE CAMPOS OBSERVADOS
                        return request.redirect(f'/web/update/{user_sudo.id}')
                    values['error'] = e.args[0]
        else:
            if 'error' in request.params and request.params.get('error') == 'access':
                values['error'] = _('Solo usuario pueden acceder a esta base de datos, contacte con su adminsitrador.')

        if 'login' not in values and request.session.get('auth_login'):
            values['login'] = request.session.get('auth_login')

        if not odoo.tools.config['list_db']:
            values['disable_database_manager'] = True

        param_obj = request.env['ir.config_parameter'].sudo()
        values['reset_password_enabled'] = param_obj.get_param('auth_signup.reset_password')
        values['signup_enabled'] = param_obj.get_param('auth_signup.invitation_scope') == 'b2c'
        values['disable_footer'] = param_obj.get_param('disable_footer')
        style = param_obj.get_param('login_background.style')
        background = param_obj.get_param('login_background.background')
        values['background_color'] = param_obj.get_param('login_background.color')
        background_image = param_obj.get_param('login_background.background_image')
        second_logo_image = param_obj.get_param('login_background.second_logo_image')
        values['display_info'] = param_obj.get_param('login_background.display_info')

        if background == 'image':
            image_url = ''
            if background_image:
                base_url = param_obj.get_param('web.base.url')
                image_url = base_url + '/web/image?' + 'model=login.image&id=' + background_image + '&field=image'
                values['background_src'] = image_url or ''
                values['background_color'] = ''

        if background == 'color':
            values['background_src'] = ''
        image_url = ''
        if second_logo_image:
            base_url = param_obj.get_param('web.base.url')
            image_url = base_url + '/web/image?' + 'model=login.image&id=' + second_logo_image + '&field=image'
            values['second_logo_src'] = image_url or ''

        # ALERT MESSAGE
        values['login_alert_type'] = param_obj.get_param('login.alert.type')
        values['login_alert_message'] = param_obj.get_param('login.alert.message', '')

        if style == 'default' or style is False:
            response = request.render('web.login', values)
        elif style == 'left':
            response = request.render('login_background.left_login_template', values)
        elif style == 'right':
            response = request.render('login_background.right_login_template', values)
        else:
            response = request.render('login_background.middle_login_template', values)

        response.headers['X-Frame-Options'] = 'DENY'
        return response


class AuthSignupVigilanciaHome(AuthSignupHome):

    @http.route('/web/signup', type='http', auth='public', website=True, sitemap=False)
    def web_auth_signup(self, *args, **kw):
        qcontext = self.get_auth_signup_qcontext()
        qcontext.update({
            'is_signup_process': True,
            'is_reset_password_process': False,
        })

        if not qcontext.get('token') and not qcontext.get('signup_enabled'):
            raise werkzeug.exceptions.NotFound()

        if 'error' not in qcontext and request.httprequest.method == 'POST':
            try:
                self.do_signup(qcontext)
                # Send an account creation confirmation email
                User = request.env['res.users']
                user_sudo = User.sudo().search(
                    User._get_login_domain(qcontext.get('login')), order=User._get_login_order(), limit=1
                )
                template = request.env.ref('auth_signup.mail_template_user_signup_account_created', raise_if_not_found=False)
                if user_sudo and template:
                    template.sudo().send_mail(user_sudo.id, force_send=True)
                return self.web_login(*args, **kw)
            except UserError as e:
                qcontext['error'] = e.args[0]
            except (SignupError, AssertionError) as e:
                if request.env["res.users"].sudo().search([("login", "=", qcontext.get("login"))]):
                    qcontext["error"] = "Otro usuario ha sido creado usando el mismo Correo Electrónico."
                else:
                    _logger.error("%s", e)
                    qcontext['error'] = _(f"Could not create a new account. {e}")

        elif 'signup_email' in qcontext:
            user = request.env['res.users'].sudo().search([('email', '=', qcontext.get('signup_email')), ('state', '!=', 'new')], limit=1)
            if user:
                return request.redirect('/web/login?%s' % url_encode({'login': user.login, 'redirect': '/web'}))

        # reCAPTCHA v2
        get_param = http.request.env['ir.config_parameter'].sudo().get_param
        captcha_enabled = get_param('vcaptcha-enabled') in ('1', 'True')
        captcha_sitekey = get_param('vcaptcha-sitekey')
        captcha_sitekey = captcha_sitekey or '6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI'

        qcontext.update({'captcha_enabled': captcha_enabled, 'captcha_sitekey': captcha_sitekey})

        response = request.render('auth_signup.signup', qcontext)
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['Content-Security-Policy'] = "frame-ancestors 'self'"
        return response

    @http.route('/web/reset_password', type='http', auth='public', website=True, sitemap=False)
    def web_auth_reset_password(self, *args, **kw):
        qcontext = self.get_auth_signup_qcontext()
        qcontext.update({
            'is_signup_process': False,
            'is_reset_password_process': True,
        })

        if not qcontext.get('token') and not qcontext.get('reset_password_enabled'):
            raise werkzeug.exceptions.NotFound()

        if 'error' not in qcontext and request.httprequest.method == 'POST':
            try:
                if qcontext.get('token'):
                    self.do_signup(qcontext)
                    return self.web_login(*args, **kw)
                else:
                    login = qcontext.get('login')
                    assert login, _("No login provided.")
                    _logger.info(
                        "Password reset attempt for <%s> by user <%s> from %s",
                        login, request.env.user.login, request.httprequest.remote_addr)
                    request.env['res.users'].sudo().reset_password(login)
                    qcontext['message'] = _("Password reset instructions sent to your email")
            except UserError as e:
                qcontext['error'] = e.args[0]
            except SignupError:
                qcontext['error'] = _("Could not reset your password")
                _logger.exception('error when resetting password')
            except Exception as e:
                qcontext['error'] = str(e)

        elif 'signup_email' in qcontext:
            user = request.env['res.users'].sudo().search(
                [('email', '=', qcontext.get('signup_email')), ('state', '!=', 'new')], limit=1)
            if user:
                return request.redirect('/web/login?%s' % url_encode({'login': user.login, 'redirect': '/web'}))

        response = request.render('auth_signup.reset_password', qcontext)
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['Content-Security-Policy'] = "frame-ancestors 'self'"
        return response

    def get_auth_signup_config(self):
        """retrieve the module config (which features are enabled) for the login page"""
        res = super(AuthSignupVigilanciaHome, self).get_auth_signup_config()
        diresas = [(d.id, d.name) for d in request.env['renipress.diresa'].search([])]
        res.update({
            'tipos_documentos': SELECTION_TIPO_DOCUMENTO,
            'diresas': diresas
        })
        return res

    def get_auth_signup_qcontext(self):
        """ Shared helper returning the rendering context for signup and reset password """
        SIGN_UP_REQUEST_PARAMS.update({
            'ruc', 'nombre', 'ciuu', 'tipo_documento', 'nro_documento',
            'declaracion_jurada_file', 'declaracion_jurada_filename',
            'direccion', 'departamento_id', 'provincia_id', 'distrito_id',
            'data_recaptcha', 'nombre_responsable', 'diresa_id', 'establecimiento_id'
        })
        qcontext = {k: v for (k, v) in request.params.items() if k in SIGN_UP_REQUEST_PARAMS}
        qcontext.update(self.get_auth_signup_config())

        if not qcontext.get('token') and request.session.get('auth_signup_token'):
            qcontext['token'] = request.session.get('auth_signup_token')
        if qcontext.get('token'):
            try:
                # retrieve the user info (name, login or email) corresponding to a signup token
                token_infos = request.env['res.partner'].sudo().signup_retrieve_info(qcontext.get('token'))
                for k, v in token_infos.items():
                    qcontext.setdefault(k, v)
            except:
                qcontext['error'] = _("Invalid signup token")
                qcontext['invalid_token'] = True
        return qcontext

    def _prepare_signup_values(self, qcontext):
        res = super(AuthSignupVigilanciaHome, self)._prepare_signup_values(qcontext)
        if qcontext.get('is_reset_password_process'):
            res.update({'lang': lang_default})
        elif qcontext.get('is_signup_process'):
            values_vigilancia = self._vigilancia_prepare_signup_values(qcontext)
            res.update(values_vigilancia)
        return res

    def _vigilancia_prepare_signup_values(self, qcontext):
        fields = [
            'ruc', 'nombre', 'ciuu', 'tipo_documento', 'nro_documento',
            'declaracion_jurada_file', 'declaracion_jurada_filename',
            'direccion', 'departamento_id', 'provincia_id', 'distrito_id',
            'nombre_responsable', 'diresa_id', 'establecimiento_id'
        ]
        values_vigilancia = {key: qcontext.get(key) for key in fields}
        if not values_vigilancia.get('ruc'):
            raise SignupError(_("El RUC es obligatorio."))
        if not values_vigilancia.get('nombre'):
            raise SignupError(_("La razón social es obligatorio."))
        if not values_vigilancia.get('tipo_documento'):
            raise SignupError(_("El tipo de documento es obligatorio."))
        if not values_vigilancia.get('nro_documento'):
            raise SignupError(_("El número de documento es obligatorio."))

        # Verificar reCaptcha de RUC
        get_param = http.request.env['ir.config_parameter'].sudo().get_param
        captcha_secretkey = get_param('vcaptcha-secret')
        captcha_secretkey = captcha_secretkey or '6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe'
        if not self._verify_site(captcha_secretkey, qcontext.get('data_recaptcha', '')):
            raise SignupError("reCaptcha Inválido.")

        param_obj = request.env["ir.config_parameter"].sudo()
        dominios_correo_nopermitidos = param_obj.get_param("dominios_correo_nopermitidos") or False
        if not dominios_correo_nopermitidos:
            raise SignupError(_("Configure el parámetro Correos NO Permitidos."))
        dominios_correo_nopermitidos = dominios_correo_nopermitidos.replace(' ', '').split(',')
        founds = [dominio for dominio in dominios_correo_nopermitidos if dominio in qcontext.get("login")]
        if founds:
            raise SignupError(_("Dominio de correo no permitido, verifique."))

        uploaded_file = values_vigilancia.get("declaracion_jurada_filename")
        if not uploaded_file.endswith('.pdf'):
            raise SignupError(_("Solo se permiten archivos tipo .pdf"))

        if not values_vigilancia.get('ciuu'):
            raise SignupError(_("El CIIU es obligatorio."))
        ciiu = int(values_vigilancia.get('ciuu'))
        ae_ciuu = None
        for key, value in ACTIVIDAD_ECONOMICA_CIIU.items():
            if key[0] <= ciiu <= key[1]:
                ae_ciuu = value
                break
        values_vigilancia["actividad_economica_ciiu"] = ae_ciuu

        url_consulta_vigilancia = param_obj.get_param("url_consulta_vigilancia") or False
        if not url_consulta_vigilancia:
            raise SignupError(_("Configure la url de consulta de datos"))

        payload = dict()
        for param_ in FIELDS_PARAMS:
            value_aux = param_obj.get_param(param_)
            if not value_aux and param_ != PARAM_RENIPRESS:
                raise SignupError(_(f"Configure el valor del parámetro: {param_}"))
            payload[param_] = param_obj.get_param(param_) or ""

        if values_vigilancia.get('tipo_documento') == '1':
            payload.update({
                'tipDocumento': values_vigilancia.get('tipo_documento'),
                'nroDocumento': values_vigilancia.get('nro_documento'),
                'usuarioConsulta': qcontext.get('login')
            })
            headers = {"Content-Type": "application/json"}
            data_json = json.dumps(payload)
            try:
                response = requests.post(url_consulta_vigilancia, headers=headers, data=data_json, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data.get("codigo") != "0000":
                        raise SignupError(_(data.get("desRespuesta")))
                    datos = data.get("datos", {})
                    apePadre = datos.get('apellidoPaterno', "")
                    apeMadre = datos.get('apellidoMaterno', "")
                    preNombres = datos.get('nombres', "")
                    values_vigilancia["nombre_responsable"] = f'{apePadre} {apeMadre} {preNombres}'
                else:
                    raise SignupError(_(f"Error desconocido {response.status_code}"))
            except requests.exceptions.Timeout:
                raise SignupError(_("Error: Tiempo de espera excedido."))
            except requests.exceptions.ConnectionError:
                raise SignupError(_("Error: No se pudo conectar al servidor."))
            except Exception as err:
                raise SignupError(_(f"Error inesperado: {err}"))

        if values_vigilancia.get('establecimiento_id'):
            establecimiento_id = int(values_vigilancia.get('establecimiento_id', 0))
            establecimiento = request.env['renipress.eess'].browse(establecimiento_id)
            if establecimiento.exists():
                values_vigilancia["diresa_id"] = establecimiento.diresa_id.id
                values_vigilancia["ejecutor_salud"] = True

        if (not "name" in qcontext) or (qcontext['name'] in (False, "")):
            values_vigilancia["name"] = qcontext['nombre']
        values_vigilancia["lang"] = lang_default
        return values_vigilancia

    @staticmethod
    def _verify_site(secret, token):
        response = requests.post(
            url='https://www.google.com/recaptcha/api/siteverify',
            data={
                "secret": secret,
                "response": token,
            }
        )
        content = response.json()
        return content.get('success', False)

    @http.route('/api/buscar_ruc', type='json', auth='public', methods=['POST'], csrf=False)
    def buscar_ruc(self):
        diresa_model = request.env['renipress.diresa']
        eess_model = request.env['renipress.eess']
        try:
            data = json.loads(request.httprequest.data)
            if not data:
                return {"error": "No se recibieron datos"}

            ruc = 'params' in data and data['params'].get('ruc')
            token = 'params' in data and data['params'].get('token')

            if not ruc or len(ruc) != 11:
                return {"error": "RUC inválido"}

            # Verificar reCaptcha de RUC
            get_param = http.request.env['ir.config_parameter'].sudo().get_param
            captcha_secretkey = get_param('vcaptcha-secret')
            captcha_secretkey = captcha_secretkey or '6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe'
            if not self._verify_site(captcha_secretkey, token):
                return {"error": "reCaptcha Inválido."}

            establecimientos = eess_model.search([("ruc", "=", ruc)])
            lista_establecimientos = [
                {
                    "id": est.id,
                    "codigo_eess": est.codigo_eess,
                    "nombre": est.name,
                }
                for est in establecimientos
            ]

            base_url = request.env["ir.config_parameter"].sudo().get_param("pidesalud.minsa")
            url = f"{base_url}/pide/sunat/consulta/ruc/v1.0/consultaruc?numRuc={ruc}"
            try:
                response = requests.get(url=url)
                if not response.ok:
                    return {"error": "No se pudo consultar el RUC"}
                data = response.json()
                if data.get("coError") != '0000':
                    return {"error": "No se encontró información con el RUC registrado."}
                if data.get("esActivo") != 'ACTIVO':
                    return {"error": "El RUC no se encuentra activo, verificar el número."}
                domain = [("code", "=", data.get("coUbigeo"))]
                ditrito_id = request.env["l10n_pe.res.city.district"].search(domain, limit=1)
                departamento_id = ditrito_id.city_id.state_id.id if ditrito_id else False
                diresa_domain = departamento_id and [('departamento_id', '=', departamento_id)] or []
                diresa_ids = diresa_model.search(diresa_domain)
                if not diresa_ids:
                    diresa_ids = diresa_model.search([])
                return {
                    "nombre": data.get("noEmpresa"),
                    "direccion": data.get("domicilioLegal"),
                    "departamento_id": departamento_id or '',
                    "provincia_id": ditrito_id.city_id.id if ditrito_id else '',
                    "distrito_id": ditrito_id.id if ditrito_id else '',
                    "diresa_ids": [(d.id, d.name) for d in diresa_ids],
                    "ciiu": data.get("ddp_ciiu"),
                    "establecimientos": lista_establecimientos
                }
            except requests.RequestException:
                return {"error": "No se pudo consultar el RUC"}
        except (ValueError, TypeError) as e:
            return {"error": "Datos inválidos: {}".format(e)}
