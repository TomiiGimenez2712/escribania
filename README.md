# Sistema de Gestión Notarial — Escribanía López

Sistema local, moderno y fácil de usar para agilizar el trabajo diario de la escribanía (**Santa Lucía, Departamento de Lavalle, Corrientes — Registro Notarial N° 478**), evitando errores de tipeo, carga repetida de datos y problemas de sincronización entre computadoras.

## Qué resuelve (Fase 1 — Extraprotocolar y Contratos)

1. **Un solo formulario -> todos los Word listos para imprimir**:
   - **Formulario 08 y 04** (vendedor, comprador, ambos, vendedor y cónyuge, rubros en blanco por casillas + opción de **Constancia de Tenencia en Trámite**).
   - **Contratos de Comodato** (modelo Estándar de la escribanía y modelo *La Única*) -> genera en simultáneo el **Contrato**, la **Hoja de Certificación A4** y el **Libro de Requerimientos**.
   - **Contratos de Locación** (Vivienda según DNU 70/2023 y Comercial, con/sin garante, ajuste ICL/IPC o porcentaje fijo compuesto, cálculo exacto de vencimiento y retención DGR 1% automática) -> genera **Contrato + Certificación + Libro**.
   - **Contratos de Arrendamiento Rural (Ley 13.246 / 22.298)** (explotación Hortícola/Agrícola, Ganadera bovinos o Mixta; precio en pesos anual/mensual, kg de novillo/ha/mes o litros de gasoil/ha/año; retención DGR 1% automática) -> genera **Contrato + Certificación + Libro**.
   - Todos los contratos admiten **cláusulas adicionales opcionales** (uno o más párrafos, con soporte de negritas) y se generan con **márgenes simétricos (doble faz)**.
   - **Cartillas de Policía / Ingreso Universitario-Terciario** (incluye soporte para menores de edad con autorización parental y acreditación del vínculo -> genera **Autorización + Certificación + Libro**).
   - **Certificación de Fotocopias** en 20 segundos (hoja calibrada 22,5 × 17,5 cm).
   - **Múltiples Hojas de Certificación bajo un mismo N° de Acta (1 hoja de Libro + varias Hojas Verdes)**: permite destildar la generación de Libro (`Solo Hoja de Certificación`) o usar el botón **Otra Hoja de Certificación (mismo Acta)** desde el resultado o el Historial; cada `.docx` incorpora el número de Foja de Actuación y verificación de rutas ocupadas para nunca sobrescribir documentos anteriores.
   - **Índice del Libro de Certificaciones** actualizado automáticamente en `.docx`.
2. **Edición selectiva de documentos y acceso directo a carpetas**:
   - Desde **Historial e Índice** se puede abrir cada `.docx` en Word, **editar y regenerar únicamente el archivo elegido** (*Editar solo este* o elegir qué archivos regenerar) sin pisar ediciones manuales hechas en los demás Word del acta, o ir directamente al archivo en el Explorador de Windows (**Ir al archivo** / **Ir al Índice**).
   - Si un archivo está abierto en Word al intentar regenerarlo, avisa con un mensaje claro (sin corromper datos).
3. **Agenda automática de Clientes e Inmuebles (urbanos y campos rurales)**:
   - Cada persona e inmueble (urbano o campo rural con hectáreas, mensura/parcela, Adrema y linderos) cargado en un trámite se guarda y deduplica automáticamente en la agenda, con opción de marcar frecuentes con estrella para reutilizarlos en segundos.
4. **Solución al Libro de Requerimientos A4 (1 pasada o 2 pasadas)**:
   - Genera **Libro en 1 sola pasada** (cabecera + cuerpo + segunda página juntos en un único `.docx` calibrado a trasluz con márgenes simétricos y salto explícito a página 2) para dejar de pasar la hoja dos veces por la impresora.
   - También incluye **Modo 2 pasadas sin pintar de blanco a mano**: el archivo *Pasada 1 (Solo Cuerpo)* ya oculta automáticamente la cabecera y el pie, y *Pasada 2* imprime cabecera y segunda página.
5. **Sincronización segura con Google Drive en varias PCs** (oficina, casa y PC de ayuda):
   - No guarda una base SQLite única en Drive (que suele corromperse si dos PCs la abren).
   - Cada cliente, inmueble y acta se guarda como un archivo `.json` pequeño con escritura atómica dentro de la carpeta sincronizada de Google Drive (`SISTEMA_ESCRIBANIA_DATOS/`).
   - Detecta automáticamente si Google Drive alguna vez creó una copia de conflicto `(1)`.
6. **Cero errores repetitivos**:
   - Corrigió errores heredados de plantillas viejas (como `"Sana Lucía"` -> `"Santa Lucía"`, `"uno por ciento (2%)"`, géneros cruzados y fechas de vencimiento mal calculadas).
   - Autocalcula **CUIL** desde DNI + sexo, pasa números/fechas/montos a letras, concuerda automáticamente el género (`nacido/a`, `EL/LA COMODATARIO/A`, `comprendido/a`), redacta `de nacionalidad argentina/boliviana/...` sin duplicar localidad/provincia cuando ya figura en el domicilio, y permite leer el **código de barras PDF417 del DNI argentino**.

