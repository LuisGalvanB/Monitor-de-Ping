
# PingMonitor (perfiles + SPEC incluido)

Este paquete incluye todo el proyecto con **perfiles por criticidad**, el **SPEC de PyInstaller** y scripts de build.

## Build recomendado (con SPEC)
```bat
build_from_spec.bat
```
- Empaqueta `config.json` e `icon.ico` como **datas**.
- Añade `hiddenimports` para asegurar módulos locales.

## Alternativa
```bat
build_with_hiddenimports.bat
```
- Usa `--hidden-import` directamente.

El `.exe` quedará en `dist\PingMonitor.exe`. Si al principio aparece dentro de `dist\PingMonitor\PingMonitor.exe`, el script lo mueve a `dist\` automáticamente.

## Variables de entorno seguras
```
setx SMTP_USER "usuario@dominio"
setx SMTP_PASS "contraseña-segura"
setx WEBHOOK_URL "https://tu.webhook/endpoint"
```
