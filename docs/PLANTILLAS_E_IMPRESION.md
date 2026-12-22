# Plantillas `.docx` y Calibración de Impresión

Todas las plantillas viven en `backend/templates/` y se generan de forma reproducible con:

```powershell
.\.venv\Scripts\python.exe backend\templates\build_templates.py
```

## Inventario de plantillas y medidas calibradas

| Plantilla | Tamaño papel | Márgenes (T / B / L / R) | Interlineado | Uso |
|---|---|---|---|---|
| `certificacion_firma.docx` | A4 (21 × 29,7 cm) | 3,45 / 0,75 / 4,4 / 2,1 cm | 25,1 pt (cuerpo 28,6 pt) | Hoja de Certificación de Firma (Hoja Verde) |
| `certificacion_solo_cuerpo.docx` | A4 (21 × 29,7 cm) | 3,45 / 0,75 / 4,4 / 2,1 cm | 25,1 pt (cuerpo 28,6 pt) | Modo 2 pasadas: solo cuerpo visible (cabecera/pie ocultos) |
| `libro_completo.docx` | Oficio sobre A4 (21,59 × 35,56 cm) | 3,28 / 2,8 / 4,9 / 2,25 cm | 28,9 pt exacto (1,02 cm/renglón) | **Modo 1 pasada**: cabecera + cuerpo + 2da hoja del Libro |
| `libro_cabecera_pie.docx` | Oficio sobre A4 (21,59 × 35,56 cm) | 3,28 / 2,8 / 4,9 / 2,25 cm | 28,9 pt exacto (1,02 cm/renglón) | Modo 2 pasadas: cabecera y 2da hoja del Libro |
| `fotocopia.docx` | 22,5 × 17,5 cm | 2,3 / 2,0 / 5,3 / 2,1 cm | 29,0 pt exacto | Hoja especial de certificación de fotocopias |
| `constancia_tramite.docx` | A4 (21 × 29,7 cm) | 1,5 / 1,5 / 3,5 / 2,0 cm | 1,35 | Constancia de Tenencia (Res. 61 Circ. 30 DNRPA) |
| `comodato_estandar.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm (simétricos) | 1,35 | Comodato vivienda o comercial (con cláusulas extra) |
| `comodato_la_unica.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm (simétricos) | 1,25 | Comodato con plazo (modelo Inmobiliaria La Única + cláusulas extra) |
| `locacion_vivienda.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm (simétricos) | 1,30 | Locación Vivienda DNU 70/2023 (con/sin garante + cláusulas extra) |
| `locacion_comercial.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm (simétricos) | 1,30 | Locación Comercial DNU 70/2023 (con cláusulas extra) |
| `arrendamiento_rural.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm (simétricos) | 1,35 | Arrendamiento Rural Ley 13.246 (hortícola, ganadero o mixto + cláusulas extra) |
| `autorizacion_menor.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm (simétricos) | 1,45 | Autorización parental Art. 645 CCCN |
| `indice_libro.docx` | A4 (21 × 29,7 cm) | 2,0 / 2,0 / 2,0 / 1,5 cm | Simple | Índice automático del Libro de Certificaciones |
| `escritura_protocolo.docx` | A4 (21 × 29,7 cm) | 3,50 / 0,60 / 4,40 / 2,00 cm (simétricos) | 2,4 (25 líneas/carilla) | Escritura Matriz de Protocolo (IN.VI.CO. y particulares) |
| `certificado_catastro.docx` | Carta (21,59 × 27,94 cm) | 3,5 / 2,5 / 3,3 / 2,3 cm | 1,35 | Pedido de Certificado Valuatorio a Catastro |
| `certificado_rpi.docx` | Oficio (21,59 × 35,57 cm) | 3,0 / 2,0 / 3,0 / 1,8 cm | 1,35 | Pedido de Certificado de Dominio e Inhibiciones al RPI |
| `concuerda_testimonio.docx` | Oficio (21,59 × 33,02 cm) | 3,75 / 1,90 / 1,90 / 1,90 cm | Tabla fija 9 renglones (0,95 cm) | Foja preimpresa de Concuerda / Testimonio |
| `minuta_rpi.docx` | A4 (21 × 29,7 cm) | 3,5 / 2,0 / 2,6 / 1,2 cm | 1,15 | Minutas para RPI (CV, Hipoteca 1er Grado, Cancelación, Donación) |
| `nota_invico_firma.docx` | A4 (21 × 29,7 cm) | 1,3 / 1,0 / 1,7 / 1,3 cm | 1,20 | Nota duplicada a IN.VI.CO. para firma del Interventor |
| `nota_invico_devolucion.docx` | A4 (21 × 29,7 cm) | 1,7 / 1,0 / 2,4 / 1,3 cm | 1,20 | Nota duplicada de devolución de expediente a IN.VI.CO. |
| `nota_invico_entrega_titulo.docx` | A4 (21 × 29,7 cm) | 2,0 / 1,0 / 3,0 / 1,5 cm | 1,25 | Nota duplicada de entrega de testimonio inscripto a IN.VI.CO. |
| `nota_invico_cobro.docx` | Oficio (21,59 × 35,57 cm) | 2,0 / 1,0 / 3,8 / 1,8 cm | 1,35 | Notas de cobro IN.VI.CO. (Pág. 1 Adjudicatario + Pág. 2 Escribana con CBU) |
| `indice_protocolo.docx` | A4 Apaisada (29,7 × 21 cm) | 4,0 / 1,5 / 1,5 / 1,5 cm | Simple | Índice automático de Protocolo ordenado alfabéticamente |

> [!NOTE]
> - **Márgenes simétricos (`MirrorMargins`)**: activados en Certificación (Hoja Verde), Libro de Requerimientos y todos los contratos/autorizaciones para que el margen interior/exterior se espeje automáticamente al imprimir a doble faz.
> - **Salto explícito a página 2 y ajuste por ancho real**: Certificación y Libro usan salto explícito de página en tabla (`w:pageBreakBefore`) y división de texto por ancho real renderizado en cm (`dividir_texto_por_ancho_cm` con `PIL.ImageFont`) en `cargas_libro_l1`, `obs_linea1` y `obs_libro_linea1` para no pisar texto preimpreso ni desbordar el margen derecho. En el Libro, las retenciones D.G.R. usan una redacción acotada (`cargas_texto_libro`) mientras la Hoja Verde conserva el texto completo.

## Cómo hacer la prueba de calibración en la impresora real

1. Generar un acta de prueba (por ejemplo un Formulario 08).
2. Imprimir `*_Certificacion.docx` y `*_Libro_1Pasada.docx` en **hojas A4 blancas comunes** (sin gastar fojas numeradas).
3. Superponer la hoja impresa sobre una foja real a trasluz.
4. Si hace falta mover todo 2 o 3 milímetros hacia arriba/abajo o izquierda/derecha:
   - Editar los márgenes en `backend/templates/build_templates.py` (`t_cm`, `l_cm`) o la altura de alguna fila (`height_cm`).
   - Volver a correr `python backend/templates/build_templates.py`.
   - ¡Listo! Todas las actas futuras saldrán con el ajuste aplicado.

## Texto oculto en Word (guía visual)
Los rótulos de las fojas preimpresas (como `//RRESPONDE: al Acta Nº`, `Folio Nº`, `Comparece/n`) están marcados como **Texto Oculto** (`<w:vanish/>`) en verde para que puedan verse en pantalla al revisar el archivo en Word (activando el botón `¶` Mostrar todo) sin imprimirse sobre el papel preimpreso.
