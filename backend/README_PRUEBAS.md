# Pruebas automatizadas — Luz & Memoria

## 1. Objetivo

Validar el funcionamiento del sistema Luz & Memoria mediante un circuito automatizado integral que contempla operaciones del administrador y del cliente, utilizando un navegador visible, los servicios reales del backend y la conexión existente a PostgreSQL mediante Supabase.

Las pruebas permiten verificar los principales procesos funcionales, las reglas de negocio, la seguridad, la trazabilidad de las operaciones y la restauración de los datos utilizados durante la ejecución.

## 2. Tecnologías utilizadas

- Python.
- Pytest.
- Playwright.
- Chromium.
- FastAPI.
- SQLAlchemy.
- PostgreSQL mediante Supabase.
- React.
- Vite.
- Git y GitHub.

## 3. Estructura de las pruebas

```text
backend/
├── app/
│   ├── core/
│   │   ├── audit_logger.py
│   │   ├── audit_middleware.py
│   │   ├── e2e_guard.py
│   │   └── e2e_middleware.py
│   └── infrastructure/
│       ├── e2e_engine.py
│       ├── e2e_storage.py
│       └── e2e_transaction.py
├── tests/
│   ├── fixtures_e2e/
│   │   ├── imagen.png
│   │   └── video.mp4
│   ├── __init__.py
│   ├── conftest.py
│   ├── datos_prueba.py
│   └── test_sistema_completo.py
├── logs/
│   └── audit.log
├── test-results/
├── .env.e2e
├── .env.e2e.example
├── ejecutar_pruebas.py
├── pytest.ini
├── requirements-test.txt
└── README_PRUEBAS.md
```

Los directorios de logs y resultados se generan localmente durante las ejecuciones y no se incorporan al repositorio.

## 4. Alcance funcional

El circuito automatizado contempla:

- Autenticación y autorización por roles.
- Inicio y cierre de sesión.
- Validación de credenciales incorrectas.
- Gestión de clientes.
- Reactivación e inactivación lógica.
- Restablecimiento y cambio de contraseña.
- Gestión de paquetes.
- Consulta de disponibilidad.
- Creación de reservaciones.
- Validación de fechas e importes.
- Confirmación de anticipos.
- Prórroga y cancelación de reservaciones.
- Generación automática de ventas.
- Subida de comprobantes de pago.
- Rechazo y aprobación de comprobantes.
- Liquidación completa de reservaciones.
- Bloqueo de pagos superiores al saldo pendiente.
- Gestión y publicación de galerías.
- Subida y descarga temporal de fotografías.
- Registro de videos externos.
- Subida temporal de archivos MP4.
- Gestión e historial de entregas.
- Consulta de información desde el portal del cliente.
- Auditoría y trazabilidad.
- Restauración de datos mediante rollback.

## 5. Requisitos previos

Contar con:

- Python 3.11.
- Node.js y npm.
- Git.
- Acceso autorizado a Supabase.
- Configuración del backend mediante su archivo privado `.env`.
- Credenciales autorizadas del administrador.
- Cliente y paquete permanentes destinados exclusivamente a pruebas.

Desde el directorio backend, crear el entorno virtual si todavía no existe:

```powershell
python -m venv .venv
```

Activar el entorno virtual:

```powershell
.\.venv\Scripts\Activate.ps1
```

Instalar las dependencias:

```powershell
python -m pip install -r requirements-test.txt
python -m playwright install chromium
```

## 6. Configuración de variables de entorno

Crear el archivo privado `.env.e2e` utilizando como referencia la plantilla `.env.e2e.example`.

```powershell
Copy-Item .env.e2e.example .env.e2e
```

Este comando únicamente debe utilizarse cuando el archivo `.env.e2e` todavía no exista.

Completar las credenciales y los datos autorizados correspondientes al cliente permanente.

Los recursos establecidos para las pruebas son:

- Identificador del cliente: 14.
- Identificador del usuario cliente: 14.
- Identificador del paquete: 5.
- Precio del paquete: 100000 centavos, equivalente a $1,000 MXN.

