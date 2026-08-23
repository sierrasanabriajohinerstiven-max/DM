# Librerias de terceros

## zxing.min.js

Lector de codigos de barras por camara. Se usa para escanear productos desde
Inventario y desde Venta directa con la webcam del equipo.

- Proyecto: [@zxing/library](https://github.com/zxing-js/library)
- Version: 0.21.3
- Licencia: Apache-2.0
- Se guarda local (no se carga desde internet) porque la app tiene que poder
  abrir y usar la camara sin conexion.

Para actualizarla:

```
curl -sL "https://unpkg.com/@zxing/library@<version>/umd/index.min.js" -o zxing.min.js
```
