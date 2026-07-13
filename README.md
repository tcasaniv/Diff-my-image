# Diff-my-image
Herramienta de software con interfaz gráfica para comparar imágenes y obtener porcentaje de similitud.

<p align="center">
  <a href="https://tcasaniv.github.io/diff-my-image-web/">
    <img src="https://img.shields.io/badge/Sitio_Web-tcasaniv.github.io-blue?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Sitio Web">
  </a>  
  <a href="https://github.com/tcasaniv/Diff-my-image/releases/download/v1.1.1/Diff-my-image_Setup.exe">
    <img src="https://img.shields.io/badge/Descargar_para_Windows-v1.0.2-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Descargar para Windows">
  </a>
  <br><br>
  <span>
    🐧 <b>Linux</b> & 🍎 <b>macOS</b>: Compatibles mediante ejecución desde el código fuente (ver <a href="#configuraci%C3%B3n-entorno-de-desarrollo-python">Instrucciones de configuración</a>). Próximamente se añadirán instaladores dedicados.
  </span>
</p>

---
- [Diff-my-image](#diff-my-image)
  - [Configuración entorno de desarrollo Python](#configuración-entorno-de-desarrollo-python)
  - [Iniciar Diff-my-image con GUI (desarrollo)](#iniciar-diff-my-image-con-gui-desarrollo)
  - [Alternativa para ejecutar la app](#alternativa-para-ejecutar-la-app)
    - [uv](#uv)
    - [Poetry](#poetry)
  - [Crear la aplicación](#crear-la-aplicación)
    - [Android](#android)
    - [iOS](#ios)
    - [macOS](#macos)
    - [Linux](#linux)
    - [Windows](#windows)


## Configuración entorno de desarrollo Python

<details open>
<summary>De forma automática</summary>

Puedes configurar el entorno e iniciar la aplicación de manera sencilla haciendo doble click en el script `flet_run_dev` con la extensión según tu sistema operativo.

> `flet_run_dev.bat` para Windows.

> `flet_run_dev.sh` para Linux y MacOS.

</details>

<details>
<summary>De forma manual</summary>

- Instalar python.
- Crear entorno virtual:
```sh
python -m venv venv
```

Una vez creado, el entorno virtual debe activarse. En Windows, puedes hacerlo con:

```pwsh
venv\Scripts\activate
```

En sistemas Unix (macOS y Linux), usa:

```sh
source venv/bin/activate
```

Luego, se deben instalar las dependencias con:

```sh
pip install -r requirements.txt 
```

</details>

## Iniciar Diff-my-image con GUI (desarrollo)

Se puede iniciar la GUI con `Python` o con el comando `flet`:

```sh
# python src/main.py
flet run
```

## Alternativa para ejecutar la app

De manera alternativa a `venv` y al comando `flet` uno puede usar `uv` o `Poetry` para instalar dependencias y ejecutar la app.


<details>
<summary>Click para ver</summary>

### uv

Ejecutar como una aplicación de escritorio:

```a
uv run flet run
```

Ejecutar como una aplicación web:

```
uv run flet run --web
```

### Poetry

Instalar dependencias de `pyproject.toml`:

```
poetry install
```

Ejecutar como una aplicación de escritorio:

```
poetry run flet run
```

Ejecutar como una aplicación web:

```
poetry run flet run --web
```

Para más detalles sobre el funcionamiento de la aplicación, consulte la [Guía de introducción](https://flet.dev/docs/getting-started/).

<details＞

## Crear la aplicación

<details>
<summary>Click para ver</summary>

### Android

```
flet build apk -v
```

Para más detalles sobre la creación y firma de `.apk` o `.aab`, consulte la [Guía de Empaquetado de Android](https://flet.dev/docs/publish/android/).

### iOS

```
flet build ipa -v
```

Para obtener más información sobre cómo crear y firmar `.ipa`, consulta la [Guía de empaquetado de iOS](https://flet.dev/docs/publish/ios/).

### macOS

```
flet build macos -v
```

Para obtener más información sobre la creación de paquetes de macOS, consulte la [Guía de empaquetado de macOS](https://flet.dev/docs/publish/macos/).

### Linux

```
flet build linux -v
```

Para más detalles sobre la creación de paquetes Linux, consulte la [Guía de Empaquetado Linux](https://flet.dev/docs/publish/linux/).

### Windows

```
flet build windows -v
```

Para más detalles sobre la creación de paquetes Windows, consulte la [Guía de Empaquetado Windows](https://flet.dev/docs/publish/windows/).

</details>