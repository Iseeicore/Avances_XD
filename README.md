# minsa_contigo

SEGUIMIENTO DE SALUD
====================
*Módulo para el seguimiento de la Salud, datos que se cargan una vez al año desarrollado en con la versión 16.0 de Odoo*

Modulos dependientes de Odoo:
----------------------------
- base
- base_setup
- mail
- web
  

CLONE EL ODOO SHARE 16
----------------------
git clone https://git.minsa.gob.pe/oidt/odoo16-share.git


Instalación
------------
*Para la siguiente instalación se asume que ya tiene instalado la versión de odoo (v. 16.0) de no ser asi puedes seguir el siguiente instructivo [Instalación de Odoo 16 en un entorno virtual de python.](https://noviello.it/es/como-instalar-odoo-16-en-ubuntu-20-04-lts/)*


Requisitos del sistema operativo:
--------------------------------
- Odoo 16
- Python 3.8 o superior

Clonar el Odoo16-share
----------------------
git clone git@git.minsa.gob.pe:oidt/odoo16-share.git

Instalación Nueva:
-----------------
mkdir py_vigilancia_salud
cd py_vigilancia_salud
git clone git@git.minsa.gob.pe:oidt/vigilancia-salud.git


Configuración básica del archivo odoo.conf
------------------------------------------
```
[options]
db_host = 127.0.0.1
db_port = 5432
db_user = db_username
db_password = db_password
addons_path = ../odoo16/addons,../py_vigilancia_salud/odoo-share,../py_vigilancia_salud,../py_vigilancia_salud/vigilancia-salud
```

## Instalación del modulo

1. seguimiento_salud

El resto de addons de "seguimiento_salud" se instalarán automáticamente por la dependencia entre ellos.
