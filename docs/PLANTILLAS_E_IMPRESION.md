# Plantillas `.docx` y Calibración de Impresión

Todas las plantillas viven en `backend/templates/` y se generan de forma reproducible con:

```powershell
.\.venv\Scripts\python.exe backend\templates\build_templates.py
```

## Inventario de plantillas y medidas calibradas

| Plantilla | Tamaño papel | Márgenes (T / B / L / R) | Interlineado | Uso |
|---|---|---|---|---|
| `certificacion_firma.docx` | A4 (21 × 29,7 cm) | 3,7 / 0,75 / 4,4 / 1,8 cm | 25,1 pt (cuerpo 28,6 pt) | Hoja de Certificación de Firma |
| `certificacion_solo_cuerpo.docx` | A4 (21 × 29,7 cm) | 3,7 / 0,75 / 4,4 / 1,8 cm | 25,1 pt (cuerpo 28,6 pt) | Modo 2 pasadas: solo cuerpo visible (cabecera/pie ocultos) |
| `libro_completo.docx` | Oficio sobre A4 (21,59 × 35,56 cm) | 3,25 / 2,8 / 5,2 / 1,8 cm | 28,6 pt exacto | **Modo 1 pasada**: cabecera + cuerpo + 2da hoja del Libro |
| `libro_cabecera_pie.docx` | Oficio sobre A4 (21,59 × 35,56 cm) | 3,25 / 2,8 / 5,2 / 1,8 cm | 28,6 pt exacto | Modo 2 pasadas: cabecera y 2da hoja del Libro |
| `fotocopia.docx` | 22,5 × 17,5 cm | 2,3 / 2,0 / 5,3 / 2,1 cm | 29,0 pt exacto | Hoja especial de certificación de fotocopias |
| `constancia_tramite.docx` | A4 (21 × 29,7 cm) | 1,5 / 1,5 / 3,5 / 2,0 cm | 1,35 | Constancia de Tenencia (Res. 61 Circ. 30 DNRPA) |
| `comodato_estandar.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm | 1,35 | Comodato vivienda o comercial |
| `comodato_la_unica.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm | 1,25 | Comodato con plazo (modelo Inmobiliaria La Única) |
| `locacion_vivienda.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm | 1,30 | Locación Vivienda DNU 70/2023 (con/sin garante) |
| `locacion_comercial.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm | 1,30 | Locación Comercial DNU 70/2023 |
| `autorizacion_menor.docx` | A4 (21 × 29,7 cm) | 2,5 / 2,5 / 3,0 / 1,8 cm | 1,45 | Autorización parental Art. 645 CCCN |
| `indice_libro.docx` | A4 (21 × 29,7 cm) | 2,0 / 2,0 / 2,0 / 1,5 cm | Simple | Índice automático del Libro de Certificaciones |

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
