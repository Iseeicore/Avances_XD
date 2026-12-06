# Modulos Odoo de Gestión

[seguimiento-salud](https://git.minsa.gob.pe/oidt/seguimiento-salud)

# 1. Requisitos/Dependencias del sistema

- mail
- base_address_extended

## 1.1 Requisitos del Sistema Operativo

- Odoo V16
- Python 3.8.\*

# 3. Instalación

```bash
mkdir seguimiento-salud
cd seguimiento-salud
git clone git@git.minsa.gob.pe:oidt/seguimiento-salud.git
```

## Configuración básica del archivo odoo.conf

```
[options]
admin_passwd = password
db_host = 127.0.0.1
db_port = 5432
db_user = db_username
db_password = db_password
addons_path = ../odoo10/addons,
              ../indicadores/odoo16-share
```

## Instalación de modulos

Instalar en el orden:

1. seguimiento-salud

## Configuración de parámetros

Ingresar al aplicativo con el usuario `admin` y activar el `modo desarrollador`.