## Qué resuelve (Fase 2 — Protocolo, Escrituras y Expedientes IN.VI.CO.)

1. **Un solo expediente -> todo el paquete sincronizado de Word (6 a 10 archivos)**:
   - **IN.VI.CO. Compraventa Simple**: Pedido a Catastro + Pedido al RPI + Escritura Matriz (25 líneas/carilla con márgenes simétricos) + Concuerda + Minuta Dominio CV + Nota Firma (duplicada) + Nota Entrega Título (duplicada) + Notas Cobro Honorarios (Adjudicatario + Escribana con CBU) + Nota Devolución opcional.
   - **IN.VI.CO. Compraventa con Hipoteca**: paquete doble automático con **2 Concuerdas** (Compraventa + Hipoteca) y **2 Minutas RPI** (Dominio CV + Hipoteca en 1er Grado) + inhibiciones de compradores en el pedido al RPI.
   - **IN.VI.CO. Cancelación de Hipoteca**: Escritura Matriz + Concuerda + Minuta Cancelación + Notas a IN.VI.CO. con concordancia de género automática.
   - **Escrituras particulares**: **Donación Simple / con Reserva de Usufructo** (incluye Asentimiento Conyugal Art. 470 CCCN, Catastro, RPI y Minuta), **Cesión de Derechos Posesorios / Hereditarios** (gratuita u onerosa, Art. 1901 CCCN) y **Poderes Generales / Especiales** para asuntos judiciales y administrativos.
2. **Tablero de seguimiento y alertas automáticas**:
   - Estados visuales por expediente (*Falta Adrema/Resolución* -> *Certificados Pedidos* -> *Lista para Firma* -> *Firmada / En RPI* -> *Inscripta / Terminada* -> *Devuelta a IN.VI.CO.*) con cambio rápido en 1 clic.
   - **Checklist anti-olvidos** (Antecedente de Dominio, Adrema, Matrícula RPI) y **alertas en vivo de vencimiento de Certificados RPI**.
3. **Asistente de Medidas y Superficie en Letras + Índice de Protocolo alfabético**:
   - Convierte frente, fondo, contrafrente y m² a redacción notarial exacta en 1 clic.
   - Genera automáticamente el **Índice de Protocolo** en hoja A4 apaisada, ordenado alfabéticamente por Otorgante.
4. **Configuración Global institucional**:
   - Un único panel en **Configuración** para actualizar Interventor de IN.VI.CO., Decreto, CUIT, Directora de Catastro, Gestores autorizados y CUIT/CBU de la escribana para todas las plantillas.

---

## Instalación rápida (en cada PC)

Requisitos: **Python 3.11+**, **Node.js 20+** (solo para compilar el frontend una vez) y **Microsoft Word** para imprimir.

```powershell
# 1. Crear entorno virtual e instalar dependencias del backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# 2. Compilar la interfaz web (solo la primera vez o cuando se actualiza el frontend)
cd frontend
npm install
npm run build
cd ..

# 3. Iniciar como programa de escritorio (sin navegador ni ventana negra)
.\INICIAR_SISTEMA.bat

# (Opcional) Crear el acceso directo con ícono propio "Escribanía López" en el Escritorio de Windows:
.\CREAR_ACCESO_DIRECTO.bat
```

Al ejecutar `INICIAR_SISTEMA.bat`, `ESCRIBANIA_LOPEZ.vbs` o el acceso directo del Escritorio, el sistema se abre en su **propia ventana de escritorio nativa** (usando WebView2 mediante `pywebview`) y se cierra automáticamente al tocar la **X**. Incluye además botón de **Modo Oscuro / Claro** en la barra lateral.

### Configurar Google Drive en otra PC (casa o PC de ayuda)
1. Abrir el sistema -> ir a **Configuración**.
2. En **Carpeta local sincronizada con Google Drive**, escribir la ruta de la carpeta compartida en esa PC (por ejemplo `G:\Mi unidad\Escribania\SISTEMA_ESCRIBANIA_DATOS`).
3. Guardar. Esa ruta queda guardada solo en `backend/local_settings.json` (específico de cada PC) y todos los datos/documentos se sincronizan automáticamente por Drive.

---

## Tests automatizados

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## Documentación adicional

- [Guía de uso para la Escribana](docs/GUIA_USUARIO.md) (lenguaje simple, ideal para imprimir).
- [Arquitectura y escalabilidad](docs/ARQUITECTURA.md) (diseño técnico, sincronización Drive y plan Fase 2 para Escrituras e IN.VI.CO.).
- [Plantillas e impresión calibrada](docs/PLANTILLAS_E_IMPRESION.md) (cómo ajustar milímetros si cambia la impresora).