Las credenciales reales deben compartirse exclusivamente mediante un canal privado y autorizado.

Los archivos `.env` y `.env.e2e` no deben incorporarse al repositorio.

Las pruebas deben ejecutarse de manera individual, evitando ejecuciones simultáneas entre integrantes del equipo sobre los mismos recursos permanentes.

## 7. Ejecución del frontend

Desde el directorio frontend:

```powershell
npm ci
npm run dev -- --host 127.0.0.1 --port 5175
```

El frontend debe permanecer activo durante toda la ejecución.

Dirección del frontend:

```text
http://127.0.0.1:5175
```

El backend normal debe estar detenido, ya que el ejecutor inicia su propia instancia transaccional en el puerto 8000.

## 8. Verificación del backend transaccional

Desde el directorio backend, con el entorno virtual activado:

```powershell
python ejecutar_pruebas.py --verificar-backend
```

Esta verificación permite comprobar la disponibilidad del backend transaccional y sus mecanismos de aislamiento antes de ejecutar el circuito completo.

## 9. Ejecución integral de las pruebas

Desde el directorio backend:

```powershell
$env:E2E_ALLOW_WRITES="true"

try {
    python ejecutar_pruebas.py
} finally {
    Remove-Item Env:E2E_ALLOW_WRITES -ErrorAction SilentlyContinue
}
```

El ejecutor inicia el backend transaccional, ejecuta Pytest y controla la finalización del proceso.

Playwright utiliza Chromium en modo visible para realizar las operaciones automatizadas.

No se requiere intervención manual durante el circuito.

## 10. Fases de ejecución

### Fase 1. Preparación administrativa

El administrador inicia sesión y realiza operaciones relacionadas con los recursos permanentes de prueba:

- Consulta y reactivación del cliente.
- Actualización de información.
- Consulta del perfil.
- Reactivación y gestión del paquete.
- Restablecimiento de contraseña.
- Habilitación del acceso del cliente.
- Cierre de sesión.

### Fase 2. Reservación del cliente

El cliente inicia sesión y realiza las siguientes operaciones:

- Cambio de contraseña cuando corresponde.
- Consulta de su perfil.
- Consulta de disponibilidad.
- Selección de fecha, tipo de evento y paquete.
- Creación de una reservación desde el portal.
- Consulta de la reservación generada.
- Cierre de sesión.

### Fase 3. Gestión administrativa y comercial

Se realizan operaciones administrativas y cambios de sesión necesarios para validar el flujo entre ambos roles:

- Consulta de reservaciones y ventas.
- Verificación de la venta generada automáticamente.
- Registro del anticipo.
- Validación de fechas ocupadas.
- Simulación controlada de vencimientos.
- Prórroga y cancelación de una reservación secundaria.
- Subida de comprobantes desde el portal del cliente.
- Revisión, rechazo y aprobación de comprobantes.
- Liquidación de la reservación.
- Creación de galerías.
- Subida temporal de fotografías.
- Registro de videos externos.
- Prueba de subida y confirmación de archivos MP4.
- Publicación de galerías.
- Creación y actualización de entregas.
- Consulta del historial de entregas.

### Fase 4. Seguimiento del cliente

El cliente consulta la información generada durante las fases anteriores:

- Reservaciones.
- Pagos y comprobantes procesados.
- Importe total pagado.
- Galerías publicadas.
- Fotografías disponibles.
- Información de entregas.

Se realizan comprobaciones complementarias mediante la API para validar los datos y el contenido de los archivos.

### Fase 5. Finalización y trazabilidad

El administrador realiza las operaciones de finalización:

- Ocultamiento de la galería.
- Verificación de restricciones de acceso.
- Validación del bloqueo de pagos adicionales.
- Inactivación lógica del paquete permanente.
- Inactivación lógica del cliente permanente.
- Cierre de sesión.
- Verificación de los registros de auditoría.

Finalmente, el ejecutor realiza el rollback y verifica la restauración de los recursos permanentes.

