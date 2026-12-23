# Arquitectura y Escalabilidad del Sistema

Este documento explica las decisiones técnicas del sistema para facilitar su mantenimiento y crecimiento futuro (por ejemplo, sumar el módulo de **Escrituras + IN.VI.CO.** en Fase 2 o migrar a base de datos en la nube).

## 1. Arquitectura en capas

```
frontend/ (React + TypeScript + Tailwind CSS)
    │  HTTP / JSON (/api/*)
    ▼
backend/app/routers/          -> Endpoints FastAPI (actas, escrituras, personas, inmuebles, fotocopias, configuración)
    │
    ├── backend/app/services/ -> Lógica de dominio pura
    │      ├── argentine_utils.py    (CUIL, PDF417 DNI, letras, medidas/superficies m², fechas, género)
    │      ├── docx_generator.py     (render docxtpl Fase 1: Certificaciones, Libro, Contratos, Fotocopias)
    │      └── protocolo_generator.py (render docxtpl Fase 2: Escrituras 25 líneas, Catastro, RPI, Concuerda, Minutas, Notas INVICO, Índice Protocolo)
    │
    └── backend/app/repositories/
           ├── base.py             (Interfaz abstracta RepositorioNotarial)
           └── drive_json_repo.py  (Implementación actual segura para Google Drive)
```

### Por qué es escalable
- **Separación de persistencia (`RepositorioNotarial`)**: ningún router ni servicio sabe si los datos vienen de archivos JSON en Google Drive, SQLite o PostgreSQL. Si el día de mañana la escribanía quiere trabajar desde la web con un servidor propio o Supabase, solo se agrega una nueva clase que implemente `RepositorioNotarial`. Incluye búsqueda normalizada y deduplicación de personas (`buscar_persona_por_dni`) e inmuebles urbanos y rurales (`buscar_inmueble_existente`).
- **Servidor unificado y app de escritorio (`backend/escritorio.py`)**: FastAPI sirve tanto la API (`/api/*`) como el frontend compilado (`frontend/dist`) con cabeceras `Cache-Control: no-store` para `index.html` y cache-busting (`?v=<mtime>`) en `pywebview`, evitando que WebView2 muestre versiones viejas tras actualizar la UI.
- **Regeneración selectiva, múltiples hojas por acta y manejo de bloqueos de Word**: `PUT /api/actas/{acta_id}` acepta `tipos_a_regenerar` (`ActaUpdate`) para regenerar únicamente los `.docx` seleccionados (`solo_tipos` en `generar_documentos_acta`) sin sobrescribir archivos editados manualmente en Word, y captura `PermissionError` como HTTP `409` con aviso claro si el archivo está abierto. Además, `ActaCreate.generar_libro` (por defecto `True`) permite emitir múltiples Hojas de Certificación bajo un mismo `numero_acta` sin regenerar ni pisar la hoja de Libro: cada certificación incluye `Foja_<folio>` en su nombre de archivo y `generar_documentos_acta` verifica `rutas_ocupadas` de otras actas (agregando sufijo `_2`, `_3`, ...) para impedir sobrescrituras o borrados cruzados. Expone también `POST /api/actas/archivos/ubicar` y `POST /api/actas/indice/ubicar` para abrir el archivo seleccionado en el Explorador de Windows (`explorer.exe /select`).
- **Plantillas `.docx` desacopladas del código**: el texto legal y la geometría de impresión viven en `backend/templates/*.docx` y se regeneran de forma 100% reproducible con `backend/templates/build_templates.py`.

---

## 2. Estrategia de sincronización con Google Drive (Multi-PC)

El sistema se usa en 2 o 3 computadoras sincronizadas mediante la misma cuenta de Google Drive (oficina, casa y PC de ayuda).

### Por qué NO se guardó un archivo `.sqlite` dentro de Google Drive
SQLite utiliza archivos auxiliares (`-wal`, `-shm`) y bloqueos a nivel de sistema operativo que Google Drive no sincroniza de forma atómica. Si dos PCs abren la app a la vez o Drive sincroniza mientras hay una transacción abierta, la base puede corromperse o generar copias divergentes donde se pierden actas.

