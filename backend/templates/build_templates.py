"""Generador reproducible de todas las plantillas .docx calibradas del sistema.

Ejecutar desde la raíz del proyecto:
    python backend/templates/build_templates.py

Genera las 12 plantillas .docx limpias, sin errores de tipeo heredados (ej. corrige
'Sana Lucía' -> 'Santa Lucía') y con las medidas exactas de las fojas preimpresas
del Colegio de Escribanos de Corrientes.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

from docx import Document
from docx.enum.table import WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

TEMPLATES_DIR = Path(__file__).resolve().parent

COLOR_OCULTO_CERT = RGBColor(0x00, 0x80, 0x00)   # Verde oscuro (referencia en pantalla, no imprime)
COLOR_OCULTO_LIBRO = RGBColor(0x00, 0x80, 0x80)  # Verde azulado (referencia en pantalla, no imprime)
COLOR_NEGRO = RGBColor(0x00, 0x00, 0x00)


def _sin_bordes_tabla(tabla) -> None:
    """Elimina todos los bordes visibles de una tabla (para formularios preimpresos)."""
    tblPr = tabla._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        "</w:tblBorders>"
    )
    tblPr.append(borders)


def _cell_margins_zero(cell) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        '<w:top w:w="0" w:type="dxa"/>'
        '<w:left w:w="30" w:type="dxa"/>'
        '<w:bottom w:w="0" w:type="dxa"/>'
        '<w:right w:w="30" w:type="dxa"/>'
        "</w:tcMar>"
    )
    tcPr.append(tcMar)


def _set_cell_width(cell, width_cm: float) -> None:
    cell.width = Cm(width_cm)
    tcPr = cell._tc.get_or_add_tcPr()
    tcW = tcPr.find(qn("w:tcW"))
    if tcW is None:
        tcW = OxmlElement("w:tcW")
        tcPr.append(tcW)
    tcW.set(qn("w:w"), str(int(round(width_cm * 566.929))))
    tcW.set(qn("w:type"), "dxa")


def _escribir_celda(
    cell,
    texto: str,
    *,
    width_cm: float,
    font_name: str = "Times New Roman",
    font_size: float = 11.0,
    hidden: bool = False,
    color: Optional[RGBColor] = None,
    line_spacing_pt: Optional[float] = 25.1,
    exact_spacing: bool = True,
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT,
    bold: bool = False,
) -> None:
    _set_cell_width(cell, width_cm)
    _cell_margins_zero(cell)
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    if line_spacing_pt is not None:
        p.paragraph_format.line_spacing_rule = (
            WD_LINE_SPACING.EXACTLY if exact_spacing else WD_LINE_SPACING.AT_LEAST
        )
        p.paragraph_format.line_spacing = Pt(line_spacing_pt)
    run = p.add_run(texto)
    run.font.name = font_name
    run.font.size = Pt(font_size)
    run.bold = bold
    if hidden:
        run.font.hidden = True
        run.font.color.rgb = color or COLOR_OCULTO_CERT
    else:
        run.font.color.rgb = color or COLOR_NEGRO


def _crear_fila_custom(
    doc: Document,
    tabla_prev,
    specs: List[Tuple[str, float, float, bool, Optional[RGBColor], Optional[float], bool, WD_ALIGN_PARAGRAPH]],
    height_cm: Optional[float] = None,
    height_rule: WD_ROW_HEIGHT_RULE = WD_ROW_HEIGHT_RULE.AT_LEAST,
):
    """Agrega una tabla de 1 fila con anchos exactos para evitar limitaciones de grid de Word.

    Al usar filas independientes con tablas sin borde pegadas (o tabla con grid exacto),
    cada fila conserva su ancho exacto al milímetro tal como el .doc original.
    """
    t = doc.add_table(rows=1, cols=len(specs))
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = False
    _sin_bordes_tabla(t)
    row = t.rows[0]
    if height_cm is not None:
        row.height = Cm(height_cm)
        row.height_rule = height_rule

    for idx, (txt, w_cm, f_sz, hid, col, ls_pt, exact_ls, align) in enumerate(specs):
        _escribir_celda(
            row.cells[idx],
            txt,
            width_cm=w_cm,
            font_size=f_sz,
            hidden=hid,
            color=col,
            line_spacing_pt=ls_pt,
            exact_spacing=exact_ls,
            align=align,
        )
    return t


def _configurar_pagina(
    doc: Document,
    w_cm: float,
    h_cm: float,
    t_cm: float,
    b_cm: float,
    l_cm: float,
    r_cm: float,
) -> None:
    sec = doc.sections[0]
    sec.page_width = Cm(w_cm)
    sec.page_height = Cm(h_cm)
    sec.top_margin = Cm(t_cm)
    sec.bottom_margin = Cm(b_cm)
    sec.left_margin = Cm(l_cm)
    sec.right_margin = Cm(r_cm)
    sec.header_distance = Cm(1.27)
    sec.footer_distance = Cm(1.27)


def _eliminar_parrafos_intermedios_entre_tablas(doc: Document) -> None:
    """Asegura que no queden párrafos vacíos agregando espacio extra entre filas de formulario."""
    body = doc._body._body
    children = list(body)
    for i, el in enumerate(children):
        if el.tag.endswith("}p") and (el.text or "") == "":
            # Solo borrar párrafos vacíos que estén entre tablas consecutivas
            prev_is_tbl = i > 0 and children[i - 1].tag.endswith("}tbl")
            next_is_tbl = i + 1 < len(children) and children[i + 1].tag.endswith("}tbl")
            if prev_is_tbl and next_is_tbl:
                body.remove(el)


# =============================================================================
# 1 y 2. CERTIFICACIÓN DE FIRMA (Completa y Solo Cuerpo para 2 pasadas)
# =============================================================================

def construir_certificacion(solo_cuerpo: bool = False) -> Path:
    """Construye la plantilla A4 calibrada de Certificación de Firma.

    Si `solo_cuerpo=True`, oculta automáticamente cabecera y pie para el modo 2 pasadas
    (evita tener que pintar de blanco manualmente en Word).
    """
    doc = Document()
    _configurar_pagina(doc, w_cm=21.0, h_cm=29.7, t_cm=3.7, b_cm=0.75, l_cm=4.4, r_cm=1.8)

    # Quitar el primer párrafo vacío si está al inicio
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    hid_cab = True if solo_cuerpo else False
    col_cab = COLOR_OCULTO_CERT if solo_cuerpo else COLOR_NEGRO

    # Fila 1: Acta y Folio
    _crear_fila_custom(doc, None, [
        ("//RRESPONDE: al Acta Nº", 5.08, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ acta_numero }}", 3.97, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("Folio Nº", 1.49, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ folio_letras }}", 4.46, 10.5, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.88, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 2: Libro y Ciudad línea 1
    _crear_fila_custom(doc, None, [
        ("del Libro", 2.10, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ libro }}", 2.48, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("Autorizada en", 2.48, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ ciudad_linea1 }}", 7.94, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.92, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 3: Ciudad línea 2 y Fecha
    _crear_fila_custom(doc, None, [
        ("{{ ciudad_linea2 }}", 7.07, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        (", el", 0.75, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ fecha_larga }}", 7.18, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.88, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 4: Escribana
    _crear_fila_custom(doc, None, [
        ("por ante mí", 2.60, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ escribana_nombre }}", 7.94, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("Escribano/a autorizante", 4.46, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.92, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 5: Carácter y Sede línea 1
    _crear_fila_custom(doc, None, [
        ("{{ escribana_caracter }}", 8.06, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("con sede notarial en", 3.72, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ sede_linea1 }}", 3.22, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.92, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 6: Sede línea 2 (ya corregido: 'Santa Lucía.-')
    _crear_fila_custom(doc, None, [
        ("{{ sede_linea2 }}", 6.57, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("de la Provincia de Corrientes, en la que requirieron", 8.43, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.88, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 7: Rótulo comparecientes
    _crear_fila_custom(doc, None, [
        ("La certificación la/s siguiente/s persona/s de mi conocimiento personal, doy fe.-", 15.00, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.83, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 8: CUERPO DE COMPARECIENTES (SIEMPRE VISIBLE)
    _crear_fila_custom(doc, None, [
        ("{{ texto_comparecientes }}", 15.00, 10.5, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
    ], height_cm=14.30, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    # Fila 9: Objeto línea 1 (SIEMPRE VISIBLE el dato)
    _crear_fila_custom(doc, None, [
        ("Habiendo puesto en mi presencia la/s firma/s en", 8.06, 10.0, True, COLOR_OCULTO_CERT, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ objeto_linea1 }}", 6.94, 11.0, False, COLOR_NEGRO, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.85, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    # Fila 10-11: Objeto línea 2 (SIEMPRE VISIBLE)
    _crear_fila_custom(doc, None, [
        ("{{ objeto_linea2 }}", 15.00, 11.0, False, COLOR_NEGRO, 25.1, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
    ], height_cm=4.20, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    # --- SEGUNDA CARA / PIE (Oculto si solo_cuerpo=True) ---
    _crear_fila_custom(doc, None, [
        ("Cargas fiscales", 3.35, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ cargas_linea1 }}", 11.65, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.88, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    _crear_fila_custom(doc, None, [
        ("{{ cargas_linea2 }}", 15.00, 11.0, hid_cab, col_cab, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=5.90, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    _crear_fila_custom(doc, None, [
        ("El documento", 2.60, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ contiene_blancos_si_no }}", 2.23, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("Contiene", 1.98, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ contiene_blancos_alcance }}", 5.21, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("datos en blanco", 2.98, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.88, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    _crear_fila_custom(doc, None, [
        ("Observaciones: (para el caso hacer constar lo exigido por el Art. 46 Inc. 9 puntos a)", 15.00, 10.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.95, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    _crear_fila_custom(doc, None, [
        ("c) y f) de la Resolución Nº 82/2009)", 6.07, 10.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ obs_linea1 }}", 8.93, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.88, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    _crear_fila_custom(doc, None, [
        ("{{ obs_linea2 }}", 15.00, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
    ], height_cm=2.20, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    _eliminar_parrafos_intermedios_entre_tablas(doc)

    # Fecha al pie
    p_pie = doc.add_paragraph()
    p_pie.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_pie.paragraph_format.space_before = Pt(36)
    p_pie.paragraph_format.space_after = Pt(0)
    r_pie = p_pie.add_run("{{ lugar_y_fecha_pie }}")
    r_pie.font.name = "Times New Roman"
    r_pie.font.size = Pt(11)
    if hid_cab:
        r_pie.font.hidden = True
        r_pie.font.color.rgb = COLOR_OCULTO_CERT

    nombre = "certificacion_solo_cuerpo.docx" if solo_cuerpo else "certificacion_firma.docx"
    out = TEMPLATES_DIR / nombre
    doc.save(out)
    return out


# =============================================================================
# 3 y 4. LIBRO DE REQUERIMIENTOS (1 pasada completa y 2 pasadas cabecera+pie)
# =============================================================================

def construir_libro(incluir_cuerpo: bool = True) -> Path:
    """Construye la plantilla calibrada del Libro de Requerimientos.

    Mantiene el tamaño y márgenes de la plantilla original con la que imprime sobre
    hoja A4 (`21.59 x 35.56 cm`, T:3.25 B:2.8 L:5.2 R:1.8, interlineado exacto 28.6pt).
    - `incluir_cuerpo=True` -> MODO 1 PASADA (todo en una sola impresión).
    - `incluir_cuerpo=False` -> MODO 2 PASADAS (cabecera y 2da hoja únicamente).
    """
    doc = Document()
    _configurar_pagina(doc, w_cm=21.59, h_cm=35.56, t_cm=3.25, b_cm=2.8, l_cm=5.2, r_cm=1.8)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    # Fila 1: Acta, Libro, Ciudad
    _crear_fila_custom(doc, None, [
        ("ACTA Nº", 2.50, 11.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ acta_numero }}", 2.50, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("del Libro", 1.75, 11.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ libro }}", 2.75, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("En la ciudad de", 3.00, 11.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ ciudad_corta }}", 2.38, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 2: Departamento y Provincia
    _crear_fila_custom(doc, None, [
        ("{{ departamento_texto }}", 5.75, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("Provincia de Corrientes, República Argentina, a los", 9.13, 11.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 3: Fecha en letras
    _crear_fila_custom(doc, None, [
        ("{{ dia_letras }}", 5.50, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("días del mes de", 3.25, 11.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ mes_letras }}", 3.75, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("de", 0.75, 11.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ anio }}", 1.63, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.CENTER),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 4: Ante mí escribana línea 1
    _crear_fila_custom(doc, None, [
        ("Ante mí notario/a autorizante", 6.00, 11.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ escribana_libro_l1 }}", 8.88, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 5: Registro y rótulo sede
    _crear_fila_custom(doc, None, [
        ("{{ escribana_libro_l2 }}", 10.50, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("Con sede notarial en calle", 4.38, 11.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 6: Sede libro
    _crear_fila_custom(doc, None, [
        ("{{ sede_libro }}", 14.88, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 7: Comparece/n
    _crear_fila_custom(doc, None, [
        ("Comparece/n: la/s persona/s, que se identifica/n en la forma que expresa/n a continuación", 14.88, 10.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 8: CUERPO COMPARECIENTES (Lleno en 1 pasada, vacío en 2 pasadas)
    cuerpo_comp = "{{ texto_comparecientes }}" if incluir_cuerpo else ""
    _crear_fila_custom(doc, None, [
        (cuerpo_comp, 14.88, 10.5, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
    ], height_cm=14.08, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    # Fila 9-10: Solicitan certifique sus firmas que coloca/n en
    obj_l1 = "{{ objeto_linea1 }}" if incluir_cuerpo else ""
    obj_l2 = "{{ objeto_linea2 }}" if incluir_cuerpo else ""
    _crear_fila_custom(doc, None, [
        ("Solicitan certifique sus firmas que coloca/n en", 8.00, 10.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        (obj_l1, 6.88, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    _crear_fila_custom(doc, None, [
        (obj_l2, 14.88, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
    ], height_cm=4.63, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    # --- SEGUNDA PÁGINA DEL LIBRO ---
    # Fila 13: Ejemplares y datos en blanco
    _crear_fila_custom(doc, None, [
        ("", 4.62, 9.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ ejemplares }}", 1.00, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("ejemplares", 1.75, 8.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ contiene_blancos_si_no }}", 1.00, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("Contiene", 1.50, 8.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ contiene_blancos_alcance }}", 2.75, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("Datos en blanco.", 2.26, 8.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 14: Idioma
    _crear_fila_custom(doc, None, [
        ("Estando redactado en idioma", 5.12, 9.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("nacional,                       no", 5.50, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("Se exige la traducción previa.", 4.26, 8.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 15: Espacio
    _crear_fila_custom(doc, None, [
        ("", 14.88, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 16-17: Importes fiscales
    _crear_fila_custom(doc, None, [
        ("Los importes fiscales que gravan al/los documento/s relacionado/s", 10.38, 9.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ cargas_libro_l1 }}", 4.50, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.01, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    _crear_fila_custom(doc, None, [
        ("{{ cargas_libro_l2 }}", 14.88, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=2.12, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    # Fila 18-19: Espacio para firmas de los comparecientes
    _crear_fila_custom(doc, None, [
        ("Previa lectura y ratificación firma/n por ante mí que doy fe", 14.88, 9.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.95, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    _crear_fila_custom(doc, None, [
        ("", 14.88, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=5.20, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 20: Folio de Actuación
    _crear_fila_custom(doc, None, [
        ("Firma/s certificada/s en folio/s de Actuación Nº", 7.88, 8.5, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("{{ folio_actuacion }}", 7.00, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=1.05, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    # Fila 21-22: Observaciones
    _crear_fila_custom(doc, None, [
        ("Observaciones:", 3.12, 10.0, True, COLOR_OCULTO_LIBRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ("", 11.76, 11.0, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
    ], height_cm=0.95, height_rule=WD_ROW_HEIGHT_RULE.EXACTLY)

    _crear_fila_custom(doc, None, [
        ("{{ observaciones_libro }}", 14.88, 10.5, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
    ], height_cm=6.00, height_rule=WD_ROW_HEIGHT_RULE.AT_LEAST)

    _eliminar_parrafos_intermedios_entre_tablas(doc)

    nombre = "libro_completo.docx" if incluir_cuerpo else "libro_cabecera_pie.docx"
    out = TEMPLATES_DIR / nombre
    doc.save(out)
    return out


# =============================================================================
# 5. CERTIFICACIÓN DE FOTOCOPIAS (Hoja especial 22.5 x 17.5 cm)
# =============================================================================

def construir_fotocopia() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=22.5, h_cm=17.5, t_cm=2.3, b_cm=2.0, l_cm=5.3, r_cm=2.1)

    def add_line(texto: str):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        p.paragraph_format.line_spacing = Pt(29)
        r = p.add_run(texto)
        r.font.name = "Arial"
        r.font.size = Pt(11)
        return p

    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    add_line("{{ cantidad_letras }}")
    add_line("")
    add_line("{{ caracter_fotocopia }}                       {{ registro_numero }}                                                 {{ departamento_fotocopia }}")
    add_line("  {{ ciudad_fecha_fotocopia }}")
    add_line("    {{ prefijo_fotocopia }} {{ descripcion }} Conste.")

    out = TEMPLATES_DIR / "fotocopia.docx"
    doc.save(out)
    return out


# =============================================================================
# 6. CONSTANCIA DE TENENCIA DE DOCUMENTACIÓN (Certificación en trámite)
# =============================================================================

def construir_constancia_tramite() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.0, h_cm=29.7, t_cm=1.5, b_cm=1.5, l_cm=3.5, r_cm=2.0)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    def add_p(txt: str, size: float = 11.0, bold: bool = False, align=WD_ALIGN_PARAGRAPH.LEFT, sa: float = 4.0, ls: float = 1.15):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(sa)
        p.paragraph_format.line_spacing = ls
        r = p.add_run(txt)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = bold
        return p

    add_p("ESCRIBANÍA LÓPEZ", size=14, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, sa=2)
    add_p("{{ escribana_nombre }} — ESCRIBANA PÚBLICA", size=11, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, sa=2)
    add_p("{{ sede_completa }} | Cel: {{ telefono }} | E-mail: {{ email }}", size=9.5, align=WD_ALIGN_PARAGRAPH.CENTER, sa=14)

    add_p("{{ ciudad }}, {{ provincia }}, {{ fecha_larga }}.", align=WD_ALIGN_PARAGRAPH.RIGHT, sa=12)
    add_p("CONSTANCIA DE TENENCIA DE DOCUMENTACIÓN", size=12, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, sa=4)
    add_p(
        "La presente tiene una validez de 30 días a partir de la fecha por Resolución N° 61 — Circular N° 30 del Registro Nacional de la Propiedad del Automotor.",
        size=9.5,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        sa=14,
    )

    add_p(
        "Por la presente JUSTIFICO que la documentación ORIGINAL correspondiente al {{ tipo_rodado_mayus }} Dominio: {{ dominio }}, Marca: {{ marca }}{% if tipo_vehiculo %}, Tipo: {{ tipo_vehiculo }}{% endif %}{% if modelo_vehiculo %}, Modelo: {{ modelo_vehiculo }}{% endif %}, ha quedado en esta ESCRIBANÍA - GESTORÍA a fin de gestionar la TRANSFERENCIA ante el {{ registro_seccional }}.",
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        sa=10,
        ls=1.35,
    )
    add_p(
        "A favor de: {{ texto_comprador }}.",
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        sa=10,
        ls=1.35,
    )
    add_p(
        "Fundamentando la tenencia de la documentación de conformidad con lo que establece el Digesto de Normas Técnico-Registrales de la Propiedad del Automotor en cuanto a las inscripciones que deben ser presentadas en el Registro correspondiente al domicilio del comprador.",
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        sa=10,
        ls=1.35,
    )
    add_p(
        "Se extiende la presente a pedido del interesado y para su presentación ante las autoridades competentes, policiales o de tránsito que así lo exijan. CONSTE.-",
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        sa=36,
        ls=1.35,
    )
    add_p("________________________________________", align=WD_ALIGN_PARAGRAPH.RIGHT, sa=2)
    add_p("Firma y Sello de la Escribana", size=10, align=WD_ALIGN_PARAGRAPH.RIGHT)

    out = TEMPLATES_DIR / "constancia_tramite.docx"
    doc.save(out)
    return out


# =============================================================================
# 7, 8, 9, 10. CONTRATOS (Comodato Estándar, Comodato La Única, Locación Vivienda y Comercial)
# =============================================================================

def _doc_contrato_base(font_name: str = "Times New Roman", font_size: float = 11.5, ls: float = 1.35) -> Document:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.0, h_cm=29.7, t_cm=2.5, b_cm=2.5, l_cm=3.0, r_cm=1.8)
    style = doc.styles["Normal"]
    style.font.name = font_name
    style.font.size = Pt(font_size)
    style.paragraph_format.line_spacing = ls
    style.paragraph_format.space_after = Pt(6)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)
    return doc


def _add_titulo_contrato(doc: Document, titulo: str, font_name: str = "Times New Roman", size: float = 13.0):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(12)
    r = p.add_run(titulo)
    r.font.name = font_name
    r.font.size = Pt(size)
    r.bold = True


def _add_parrafo_justificado(doc: Document, texto: str, font_name: str = "Times New Roman", size: float = 11.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(texto)
    r.font.name = font_name
    r.font.size = Pt(size)


def construir_comodato_estandar() -> Path:
    doc = _doc_contrato_base("Times New Roman", 11.5, 1.35)
    _add_titulo_contrato(doc, "CONTRATO DE COMODATO DE INMUEBLE")

    parrafos = [
        "En la ciudad de {{ ciudad }}, Departamento de {{ departamento }}, Provincia de {{ provincia }}, República Argentina, {{ fecha_en_letras }}, entre {{ comodante_texto }}, en lo sucesivo {{ comodante_llamado }} \"{{ comodante_rol }}\", por una parte, y por la otra {{ comodatario_texto }}, en adelante {{ comodatario_llamado }} \"{{ comodatario_rol }}\", convienen en celebrar el presente CONTRATO DE COMODATO sujeto a las siguientes cláusulas y condiciones:",
        "PRIMERA — OBJETO: {{ comodante_art }} {{ comodante_rol }} entrega en calidad de préstamo de uso gratuito {{ comodatario_al }} {{ comodatario_rol }} un inmueble ubicado en {{ direccion_inmueble }}, de la ciudad de {{ localidad_inmueble }}{% if adrema %}, inscripto en la Dirección General de Catastro bajo Adrema {{ adrema }}{% endif %}{% if descripcion_ambientes %}, que consta de los siguientes compartimientos: {{ descripcion_ambientes }}{% endif %}{% if inventario_muebles %}. Quedan incluidos en el presente comodato los siguientes bienes muebles y artefactos: {{ inventario_muebles }}, todo en normal estado de uso y conservación, debiendo restituirse en iguales condiciones{% endif %}.",
        "SEGUNDA — PLAZO: El plazo de este comodato es de {{ plazo_letras }}, contados a partir del día {{ fecha_inicio_larga }}, por lo cual vencerá de pleno derecho y en forma automática el día {{ fecha_fin_larga }} a las 23:59 horas, sin necesidad de notificación ni interpelación judicial ni extrajudicial de ninguna naturaleza, y {{ comodatario_art }} {{ comodatario_rol }} deberá restituir EL INMUEBLE {{ comodante_al }} {{ comodante_rol }} al vencimiento del contrato, en un todo conforme con lo estipulado. Toda prórroga de este contrato debe ser convenida por escrito. No ejercida la prórroga, si {{ comodatario_art }} {{ comodatario_rol }} no entregara el inmueble en la fecha determinada, {{ comodante_art }} {{ comodante_rol }} sin requerimiento previo de ninguna naturaleza podrá proceder a tomar posesión del mismo sin perjuicio de los derechos legales que pueda reclamar con posterioridad. {{ comodante_art }} {{ comodante_rol }} se reserva el ejercicio del derecho previsto en el artículo 1539, inc. a) del Código Civil y Comercial de la Nación de exigir la restitución del inmueble antes del vencimiento del plazo, previa notificación con {{ preaviso_dias }} días de antelación, lo cual {{ comodatario_art }} {{ comodatario_rol }} acepta expresamente.",
        "TERCERA — DESTINO: El inmueble cedido en comodato se destinará exclusivamente a {{ destino }}.",
        "CUARTA — GRATUIDAD: El comodato se realiza en forma totalmente gratuita y sin contraprestación de ninguna naturaleza; no obstante, {{ comodatario_art }} {{ comodatario_rol }} se compromete al cuidado y conservación del inmueble.",
        "QUINTA — SERVICIOS: {{ comodatario_art }} {{ comodatario_rol }} se obliga a abonar los servicios de {{ servicios_a_cargo }}, como asimismo a mantener el inmueble en buenas condiciones. Los comprobantes de pago de los servicios deberán ser entregados mensualmente {{ comodante_al }} {{ comodante_rol }}.",
        "SEXTA — PROHIBICIÓN DE CAMBIO DE DESTINO: {{ comodatario_art }} {{ comodatario_rol }} no podrá dar al inmueble cedido otro destino que aquel para el cual se otorgó el uso y goce, siendo su incumplimiento causal de rescisión contractual.",
        "SÉPTIMA — DECLARACIONES Y DAÑOS: {{ comodatario_art }} {{ comodatario_rol }} declara que recibe y acepta el inmueble de plena conformidad en buen estado de uso y conservación, comprometiéndose a mantenerlo en las mismas condiciones hasta la restitución del bien, salvo el natural desgaste producido por el buen uso y el transcurso del tiempo, cargando consecuentemente con los gastos que demande su buena conservación. {{ comodante_art }} {{ comodante_rol }} no se responsabiliza por los daños y perjuicios que se ocasionaren {{ comodatario_al }} {{ comodatario_rol }} en su persona, en los bienes de su pertenencia, personal o terceros que con o sin autorización de {{ comodatario_art }} {{ comodatario_rol }} frecuenten y/o ingresen al inmueble, como así tampoco como consecuencia de roturas, desperfectos en cañerías, cortocircuitos o por cualquier otra causa desde que {{ comodatario_art }} {{ comodatario_rol }} toma posesión del bien, asumiendo la totalidad de las responsabilidades durante el lapso de ocupación.",
        "OCTAVA — MEJORAS: Queda prohibida toda modificación y/o mejora voluntaria en el inmueble salvo las autorizadas por {{ comodante_art }} {{ comodante_rol }} por escrito, las que quedarán en beneficio de la propiedad sin derecho a reembolso ni indemnización.",
        "NOVENA — CARÁCTER PERSONAL: {{ comodatario_art }} {{ comodatario_rol }} no podrá dar en alquiler el inmueble, ni transferir, ceder, donar o permutar el presente contrato, y de ninguna manera podrá variar su carácter de PERSONAL E INTRANSFERIBLE.",
        "DÉCIMA — RESTITUCIÓN Y MULTA: Al término de este contrato, {{ comodatario_art }} {{ comodatario_rol }} deberá restituir {{ comodante_al }} {{ comodante_rol }} EL INMUEBLE cedido por este acuerdo en el mismo estado de uso, conservación y funcionamiento en que le fuera entregado{% if pintado_a_nuevo %}, obligándose asimismo a entregarlo pintado a nuevo{% endif %}. En caso de incumplimiento en tiempo y forma de la obligación de restitución, {{ comodatario_art }} {{ comodatario_rol }} deberá abonar {{ comodante_al }} {{ comodante_rol }} una multa diaria de {{ multa_diaria_letras }} por cada día de demora en la entrega y hasta la efectiva y completa restitución del inmueble de conformidad de {{ comodante_art }} {{ comodante_rol }}.",
        "DÉCIMA PRIMERA — MORA E INCUMPLIMIENTO: La mora se pacta de forma automática y de pleno derecho por el mero transcurso del tiempo, sin necesidad de interpelación judicial ni extrajudicial de ninguna naturaleza. En caso de incumplimiento de {{ comodatario_art }} {{ comodatario_rol }} a las obligaciones asumidas en este contrato y/o que la ley impone a su cargo, {{ comodante_art }} {{ comodante_rol }} podrá reclamar a su elección el cumplimiento o la resolución extrajudicial o judicial de este convenio y el desalojo inmediato del inmueble, con más los daños y perjuicios que correspondan.",
        "DÉCIMA SEGUNDA — INSPECCIÓN: {{ comodante_art }} {{ comodante_rol }} podrá inspeccionar por sí o por terceros autorizados la propiedad objeto de este contrato a fin de comprobar el cumplimiento de las obligaciones a cargo de {{ comodatario_art }} {{ comodatario_rol }}.",
        "{% if es_comercial %}DÉCIMA TERCERA — EXPLOTACIÓN COMERCIAL: Será a cargo exclusivo de {{ comodatario_art }} {{ comodatario_rol }} el pago de todas las tasas, impuestos y sumas que por cualquier concepto deban abonarse provenientes de la explotación comercial, desobligando expresamente {{ comodante_al }} {{ comodante_rol }} de cualquier reclamo derivado de la misma; a tales efectos {{ comodatario_art }} {{ comodatario_rol }} es {{ comodatario_unico }} responsable de los empleados o dependientes que emplee para el desarrollo de su actividad y se obliga a efectuar las correspondientes inscripciones ante ARCA (ex AFIP), D.G.R. Corrientes, Municipalidad y demás organismos pertinentes. {% endif %}JURISDICCIÓN Y DOMICILIOS: Para todos los efectos legales, judiciales o extrajudiciales emergentes de este contrato, las partes se someten a la jurisdicción del Juzgado Civil, Comercial, Laboral, Familia, Niñez, Adolescencia y de Paz de Santa Lucía, Corrientes, renunciando a cualquier otro fuero que pudiere corresponder, fijando sus domicilios especiales {{ comodante_art }} {{ comodante_rol }} en el indicado ut supra y {{ comodatario_art }} {{ comodatario_rol }} en el inmueble objeto de este contrato, en los cuales las notificaciones judiciales o extrajudiciales serán de plena validez.",
        "EN PRUEBA DE CONFORMIDAD se firman {{ ejemplares_letras }} ejemplares de un mismo tenor y a un solo efecto en el lugar y fecha indicados en el encabezamiento.",
    ]
    for txt in parrafos:
        _add_parrafo_justificado(doc, txt)

    out = TEMPLATES_DIR / "comodato_estandar.docx"
    doc.save(out)
    return out


def construir_comodato_la_unica() -> Path:
    doc = _doc_contrato_base("Arial", 11.0, 1.25)
    _add_titulo_contrato(doc, "COMODATO DE INMUEBLE CON PLAZO", font_name="Arial", size=12.0)

    parrafos = [
        "Entre {{ comodante_texto }}, por una parte, en adelante {{ comodante_art }} {{ comodante_rol }}, y {{ comodatario_texto }}, por la otra, en adelante {{ comodatario_art }} {{ comodatario_rol }}, y en conjunto LAS PARTES, teniendo en cuenta los siguientes ANTECEDENTES:",
        "1) {{ comodante_art }} {{ comodante_rol }} es titular dominial de un inmueble ubicado en {{ direccion_inmueble }}, de la ciudad de {{ localidad_inmueble }} (en lo sucesivo, EL INMUEBLE);",
        "2) EL INMUEBLE no es sede de la vivienda familiar de {{ comodante_art }} {{ comodante_rol }} ni recae sobre EL INMUEBLE ninguna restricción o impedimento para celebrar este contrato;",
        "3) {{ comodatario_art }} {{ comodatario_rol }} necesita un inmueble de las características, funcionalidad, dimensiones y destino similares a EL INMUEBLE para {{ destino }};",
        "4) {{ comodante_art }} {{ comodante_rol }} y {{ comodatario_art }} {{ comodatario_rol }} convienen en la cesión del uso gratuito de EL INMUEBLE por un plazo determinado y sujeto a las estipulaciones de este acuerdo;",
        "5) Es condición esencial de este acuerdo que {{ comodatario_art }} {{ comodatario_rol }} use EL INMUEBLE exclusivamente para el destino previsto y lo restituya al finalizar el plazo por el cual se concede su uso.",
        "En consecuencia, teniendo en cuenta los ANTECEDENTES precedentes, LAS PARTES han decidido acordar este Contrato de Comodato que se sujeta a los términos y cláusulas siguientes:",
        "PRIMERA. OBJETO: {{ comodante_art }} {{ comodante_rol }} cede y entrega EL INMUEBLE {{ comodatario_al }} {{ comodatario_rol }} en carácter de comodato para su uso gratuito.{% if descripcion_ambientes %} El mismo consiste en: {{ descripcion_ambientes }}.{% endif %}{% if capacidad_maxima_personas %} Capacidad máxima acreditada para {{ capacidad_maxima_personas }} personas.{% endif %}{% if inventario_muebles %} Forman parte de EL INMUEBLE los siguientes muebles, artefactos y accesorios: {{ inventario_muebles }}, en perfecto estado de uso, aseo y conservación, que se entregan con él y deberán restituirse al concluir este contrato.{% endif %}",
        "SEGUNDA. ESTADO DE USO Y CONSERVACIÓN: EL INMUEBLE se encuentra en excelente estado de uso, aseo y conservación, con todos los servicios domiciliarios en buen estado de suministro, conexión y funcionamiento, y libre de todo ocupante. {{ comodatario_art }} {{ comodatario_rol }} conoce antes de ahora EL INMUEBLE por haberlo visitado con anterioridad, lo acepta y recibe en este acto en el estado descripto y de conformidad, sirviendo este acuerdo de suficiente recibo, y se compromete a utilizarlo para el destino indicado y cumplir con todas las obligaciones de este acuerdo.",
        "TERCERA. DESTINO: {{ comodatario_art }} {{ comodatario_rol }} debe utilizar el espacio otorgado en comodato exclusivamente para {{ destino }} y no podrá darle total ni parcialmente ningún otro destino, uso ni finalidad.",
        "CUARTA. PLAZO: El plazo de este comodato es de {{ plazo_letras }}, contados a partir del día {{ fecha_inicio_barra }}, por lo cual vencerá de pleno derecho y en forma automática el día {{ fecha_fin_barra }} a las 23:59 horas, sin necesidad de notificación ni interpelación judicial ni extrajudicial de ninguna naturaleza, debiendo {{ comodatario_art }} {{ comodatario_rol }} restituir EL INMUEBLE {{ comodante_al }} {{ comodante_rol }} al vencimiento. Toda prórroga debe ser convenida por escrito entre LAS PARTES. {{ comodante_art }} {{ comodante_rol }} se reserva el ejercicio del derecho previsto en el art. 1539, inc. a) del Código Civil y Comercial de la Nación (restitución anticipada sin justa causa), lo cual {{ comodatario_art }} {{ comodatario_rol }} acepta expresamente. Se deja expresa constancia de que {{ comodatario_art }} {{ comodatario_rol }} no guarda con {{ comodante_art }} {{ comodante_rol }} y/o su familia ningún tipo de relación laboral ni de dependencia.",
        "QUINTA. GRATUIDAD: La cesión de uso de EL INMUEBLE acordada en este contrato es gratuita y sin contraprestación alguna, con excepción de lo establecido en la cláusula séptima.",
        "SEXTA. OBLIGACIÓN DE CONSERVACIÓN: {{ comodatario_art }} {{ comodatario_rol }} debe cuidar y conservar EL INMUEBLE y usarlo con prudencia y diligencia, siendo a su cargo todos los gastos por reparaciones, roturas, daños y deterioros ocasionados por su uso, excepto el natural desgaste por el buen uso y el transcurso del tiempo. {{ comodante_art }} {{ comodante_rol }} podrá inspeccionar EL INMUEBLE por sí o por terceros autorizados en días hábiles de 08:00 a 20:00 horas.",
        "SÉPTIMA. GASTOS: Todos los gastos y costos de los servicios públicos ({{ servicios_a_cargo }}) devengados durante la vigencia de este contrato son a cargo exclusivo de {{ comodatario_art }} {{ comodatario_rol }}. Los gastos y expensas extraordinarias son a cargo exclusivo de {{ comodante_art }} {{ comodante_rol }}.",
        "OCTAVA. PROHIBICIÓN DE CESIÓN: {{ comodatario_art }} {{ comodatario_rol }} no podrá alquilar, dar en comodato, ceder ni prestar EL INMUEBLE a ningún tercero ni por ningún título, sea en forma parcial o total.",
        "NOVENA. PROHIBICIÓN DE MEJORAS: {{ comodatario_art }} {{ comodatario_rol }} no podrá realizar mejoras ni reformas de ningún tipo sin la conformidad previa y por escrito de {{ comodante_art }} {{ comodante_rol }}. Toda mejora realizada en infracción quedará en beneficio de EL INMUEBLE sin derecho a reembolso ni indemnización.",
        "DÉCIMA. RESTITUCIÓN Y MULTA: Al término de este contrato, {{ comodatario_art }} {{ comodatario_rol }} deberá restituir EL INMUEBLE en el mismo estado de uso, conservación y funcionamiento en que le fuera entregado{% if pintado_a_nuevo %}, obligándose también a entregarlo pintado a nuevo{% endif %}. Solo podrá tenerse por eficaz la restitución por escrito emanado de {{ comodante_art }} {{ comodante_rol }}. En caso de incumplimiento, deberá abonar una multa diaria de {{ multa_diaria_letras }} por cada día de demora hasta la efectiva y completa restitución.",
        "DÉCIMA PRIMERA. MORA: La mora se pacta de forma automática y de pleno derecho por el mero transcurso del tiempo, sin necesidad de interpelación judicial ni extrajudicial.",
        "DÉCIMA SEGUNDA. NORMA ACLARATORIA: Cuando en este acuerdo se hace referencia a EL INMUEBLE, se comprende EL INMUEBLE propiamente dicho y todos los muebles, artefactos y accesorios entregados junto con él.",
        "DÉCIMA TERCERA. DOMICILIOS: LAS PARTES constituyen domicilios especiales en los indicados en el encabezamiento{% if comodatario_contacto %}, declarando {{ comodatario_art }} {{ comodatario_rol }} como domicilio electrónico y contacto: {{ comodatario_contacto }}{% endif %}.",
        "DÉCIMA CUARTA. JURISDICCIÓN: Para cualquier controversia derivada de este contrato, LAS PARTES se someten a la jurisdicción del Juzgado de Paz de la ciudad de Santa Lucía, Corrientes, con renuncia a cualquier otro fuero.",
        "En prueba de plena conformidad, se firman {{ ejemplares_letras }} ejemplares de un mismo tenor y a un solo efecto, en la ciudad de {{ ciudad }}, Departamento de {{ departamento }}, Provincia de {{ provincia }}, {{ fecha_en_letras }}.",
    ]
    for txt in parrafos:
        _add_parrafo_justificado(doc, txt, font_name="Arial", size=11.0)

    out = TEMPLATES_DIR / "comodato_la_unica.docx"
    doc.save(out)
    return out


def construir_locacion(es_comercial: bool = False) -> Path:
    doc = _doc_contrato_base("Times New Roman", 11.0, 1.3)
    titulo = "CONTRATO DE LOCACIÓN COMERCIAL" if es_comercial else "CONTRATO DE LOCACIÓN DE INMUEBLE"
    _add_titulo_contrato(doc, titulo, size=12.5)

    parrafos = [
        "En la localidad de {{ ciudad }}, Departamento de {{ departamento }}, Provincia de {{ provincia }}, República Argentina, {{ fecha_en_letras }}, entre {{ locador_texto }}, en adelante {{ locador_denominado }} \"{{ locador_rol }}\", y por la otra parte {{ locatario_texto }}, en adelante {{ locatario_denominado }} \"{{ locatario_rol }}\", convienen en celebrar el presente " + titulo + ", el que se regirá por las siguientes cláusulas y condiciones, por el Código Civil y Comercial de la Nación con las modificaciones introducidas por el DNU N° 70/2023 y demás normas vigentes aplicables en la materia:",
        "PRIMERA — OBJETO: {{ locador_art }} {{ locador_rol }} da en locación {{ locatario_al }} {{ locatario_rol }}, quien acepta, el inmueble ubicado en {{ direccion_inmueble }}, de la localidad de {{ localidad_inmueble }}{% if manzana_lote %}, individualizado en {{ manzana_lote }}{% endif %}{% if descripcion_ambientes %}, que consta de: {{ descripcion_ambientes }}{% endif %}{% if inventario_muebles %}. Quedan incluidos en el arrendamiento los siguientes bienes muebles y artefactos: {{ inventario_muebles }}{% endif %}{% if adrema %}. Inscripto en la Dirección General de Catastro bajo Adrema {{ adrema }}{% endif %}. El inmueble locado se entrega en buen estado de conservación, instalación y funcionamiento, y {{ locatario_art }} {{ locatario_rol }} al reintegrarlo deberá hacerlo en iguales condiciones.",
        "SEGUNDA — PRECIO Y AJUSTE: Por la locación las partes convienen un canon locativo mensual de {{ canon_letras }}, durante los primeros {{ periodo_inicial_letras }} meses iniciales de locación. El canon locativo mensual se ajustará {{ ajuste_adverbio }}, conforme al artículo 1199 del Código Civil y Comercial de la Nación modificado por el artículo 257 del DNU N° 70/2023, según el índice {{ indice_ajuste }}; para ello {{ locador_art }} {{ locador_rol }} realizará el cálculo indexatorio con una anticipación no menor a cinco (5) días al vencimiento de cada período {{ ajuste_adjetivo }} del contrato, informando el nuevo valor {{ locatario_al }} {{ locatario_rol }} en el domicilio objeto de este contrato o vía WhatsApp. El alquiler pactado será abonado por mes adelantado del 01 al 10 de cada mes {{ forma_pago }}.",
        "TERCERA — PLAZO Y RESCISIÓN: a) PLAZO: El plazo de la locación se fija por el término de {{ plazo_letras }}, comenzando su vigencia el día {{ fecha_inicio_larga }} y venciendo en consecuencia el día {{ fecha_fin_larga }}, pudiendo ser prorrogado de común acuerdo entre las partes hecho por escrito. b) RESCISIÓN ANTICIPADA: Según lo dispuesto en el artículo 1221 del Código Civil y Comercial, {{ locatario_art }} {{ locatario_rol }} tiene la facultad de resolución anticipada y podrá ejercerla en cualquier momento, abonando el equivalente al diez por ciento (10%) del saldo del canon locativo futuro calculado desde la fecha de la notificación hasta la fecha de finalización pactada, obligándose a preavisar en forma fehaciente con una anticipación mínima de treinta (30) días corridos conforme al artículo 1011 del CCCN. c) RESCISIÓN POR PARTE DE {{ locador_art }} {{ locador_rol }}: Podrá resolver el contrato por falta de pago de un mes de locación, cambio de destino o uso irregular (art. 1205 CCCN), falta de conservación o abandono, o cualquier otro incumplimiento, previa intimación de pago por el plazo de diez (10) días corridos (art. 1222 CCCN). d) FINALIZACIÓN: Al vencimiento del plazo será obligación de {{ locatario_art }} {{ locatario_rol }} restituir el inmueble locado sin interpelación alguna; caso contrario deberá pagar como cláusula penal el diez por ciento (10%) del alquiler por día de demora, exigible por procedimiento judicial ejecutivo, con mora automática.",
        "CUARTA — MORA EN EL PAGO: Sin perjuicio de lo estipulado en la cláusula precedente, si los alquileres no se abonaren en el lugar y fecha indicados, {{ locatario_art }} {{ locatario_rol }} abonará {{ locador_al }} {{ locador_rol }} una multa penal del dos por ciento (2%) del monto del alquiler por cada día de demora, pudiendo {{ locador_art }} {{ locador_rol }} no recibir el pago del alquiler si no se cancela también el recargo por atraso.",
        "QUINTA — VENCIMIENTO DEL PLAZO: Vencido el plazo de locación, {{ locatario_art }} {{ locatario_rol }} deberá reintegrar la tenencia del inmueble en buen estado de funcionamiento, libre de ocupantes, efectos o instalaciones que le pertenezcan.",
        "SEXTA — DESTINO: El inmueble locado será destinado exclusivamente a {{ destino }}, no pudiendo darle otro destino exista o no perjuicio material o potencial para {{ locador_art }} {{ locador_rol }}.",
        "SÉPTIMA — DECLARACIONES Y DAÑOS: {{ locatario_art }} {{ locatario_rol }} declara que recibe y acepta el inmueble de plena conformidad en buen estado de uso y conservación, comprometiéndose a mantenerlo en las mismas condiciones salvo el natural desgaste por el buen uso y el transcurso del tiempo. {{ locador_art }} {{ locador_rol }} no se responsabiliza por los daños y perjuicios que se ocasionaren {{ locatario_al }} {{ locatario_rol }} o a terceros que ingresen al inmueble durante la ocupación.",
        "OCTAVA — MEJORAS: Queda prohibida toda modificación y/o mejora voluntaria en el inmueble locado salvo las autorizadas por {{ locador_art }} {{ locador_rol }} por escrito, las que quedarán en beneficio de la propiedad.",
        "NOVENA — CARÁCTER PERSONAL: {{ locatario_art }} {{ locatario_rol }} no podrá subarrendar total o parcialmente el inmueble, ni transferir, ceder, donar o permutar la presente locación, salvo conformidad previa y expresa dada por escrito por {{ locador_art }} {{ locador_rol }}.",
        "DÉCIMA — INSPECCIÓN: {{ locador_art }} {{ locador_rol }} podrá inspeccionar por sí o por terceros autorizados la propiedad locada, dando aviso previo con cuarenta y ocho (48) horas de anticipación.",
        "DÉCIMA PRIMERA — CARGAS Y SERVICIOS: Son a cargo de {{ locatario_art }} {{ locatario_rol }} los servicios de {{ servicios_a_cargo }}, debiendo entregar mensualmente los comprobantes de pago junto con el alquiler." + (
            " También serán a cargo exclusivo de {{ locatario_art }} {{ locatario_rol }} todas las tasas, impuestos y obligaciones derivadas de la explotación comercial, empleados e inscripciones ante ARCA (ex AFIP), D.G.R. Corrientes y Municipalidad, desobligando expresamente {{ locador_al }} {{ locador_rol }}."
            if es_comercial else ""
        ),
        "DÉCIMA SEGUNDA — ACTOS EXCLUSIVAMENTE ESCRITOS: Ambas partes declaran y se obligan a que todos los actos jurídicos, prórrogas o modificaciones únicamente se perfeccionarán por escrito y firmados por las partes.",
        "{% if tiene_garante %}DÉCIMA TERCERA — GARANTÍA: En garantía del pago inmediato de todas las obligaciones de {{ locatario_art }} {{ locatario_rol }} y hasta la efectiva restitución del inmueble locado, {{ garante_texto }} se constituye en garante personal, codeudor solidario y principal pagador, con expresa renuncia a los beneficios de división y exclusión, incluyendo gastos, costas y honorarios judiciales.{% if recibo_sueldo_garante %} Se adjunta constancia de ingresos: {{ recibo_sueldo_garante }}.{% endif %}\n{% endif %}{% if en_venta_clausula %}PROPIEDAD EN VENTA: {{ locatario_art }} {{ locatario_rol }} toma conocimiento de que la propiedad se encuentra en venta; en caso de visitas se coordinará con 48 horas de anticipación y, de formalizarse la venta, se otorgará un plazo de dos (2) meses para desalojar el inmueble.\n{% endif %}CONVENIO DE DESOCUPACIÓN: Por cumplimiento del término, rescisión o incumplimiento, la restitución del inmueble será inmediata y automática, libre de ocupantes y bienes dentro de las cuarenta y ocho (48) horas, haciendo entrega de las llaves en el estado original.",
        "DOMICILIOS CONSTITUIDOS Y JURISDICCIÓN: Para todos los efectos legales que emerjan del presente contrato, las partes se someten a la jurisdicción del Juzgado Civil, Comercial, Laboral, Familia, Niñez, Adolescencia y de Paz de Santa Lucía, Corrientes, renunciando a cualquier otro fuero que pudiere corresponder, fijando sus domicilios especiales {{ locador_art }} {{ locador_rol }} en el indicado ut supra y {{ locatario_art }} {{ locatario_rol }} en el inmueble objeto de este contrato.",
        "EN PRUEBA DE CONFORMIDAD se firman {{ ejemplares_letras }} ejemplares de un mismo tenor y a un solo efecto en el lugar y fecha indicados en el encabezamiento.",
    ]
    for txt in parrafos:
        _add_parrafo_justificado(doc, txt, size=11.0)

    nombre = "locacion_comercial.docx" if es_comercial else "locacion_vivienda.docx"
    out = TEMPLATES_DIR / nombre
    doc.save(out)
    return out


# =============================================================================
# 11. AUTORIZACIÓN PARENTAL PARA MENOR (Policía / Gendarmería / Estudios)
# =============================================================================

def construir_autorizacion_menor() -> Path:
    doc = _doc_contrato_base("Times New Roman", 12.0, 1.45)
    _add_titulo_contrato(doc, "AUTORIZACIÓN", size=14.0)

    _add_parrafo_justificado(
        doc,
        "En la ciudad de {{ ciudad }}, Departamento de {{ departamento }}, Provincia de {{ provincia }}, República Argentina, {{ fecha_en_letras }}, {{ autorizantes_intro }} por la presente {{ dicen_verbo }}: Que en ejercicio de la RESPONSABILIDAD PARENTAL vienen a AUTORIZAR SUFICIENTEMENTE a {{ hijo_a_texto }} {{ menor_texto }}; quien también se encuentra presente y presta su expreso consentimiento al acto, en los términos del artículo 645 último párrafo del Código Civil y Comercial de la Nación, firmando la presente en prueba de conformidad; para que ingrese, se incorpore e inicie sus correspondientes estudios en {{ institucion_destino }}.",
        size=12.0,
    )
    _add_parrafo_justificado(
        doc,
        "Acreditación del vínculo: Se acredita el nacimiento de {{ menor_nombre_completo }} con {{ acta_nacimiento_texto }}.",
        size=12.0,
    )
    _add_parrafo_justificado(
        doc,
        "De plena conformidad se firma la presente en el lugar y fecha arriba indicados.-",
        size=12.0,
    )

    out = TEMPLATES_DIR / "autorizacion_menor.docx"
    doc.save(out)
    return out


# =============================================================================
# 12. ÍNDICE DEL LIBRO DE CERTIFICACIONES DE FIRMA (Automático)
# =============================================================================

def construir_indice_libro() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.0, h_cm=29.7, t_cm=2.0, b_cm=2.0, l_cm=2.0, r_cm=1.5)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    p_tit = doc.add_paragraph()
    p_tit.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_tit.paragraph_format.space_after = Pt(10)
    r_tit = p_tit.add_run("LIBRO {{ libro }} DE CERTIFICACIONES DE FIRMA — ÍNDICE")
    r_tit.font.name = "Times New Roman"
    r_tit.font.size = Pt(13)
    r_tit.bold = True

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(12)
    r_sub = p_sub.add_run("{{ escribana_nombre }} — {{ escribana_caracter }} — Generado el {{ fecha_generacion }}")
    r_sub.font.name = "Times New Roman"
    r_sub.font.size = Pt(10)

    tabla = doc.add_table(rows=4, cols=5)
    tabla.style = "Table Grid"
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER

    anchos = [1.5, 2.4, 4.8, 5.8, 3.0]
    encabezados = ["Acta N°", "Fecha", "Documento", "Otorgantes", "Folio / Obs."]
    for idx, (tit, w) in enumerate(zip(encabezados, anchos)):
        c = tabla.rows[0].cells[idx]
        _set_cell_width(c, w)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(tit)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)
        r.bold = True

    tabla.rows[1].cells[0].paragraphs[0].add_run("{%tr for fila in filas %}")

    valores = [
        "{{ fila.numero_acta }}",
        "{{ fila.fecha }}",
        "{{ fila.documento }}",
        "{{ fila.otorgantes }}",
        "{{ fila.folio_obs }}",
    ]
    for idx, (val, w) in enumerate(zip(valores, anchos)):
        c = tabla.rows[2].cells[idx]
        _set_cell_width(c, w)
        p = c.paragraphs[0]
        r = p.add_run(val)
        r.font.name = "Times New Roman"
        r.font.size = Pt(9.5)

    tabla.rows[3].cells[0].paragraphs[0].add_run("{%tr endfor %}")

    out = TEMPLATES_DIR / "indice_libro.docx"
    doc.save(out)
    return out


def construir_todas() -> List[Path]:
    generadas = [
        construir_certificacion(solo_cuerpo=False),
        construir_certificacion(solo_cuerpo=True),
        construir_libro(incluir_cuerpo=True),
        construir_libro(incluir_cuerpo=False),
        construir_fotocopia(),
        construir_constancia_tramite(),
        construir_comodato_estandar(),
        construir_comodato_la_unica(),
        construir_locacion(es_comercial=False),
        construir_locacion(es_comercial=True),
        construir_autorizacion_menor(),
        construir_indice_libro(),
    ]
    return generadas


if __name__ == "__main__":
    archivos = construir_todas()
    for a in archivos:
        print(f"Plantilla generada: {a.name}")