## 11. Flujo de comprobantes y liquidación

La reservación principal utiliza un paquete de $1,000 MXN.

| Operación | Importe |
|---|---:|
| Total de la reservación | $1,000 |
| Anticipo registrado | $500 |
| Primer comprobante rechazado | $0 |
| Segundo comprobante aprobado | $500 |
| Total pagado | $1,000 |
| Saldo pendiente | $0 |

El cliente únicamente selecciona y envía la imagen del comprobante.

El administrador revisa el comprobante, captura el importe verificado y determina si corresponde aprobarlo o rechazarlo.

La prueba verifica que la reservación quede completamente liquidada y que el sistema impida registrar pagos adicionales.

No se realizan transferencias bancarias ni cobros reales.

## 12. Seguridad y aislamiento

Las pruebas utilizan la base de datos existente en Supabase sin crear bases de datos independientes ni modificar su estructura.

Se reutilizan exclusivamente los recursos permanentes autorizados.

Las operaciones comerciales se realizan dentro de una transacción controlada que se revierte al finalizar.

El backend transaccional incorpora mecanismos para restringir las solicitudes, identificar la ejecución autorizada y proteger los recursos ajenos a las pruebas.

No se realizan eliminaciones físicas de registros comerciales como mecanismo de limpieza.

Los comprobantes, fotografías y videos de prueba se almacenan temporalmente en memoria, evitando incorporar archivos ficticios al almacenamiento real de Supabase.

El ejecutor verifica la restauración de los recursos permanentes después del rollback.

Aunque las operaciones se reviertan, las secuencias de identificadores de PostgreSQL pueden avanzar.

La ejecución debe realizarse con autorización y preferentemente en un periodo sin actividad comercial, debido a los posibles bloqueos temporales de la transacción.

## 13. Auditoría y trazabilidad

El archivo principal de auditoría se encuentra en:

```text
backend/logs/audit.log
```

Los registros contienen:

- Fecha y hora.
- Identificador del usuario.
- Usuario.
- Rol.
- Módulo.
- Acción.
- Resultado.
- Código HTTP.
- Método HTTP.
- Ruta solicitada.
- Duración de la solicitud.
- Identificador de sesión.
- Identificador de solicitud.
- Identificador de ejecución.
- Detalle de la operación.

El identificador de ejecución permite relacionar las operaciones correspondientes al mismo circuito automatizado.

El identificador de sesión permite relacionar las solicitudes realizadas durante una sesión autenticada.

El archivo también registra el resultado del rollback y de la verificación de restauración.

Los registros de auditoría se conservan como evidencia de las operaciones ejecutadas, aunque las modificaciones comerciales sean revertidas.

## 14. Evidencias y reportes

Los resultados se almacenan localmente en:

```text
backend/test-results/
```

Se generan:

- Capturas de pantalla en formato PNG.
- Grabación del navegador en formato WebM.
- Reporte de Pytest en formato XML.
- Reporte de casos adicionales en formato JSON.
- Registros de auditoría en el archivo audit.log.

Las evidencias permiten demostrar las operaciones realizadas desde las interfaces y complementar la verificación técnica de los resultados.

Estos archivos pueden contener información personal o credenciales temporales, por lo que no deben publicarse en GitHub.

## 15. Último resultado validado

- Fecha de finalización: 30 de noviembre de 2026.
- Identificador de ejecución: 42026dc1-bfbf-4300-adaa-824aa16dcfc5.
- Resultado Pytest: 1 passed.
- Duración aproximada: 8 minutos y 6 segundos.
- Fases ejecutadas: 5 de 5.
- Capturas de pantalla: 18.
- Grabaciones de navegador: 1.
- Reportes JSON: 1.
- Reportes XML: 1.
- Rollback: verificado correctamente.
- Restauración de recursos permanentes: verificada.
- Resultado general: parcial.

### Resumen de casos adicionales

| Resultado | Cantidad |
|---|---:|
| Aprobados | 16 |
| Bloqueados | 1 |
| Fuera del alcance | 4 |
| Total | 21 |

