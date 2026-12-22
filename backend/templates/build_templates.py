"""Generador reproducible de todas las plantillas .docx calibradas del sistema.

Ejecutar desde la raíz del proyecto:
    python backend/templates/build_templates.py

Cada fila de los formularios preimpresos (Certificación A4 y Libro) se construye como
una única tabla Word de ancho fijo (`tblLayout=fixed`) con `tblGrid` en pasos de 1 mm
y celdas combinadas (`gridSpan`) exactas, garantizando que el ancho total NUNCA exceda
el área imprimible de la hoja (14,80 cm en Certificación A4; 14,59 cm en Libro).
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import List, Optional, Tuple

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

TEMPLATES_DIR = Path(__file__).resolve().parent

COLOR_OCULTO_CERT = RGBColor(0x00, 0x80, 0x00)   # Verde oscuro (referencia en pantalla, no imprime)
COLOR_OCULTO_LIBRO = RGBColor(0x00, 0x80, 0x80)  # Verde azulado (referencia en pantalla, no imprime)
COLOR_NEGRO = RGBColor(0x00, 0x00, 0x00)


def _cm_to_dxa(cm: float) -> int:
    return int(round(cm * 566.929133858))


def _configurar_pagina(
    doc: Document,
    w_cm: float,
    h_cm: float,
    t_cm: float,
    b_cm: float,
    l_cm: float,
    r_cm: float,
    espejar_margenes: bool = False,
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
    if espejar_margenes:
        settings = doc.settings.element
        if settings.find(qn("w:mirrorMargins")) is None:
            settings.append(OxmlElement("w:mirrorMargins"))


def _crear_tabla_formulario_fijo(
    doc: Document,
    ancho_total_cm: float,
    filas: List[
        Tuple[
            Optional[float],
            WD_ROW_HEIGHT_RULE,
            List[Tuple],
        ]
    ],
    filas_salto_pagina: Optional[set] = None,
) -> None:
    """Construye una ÚNICA tabla Word con ancho fijo exacto (`tblLayout=fixed`) usando
    celdas independientes por fila mediante `<w:tcW>` y `<w:gridSpan>` exactos.

    A diferencia de concatenar varias tablas (que Word fusiona sumando columnas y desborda
    el margen derecho), una tabla única con una grilla fina común (todos los cortes de
    columna ordenados) garantiza que el ancho total sea SIEMPRE exactamente `ancho_total_cm`.
    """
    # 1. Recolectar todas las posiciones X de borde de columna (normalizadas a ancho_total_cm)
    cortes = {0.0, round(ancho_total_cm, 3)}
    filas_norm = []
    for h_cm, h_rule, specs in filas:
        suma_w = sum(s[1] for s in specs)
        factor = ancho_total_cm / suma_w if suma_w > 0 else 1.0
        x = 0.0
        specs_norm = []
        for idx, s in enumerate(specs):
            w_adj = round(s[1] * factor, 3) if idx < len(specs) - 1 else round(ancho_total_cm - x, 3)
            x_ini = round(x, 3)
            x_fin = round(x + w_adj, 3)
            cortes.add(x_ini)
            cortes.add(x_fin)
            specs_norm.append((s, x_ini, x_fin))
            x = x_fin
        filas_norm.append((h_cm, h_rule, specs_norm))

    xs = sorted(cortes)
    # Limpiar micro-intervalos < 0.02 cm por redondeo
    xs_limpios = [xs[0]]
    for val in xs[1:]:
        if val - xs_limpios[-1] >= 0.02:
            xs_limpios.append(val)
    if xs_limpios[-1] != round(ancho_total_cm, 3):
        xs_limpios[-1] = round(ancho_total_cm, 3)

    num_grid_cols = len(xs_limpios) - 1
    grid_widths_dxa = [_cm_to_dxa(xs_limpios[i + 1] - xs_limpios[i]) for i in range(num_grid_cols)]
    total_dxa = sum(grid_widths_dxa)

    # 2. Construir el XML <w:tbl> limpio directamente para control milimétrico total
    tbl = OxmlElement("w:tbl")
    tblPr = parse_xml(
        f'<w:tblPr {nsdecls("w")}>'
        f'<w:tblW w:w="{total_dxa}" w:type="dxa"/>'
        '<w:jc w:val="left"/>'
        '<w:tblLayout w:type="fixed"/>'
        '<w:tblBorders>'
        '<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '<w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        '</w:tblBorders>'
        '<w:tblCellMar>'
        '<w:top w:w="0" w:type="dxa"/>'
        '<w:left w:w="25" w:type="dxa"/>'
        '<w:bottom w:w="0" w:type="dxa"/>'
        '<w:right w:w="25" w:type="dxa"/>'
        '</w:tblCellMar>'
        "</w:tblPr>"
    )
    tbl.append(tblPr)

    tblGrid = OxmlElement("w:tblGrid")
    for w_dxa in grid_widths_dxa:
        gc = OxmlElement("w:gridCol")
        gc.set(qn("w:w"), str(w_dxa))
        tblGrid.append(gc)
    tbl.append(tblGrid)

    def _indice_mas_cercano(x_val: float) -> int:
        return min(range(len(xs_limpios)), key=lambda i: abs(xs_limpios[i] - x_val))

    align_map = {
        WD_ALIGN_PARAGRAPH.LEFT: "left",
        WD_ALIGN_PARAGRAPH.CENTER: "center",
        WD_ALIGN_PARAGRAPH.RIGHT: "right",
        WD_ALIGN_PARAGRAPH.JUSTIFY: "both",
    }

    for row_idx, (h_cm, h_rule, specs_norm) in enumerate(filas_norm):
        tr = OxmlElement("w:tr")
        if h_cm is not None:
            trPr = OxmlElement("w:trPr")
            trH = OxmlElement("w:trHeight")
            trH.set(qn("w:val"), str(_cm_to_dxa(h_cm)))
            trH.set(qn("w:hRule"), "exact" if h_rule == WD_ROW_HEIGHT_RULE.EXACTLY else "atLeast")
            trPr.append(trH)
            tr.append(trPr)

        for col_idx, (spec, x_ini, x_fin) in enumerate(specs_norm):
            txt = spec[0]
            f_sz = spec[2]
            hid = spec[3]
            col = spec[4]
            ls_pt = spec[5]
            exact_ls = spec[6]
            align = spec[7]
            is_bold = spec[8] if len(spec) > 8 else False
            i_ini = _indice_mas_cercano(x_ini)
            i_fin = _indice_mas_cercano(x_fin)
            span = max(1, i_fin - i_ini)
            cell_dxa = sum(grid_widths_dxa[i_ini : i_ini + span])

            tc = OxmlElement("w:tc")
            tcPr = OxmlElement("w:tcPr")
            tcW = OxmlElement("w:tcW")
            tcW.set(qn("w:w"), str(cell_dxa))
            tcW.set(qn("w:type"), "dxa")
            tcPr.append(tcW)
            if span > 1:
                gs = OxmlElement("w:gridSpan")
                gs.set(qn("w:val"), str(span))
                tcPr.append(gs)
            tc.append(tcPr)

            # Párrafo dentro de la celda
            p = OxmlElement("w:p")
            pPr = OxmlElement("w:pPr")
            if filas_salto_pagina and row_idx in filas_salto_pagina and col_idx == 0:
                pPr.append(OxmlElement("w:pageBreakBefore"))
            jc = OxmlElement("w:jc")
            jc.set(qn("w:val"), align_map.get(align, "left"))
            pPr.append(jc)
            spacing = OxmlElement("w:spacing")
            spacing.set(qn("w:before"), "0")
            spacing.set(qn("w:after"), "0")
            if ls_pt is not None:
                spacing.set(qn("w:line"), str(int(round(ls_pt * 20))))
                spacing.set(qn("w:lineRule"), "exact" if exact_ls else "atLeast")
            pPr.append(spacing)
            p.append(pPr)

            r = OxmlElement("w:r")
            rPr = OxmlElement("w:rPr")
            rFonts = OxmlElement("w:rFonts")
            rFonts.set(qn("w:ascii"), "Times New Roman")
            rFonts.set(qn("w:hAnsi"), "Times New Roman")
            rFonts.set(qn("w:cs"), "Times New Roman")
            rPr.append(rFonts)
            sz_half = str(int(round(f_sz * 2)))
            sz = OxmlElement("w:sz")
            sz.set(qn("w:val"), sz_half)
            szCs = OxmlElement("w:szCs")
            szCs.set(qn("w:val"), sz_half)
            rPr.append(sz)
            rPr.append(szCs)

            rgb = col or (COLOR_OCULTO_CERT if hid else COLOR_NEGRO)
            color_el = OxmlElement("w:color")
            color_el.set(qn("w:val"), f"{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}")
            rPr.append(color_el)
            if is_bold:
                rPr.append(OxmlElement("w:b"))
                rPr.append(OxmlElement("w:bCs"))
            if hid:
                rPr.append(OxmlElement("w:vanish"))
            r.append(rPr)

            t_el = OxmlElement("w:t")
            t_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            t_el.text = txt
            r.append(t_el)
            p.append(r)
            tc.append(p)
            tr.append(tc)

        tbl.append(tr)

    sectPr = doc._body._body.find(qn("w:sectPr"))
    if sectPr is not None:
        sectPr.addprevious(tbl)
    else:
        doc._body._body.append(tbl)


def _set_cell_width(cell, width_cm: float) -> None:
    cell.width = Cm(width_cm)
    tcPr = cell._tc.get_or_add_tcPr()
    tcW = tcPr.find(qn("w:tcW"))
    if tcW is None:
        tcW = OxmlElement("w:tcW")
        tcPr.append(tcW)
    tcW.set(qn("w:w"), str(_cm_to_dxa(width_cm)))
    tcW.set(qn("w:type"), "dxa")


# =============================================================================
# 1 y 2. CERTIFICACIÓN DE FIRMA (A4: 21 - 4.4 - 2.1 = 14.50 cm exactos)
# Calibrado a trasluz contra Hoja Verde oficial del Colegio de Escribanos Ctes:
# - t_cm = 3.45 cm (baja encabezado pág 1 y cuerpo pág 2 +0.20 cm sobre línea base)
# - l_cm = 4.40 cm (pág 1 intacto; margen derecho de pág 2 intacto para lugar y fecha)
# - r_cm = 2.10 cm (margen izquierdo de pág 2)
# - R06 = 1.08 cm mantiene Cuerpo de Comparecientes (10.48 cm) y Objeto (24.84 / 25.88 cm) intactos
# - R13 centra "no" (-0.20 cm) y "totalmente" (-0.45 cm) sobre sus rótulos preimpresos
# - R15 corre obs_linea1 +0.25 cm derecha tras "82/2009)." (10.5 pt para que entre "contenido")
# - R16 = 6.35 cm sube lugar_y_fecha_pie -0.25 cm hasta y = 23.95 cm (línea 46 exacta)
# =============================================================================

def construir_certificacion(solo_cuerpo: bool = False) -> Path:
    doc = Document()
    _configurar_pagina(
        doc,
        w_cm=21.0,
        h_cm=29.7,
        t_cm=3.45,
        b_cm=0.75,
        l_cm=4.4,
        r_cm=2.1,
        espejar_margenes=True,
    )
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    hid_cab = True if solo_cuerpo else False
    col_cab = COLOR_OCULTO_CERT if solo_cuerpo else COLOR_NEGRO

    filas = [
        # Fila 1: Acta y Folio (y = 3.25 -> 4.19 cm)
        (0.94, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("//RRESPONDE: al Acta Nº", 5.00, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ acta_numero }}", 3.85, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("Folio Nº", 1.50, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ folio_letras }}", 4.15, 10.5, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 2: Libro y Ciudad línea 1 (y = 4.19 -> 5.25 cm)
        (1.06, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("del Libro", 2.10, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ libro }}", 2.40, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("Autorizada en", 2.45, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ ciudad_linea1 }}", 7.55, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 3: Ciudad línea 2 y Fecha (y = 5.25 -> 6.19 cm)
        (0.94, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("{{ ciudad_linea2 }}", 6.95, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            (", el", 0.75, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ fecha_larga }}", 6.80, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 4: Escribana en negrita (y = 6.19 -> 7.25 cm)
        (1.06, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("por ante mí", 2.55, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ escribana_nombre }}", 7.85, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT, True),
            ("Escribano/a autorizante", 4.10, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 5: Carácter y Sede línea 1 (y = 7.25 -> 8.26 cm; "Calle San" +0.30 cm derecha -> x = 16.30 cm)
        (1.01, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("{{ escribana_caracter }}", 7.95, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("con sede notarial en", 3.95, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ sede_linea1 }}", 2.60, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 6: Sede línea 2 (y = 8.26 -> 9.20 cm)
        (0.94, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("{{ sede_linea2 }}", 6.50, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("de la Provincia de Corrientes, en la que requirieron", 8.00, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 7: Rótulo comparecientes (y = 9.40 -> 10.48 cm para que cuerpo y objeto queden intactos)
        (1.08, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("La certificación la/s siguiente/s persona/s de mi conocimiento personal, doy fe.-", 14.50, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 8: CUERPO DE COMPARECIENTES (y = 10.48 -> 24.84 cm; sube objeto_linea1 0.15 cm)
        (14.36, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("{{r texto_comparecientes }}", 14.50, 10.5, False, COLOR_NEGRO, 28.6, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
        ]),
        # Fila 9: Objeto línea 1 (y = 24.84 -> 25.88 cm; 0.15 cm más arriba sin mover objeto_linea2)
        (1.04, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("Habiendo puesto en mi presencia la/s firma/s en", 7.95, 10.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ objeto_linea1 }}", 6.55, 11.0, False, COLOR_NEGRO, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 10: Objeto línea 2 (empieza en pág 1 y = 25.88 cm, igual que antes)
        (0.39, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("{{ objeto_linea2 }}", 14.50, 11.0, False, COLOR_NEGRO, 25.1, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
        ]),
        # --- SEGUNDA PÁGINA (y = 3.25 cm, margen izquierdo = 2.10 cm) ---
        # Fila 11: Espaciador superior de página 2 (y = 3.25 -> 7.27 cm)
        (4.02, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("", 14.50, 11.0, False, COLOR_NEGRO, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 12: Cargas fiscales línea 1 (pág 2 y = 7.27 -> 8.21 cm)
        (0.94, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("Cargas fiscales", 3.30, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ cargas_linea1 }}", 11.20, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 13: Cargas fiscales línea 2 (pág 2 y = 8.21 -> 14.50 cm)
        (6.29, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("{{ cargas_linea2 }}", 14.50, 11.0, hid_cab, col_cab, 28.6, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 14: Datos en blanco (pág 2 y = 14.70 -> 15.64 cm; "no" -0.20 cm y "totalmente" -0.45 cm)
        (0.94, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("El documento", 2.35, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ contiene_blancos_si_no }}", 2.20, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("Contiene", 1.70, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ contiene_blancos_alcance }}", 5.15, 11.0, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("datos en blanco", 3.10, 9.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 15: Observaciones rótulo (pág 2 y = 15.64 -> 16.71 cm)
        (1.07, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("Observaciones: (para el caso hacer constar lo exigido por el Art. 46 Inc. 9 puntos a)", 14.50, 10.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 16: Observaciones línea 1 (pág 2 y = 16.71 -> 17.60 cm; +0.25 cm aire tras "82/2009).")
        (0.89, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("c) y f) de la Resolución Nº 82/2009).", 6.25, 10.0, True, COLOR_OCULTO_CERT, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ obs_linea1 }}", 8.25, 10.5, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 17: Observaciones línea 2 (y = 17.60 -> 23.95 cm; sube lugar_y_fecha_pie -0.25 cm a línea 46)
        (6.35, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("{{ obs_linea2 }}", 14.50, 10.5, hid_cab, col_cab, 25.1, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
        ]),
    ]

    _crear_tabla_formulario_fijo(doc, ancho_total_cm=14.50, filas=filas, filas_salto_pagina={10})

    # Fecha al pie (en página 2, y ≈ 24.21 cm, borde derecho en 21.00 - 4.40 = 16.60 cm, intacta)
    p_pie = doc.add_paragraph()
    p_pie.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_pie.paragraph_format.space_before = Pt(0)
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
# 3 y 4. LIBRO DE REQUERIMIENTOS (21.59 - 4.90 - 2.25 = 14.44 cm exactos)
# Calibrado a trasluz contra Libro de Requerimientos oficial del Colegio de Escribanos Ctes:
# - l_cm = 4.90 cm (pág 1 intacta en todos sus inicios horizontales y alturas)
# - r_cm = 2.25 cm (entra 0.25 cm el borde derecho en pág 1 para que r. 23 no roce el marco,
#   y corre +0.25 cm a la derecha el margen izquierdo de pág 2 para alinear r. 32, 46 y 47)
# - Interlineado exacto 28.9 pt (1.02 cm/renglón) corrige el error de arrastre vertical
# - Pág 2: R10=+0.15 cm baja r. 28/29/31-32 a la línea base (compensado en R17 para no mover r. 43/45);
#   r. 29 ubica "nacional," y "no" en celdas propias; r. 31 corre cargas +0.40 cm tras "relacionado/s";
#   r. 45 arrima obs_libro_linea1 ~1.05 cm a la izquierda tras "de la Resolución Nº 82/2009)."
# =============================================================================

def construir_libro(incluir_cuerpo: bool = True) -> Path:
    doc = Document()
    _configurar_pagina(
        doc,
        w_cm=21.59,
        h_cm=35.56,
        t_cm=3.28,
        b_cm=2.8,
        l_cm=4.9,
        r_cm=2.25,
        espejar_margenes=True,
    )
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    cuerpo_comp = "{{r texto_comparecientes }}" if incluir_cuerpo else ""
    obj_l1 = "{{ objeto_linea1 }}" if incluir_cuerpo else ""
    obj_l2 = "{{ objeto_linea2 }}" if incluir_cuerpo else ""

    ls_lib = 28.9  # 28.9 pt = 1.0195 cm por renglón (calibrado sin error de arrastre)
    rh = 1.02      # altura de 1 renglón exacto en cm

    filas = [
        # Fila 1: Acta, Libro, Ciudad (y = 3.28 -> 4.30 cm; posiciones X de pág 1 intactas)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("ACTA Nº", 1.95, 11.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ acta_numero }}", 2.45, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("del Libro", 1.70, 11.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ libro }}", 2.70, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("En la ciudad de", 2.95, 11.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ ciudad_corta }}", 2.69, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 2: Departamento y Provincia (y = 4.30 -> 5.32 cm)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("{{ departamento_texto }}", 5.65, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("Provincia de Corrientes, República Argentina, a los", 8.79, 11.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 3: Fecha en letras (y = 5.32 -> 6.34 cm)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("{{ dia_letras }}", 4.55, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("días del mes de", 3.50, 11.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ mes_letras }}", 3.70, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("de", 0.74, 11.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ anio }}", 1.60, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("", 0.35, 11.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 4: Escribana l1 (y = 6.34 -> 7.36 cm)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("Ante mí notario/a autorizante", 5.35, 11.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{r escribana_libro_l1 }}", 9.09, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 5: Escribana l2 y sede (y = 7.36 -> 8.38 cm)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("{{ escribana_libro_l2 }}", 10.30, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("Con sede notarial en calle", 4.14, 11.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 6: Sede (y = 8.38 -> 9.40 cm)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("{{ sede_libro }}", 14.44, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 7: Rótulo comparecientes (y = 9.40 -> 10.42 cm)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("Comparece/n: la/s persona/s, que se identifica/n en la forma que expresa/n a continuación", 14.44, 10.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 8: Cuerpo comparecientes (14 renglones exactos: y = 10.42 -> 24.70 cm)
        (14 * rh, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            (cuerpo_comp, 14.44, 10.5, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
        ]),
        # Fila 9: Solicitan certifique sus firmas l1 (y = 24.70 -> 25.72 cm)
        (rh, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("Solicitan certifique sus firmas que coloca/n en", 7.85, 10.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            (obj_l1, 6.59, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 10: Objeto l2 (y = 25.72 -> 30.82 cm; 5 renglones al pie de hoja 1, borde derecho -0.25 cm)
        (5 * rh, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            (obj_l2, 14.44, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
        ]),
        # --- SEGUNDA PÁGINA (salto explícito, y = 3.28 cm, margen izquierdo = 2.25 cm) ---
        # Fila 11: Margen superior de pág 2 hasta Ejemplares (2*rh + 0.15 cm = 2.19 cm; baja r. 28/29/31 a base)
        (2 * rh + 0.15, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("", 14.44, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 12: Ejemplares y datos en blanco (r. 28; "no" +0.20 cm derecha sobre "(no)")
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("", 4.25, 9.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ ejemplares }}", 1.00, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("ejemplares", 1.95, 8.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ contiene_blancos_si_no }}", 1.00, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("Contiene", 1.30, 8.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ contiene_blancos_alcance }}", 2.65, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("Datos en blanco.", 2.29, 8.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 13: Idioma (r. 29; "nacional," +0.30 cm y "no" +0.55 cm centrados sobre sus rótulos)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("Estando redactado en idioma", 5.05, 9.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("nacional,", 3.55, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("no", 1.15, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("Se exige la traducción previa.", 4.69, 8.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 14: Espacio (r. 30)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("", 14.44, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 15: Importes fiscales l1 (r. 31; +0.40 cm derecha tras "relacionado/s", 10.5 pt para que no pise ni desborde)
        (rh, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("Los importes fiscales que gravan al/los documento/s relacionado/s", 10.60, 9.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ cargas_libro_l1 }}", 3.84, 10.5, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 16: Importes fiscales l2 (r. 32; 2 renglones, alineado al margen izquierdo preimpreso x = 2.55 cm)
        (2 * rh, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("", 0.30, 9.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ cargas_libro_l2 }}", 14.14, 10.5, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 17: Previa lectura (r. 33)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("", 0.30, 9.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("Previa lectura y ratificación firma/n por ante mí que doy fe", 14.14, 9.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 18: Espacio para firmas (8*rh - 0.15 cm = 8.01 cm; mantiene r. 43 y r. 45-47 en su Y exacto)
        (8 * rh - 0.15, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("", 14.44, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 19: Folio actuación (r. 43; intacto en x = 10.05 cm, y = 20.62 cm)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("Firma/s certificada/s en folio/s de Actuación Nº", 7.80, 8.5, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ folio_actuacion }}", 6.64, 11.0, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 20: Observaciones rótulo línea 1 (r. 44)
        (rh, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("", 0.30, 9.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("Observaciones: (para el caso hacer constar lo exigido por el Art. 28 Inc. 11, puntos c) y e)", 14.14, 10.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 21: Observaciones línea 1 tras "de la Resolución Nº 82/2009)." (r. 45; arrimado ~1.05 cm izquierda)
        (rh, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("de la Resolución Nº 82/2009).", 5.10, 10.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ obs_libro_linea1 }}", 9.34, 10.5, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Fila 22: Observaciones línea 2 (r. 46-47; alineado al margen izquierdo preimpreso x = 2.55 cm)
        (5 * rh, WD_ROW_HEIGHT_RULE.AT_LEAST, [
            ("", 0.30, 9.0, True, COLOR_OCULTO_LIBRO, ls_lib, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ obs_libro_linea2 }}", 14.14, 10.5, False, COLOR_NEGRO, ls_lib, True, WD_ALIGN_PARAGRAPH.JUSTIFY),
        ]),
    ]

    _crear_tabla_formulario_fijo(doc, ancho_total_cm=14.44, filas=filas, filas_salto_pagina={10})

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
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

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

    def _agregar_runs_con_negritas(p, txt: str, font_name: str, size: float, bold_global: bool = False):
        if bold_global:
            r = p.add_run(txt)
            r.font.name = font_name
            r.font.size = Pt(size)
            r.bold = True
            return
        for parte in re.split(r"(\*\*.*?\*\*)", txt):
            if not parte:
                continue
            es_b = parte.startswith("**") and parte.endswith("**") and len(parte) > 4
            contenido = parte[2:-2] if es_b else parte
            r = p.add_run(contenido)
            r.font.name = font_name
            r.font.size = Pt(size)
            r.bold = es_b

    def add_p(txt: str, size: float = 11.0, bold: bool = False, align=WD_ALIGN_PARAGRAPH.LEFT, sa: float = 4.0, ls: float = 1.15):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(sa)
        p.paragraph_format.line_spacing = ls
        _agregar_runs_con_negritas(p, txt, "Times New Roman", size, bold_global=bold)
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
        "Por la presente **JUSTIFICO** que la documentación **ORIGINAL** correspondiente al **{{ tipo_rodado_mayus }} Dominio: {{ dominio }}, Marca: {{ marca }}{% if tipo_vehiculo %}, Tipo: {{ tipo_vehiculo }}{% endif %}{% if modelo_vehiculo %}, Modelo: {{ modelo_vehiculo }}{% endif %}**, ha quedado en esta ESCRIBANÍA - GESTORÍA a fin de gestionar la TRANSFERENCIA ante el {{ registro_seccional }}.",
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        sa=10,
        ls=1.35,
    )
    add_p(
        "A favor de: {{r texto_comprador }}.",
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
    _configurar_pagina(
        doc,
        w_cm=21.0,
        h_cm=29.7,
        t_cm=2.5,
        b_cm=2.5,
        l_cm=3.0,
        r_cm=1.8,
        espejar_margenes=True,
    )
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
    for parte in re.split(r"(\*\*.*?\*\*)", texto):
        if not parte:
            continue
        es_b = parte.startswith("**") and parte.endswith("**") and len(parte) > 4
        contenido = parte[2:-2] if es_b else parte
        r = p.add_run(contenido)
        r.font.name = font_name
        r.font.size = Pt(size)
        r.bold = es_b


def construir_comodato_estandar() -> Path:
    doc = _doc_contrato_base("Times New Roman", 11.5, 1.35)
    _add_titulo_contrato(doc, "CONTRATO DE COMODATO DE INMUEBLE")

    parrafos = [
        "En la ciudad de {{ ciudad }}, Departamento de {{ departamento }}, Provincia de {{ provincia }}, República Argentina, {{ fecha_en_letras }}, entre {{r comodante_texto }}, en lo sucesivo {{ comodante_llamado }} **\"{{ comodante_rol }}\"**, por una parte, y por la otra {{r comodatario_texto }}, en adelante {{ comodatario_llamado }} **\"{{ comodatario_rol }}\"**, convienen en celebrar el presente **CONTRATO DE COMODATO** sujeto a las siguientes cláusulas y condiciones:",
        "**PRIMERA — OBJETO:** {{ comodante_art }} {{ comodante_rol }} entrega en calidad de préstamo de uso gratuito {{ comodatario_al }} {{ comodatario_rol }} un inmueble ubicado en {{ direccion_inmueble }}, de la ciudad de {{ localidad_inmueble }}{% if adrema %}, inscripto en la Dirección General de Catastro bajo Adrema {{ adrema }}{% endif %}{% if descripcion_ambientes %}, que consta de los siguientes compartimientos: {{ descripcion_ambientes }}{% endif %}{% if inventario_muebles %}. Quedan incluidos en el presente comodato los siguientes bienes muebles y artefactos: {{ inventario_muebles }}, todo en normal estado de uso y conservación, debiendo restituirse en iguales condiciones{% endif %}.",
        "**SEGUNDA — PLAZO:** El plazo de este comodato es de {{ plazo_letras }}, contados a partir del día {{ fecha_inicio_larga }}, por lo cual vencerá de pleno derecho y en forma automática el día {{ fecha_fin_larga }} a las 23:59 horas, sin necesidad de notificación ni interpelación judicial ni extrajudicial de ninguna naturaleza, y {{ comodatario_art }} {{ comodatario_rol }} deberá restituir EL INMUEBLE {{ comodante_al }} {{ comodante_rol }} al vencimiento del contrato, en un todo conforme con lo estipulado. Toda prórroga de este contrato debe ser convenida por escrito. No ejercida la prórroga, si {{ comodatario_art }} {{ comodatario_rol }} no entregara el inmueble en la fecha determinada, {{ comodante_art }} {{ comodante_rol }} sin requerimiento previo de ninguna naturaleza podrá proceder a tomar posesión del mismo sin perjuicio de los derechos legales que pueda reclamar con posterioridad. {{ comodante_art }} {{ comodante_rol }} se reserva el ejercicio del derecho previsto en el artículo 1539, inc. a) del Código Civil y Comercial de la Nación de exigir la restitución del inmueble antes del vencimiento del plazo, previa notificación con {{ preaviso_dias }} días de antelación, lo cual {{ comodatario_art }} {{ comodatario_rol }} acepta expresamente.",
        "**TERCERA — DESTINO:** El inmueble cedido en comodato se destinará exclusivamente a {{ destino }}.",
        "**CUARTA — GRATUIDAD:** El comodato se realiza en forma totalmente gratuita y sin contraprestación de ninguna naturaleza; no obstante, {{ comodatario_art }} {{ comodatario_rol }} se compromete al cuidado y conservación del inmueble.",
        "**QUINTA — SERVICIOS:** {{ comodatario_art }} {{ comodatario_rol }} se obliga a abonar los servicios de {{ servicios_a_cargo }}, como asimismo a mantener el inmueble en buenas condiciones. Los comprobantes de pago de los servicios deberán ser entregados mensualmente {{ comodante_al }} {{ comodante_rol }}.",
        "**SEXTA — PROHIBICIÓN DE CAMBIO DE DESTINO:** {{ comodatario_art }} {{ comodatario_rol }} no podrá dar al inmueble cedido otro destino que aquel para el cual se otorgó el uso y goce, siendo su incumplimiento causal de rescisión contractual.",
        "**SÉPTIMA — DECLARACIONES Y DAÑOS:** {{ comodatario_art }} {{ comodatario_rol }} declara que recibe y acepta el inmueble de plena conformidad en buen estado de uso y conservación, comprometiéndose a mantenerlo en las mismas condiciones hasta la restitución del bien, salvo el natural desgaste producido por el buen uso y el transcurso del tiempo, cargando consecuentemente con los gastos que demande su buena conservación. {{ comodante_art }} {{ comodante_rol }} no se responsabiliza por los daños y perjuicios que se ocasionaren {{ comodatario_al }} {{ comodatario_rol }} en su persona, en los bienes de su pertenencia, personal o terceros que con o sin autorización de {{ comodatario_art }} {{ comodatario_rol }} frecuenten y/o ingresen al inmueble, como así tampoco como consecuencia de roturas, desperfectos en cañerías, cortocircuitos o por cualquier otra causa desde que {{ comodatario_art }} {{ comodatario_rol }} toma posesión del bien, asumiendo la totalidad de las responsabilidades durante el lapso de ocupación.",
        "**OCTAVA — MEJORAS:** Queda prohibida toda modificación y/o mejora voluntaria en el inmueble salvo las autorizadas por {{ comodante_art }} {{ comodante_rol }} por escrito, las que quedarán en beneficio de la propiedad sin derecho a reembolso ni indemnización.",
        "**NOVENA — CARÁCTER PERSONAL:** {{ comodatario_art }} {{ comodatario_rol }} no podrá dar en alquiler el inmueble, ni transferir, ceder, donar o permutar el presente contrato, y de ninguna manera podrá variar su carácter de PERSONAL E INTRANSFERIBLE.",
        "**DÉCIMA — RESTITUCIÓN Y MULTA:** Al término de este contrato, {{ comodatario_art }} {{ comodatario_rol }} deberá restituir {{ comodante_al }} {{ comodante_rol }} EL INMUEBLE cedido por este acuerdo en el mismo estado de uso, conservación y funcionamiento en que le fuera entregado{% if pintado_a_nuevo %}, obligándose asimismo a entregarlo pintado a nuevo{% endif %}. En caso de incumplimiento en tiempo y forma de la obligación de restitución, {{ comodatario_art }} {{ comodatario_rol }} deberá abonar {{ comodante_al }} {{ comodante_rol }} una multa diaria de {{ multa_diaria_letras }} por cada día de demora en la entrega y hasta la efectiva y completa restitución del inmueble de conformidad de {{ comodante_art }} {{ comodante_rol }}.",
        "**DÉCIMA PRIMERA — MORA E INCUMPLIMIENTO:** La mora se pacta de forma automática y de pleno derecho por el mero transcurso del tiempo, sin necesidad de interpelación judicial ni extrajudicial de ninguna naturaleza. En caso de incumplimiento de {{ comodatario_art }} {{ comodatario_rol }} a las obligaciones asumidas en este contrato y/o que la ley impone a su cargo, {{ comodante_art }} {{ comodante_rol }} podrá reclamar a su elección el cumplimiento o la resolución extrajudicial o judicial de este convenio y el desalojo inmediato del inmueble, con más los daños y perjuicios que correspondan.",
        "**DÉCIMA SEGUNDA — INSPECCIÓN:** {{ comodante_art }} {{ comodante_rol }} podrá inspeccionar por sí o por terceros autorizados la propiedad objeto de este contrato a fin de comprobar el cumplimiento de las obligaciones a cargo de {{ comodatario_art }} {{ comodatario_rol }}.",
        "{%p if es_comercial %}",
        "**DÉCIMA TERCERA — EXPLOTACIÓN COMERCIAL:** Será a cargo exclusivo de {{ comodatario_art }} {{ comodatario_rol }} el pago de todas las tasas, impuestos y sumas que por cualquier concepto deban abonarse provenientes de la explotación comercial, desobligando expresamente {{ comodante_al }} {{ comodante_rol }} de cualquier reclamo derivado de la misma; a tales efectos {{ comodatario_art }} {{ comodatario_rol }} es {{ comodatario_unico }} responsable de los empleados o dependientes que emplee para el desarrollo de su actividad y se obliga a efectuar las correspondientes inscripciones ante ARCA (ex AFIP), D.G.R. Corrientes, Municipalidad y demás organismos pertinentes.",
        "{%p endif %}",
        "{%p for cl in clausulas_extra %}",
        "{{r cl }}",
        "{%p endfor %}",
        "**JURISDICCIÓN Y DOMICILIOS:** Para todos los efectos legales, judiciales o extrajudiciales emergentes de este contrato, las partes se someten a la jurisdicción del Juzgado Civil, Comercial, Laboral, Familia, Niñez, Adolescencia y de Paz de Santa Lucía, Corrientes, renunciando a cualquier otro fuero que pudiere corresponder, fijando sus domicilios especiales {{ comodante_art }} {{ comodante_rol }} en el indicado ut supra y {{ comodatario_art }} {{ comodatario_rol }} en el inmueble objeto de este contrato, en los cuales las notificaciones judiciales o extrajudiciales serán de plena validez.",
        "**EN PRUEBA DE CONFORMIDAD** se firman {{ ejemplares_letras }} ejemplares de un mismo tenor y a un solo efecto en el lugar y fecha indicados en el encabezamiento.",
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
        "Entre {{r comodante_texto }}, por una parte, en adelante **{{ comodante_art }} {{ comodante_rol }}**, y {{r comodatario_texto }}, por la otra, en adelante **{{ comodatario_art }} {{ comodatario_rol }}**, y en conjunto LAS PARTES, teniendo en cuenta los siguientes ANTECEDENTES:",
        "1) {{ comodante_art }} {{ comodante_rol }} es titular dominial de un inmueble ubicado en {{ direccion_inmueble }}, de la ciudad de {{ localidad_inmueble }} (en lo sucesivo, EL INMUEBLE);",
        "2) EL INMUEBLE no es sede de la vivienda familiar de {{ comodante_art }} {{ comodante_rol }} ni recae sobre EL INMUEBLE ninguna restricción o impedimento para celebrar este contrato;",
        "3) {{ comodatario_art }} {{ comodatario_rol }} necesita un inmueble de las características, funcionalidad, dimensiones y destino similares a EL INMUEBLE para {{ destino }};",
        "4) {{ comodante_art }} {{ comodante_rol }} y {{ comodatario_art }} {{ comodatario_rol }} convienen en la cesión del uso gratuito de EL INMUEBLE por un plazo determinado y sujeto a las estipulaciones de este acuerdo;",
        "5) Es condición esencial de este acuerdo que {{ comodatario_art }} {{ comodatario_rol }} use EL INMUEBLE exclusivamente para el destino previsto y lo restituya al finalizar el plazo por el cual se concede su uso.",
        "En consecuencia, teniendo en cuenta los ANTECEDENTES precedentes, LAS PARTES han decidido acordar este Contrato de Comodato que se sujeta a los términos y cláusulas siguientes:",
        "**PRIMERA. OBJETO:** {{ comodante_art }} {{ comodante_rol }} cede y entrega EL INMUEBLE {{ comodatario_al }} {{ comodatario_rol }} en carácter de comodato para su uso gratuito.{% if descripcion_ambientes %} El mismo consiste en: {{ descripcion_ambientes }}.{% endif %}{% if capacidad_maxima_personas %} Capacidad máxima acreditada para {{ capacidad_maxima_personas }} personas.{% endif %}{% if inventario_muebles %} Forman parte de EL INMUEBLE los siguientes muebles, artefactos y accesorios: {{ inventario_muebles }}, en perfecto estado de uso, aseo y conservación, que se entregan con él y deberán restituirse al concluir este contrato.{% endif %}",
        "**SEGUNDA. ESTADO DE USO Y CONSERVACIÓN:** EL INMUEBLE se encuentra en excelente estado de uso, aseo y conservación, con todos los servicios domiciliarios en buen estado de suministro, conexión y funcionamiento, y libre de todo ocupante. {{ comodatario_art }} {{ comodatario_rol }} conoce antes de ahora EL INMUEBLE por haberlo visitado con anterioridad, lo acepta y recibe en este acto en el estado descripto y de conformidad, sirviendo este acuerdo de suficiente recibo, y se compromete a utilizarlo para el destino indicado y cumplir con todas las obligaciones de este acuerdo.",
        "**TERCERA. DESTINO:** {{ comodatario_art }} {{ comodatario_rol }} debe utilizar el espacio otorgado en comodato exclusivamente para {{ destino }} y no podrá darle total ni parcialmente ningún otro destino, uso ni finalidad.",
        "**CUARTA. PLAZO:** El plazo de este comodato es de {{ plazo_letras }}, contados a partir del día {{ fecha_inicio_barra }}, por lo cual vencerá de pleno derecho y en forma automática el día {{ fecha_fin_barra }} a las 23:59 horas, sin necesidad de notificación ni interpelación judicial ni extrajudicial de ninguna naturaleza, debiendo {{ comodatario_art }} {{ comodatario_rol }} restituir EL INMUEBLE {{ comodante_al }} {{ comodante_rol }} al vencimiento. Toda prórroga debe ser convenida por escrito entre LAS PARTES. {{ comodante_art }} {{ comodante_rol }} se reserva el ejercicio del derecho previsto en el art. 1539, inc. a) del Código Civil y Comercial de la Nación (restitución anticipada sin justa causa), lo cual {{ comodatario_art }} {{ comodatario_rol }} acepta expresamente. Se deja expresa constancia de que {{ comodatario_art }} {{ comodatario_rol }} no guarda con {{ comodante_art }} {{ comodante_rol }} y/o su familia ningún tipo de relación laboral ni de dependencia.",
        "**QUINTA. GRATUIDAD:** La cesión de uso de EL INMUEBLE acordada en este contrato es gratuita y sin contraprestación alguna, con excepción de lo establecido en la cláusula séptima.",
        "**SEXTA. OBLIGACIÓN DE CONSERVACIÓN:** {{ comodatario_art }} {{ comodatario_rol }} debe cuidar y conservar EL INMUEBLE y usarlo con prudencia y diligencia, siendo a su cargo todos los gastos por reparaciones, roturas, daños y deterioros ocasionados por su uso, excepto el natural desgaste por el buen uso y el transcurso del tiempo. {{ comodante_art }} {{ comodante_rol }} podrá inspeccionar EL INMUEBLE por sí o por terceros autorizados en días hábiles de 08:00 a 20:00 horas.",
        "**SÉPTIMA. GASTOS:** Todos los gastos y costos de los servicios públicos ({{ servicios_a_cargo }}) devengados durante la vigencia de este contrato son a cargo exclusivo de {{ comodatario_art }} {{ comodatario_rol }}. Los gastos y expensas extraordinarias son a cargo exclusivo de {{ comodante_art }} {{ comodante_rol }}.",
        "**OCTAVA. PROHIBICIÓN DE CESIÓN:** {{ comodatario_art }} {{ comodatario_rol }} no podrá alquilar, dar en comodato, ceder ni prestar EL INMUEBLE a ningún tercero ni por ningún título, sea en forma parcial o total.",
        "**NOVENA. PROHIBICIÓN DE MEJORAS:** {{ comodatario_art }} {{ comodatario_rol }} no podrá realizar mejoras ni reformas de ningún tipo sin la conformidad previa y por escrito de {{ comodante_art }} {{ comodante_rol }}. Toda mejora realizada en infracción quedará en beneficio de EL INMUEBLE sin derecho a reembolso ni indemnización.",
        "**DÉCIMA. RESTITUCIÓN Y MULTA:** Al término de este contrato, {{ comodatario_art }} {{ comodatario_rol }} deberá restituir EL INMUEBLE en el mismo estado de uso, conservación y funcionamiento en que le fuera entregado{% if pintado_a_nuevo %}, obligándose también a entregarlo pintado a nuevo{% endif %}. Solo podrá tenerse por eficaz la restitución por escrito emanado de {{ comodante_art }} {{ comodante_rol }}. En caso de incumplimiento, deberá abonar una multa diaria de {{ multa_diaria_letras }} por cada día de demora hasta la efectiva y completa restitución.",
        "**DÉCIMA PRIMERA. MORA:** La mora se pacta de forma automática y de pleno derecho por el mero transcurso del tiempo, sin necesidad de interpelación judicial ni extrajudicial.",
        "**DÉCIMA SEGUNDA. NORMA ACLARATORIA:** Cuando en este acuerdo se hace referencia a EL INMUEBLE, se comprende EL INMUEBLE propiamente dicho y todos los muebles, artefactos y accesorios entregados junto con él.",
        "{%p for cl in clausulas_extra %}",
        "{{r cl }}",
        "{%p endfor %}",
        "**DÉCIMA TERCERA. DOMICILIOS:** LAS PARTES constituyen domicilios especiales en los indicados en el encabezamiento{% if comodatario_contacto %}, declarando {{ comodatario_art }} {{ comodatario_rol }} como domicilio electrónico y contacto: {{ comodatario_contacto }}{% endif %}.",
        "**DÉCIMA CUARTA. JURISDICCIÓN:** Para cualquier controversia derivada de este contrato, LAS PARTES se someten a la jurisdicción del Juzgado de Paz de la ciudad de Santa Lucía, Corrientes, con renuncia a cualquier otro fuero.",
        "**En prueba de plena conformidad**, se firman {{ ejemplares_letras }} ejemplares de un mismo tenor y a un solo efecto, en la ciudad de {{ ciudad }}, Departamento de {{ departamento }}, Provincia de {{ provincia }}, {{ fecha_en_letras }}.",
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
        "En la localidad de {{ ciudad }}, Departamento de {{ departamento }}, Provincia de {{ provincia }}, República Argentina, {{ fecha_en_letras }}, entre {{r locador_texto }}, en adelante {{ locador_denominado }} **\"{{ locador_rol }}\"**, y por la otra parte {{r locatario_texto }}, en adelante {{ locatario_denominado }} **\"{{ locatario_rol }}\"**, convienen en celebrar el presente **" + titulo + "**, el que se regirá por las siguientes cláusulas y condiciones, por el Código Civil y Comercial de la Nación con las modificaciones introducidas por el DNU N° 70/2023 y demás normas vigentes aplicables en la materia:",
        "**PRIMERA — OBJETO:** {{ locador_art }} {{ locador_rol }} da en locación {{ locatario_al }} {{ locatario_rol }}, quien acepta, el inmueble ubicado en {{ direccion_inmueble }}, de la localidad de {{ localidad_inmueble }}{% if manzana_lote %}, individualizado en {{ manzana_lote }}{% endif %}{% if descripcion_ambientes %}, que consta de: {{ descripcion_ambientes }}{% endif %}{% if inventario_muebles %}. Quedan incluidos en el arrendamiento los siguientes bienes muebles y artefactos: {{ inventario_muebles }}{% endif %}{% if adrema %}. Inscripto en la Dirección General de Catastro bajo Adrema {{ adrema }}{% endif %}. El inmueble locado se entrega en buen estado de conservación, instalación y funcionamiento, y {{ locatario_art }} {{ locatario_rol }} al reintegrarlo deberá hacerlo en iguales condiciones.",
        "**SEGUNDA — PRECIO Y AJUSTE:** Por la locación las partes convienen un canon locativo mensual de {{ canon_letras }}{{ texto_clausula_segunda_ajuste }} El alquiler pactado será abonado por mes adelantado del 01 al 10 de cada mes {{ forma_pago }}.",
        "**TERCERA — PLAZO Y RESCISIÓN:** a) PLAZO: El plazo de la locación se fija por el término de {{ plazo_letras }}, comenzando su vigencia el día **{{ fecha_inicio_larga }}** y venciendo en consecuencia el día **{{ fecha_fin_larga }}**, pudiendo ser prorrogado de común acuerdo entre las partes hecho por escrito. b) RESCISIÓN ANTICIPADA: Según lo dispuesto en el artículo 1221 del Código Civil y Comercial, {{ locatario_art }} {{ locatario_rol }} tiene la facultad de resolución anticipada y podrá ejercerla en cualquier momento, abonando el equivalente al diez por ciento (10%) del saldo del canon locativo futuro calculado desde la fecha de la notificación hasta la fecha de finalización pactada, obligándose a preavisar en forma fehaciente con una anticipación mínima de treinta (30) días corridos conforme al artículo 1011 del CCCN. c) RESCISIÓN POR PARTE DE {{ locador_art }} {{ locador_rol }}: Podrá resolver el contrato por falta de pago de un mes de locación, cambio de destino o uso irregular (art. 1205 CCCN), falta de conservación o abandono, o cualquier otro incumplimiento, previa intimación de pago por el plazo de diez (10) días corridos (art. 1222 CCCN). d) FINALIZACIÓN: Al vencimiento del plazo será obligación de {{ locatario_art }} {{ locatario_rol }} restituir el inmueble locado sin interpelación alguna; caso contrario deberá pagar como cláusula penal el diez por ciento (10%) del alquiler por día de demora, exigible por procedimiento judicial ejecutivo, con mora automática.",
        "**CUARTA — MORA EN EL PAGO:** Sin perjuicio de lo estipulado en la cláusula precedente, si los alquileres no se abonaren en el lugar y fecha indicados, {{ locatario_art }} {{ locatario_rol }} abonará {{ locador_al }} {{ locador_rol }} una multa penal del dos por ciento (2%) del monto del alquiler por cada día de demora, pudiendo {{ locador_art }} {{ locador_rol }} no recibir el pago del alquiler si no se cancela también el recargo por atraso.",
        "**QUINTA — VENCIMIENTO DEL PLAZO:** Vencido el plazo de locación, {{ locatario_art }} {{ locatario_rol }} deberá reintegrar la tenencia del inmueble en buen estado de funcionamiento, libre de ocupantes, efectos o instalaciones que le pertenezcan.",
        "**SEXTA — DESTINO:** El inmueble locado será destinado exclusivamente a {{ destino }}, no pudiendo darle otro destino exista o no perjuicio material o potencial para {{ locador_art }} {{ locador_rol }}.",
        "**SÉPTIMA — DECLARACIONES Y DAÑOS:** {{ locatario_art }} {{ locatario_rol }} declara que recibe y acepta el inmueble de plena conformidad en buen estado de uso y conservación, comprometiéndose a mantenerlo en las mismas condiciones salvo el natural desgaste por el buen uso y el transcurso del tiempo. {{ locador_art }} {{ locador_rol }} no se responsabiliza por los daños y perjuicios que se ocasionaren {{ locatario_al }} {{ locatario_rol }} o a terceros que ingresen al inmueble durante la ocupación.",
        "**OCTAVA — MEJORAS:** Queda prohibida toda modificación y/o mejora voluntaria en el inmueble locado salvo las autorizadas por {{ locador_art }} {{ locador_rol }} por escrito, las que quedarán en beneficio de la propiedad.",
        "**NOVENA — CARÁCTER PERSONAL:** {{ locatario_art }} {{ locatario_rol }} no podrá subarrendar total o parcialmente el inmueble, ni transferir, ceder, donar o permutar la presente locación, salvo conformidad previa y expresa dada por escrito por {{ locador_art }} {{ locador_rol }}.",
        "**DÉCIMA — INSPECCIÓN:** {{ locador_art }} {{ locador_rol }} podrá inspeccionar por sí o por terceros autorizados la propiedad locada, dando aviso previo con cuarenta y ocho (48) horas de anticipación.",
        "**DÉCIMA PRIMERA — CARGAS Y SERVICIOS:** Son a cargo de {{ locatario_art }} {{ locatario_rol }} los servicios de {{ servicios_a_cargo }}, debiendo entregar mensualmente los comprobantes de pago junto con el alquiler." + (
            " También serán a cargo exclusivo de {{ locatario_art }} {{ locatario_rol }} todas las tasas, impuestos y obligaciones derivadas de la explotación comercial, empleados e inscripciones ante ARCA (ex AFIP), D.G.R. Corrientes y Municipalidad, desobligando expresamente {{ locador_al }} {{ locador_rol }}."
            if es_comercial else ""
        ),
        "**DÉCIMA SEGUNDA — ACTOS EXCLUSIVAMENTE ESCRITOS:** Ambas partes declaran y se obligan a que todos los actos jurídicos, prórrogas o modificaciones únicamente se perfeccionarán por escrito y firmados por las partes.",
        "{% if tiene_garante %}**DÉCIMA TERCERA — GARANTÍA:** En garantía del pago inmediato de todas las obligaciones de {{ locatario_art }} {{ locatario_rol }} y hasta la efectiva restitución del inmueble locado, {{r garante_texto }} se constituye en garante personal, codeudor solidario y principal pagador, con expresa renuncia a los beneficios de división y exclusión, incluyendo gastos, costas y honorarios judiciales.{% if recibo_sueldo_garante %} Se adjunta constancia de ingresos: {{ recibo_sueldo_garante }}.{% endif %}\n{% endif %}{% if en_venta_clausula %}**PROPIEDAD EN VENTA:** {{ locatario_art }} {{ locatario_rol }} toma conocimiento de que la propiedad se encuentra en venta; en caso de visitas se coordinará con 48 horas de anticipación y, de formalizarse la venta, se otorgará un plazo de dos (2) meses para desalojar el inmueble.\n{% endif %}**CONVENIO DE DESOCUPACIÓN:** Por cumplimiento del término, rescisión o incumplimiento, la restitución del inmueble será inmediata y automática, libre de ocupantes y bienes dentro de las cuarenta y ocho (48) horas, haciendo entrega de las llaves en el estado original.",
        "{%p for cl in clausulas_extra %}",
        "{{r cl }}",
        "{%p endfor %}",
        "**DOMICILIOS CONSTITUIDOS Y JURISDICCIÓN:** Para todos los efectos legales que emerjan del presente contrato, las partes se someten a la jurisdicción del Juzgado Civil, Comercial, Laboral, Familia, Niñez, Adolescencia y de Paz de Santa Lucía, Corrientes, renunciando a cualquier otro fuero que pudiere corresponder, fijando sus domicilios especiales {{ locador_art }} {{ locador_rol }} en el indicado ut supra y {{ locatario_art }} {{ locatario_rol }} en el inmueble objeto de este contrato.",
        "**EN PRUEBA DE CONFORMIDAD** se firman {{ ejemplares_letras }} ejemplares de un mismo tenor y a un solo efecto en el lugar y fecha indicados en el encabezamiento.",
    ]
    for txt in parrafos:
        _add_parrafo_justificado(doc, txt, size=11.0)

    nombre = "locacion_comercial.docx" if es_comercial else "locacion_vivienda.docx"
    out = TEMPLATES_DIR / nombre
    doc.save(out)
    return out


# =============================================================================
# 11. AUTORIZACIÓN PARENTAL PARA MENOR
# =============================================================================

def construir_autorizacion_menor() -> Path:
    doc = _doc_contrato_base("Times New Roman", 12.0, 1.45)
    _add_titulo_contrato(doc, "AUTORIZACIÓN", size=14.0)

    _add_parrafo_justificado(
        doc,
        "En la ciudad de {{ ciudad }}, Departamento de {{ departamento }}, Provincia de {{ provincia }}, República Argentina, {{ fecha_en_letras }}, {{r autorizantes_intro }} por la presente {{ dicen_verbo }}: Que en ejercicio de la **RESPONSABILIDAD PARENTAL** vienen a **AUTORIZAR SUFICIENTEMENTE** a {{ hijo_a_texto }} {{r menor_texto }}; quien también se encuentra presente y presta su expreso consentimiento al acto, en los términos del artículo 645 último párrafo del Código Civil y Comercial de la Nación, firmando la presente en prueba de conformidad; para que ingrese, se incorpore e inicie sus correspondientes estudios en **{{ institucion_destino }}**.",
        size=12.0,
    )
    _add_parrafo_justificado(
        doc,
        "**Acreditación del vínculo:** Se acredita el nacimiento de **{{ menor_nombre_completo }}** con {{ acta_nacimiento_texto }}.",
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
# 11B. CONTRATO DE ARRENDAMIENTO RURAL (Ley 13.246 / Ley 22.298)
# =============================================================================

def construir_arrendamiento_rural() -> Path:
    doc = _doc_contrato_base("Times New Roman", 11.5, 1.35)
    _add_titulo_contrato(doc, "CONTRATO DE ARRENDAMIENTO RURAL", size=13.0)

    parrafos = [
        "En la ciudad de {{ ciudad }}, Departamento de {{ departamento }}, Provincia de {{ provincia }}, República Argentina, {{ fecha_en_letras }}, entre {{r arrendador_texto }}, en adelante {{ arrendador_llamado }} **\"{{ arrendador_rol }}\"**, por una parte, y por la otra {{r arrendatario_texto }}, en adelante {{ arrendatario_denominado }} **\"{{ arrendatario_rol }}\"**, ambos contratantes hábiles para contratar, acuerdan en celebrar el presente **CONTRATO DE ARRENDAMIENTO RURAL** sujeto a la Ley N° 13.246, modificada por la Ley N° 22.298, Código Civil y Comercial de la Nación y a las siguientes cláusulas y condiciones:",
        "**PRIMERA — OBJETO:** {{ arrendador_art }} {{ arrendador_rol }} cede en arrendamiento a favor de {{ arrendatario_art }} {{ arrendatario_rol }}, quien acepta, una fracción de campo ubicada en {{ ubicacion_campo }}{% if mensura_parcela %}, individualizada en {{ mensura_parcela }}{% endif %}, constante de una superficie de {{ superficie_descripcion }}{% if linderos %}, dentro de los siguientes linderos: {{ linderos }}{% endif %}{% if adrema %}; inscripta en la Dirección General de Catastro bajo Adrema {{ adrema }}{% endif %}. {{ arrendatario_art }} {{ arrendatario_rol }} la recibe en el estado en que se encuentra{% if es_ganadera %}, totalmente alambrada{% endif %}, que declara conocer por haberla visto antes de ahora.",
        "**SEGUNDA — DESTINO:** {{ texto_clausula_destino }}",
        "**TERCERA — PLAZO Y RENOVACIÓN:** El presente contrato tendrá una vigencia de {{ plazo_anios_letras }}, comenzando a contarse a partir del día **{{ fecha_inicio_larga }}** y venciendo en consecuencia el día **{{ fecha_fin_larga }}**, debiendo {{ arrendatario_art }} {{ arrendatario_rol }} restituir el predio libre de ocupantes y efectos en las mismas condiciones de conservación en que lo recibió, salvo el natural desgaste por el buen uso y el transcurso del tiempo. **OPCIÓN DE RENOVACIÓN:** Queda pactado que ambas partes de común acuerdo podrán renovar el presente contrato por un lapso y precio a estipular a partir de su vencimiento; para ejercer esta opción deberán hacerlo por escrito.",
        "**CUARTA — PRECIO Y FORMA DE PAGO:** {{ texto_clausula_precio }}",
        "**QUINTA — MORA:** Para el caso de mora en el pago del arrendamiento en la forma y época convenidas, {{ arrendatario_art }} {{ arrendatario_rol }} deberá abonar {{ texto_clausula_mora }}. La mora se produce de forma automática y de pleno derecho por el solo vencimiento de los plazos y obligaciones, sin necesidad de aviso ni interpelación judicial o extrajudicial.",
        "**SEXTA — OBLIGACIONES Y MEJORAS:** {{ arrendatario_art }} {{ arrendatario_rol }} se obliga a: a) Mantener el campo libre de malezas y especies animales o vegetales declaradas plagas, cumpliendo las normas vigentes en la materia; b) Impedir que sus dependientes, empleados, familiares o terceros realicen actividades de caza o destrucción de la flora y fauna silvestre no declarada plaga; c) Mantener y conservar en buen estado todas las instalaciones y alambrados existentes en el predio; d) Mantener el predio libre de residuos, debiendo disponerlos en el basurero público. {{ texto_clausula_mejoras }}",
        "**SÉPTIMA — PROHIBICIÓN DE CESIÓN Y SUBARRIENDO:** {{ arrendatario_art }} {{ arrendatario_rol }} no podrá subarrendar ni ceder, total o parcialmente, la fracción arrendada ni sus derechos sobre este contrato, sin previo consentimiento de {{ arrendador_art }} {{ arrendador_rol }} otorgado por escrito.",
        "**OCTAVA — INCUMPLIMIENTO:** El incumplimiento por parte de {{ arrendatario_art }} {{ arrendatario_rol }} de cualquiera de las obligaciones asumidas por este contrato dará derecho a {{ arrendador_art }} {{ arrendador_rol }} a declarar la rescisión, solicitar el desalojo del predio y reclamar los daños y perjuicios derivados del incumplimiento.",
        "**NOVENA — RESOLUCIÓN ANTICIPADA:** {{ arrendatario_art }} {{ arrendatario_rol }} podrá resolver anticipadamente este contrato a partir de los seis (6) meses de vigencia, dando aviso en forma fehaciente a {{ arrendador_art }} {{ arrendador_rol }} con una antelación mínima de treinta (30) días corridos y abonando las sumas que correspondan.",
        "**DÉCIMA — INSPECCIÓN:** {{ arrendador_art }} {{ arrendador_rol }} se reserva el derecho de transitar dentro del predio arrendado y supervisar por sí o por terceros autorizados el cabal cumplimiento del contrato y el estado de conservación del campo.",
        "**DÉCIMA PRIMERA — IMPUESTOS, SERVICIOS Y DESVINCULACIÓN LABORAL:** Es a cargo de {{ arrendador_art }} {{ arrendador_rol }} el pago del impuesto inmobiliario rural del campo. {{ arrendatario_art }} {{ arrendatario_rol }} toma a su cargo {% if incluye_bajada_luz %}el pago de la energía eléctrica, debiendo gestionar la bajada del medidor a su nombre, y {% endif %}el pago de todas las tasas, impuestos y sumas que por cualquier concepto deban abonarse provenientes de la explotación agropecuaria, desobligando expresamente a {{ arrendador_art }} {{ arrendador_rol }} de cualquier reclamo derivado de la actividad o de los empleados o dependientes que emplee (incluyendo obligaciones laborales, previsionales, de riesgos del trabajo, OSPRERA, RENATRE y ARCA); a tales efectos {{ arrendatario_art }} {{ arrendatario_rol }} es {{ arrendatario_unico }} responsable.",
        "{%p for cl in clausulas_extra %}",
        "{{r cl }}",
        "{%p endfor %}",
        "**DÉCIMA SEGUNDA — JURISDICCIÓN Y DOMICILIOS:** Para todos los efectos legales que emerjan del presente contrato, las partes fijan sus domicilios especiales en los indicados en el encabezamiento y se someten a la jurisdicción del Juzgado Civil, Comercial, Laboral, Familia, Niñez, Adolescencia y de Paz de Santa Lucía, Corrientes, con renuncia expresa a cualquier otro fuero o jurisdicción que pudiere corresponder.",
        "**EN PRUEBA DE CONFORMIDAD** se firman {{ ejemplares_letras }} ejemplares de un mismo tenor y a un solo efecto en el lugar y fecha indicados en el encabezamiento.",
    ]
    for txt in parrafos:
        _add_parrafo_justificado(doc, txt, size=11.5)

    out = TEMPLATES_DIR / "arrendamiento_rural.docx"
    doc.save(out)
    return out


# =============================================================================
# 12. ÍNDICE DEL LIBRO DE CERTIFICACIONES DE FIRMA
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


# =============================================================================
# FASE 2 — PLANTILLAS DE PROTOCOLO Y EXPEDIENTES IN.VI.CO.
# =============================================================================

def _add_linea_simple(
    doc: Document,
    texto: str,
    size: float = 11.5,
    bold: bool = False,
    align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.LEFT,
    space_after_pt: float = 4.0,
    line_spacing: float = 1.15,
) -> None:
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after_pt)
    p.paragraph_format.line_spacing = line_spacing
    partes = re.split(r"(\*\*.*?\*\*)", texto)
    for parte in partes:
        if not parte:
            continue
        es_b = bold or (parte.startswith("**") and parte.endswith("**") and len(parte) > 4)
        contenido = parte[2:-2] if (parte.startswith("**") and parte.endswith("**") and len(parte) > 4) else parte
        r = p.add_run(contenido)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = es_b


# 13. ESCRITURA MATRIZ DE PROTOCOLO (A4, 25 líneas por carilla, márgenes simétricos)
def construir_escritura_protocolo() -> Path:
    doc = Document()
    _configurar_pagina(
        doc,
        w_cm=21.0,
        h_cm=29.7,
        t_cm=3.50,
        b_cm=0.60,
        l_cm=4.40,
        r_cm=2.00,
        espejar_margenes=True,
    )
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    p.paragraph_format.line_spacing = 2.4
    r = p.add_run("{{r cuerpo_escritura }}")
    r.font.name = "Times New Roman"
    r.font.size = Pt(10.5)

    out = TEMPLATES_DIR / "escritura_protocolo.docx"
    doc.save(out)
    return out


# 14. PEDIDO DE CERTIFICADO VALUATORIO A CATASTRO
def construir_certificado_catastro() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.59, h_cm=27.94, t_cm=3.50, b_cm=2.50, l_cm=3.30, r_cm=2.30)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    _add_linea_simple(doc, "**Referencia:** Certificado Valuatorio. ZONA N° {{ zona_catastro }}.", size=11.5, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=6)
    _add_linea_simple(doc, "Santa Lucía, Corrientes, {{ fecha_pedido_larga }}.", size=11.5, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=12)
    _add_linea_simple(doc, "**Al Sr. Director / Sra. Directora de la Dirección General de Catastro y Cartografía**", size=11.5, space_after_pt=2)
    _add_linea_simple(doc, "**{{ catastro_director }}**", size=11.5, space_after_pt=2)
    _add_linea_simple(doc, "S--------------------/------------------D:", size=11.5, space_after_pt=14)
    _add_linea_simple(
        doc,
        "**SÍRVASE CERTIFICAR** la valuación fiscal del inmueble descripto bajo **Adrema: {{ adrema }}**{% if detalle_inmueble_corto %} ({{ detalle_inmueble_corto }}){% endif %}.",
        size=11.5,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=10,
        line_spacing=1.35,
    )
    _add_linea_simple(
        doc,
        "**OBJETO:** {{ objeto_catastro }}",
        size=11.5,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=10,
        line_spacing=1.35,
    )
    _add_linea_simple(
        doc,
        "**SOLICITANTE:** Escribana {{ escribana_nombre }}, D.N.I. N° {{ escribana_dni }}, {{ escribana_caracter }}, con domicilio legal y constituido en {{ sede_completa }}, Provincia de Corrientes; Email: {{ email }}; celular: {{ telefono }}.",
        size=11.5,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=10,
        line_spacing=1.35,
    )
    _add_linea_simple(
        doc,
        "**AUTORIZACIÓN:** Autorizo suficientemente para diligenciar a: {{ catastro_gestora_texto }}",
        size=11.5,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=16,
        line_spacing=1.35,
    )
    _add_linea_simple(doc, "Sin otro particular, saludo a Ud. atentamente.", size=11.5, space_after_pt=36)
    _add_linea_simple(doc, "_______________________________________", size=11.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=2)
    _add_linea_simple(doc, "**Escribana {{ escribana_nombre }}**", size=11.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=2)
    _add_linea_simple(doc, "{{ escribana_caracter }}", size=10.5, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=0)

    out = TEMPLATES_DIR / "certificado_catastro.docx"
    doc.save(out)
    return out


# 15. PEDIDO DE CERTIFICADO DE DOMINIO E INHIBICIONES AL RPI
def construir_certificado_rpi() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.59, h_cm=35.57, t_cm=3.00, b_cm=2.00, l_cm=3.00, r_cm=1.80)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    _add_linea_simple(doc, "Santa Lucía, Corrientes, {{ fecha_pedido_larga }}.", size=11.5, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=12)
    _add_linea_simple(doc, "**A LA**", size=11.5, space_after_pt=2)
    _add_linea_simple(doc, "**{{ rpi_destinatario }}**", size=11.5, space_after_pt=2)
    _add_linea_simple(doc, "**SU DESPACHO — CORRIENTES**", size=11.5, space_after_pt=14)
    _add_linea_simple(
        doc,
        "**Sírvase CERTIFICAR** {{ texto_inhibiciones_rpi }}",
        size=11.5,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=10,
        line_spacing=1.35,
    )
    _add_linea_simple(
        doc,
        "Y si el siguiente inmueble consistente en {{ descripcion_inmueble_rpi }} se halla inscripto en debida forma a nombre de {{ titular_registral }}, ha sufrido modificaciones de dominio o reconoce algún gravamen.",
        size=11.5,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=10,
        line_spacing=1.35,
    )
    _add_linea_simple(
        doc,
        "**INSCRIPCIÓN:** {{ texto_inscripcion_rpi }}",
        size=11.5,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=10,
        line_spacing=1.35,
    )
    _add_linea_simple(
        doc,
        "**OBJETO:** {{ objeto_rpi }}",
        size=11.5,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=14,
        line_spacing=1.35,
    )
    _add_linea_simple(
        doc,
        "**SOLICITANTE:** Escribana {{ escribana_nombre }}, {{ escribana_caracter }} ({{ sede_completa }}).",
        size=11.0,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=18,
    )
    _add_linea_simple(doc, "Saluda atentamente.", size=11.5, space_after_pt=36)
    _add_linea_simple(doc, "_______________________________________", size=11.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=2)
    _add_linea_simple(doc, "**Escribana {{ escribana_nombre }}**", size=11.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=0)

    out = TEMPLATES_DIR / "certificado_rpi.docx"
    doc.save(out)
    return out


# 16. CONCUERDA / TESTIMONIO (Oficio 21.59 x 33.02 cm, tabla fija 9 renglones calibrados)
def construir_concuerda_testimonio() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.59, h_cm=33.02, t_cm=3.75, b_cm=1.90, l_cm=1.90, r_cm=1.90)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    # Ancho útil: 21.59 - 1.90 - 1.90 = 17.79 cm
    # Altura por renglón: ~0.95 cm (equivalente a Times 12pt x interlineado 2.05)
    ancho_conc = 17.79
    h_fila = 0.95
    oc = COLOR_OCULTO_CERT
    nk = COLOR_NEGRO

    filas_conc = [
        # Renglón 1: Folios del protocolo a la derecha
        (h_fila, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("CONCUERDA con su matriz que pasó ante mí al folio ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ folios_protocolo }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Renglón 2: N° Registro + Ciudad
        (h_fila, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("del Registro Notarial N° ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ registro_numero }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.CENTER),
            ("con asiento en ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ ciudad_sede }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Renglón 3: Escribana
        (h_fila, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("autorizada por ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("La Escribana {{ escribana_nombre }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Renglón 4: Destinatario (en negrita como en las originales)
        (h_fila, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("Para ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ destinatario_concuerda }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT, True),
        ]),
        # Renglón 5: Carácter (Adscripta)
        (h_fila, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("en mi carácter de ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ caracter_corto }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Renglón 6: Número de testimonio (Primer / Segundo)
        (h_fila, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("expido este ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ numero_testimonio }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Renglón 7: Fojas de testimonio + Cantidad
        (h_fila, WD_ROW_HEIGHT_RULE.EXACTLY, [
            (" ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ fojas_testimonio }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("fojas: ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ cantidad_fojas_testimonio }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Renglón 8: Lugar + Día en letras
        (h_fila, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("En ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ lugar_concuerda }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("a los ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ dia_letras }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
        # Renglón 9: Mes + Año con punto
        (h_fila, WD_ROW_HEIGHT_RULE.EXACTLY, [
            ("días del mes de ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ mes_nombre }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("del año ", 11.5, True, oc, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
            ("{{ anio_con_punto }}", 12.0, False, nk, 24.0, True, WD_ALIGN_PARAGRAPH.LEFT),
        ]),
    ]

    # Insertar anchos exactos (suma = 17.79 cm en cada fila)
    anchos_por_fila = [
        [14.20, 3.59],
        [7.20, 2.50, 2.50, 5.59],
        [5.50, 12.29],
        [2.50, 15.29],
        [6.20, 11.59],
        [3.20, 14.59],
        [1.00, 11.00, 2.20, 3.59],
        [6.00, 5.80, 1.50, 4.49],
        [4.20, 5.80, 2.40, 5.39],
    ]
    filas_con_anchos = []
    for (h_c, h_r, specs), ws in zip(filas_conc, anchos_por_fila):
        nuevos_specs = []
        for spec, w in zip(specs, ws):
            # spec: (txt, f_sz, hid, col, ls_pt, exact_ls, align[, is_bold])
            if len(spec) == 8:
                nuevos_specs.append((spec[0], w, spec[1], spec[2], spec[3], spec[4], spec[5], spec[6], spec[7]))
            else:
                nuevos_specs.append((spec[0], w, spec[1], spec[2], spec[3], spec[4], spec[5], spec[6]))
        filas_con_anchos.append((h_c, h_r, nuevos_specs))

    _crear_tabla_formulario_fijo(doc, ancho_conc, filas_con_anchos)

    out = TEMPLATES_DIR / "concuerda_testimonio.docx"
    doc.save(out)
    return out


# 17. MINUTA PARA REGISTRO DE LA PROPIEDAD INMUEBLE (CV, Hipoteca, Cancelación, Donación)
def construir_minuta_rpi() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.0, h_cm=29.7, t_cm=3.50, b_cm=2.00, l_cm=2.60, r_cm=1.20)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    p_tit = doc.add_paragraph()
    p_tit.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_tit.paragraph_format.space_after = Pt(10)
    r_tit = p_tit.add_run("{{ titulo_minuta }}")
    r_tit.font.name = "Times New Roman"
    r_tit.font.size = Pt(12)
    r_tit.bold = True

    p_loop_ini = doc.add_paragraph()
    p_loop_ini.add_run("{%p for bloque in bloques_minuta %}")

    p_item = doc.add_paragraph()
    p_item.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_item.paragraph_format.space_before = Pt(0)
    p_item.paragraph_format.space_after = Pt(4)
    p_item.paragraph_format.line_spacing = 1.15
    r_item = p_item.add_run("{{r bloque }}")
    r_item.font.name = "Times New Roman"
    r_item.font.size = Pt(10.5)

    p_loop_fin = doc.add_paragraph()
    p_loop_fin.add_run("{%p endfor %}")

    out = TEMPLATES_DIR / "minuta_rpi.docx"
    doc.save(out)
    return out


# 18. NOTA A IN.VI.CO. — ENTREGA PARA FIRMA DEL INTERVENTOR (DUPLICADA EN 1 HOJA A4)
def construir_nota_invico_firma() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.0, h_cm=29.7, t_cm=1.30, b_cm=1.00, l_cm=1.70, r_cm=1.30)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    for copia in range(2):
        _add_linea_simple(doc, "Corrientes Capital, {{ fecha_nota_larga }}.", size=11.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=6)
        _add_linea_simple(doc, "**Al Sr. Interventor del IN.VI.CO.**", size=11.0, space_after_pt=1)
        _add_linea_simple(doc, "**{{ interventor_tratamiento }} {{ interventor_nombre }}**", size=11.0, space_after_pt=1)
        _add_linea_simple(doc, "S--------------------/-------------------D:", size=11.0, space_after_pt=8)
        _add_linea_simple(
            doc,
            "La que suscribe Escribana Pública Nacional, **{{ escribana_nombre }}**, de la localidad de {{ ciudad_defecto }}, tiene el agrado de dirigirse a Ud. y por su intermedio a quien corresponda, a los efectos de entregar el siguiente expediente debido a que se formalizó la escritura respectiva:",
            size=11.0,
            align=WD_ALIGN_PARAGRAPH.JUSTIFY,
            space_after_pt=6,
            line_spacing=1.2,
        )
        _add_linea_simple(
            doc,
            "* **Expediente N° {{ numero_expediente }}**; Escritura N° **{{ numero_escritura }}**, de fecha **{{ fecha_escritura_corta }}**, de **{{ tipo_acto_mayus }}** otorgada por el IN.VI.CO. a favor de **{{ beneficiarios_texto }}** ({{ localidad_inmueble }} — Departamento de {{ departamento_inmueble }}).",
            size=11.0,
            align=WD_ALIGN_PARAGRAPH.JUSTIFY,
            space_after_pt=6,
            line_spacing=1.2,
        )
        _add_linea_simple(
            doc,
            "Asimismo adjunto la escritura Matriz para la correspondiente firma del Sr. Interventor.",
            size=11.0,
            align=WD_ALIGN_PARAGRAPH.JUSTIFY,
            space_after_pt=8,
        )
        _add_linea_simple(doc, "Sin otro particular, saluda a Ud. muy atentamente.", size=11.0, space_after_pt=28 if copia == 0 else 18)
        _add_linea_simple(doc, "_______________________________________", size=10.5, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=1)
        _add_linea_simple(doc, "Escribana {{ escribana_nombre }} — Reg. N° {{ registro_numero }}", size=10.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=28 if copia == 0 else 0)
        if copia == 0:
            _add_linea_simple(doc, "- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -", size=9.0, align=WD_ALIGN_PARAGRAPH.CENTER, space_after_pt=20)

    out = TEMPLATES_DIR / "nota_invico_firma.docx"
    doc.save(out)
    return out


# 19. NOTA A IN.VI.CO. — DEVOLUCIÓN DE EXPEDIENTE (FALTA ADREMA / RESOLUCIÓN / OTRO)
def construir_nota_invico_devolucion() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.0, h_cm=29.7, t_cm=1.70, b_cm=1.00, l_cm=2.40, r_cm=1.30)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    for copia in range(2):
        _add_linea_simple(doc, "Corrientes Capital, {{ fecha_nota_larga }}.", size=11.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=6)
        _add_linea_simple(doc, "**Al Sr. Interventor del IN.VI.CO.**", size=11.0, space_after_pt=1)
        _add_linea_simple(doc, "**{{ interventor_tratamiento }} {{ interventor_nombre }}**", size=11.0, space_after_pt=1)
        _add_linea_simple(doc, "S--------------------/-------------------D:", size=11.0, space_after_pt=8)
        _add_linea_simple(
            doc,
            "La que suscribe Escribana Pública Nacional, **{{ escribana_nombre }}**, de la localidad de {{ ciudad_defecto }}, tiene el agrado de dirigirse a Ud. y por su intermedio a quien corresponda, a los efectos de proceder a la devolución del siguiente expediente, debido a que {{ motivo_devolucion }}:",
            size=11.0,
            align=WD_ALIGN_PARAGRAPH.JUSTIFY,
            space_after_pt=6,
            line_spacing=1.2,
        )
        _add_linea_simple(
            doc,
            "* **Expediente N° {{ numero_expediente }}** — Adjudicatario/a: **{{ beneficiarios_texto }}** ({{ detalle_vivienda_nota }}, localidad de {{ localidad_inmueble }}).",
            size=11.0,
            align=WD_ALIGN_PARAGRAPH.JUSTIFY,
            space_after_pt=8,
            line_spacing=1.2,
        )
        _add_linea_simple(
            doc,
            "Se deja constancia que se dio cumplimiento a los recaudos establecidos en el Reglamento de Escribanos del IN.VI.CO.",
            size=10.5,
            align=WD_ALIGN_PARAGRAPH.JUSTIFY,
            space_after_pt=8,
        )
        _add_linea_simple(doc, "Sin otro particular, saluda a Ud. muy atentamente.", size=11.0, space_after_pt=26 if copia == 0 else 18)
        _add_linea_simple(doc, "_______________________________________", size=10.5, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=1)
        _add_linea_simple(doc, "Escribana {{ escribana_nombre }} — Reg. N° {{ registro_numero }}", size=10.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=26 if copia == 0 else 0)
        if copia == 0:
            _add_linea_simple(doc, "- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -", size=9.0, align=WD_ALIGN_PARAGRAPH.CENTER, space_after_pt=18)

    out = TEMPLATES_DIR / "nota_invico_devolucion.docx"
    doc.save(out)
    return out


# 20. NOTA A IN.VI.CO. — ENTREGA DE TÍTULO INSCRIPTO EN RPI (DUPLICADA EN 1 HOJA A4)
def construir_nota_invico_entrega_titulo() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.0, h_cm=29.7, t_cm=2.00, b_cm=1.00, l_cm=3.00, r_cm=1.50)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    for copia in range(2):
        _add_linea_simple(doc, "Corrientes Capital, {{ fecha_nota_larga }}.", size=11.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=6)
        _add_linea_simple(doc, "**Al Sr. Interventor del IN.VI.CO.**", size=11.0, space_after_pt=1)
        _add_linea_simple(doc, "**{{ interventor_tratamiento }} {{ interventor_nombre }}**", size=11.0, space_after_pt=1)
        _add_linea_simple(doc, "S----------------/-----------------D:", size=11.0, space_after_pt=8)
        _add_linea_simple(
            doc,
            "La que suscribe Escribana Pública Nacional, **{{ escribana_nombre }}**, de la localidad de {{ ciudad_defecto }}, tiene el agrado de dirigirse a Ud. y por su intermedio a quien corresponda, a los efectos de entregar el testimonio de la **Escritura N° {{ numero_escritura }}** de fecha **{{ fecha_escritura_corta }}** de **{{ tipo_acto_titulo }}** otorgada por el IN.VI.CO. a favor de **{{ beneficiarios_texto }}** ({{ localidad_inmueble }}), con su respectiva inscripción en el Registro de la Propiedad Inmueble.",
            size=11.0,
            align=WD_ALIGN_PARAGRAPH.JUSTIFY,
            space_after_pt=10,
            line_spacing=1.25,
        )
        _add_linea_simple(doc, "Sin otro particular, saluda a Ud. muy atentamente.", size=11.0, space_after_pt=28 if copia == 0 else 18)
        _add_linea_simple(doc, "_______________________________________", size=10.5, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=1)
        _add_linea_simple(doc, "Escribana {{ escribana_nombre }} — Reg. N° {{ registro_numero }}", size=10.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=28 if copia == 0 else 0)
        if copia == 0:
            _add_linea_simple(doc, "- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -", size=9.0, align=WD_ALIGN_PARAGRAPH.CENTER, space_after_pt=20)

    out = TEMPLATES_DIR / "nota_invico_entrega_titulo.docx"
    doc.save(out)
    return out


# 21. NOTAS DE COBRO A IN.VI.CO. (Pág. 1 Adjudicatario + Pág. 2 Escribana con CBU)
def construir_nota_invico_cobro() -> Path:
    doc = Document()
    _configurar_pagina(doc, w_cm=21.59, h_cm=35.57, t_cm=2.00, b_cm=1.00, l_cm=3.80, r_cm=1.80)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    # Página 1: Nota del Adjudicatario
    _add_linea_simple(doc, "Corrientes Capital, {{ fecha_nota_larga }}.", size=12.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=12)
    _add_linea_simple(doc, "**Al Sr. Interventor del IN.VI.CO.**", size=12.0, space_after_pt=2)
    _add_linea_simple(doc, "**{{ interventor_tratamiento }} {{ interventor_nombre }}**", size=12.0, space_after_pt=2)
    _add_linea_simple(doc, "S----------------/-----------------D:", size=12.0, space_after_pt=14)
    _add_linea_simple(
        doc,
        "{{ encabezado_adjudicatario }} **{{ beneficiarios_con_dni }}**, {{ adjudicatario_rol }} de la vivienda identificada como {{ detalle_vivienda_nota }} de la localidad de {{ localidad_inmueble }}, Departamento de {{ departamento_inmueble }}, Provincia de Corrientes.",
        size=12.0,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=12,
        line_spacing=1.35,
    )
    _add_linea_simple(
        doc,
        "Se dirige a Ud. a fin de solicitarle tenga a bien ordenar el pago de gastos y honorarios de la escritura de mi vivienda a la Escribana **{{ escribana_nombre }}** de la localidad de {{ ciudad_defecto }}.",
        size=12.0,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=16,
        line_spacing=1.35,
    )
    _add_linea_simple(doc, "Sin otro particular, lo saludo atentamente.", size=12.0, space_after_pt=48)
    _add_linea_simple(doc, "_______________________________________", size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_after_pt=2)
    _add_linea_simple(doc, "Firma del/la Adjudicatario/a", size=11.0, align=WD_ALIGN_PARAGRAPH.CENTER, space_after_pt=48)
    _add_linea_simple(doc, "_______________________________________", size=11.5, align=WD_ALIGN_PARAGRAPH.CENTER, space_after_pt=2)
    _add_linea_simple(doc, "Firma y sello de la Escribana", size=11.0, align=WD_ALIGN_PARAGRAPH.CENTER, space_after_pt=0)

    # Salto a Página 2: Nota de la Escribana con CUIT y CBU
    doc.add_page_break()

    _add_linea_simple(doc, "Corrientes Capital, {{ fecha_nota_larga }}.", size=12.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=12)
    _add_linea_simple(doc, "**Al Sr. Interventor del IN.VI.CO.**", size=12.0, space_after_pt=2)
    _add_linea_simple(doc, "**{{ interventor_tratamiento }} {{ interventor_nombre }}**", size=12.0, space_after_pt=2)
    _add_linea_simple(doc, "S----------------/-----------------D:", size=12.0, space_after_pt=14)
    _add_linea_simple(
        doc,
        "La que suscribe Escribana **{{ escribana_nombre }}**, CUIT **{{ escribana_cuit }}**, CBU: **{{ escribana_cbu }}**, se dirige a Ud. a fin de solicitar tenga a bien ordenar el pago de los gastos y honorarios de la escritura cuyo testimonio se acompaña, perteneciente a: **{{ beneficiarios_con_dni }}** (Expediente N° {{ numero_expediente }} — Escritura N° {{ numero_escritura }}).",
        size=12.0,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=12,
        line_spacing=1.35,
    )
    _add_linea_simple(
        doc,
        "Adjunto nota suscripta por el/la adjudicatario/a, comprobante de gastos y comprobante del CBU a los efectos de efectuar la transferencia bancaria.-",
        size=12.0,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        space_after_pt=16,
        line_spacing=1.35,
    )
    _add_linea_simple(doc, "Sin otro particular, lo saludo atentamente.", size=12.0, space_after_pt=48)
    _add_linea_simple(doc, "_______________________________________", size=11.5, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=2)
    _add_linea_simple(doc, "**Escribana {{ escribana_nombre }}**", size=11.5, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=2)
    _add_linea_simple(doc, "{{ escribana_caracter }}", size=11.0, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after_pt=0)

    out = TEMPLATES_DIR / "nota_invico_cobro.docx"
    doc.save(out)
    return out


# 22. ÍNDICE DE PROTOCOLO (A4 APAISADA, ORDENADO ALFABÉTICAMENTE POR OTORGANTE)
def construir_indice_protocolo() -> Path:
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    _configurar_pagina(doc, w_cm=29.7, h_cm=21.0, t_cm=4.0, b_cm=1.5, l_cm=1.5, r_cm=1.5)
    if doc.paragraphs:
        p0 = doc.paragraphs[0]
        p0._element.getparent().remove(p0._element)

    p_tit = doc.add_paragraph()
    p_tit.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_tit.paragraph_format.space_after = Pt(12)
    r_tit = p_tit.add_run("INDICE PROTOCOLO {{ anio }}")
    r_tit.font.name = "Times New Roman"
    r_tit.font.size = Pt(20)
    r_tit.bold = True

    tabla = doc.add_table(rows=4, cols=6)
    tabla.style = "Table Grid"
    tabla.alignment = WD_TABLE_ALIGNMENT.CENTER

    # Ancho útil apaisado: 29.7 - 1.5 - 1.5 = 26.7 cm
    anchos = [5.8, 5.8, 8.1, 2.4, 2.2, 2.4]
    encabezados = ["OTORGANTE", "A FAVOR DE", "OBJETO", "FECHA", "ESC. Nº", "FOLIO"]
    for idx, (tit, w) in enumerate(zip(encabezados, anchos)):
        c = tabla.rows[0].cells[idx]
        _set_cell_width(c, w)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(tit)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10.5)
        r.bold = True

    tabla.rows[1].cells[0].paragraphs[0].add_run("{%tr for fila in filas %}")

    valores = [
        "{{ fila.otorgante }}",
        "{{ fila.a_favor_de }}",
        "{{ fila.objeto }}",
        "{{ fila.fecha }}",
        "{{ fila.numero_escritura }}",
        "{{ fila.folio }}",
    ]
    for idx, (val, w) in enumerate(zip(valores, anchos)):
        c = tabla.rows[2].cells[idx]
        _set_cell_width(c, w)
        p = c.paragraphs[0]
        if idx >= 3:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(val)
        r.font.name = "Times New Roman"
        r.font.size = Pt(10)

    tabla.rows[3].cells[0].paragraphs[0].add_run("{%tr endfor %}")

    out = TEMPLATES_DIR / "indice_protocolo.docx"
    doc.save(out)
    return out


def construir_todas() -> List[Path]:
    return [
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
        construir_arrendamiento_rural(),
        construir_autorizacion_menor(),
        construir_indice_libro(),
        # Fase 2 — Protocolo e IN.VI.CO.
        construir_escritura_protocolo(),
        construir_certificado_catastro(),
        construir_certificado_rpi(),
        construir_concuerda_testimonio(),
        construir_minuta_rpi(),
        construir_nota_invico_firma(),
        construir_nota_invico_devolucion(),
        construir_nota_invico_entrega_titulo(),
        construir_nota_invico_cobro(),
        construir_indice_protocolo(),
    ]


if __name__ == "__main__":
    for a in construir_todas():
        print(f"Plantilla generada: {a.name}")