### Cómo lo resolvemos en `DriveJsonRepository`
1. **Un archivo JSON por registro** dentro de `<CarpetaDrive>/SISTEMA_ESCRIBANIA_DATOS/`:
   ```
   SISTEMA_ESCRIBANIA_DATOS/
   ├── datos/
   │   ├── config.json
   │   ├── personas/per_xxxxxxxxxx.json
   │   ├── inmuebles/inm_xxxxxxxxxx.json
   │   ├── actas/2026/acta_2026_0120_xxxxxx.json
   │   ├── escrituras/2026/esc_2026_0013_xxxxxx.json
   │   └── fotocopias/2026/fot_2026_xxxxxxxx.json
   └── documentos/
       └── 2026/
           ├── Certificaciones/Libro_VIII/
           ├── Libro/Libro_VIII/
           ├── Contratos/Comodatos/
           ├── Contratos/Viviendas/
           ├── Contratos/Comerciales/
           ├── Contratos/Arrendamientos/
           ├── Constancias_Tramite/
           ├── Autorizaciones/
           ├── Fotocopias/
           ├── Indices/
           └── Protocolo/
               ├── Certificados/
               ├── Escrituras/
               ├── Concuerdas/
               ├── Minutas/
               ├── Notas_INVICO/
               └── Indices/
   ```
2. **Escritura atómica**: se escribe a un archivo `.tmp` único y luego se reemplaza con `os.replace()`. Google Drive nunca sube un archivo a medio escribir.
3. **Sin caché en memoria desactualizada**: cada consulta lee el estado actual en disco. Apenas Drive baja un archivo nuevo desde otra PC, con hacer clic en **Actualizar** (o cambiar de pestaña) aparece al instante.
4. **Correlativos calculados dinámicamente**: el próximo número de Acta y Foja se calcula escaneando los archivos reales del Libro actual, evitando superposiciones entre PCs.
5. **Configuración de ruta por PC (`backend/local_settings.json`)**: este archivo no se sincroniza por Git ni por Drive; solo guarda dónde está montado Google Drive en *esa* computadora puntual.
6. **Detección de conflictos**: `estado_sincronizacion()` detecta si Google Drive generó copias `*(1).json` y muestra un aviso en pantalla.

---

## 3. Módulo de Fase 2 implementado (Escrituras, Protocolo e IN.VI.CO.)

Siguiendo exactamente la misma arquitectura en capas y sincronización atómica por Google Drive:
1. **Modelos y persistencia**: `ExpedienteEscritura`, `DatosInmuebleProtocolar`, `DatosInvico`, `DatosCertificadosProtocolo`, `DatosConcuerda`, `DatosPoder`, `DatosDonacionCesion` en `models/schemas.py`, métodos protocolares en `RepositorioNotarial` y `DriveJsonRepository` (`datos/escrituras/<anio>/`).
2. **Endpoints (`/api/escrituras/*`)**:
   - `GET /api/escrituras/sugerir-correlativo`, `GET /api/escrituras`, `POST /api/escrituras`, `PUT /api/escrituras/{id}` (con `tipos_a_regenerar` selectivo y HTTP `409` si el Word está abierto), `PATCH /api/escrituras/{id}/estado`, `DELETE /api/escrituras/{id}`.
   - `POST /api/escrituras/generar-indice`, `POST /api/escrituras/indice/ubicar` y `POST /api/escrituras/util/medidas-letras`.
3. **Plantillas calibradas de Fase 2 en `backend/templates/`**:
   - `escritura_protocolo.docx` (A4, `MirrorMargins`, 25 líneas/carilla)
   - `certificado_catastro.docx` y `certificado_rpi.docx`
   - `concuerda_testimonio.docx` (Oficio, tabla fija de 9 renglones con texto oculto)
   - `minuta_rpi.docx` (CV, Hipoteca 1er Grado, Cancelación, Donación)
   - `nota_invico_firma.docx`, `nota_invico_devolucion.docx`, `nota_invico_entrega_titulo.docx`, `nota_invico_cobro.docx`
   - `indice_protocolo.docx` (A4 apaisada, ordenado alfabéticamente por Otorgante)
4. **Interfaz**: nueva sección **Escrituras / INVICO** con tablero de seguimiento por estados, alertas en vivo de vencimiento RPI, asistente de medidas a letras y configuración global institucional en **Configuración**.