Este resumen corresponde a los casos adicionales registrados individualmente y no representa la totalidad de las comprobaciones realizadas dentro del circuito integral.

### Verificación independiente en Supabase

Después de la ejecución se realizó una consulta de solo lectura para comprobar la restauración de los recursos utilizados.

| Recurso | Resultado |
|---|---|
| Cliente permanente | Inactivo |
| Usuario permanente | Inactivo |
| Paquete permanente | Inactivo |
| Precio del paquete | 100000 centavos |
| Reservaciones de prueba residuales | 0 |
| Ventas de prueba residuales | 0 |
| Pagos de prueba residuales | 0 |
| Comprobantes de prueba residuales | 0 |
| Galerías de prueba residuales | 0 |
| Fotografías de prueba residuales | 0 |
| Videos de prueba residuales | 0 |
| Entregas de prueba residuales | 0 |

Los conteos corresponden a los recursos comprobados de la ejecución.

## 16. Limitaciones conocidas

### Caso G03: confirmación de archivos MP4

La confirmación del registro de archivos MP4 presenta una incompatibilidad con la restricción existente `videos_url_externa_check`, que exige rutas con el prefijo `7/` para videos de Supabase.

La solicitud de subida y el almacenamiento temporal funcionan, pero la confirmación del registro permanece bloqueada.

La incidencia se conserva documentada debido a la decisión de no modificar el esquema de la base de datos.

### Casos fuera del alcance

- B01: creación de clientes adicionales y registro público.
- B02: creación de paquetes adicionales.
- B03: integración con el almacenamiento real de Supabase Storage.
- B04: eliminación física de archivos multimedia.

### Consideraciones adicionales

El circuito combina interacciones automatizadas mediante la interfaz gráfica y solicitudes directas a la API.

La creación de la reservación secundaria, algunas validaciones negativas, las comprobaciones binarias de archivos y determinadas consultas de entregas se realizan mediante la API.

El almacenamiento temporal permite verificar los flujos funcionales de archivos, pero no sustituye una prueba de integración con Supabase Storage.

La aprobación de Pytest no implica una cobertura exhaustiva de todas las funcionalidades del sistema.

El resultado general permanece parcial mientras exista un caso bloqueado dentro del alcance.

## 17. Interpretación del resultado del ejecutor

El ejecutor utiliza los siguientes códigos de salida:

| Código | Interpretación |
|---|---|
| 0 | Ejecución aprobada dentro del alcance, sin casos bloqueados y con restauración verificada. |
| 1 | Ejecución fallida o restauración no verificada. |
| 2 | Ejecución parcial debido a casos bloqueados. |

El código de salida 2 permite distinguir una ejecución que terminó correctamente a nivel de Pytest, pero conserva limitaciones funcionales pendientes.

## 18. Control de versiones

El repositorio conserva el código fuente de las pruebas, los mecanismos de auditoría, los archivos ficticios utilizados como fixtures, las dependencias y la documentación.

No deben incorporarse:

- Archivos de credenciales.
- Entornos virtuales.
- Dependencias instaladas.
- Logs de auditoría.
- Capturas de pantalla generadas.
- Grabaciones de ejecución.
- Reportes generados.
- Archivos temporales.
- Compilaciones locales.

Cada integrante del equipo debe configurar sus archivos privados y generar sus propias evidencias al ejecutar el circuito.

## 19. Conclusión

La implementación permite ejecutar un circuito automatizado integral de Luz & Memoria utilizando las interfaces del administrador y del cliente, los servicios reales del backend y la conexión existente a Supabase.

Las cinco fases fueron ejecutadas, se generaron evidencias y se verificó la restauración de los recursos utilizados.

La trazabilidad permite identificar las operaciones realizadas y relacionarlas con una ejecución específica.

El resultado funcional es parcial debido a la limitación documentada en la confirmación de archivos MP4, sin alterar la estructura de la base de datos ni afectar permanentemente los registros comerciales utilizados durante las pruebas.