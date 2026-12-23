"""Motor de generación de documentos .docx usando docxtpl sobre las plantillas calibradas."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from docxtpl import DocxTemplate

from backend.app.config import TEMPLATES_DIR
from backend.app.models.schemas import (
    ActaCreate,
    ArchivoGenerado,
    ConfiguracionSistema,
    FotocopiaRequest,
    ModeloComodato,
    ModoImpresionLibro,
    PersonaBase,
    Sexo,
    TipoActa,
    VarianteF08,
)
from backend.app.services.argentine_utils import (
    MESES_ES,
    calcular_cronograma_alquiler,
    calcular_fecha_vencimiento,
    calcular_resumen_arrendamiento,
    dia_a_letras,
    dividir_texto_en_dos_lineas,
    dividir_texto_por_ancho_cm,
    estimar_advertencias_desborde,
    fecha_corta_barra,
    fecha_en_letras_contrato,
    fecha_larga,
    formatear_monto_ar,
    formatear_porcentaje,
    hectareas_en_letras,
    monto_en_letras,
    numero_a_letras,
    periodicidad_ajuste_texto,
    plazo_en_letras,
    quitar_marcadores_negrita,
    redactar_bloque_comparecientes,
    redactar_persona_inline,
    texto_a_richtext_con_negritas,
)


def _slug_archivo(texto: str, max_len: int = 45) -> str:
    limpio = re.sub(r'[<>:"/\\|?*]+', "", texto or "")
    limpio = re.sub(r"\s+", "_", limpio.strip())
    return limpio[:max_len].strip("_") or "sin_nombre"


def _slug_folio(folio: str) -> str:
    """Extrae una clave limpia de la foja de actuación (ej: '“B”00472861' -> 'B00472861')."""
    limpio = re.sub(r"[^A-Za-z0-9]+", "", (folio or "").strip())
    return limpio[:24]


def _resolver_nombre_unico(
    base_rel: Path,
    nombre: str,
    rutas_ocupadas: Optional[Set[str]],
) -> Tuple[str, Path]:
    """Garantiza que la ruta generada nunca pise un archivo ya perteneciente a otra acta."""
    rel = base_rel / nombre
    if not rutas_ocupadas:
        return nombre, rel
    rel_str = str(rel).replace("\\", "/")
    if rel_str not in rutas_ocupadas:
        return nombre, rel
    stem = Path(nombre).stem
    suffix = Path(nombre).suffix
    idx = 2
    while True:
        candidato = f"{stem}_{idx}{suffix}"
        rel_cand = base_rel / candidato
        if str(rel_cand).replace("\\", "/") not in rutas_ocupadas:
            return candidato, rel_cand
        idx += 1


def _render_plantilla(nombre_plantilla: str, contexto: Dict[str, object], destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tpl = DocxTemplate(str(TEMPLATES_DIR / nombre_plantilla))
    tpl.render(contexto)
    tpl.save(str(destino))


def _armar_clausulas_extra_rt(
    texto: Optional[str],
    font_name: str,
    font_size_pt: float,
) -> List[object]:
    """Convierte texto libre de cláusulas adicionales en una lista de párrafos RichText."""
    if not texto or not texto.strip():
        return []
    lineas = [ln.strip() for ln in texto.splitlines() if ln.strip()]
    return [texto_a_richtext_con_negritas(ln, font_name, font_size_pt) for ln in lineas]


def _etiquetas_genero_parte(persona: PersonaBase, rol_base: str) -> Dict[str, str]:
    """Devuelve artículos y sustantivos concordados para contratos (EL/LA, AL/A LA, etc.)."""
    es_f = persona.sexo == Sexo.FEMENINO
    r = rol_base.upper()
    if r == "COMODANTE":
        rol = "COMODANTE"
    elif r == "COMODATARIO":
        rol = "COMODATARIA" if es_f else "COMODATARIO"
    elif r == "LOCADOR":
        rol = "LOCADORA" if es_f else "LOCADOR"
    elif r == "LOCATARIO":
        rol = "LOCATARIA" if es_f else "LOCATARIO"
    elif r == "ARRENDADOR":
        rol = "ARRENDADORA" if es_f else "ARRENDADOR"
    elif r == "ARRENDATARIO":
        rol = "ARRENDATARIA" if es_f else "ARRENDATARIO"
    else:
        rol = r

    return {
        "rol": rol,
        "art": "LA" if es_f else "EL",
        "al": "a LA" if es_f else "al",
        "llamado": "llamada" if es_f else "llamado",
        "denominado": "denominada" if es_f else "denominado",
        "unico": "la única obligada y" if es_f else "el único obligado y",
    }


def _armar_textos_acta(
    acta: ActaCreate,
    cfg: ConfiguracionSistema,
) -> Tuple[Dict[str, object], str, str, List[str]]:
    """Construye el contexto unificado para Certificación + Libro, más resúmenes y advertencias."""
    es_vend_cony = (
        acta.tipo == TipoActa.FORMULARIO_08
        and acta.datos_f08 is not None
        and acta.datos_f08.variante == VarianteF08.VENDEDOR_Y_CONYUGE
    )
    es_menor_aut = (
        acta.tipo == TipoActa.CARTILLA_INGRESO
        and acta.datos_cartilla is not None
        and acta.datos_cartilla.es_menor_con_autorizacion
    )

    texto_comparecientes_marcado = redactar_bloque_comparecientes(
        acta.comparecientes,
        es_vendedor_y_conyuge=es_vend_cony,
        es_menor_con_autorizacion=es_menor_aut,
        con_negritas=True,
    )
    texto_comparecientes_plano = quitar_marcadores_negrita(texto_comparecientes_marcado)
    texto_comparecientes_rt = texto_a_richtext_con_negritas(
        texto_comparecientes_marcado,
        font_name="Times New Roman",
        font_size_pt=10.5,
    )

    # Defaults
    objeto_completo = ""
    cargas_texto = "No corresponde debido a la gratuidad del acto."
    cargas_texto_libro: Optional[str] = None
    contiene_blancos = False
    observaciones = "La presente certificación no juzga sobre el contenido ni la forma del documento anexo."
    resumen_doc = acta.tipo.value

    if acta.tipo == TipoActa.FORMULARIO_08 and acta.datos_f08:
        d = acta.datos_f08
        rodado = "motovehículo" if d.es_moto else "vehículo"
        dom_up = d.dominio.strip().upper()
        marca_up = d.marca.strip().upper()

        if d.incluir_f04 and d.numero_f04:
            objeto_completo = (
                f"Formularios: 08 N° {d.numero_f08.strip()}, de transferencia del {rodado}, "
                f"y Formulario 04 N° {d.numero_f04.strip()}, de solicitud de cambio de radicación "
                f"del {rodado}, Dominio: {dom_up}, Marca: {marca_up}."
            )
            resumen_doc = f"Formulario 08 y 04 ({dom_up})"
        else:
            objeto_completo = (
                f"Formulario 08 N° {d.numero_f08.strip()}, de transferencia del {rodado}, "
                f"Dominio: {dom_up}, Marca: {marca_up}."
            )
            resumen_doc = f"Formulario 08 ({d.variante.value.replace('_', ' ')}) - {dom_up}"

        cargas_texto = (
            "Será retenido por el Registro Nacional de la Propiedad del Automotor, "
            "conforme al artículo 6, Resolución 252/23 DGR."
        )
        contiene_blancos = len(d.rubros_en_blanco) > 0
        rubros_str = "-".join(d.rubros_en_blanco)

        alcance_firma_map = {
            VarianteF08.VENDEDOR: "Se certifica únicamente la firma de la parte vendedora.",
            VarianteF08.COMPRADOR: "Se certifica únicamente la firma de la parte compradora.",
            VarianteF08.VENDEDOR_Y_COMPRADOR: "Se certifica la firma del vendedor y comprador.",
            VarianteF08.VENDEDOR_Y_CONYUGE: "Se certifica únicamente la firma del vendedor y su cónyuge.",
        }
        nota_firma = alcance_firma_map[d.variante]
        if d.incluir_f04 and d.numero_f04:
            rubros_04 = "-".join(d.rubros_blanco_f04)
            observaciones = f"Rubros en Blanco: Formulario 08: {rubros_str}, y Formulario 04: {rubros_04}. {nota_firma} Conste."
        else:
            observaciones = f"Rubros en Blanco: {rubros_str}. {nota_firma} Conste."

    elif acta.tipo == TipoActa.COMODATO and acta.datos_contrato:
        c = acta.datos_contrato
        plazo_txt = f"{c.plazo_meses} meses" if c.plazo_meses < 24 or c.plazo_meses % 12 != 0 else f"{c.plazo_meses // 12:02d} AÑOS"
        destino_corto = f" ({c.destino})" if c.destino else ""
        adrema_txt = f", Adrema {c.adrema.strip()}" if c.adrema else ""
        objeto_completo = (
            f"Contrato de Comodato de un inmueble ubicado en {c.direccion_inmueble.strip()} "
            f"de la ciudad de {c.localidad_inmueble.strip()}{adrema_txt}, duración {plazo_txt}{destino_corto}, (gratuito)."
        )
        resumen_doc = f"Contrato de Comodato ({c.direccion_inmueble.strip()})"
        cargas_texto = "No corresponde, debido a la gratuidad del acto."
        contiene_blancos = False
        if c.no_es_de_autoria:
            observaciones += " Se aclara que el documento contrato no fue redactado por la escribana certificante (no es de autoría de la escribana). Conste."
        else:
            observaciones += " Conste."

    elif acta.tipo in (TipoActa.LOCACION_VIVIENDA, TipoActa.LOCACION_COMERCIAL) and acta.datos_contrato:
        c = acta.datos_contrato
        tipo_loc = "Contrato de Locación Comercial" if acta.tipo == TipoActa.LOCACION_COMERCIAL else "Contrato de Locación de inmueble"
        canon_fmt = formatear_monto_ar(c.canon_mensual or 0)
        adv, adj, _ = periodicidad_ajuste_texto(c.ajuste_cada_meses)
        adrema_txt = f"; Adrema {c.adrema.strip()}" if c.adrema else ""

        crono = calcular_cronograma_alquiler(
            canon_inicial=c.canon_mensual or 0,
            plazo_meses=c.plazo_meses,
            fecha_inicio=c.fecha_inicio,
            ajuste_cada_meses=c.ajuste_cada_meses,
            indice_ajuste=c.indice_ajuste,
            porcentaje_fijo=c.porcentaje_aumento_fijo,
        )

        if crono["es_porcentaje_fijo"] and c.porcentaje_aumento_fijo:
            pct_str = formatear_porcentaje(c.porcentaje_aumento_fijo)
            objeto_completo = (
                f"{tipo_loc} ubicado en {c.direccion_inmueble.strip()} de la localidad de {c.localidad_inmueble.strip()}, "
                f"duración {c.plazo_meses} meses{adrema_txt}. Precio {canon_fmt} por mes con incremento del {pct_str} {adj}; "
                f"Precio Total {formatear_monto_ar(float(crono['total_contrato']))}."
            )
        elif c.indice_ajuste == "SIN_AUMENTO":
            objeto_completo = (
                f"{tipo_loc} ubicado en {c.direccion_inmueble.strip()} de la localidad de {c.localidad_inmueble.strip()}, "
                f"precio {canon_fmt} por mes fijo; duración {c.plazo_meses} meses; "
                f"Precio Total {formatear_monto_ar(float(crono['total_contrato']))}{adrema_txt}."
            )
        else:
            objeto_completo = (
                f"{tipo_loc} ubicado en {c.direccion_inmueble.strip()} de la localidad de {c.localidad_inmueble.strip()}, "
                f"precio {canon_fmt} por mes durante los primeros {c.ajuste_cada_meses} meses iniciales; "
                f"se ajustará {adv} según {c.indice_ajuste}; duración {c.plazo_meses} meses{adrema_txt}."
            )

        resumen_doc = f"{tipo_loc} ({c.direccion_inmueble.strip()})"

        # Retención D.G.R. Corrientes: si no se indicó manualmente, se calcula automáticamente al 1% del total del contrato
        dgr_monto = (
            c.sellado_dgr_monto
            if (c.sellado_dgr_monto is not None and c.sellado_dgr_monto > 0)
            else float(crono["retencion_dgr"])
        )
        if dgr_monto > 0:
            cargas_texto = (
                f"Se retiene la suma de {formatear_monto_ar(dgr_monto)}, conforme a las normas legales vigentes, "
                f"para ser abonado a cuenta de la D.G.R. Corrientes, dentro del plazo legal."
            )
            cargas_texto_libro = (
                f"Se retiene la suma de {formatear_monto_ar(dgr_monto)}, conforme a las normas legales vigentes."
            )
        else:
            cargas_texto = "Impuesto de Sellos conforme normativa vigente de D.G.R. Corrientes."

        contiene_blancos = False
        extras = []
        if c.sellado_ya_pagado:
            extras.append("Impuesto de Sellos: se adjunta comprobante de pago.")
        if c.no_es_de_autoria:
            extras.append("Se aclara que el contrato no es de autoría de la escribana certificante.")
        observaciones = " ".join([observaciones] + extras + ["Conste."])

    elif acta.tipo == TipoActa.ARRENDAMIENTO_RURAL and acta.datos_arrendamiento:
        ar = acta.datos_arrendamiento
        sup_corta = (
            ar.superficie_texto.strip()
            if ar.superficie_texto and ar.superficie_texto.strip()
            else f"{ar.hectareas:g} hectáreas aproximadamente"
        )
        mens_txt = f"; individualizado en {ar.mensura_parcela.strip()}" if ar.mensura_parcela else ""
        adrema_txt = f", Adrema {ar.adrema.strip()}" if ar.adrema else ""

        res_ar = calcular_resumen_arrendamiento(
            hectareas=ar.hectareas,
            plazo_anios=ar.plazo_anios,
            modalidad_precio=ar.modalidad_precio,
            monto_pesos=ar.monto_pesos,
            ajuste_indice=ar.ajuste_indice,
            porcentaje_fijo=ar.porcentaje_aumento_fijo,
            cantidad_unidad=ar.cantidad_unidad,
            precio_referencia_unidad=ar.precio_referencia_unidad,
        )
        total_ar = float(res_ar["total_contrato"])

        if ar.modalidad_precio == "pesos_anual":
            precio_resumen = f"Precio {formatear_monto_ar(ar.monto_pesos or 0)} por año"
            if ar.ajuste_indice == "PORCENTAJE_FIJO" and ar.porcentaje_aumento_fijo:
                precio_resumen += f", con incremento anual del {formatear_porcentaje(ar.porcentaje_aumento_fijo)}"
            elif ar.ajuste_indice in ("IPC", "ICL"):
                precio_resumen += f", con ajuste anual según {ar.ajuste_indice}"
        elif ar.modalidad_precio == "pesos_mensual":
            precio_resumen = f"Precio {formatear_monto_ar(ar.monto_pesos or 0)} por mes"
        elif ar.modalidad_precio == "kg_novillo":
            kg = ar.cantidad_unidad or 1
            pr = formatear_monto_ar(ar.precio_referencia_unidad or 0)
            precio_resumen = f"Precio equivalente a {kg:g} kg de novillo (precio ref. {pr}/kg) por hectárea por mes"
        else:
            lts = ar.cantidad_unidad or 0
            prod = ar.producto_referencia or "gasoil"
            precio_resumen = f"Precio equivalente a {lts:g} litros de {prod} por hectárea anual"

        total_txt = f". Precio Total {formatear_monto_ar(total_ar)}" if total_ar > 0 else ""
        anios_txt = "1 año" if ar.plazo_anios == 1 else f"{ar.plazo_anios} años"
        objeto_completo = (
            f"Contrato de Arrendamiento Rural de una fracción de campo ubicada en {ar.ubicacion_campo.strip()}"
            f"{mens_txt}, constante de {sup_corta}{adrema_txt}. Duración: {anios_txt}. {precio_resumen}{total_txt}."
        )
        resumen_doc = f"Contrato de Arrendamiento Rural ({sup_corta})"

        dgr_monto = (
            ar.sellado_dgr_monto
            if (ar.sellado_dgr_monto is not None and ar.sellado_dgr_monto > 0)
            else float(res_ar["retencion_dgr"])
        )
        if dgr_monto > 0:
            cargas_texto = (
                f"Se retiene la suma de {formatear_monto_ar(dgr_monto)}, conforme a las normas legales vigentes, "
                f"para ser abonado a cuenta de la D.G.R. Corrientes, dentro del plazo legal."
            )
            cargas_texto_libro = (
                f"Se retiene la suma de {formatear_monto_ar(dgr_monto)}, conforme a las normas legales vigentes."
            )
        else:
            cargas_texto = "Impuesto de Sellos conforme normativa vigente de D.G.R. Corrientes."

        contiene_blancos = False
        extras = []
        if ar.sellado_ya_pagado:
            extras.append("Impuesto de Sellos: se adjunta comprobante de pago.")
        if ar.no_es_de_autoria:
            extras.append("Se aclara que el contrato no es de autoría de la escribana certificante.")
        observaciones = " ".join([observaciones] + extras + ["Conste."])

    elif acta.tipo == TipoActa.CARTILLA_INGRESO and acta.datos_cartilla:
        dc = acta.datos_cartilla
        if dc.descripcion_documento and dc.descripcion_documento.strip():
            objeto_completo = dc.descripcion_documento.strip()
        else:
            objeto_completo = (
                f"Cartilla de Inscripción para ingreso {acta.fecha.year} “{dc.promocion_texto}” "
                f"para Aspirantes a {dc.institucion} año {dc.anio_ingreso} y Declaración Jurada sobre Historia Médica."
            )
        if dc.es_menor_con_autorizacion:
            objeto_completo = objeto_completo.rstrip(".") + " y Autorización parental."
            # Buscar acta de nacimiento en el menor
            actas_nac = [c.acta_nacimiento_texto for c in acta.comparecientes if c.acta_nacimiento_texto]
            if actas_nac:
                observaciones += f" Acreditación del Vínculo: {actas_nac[0].strip()}."
        resumen_doc = f"Cartilla de Inscripción ({dc.institucion})"
        cargas_texto = "No corresponde debido a la gratuidad del acto."
        contiene_blancos = False
        observaciones += " Conste."

    elif acta.datos_otro:
        do = acta.datos_otro
        objeto_completo = do.descripcion_objeto.strip()
        resumen_doc = do.titulo_documento.strip()
        cargas_texto = do.cargas_fiscales.strip()
        contiene_blancos = do.contiene_blancos
        if do.observaciones_extra:
            observaciones = f"{observaciones} {do.observaciones_extra.strip()} Conste."
        else:
            observaciones += " Conste."

    if acta.observaciones_adicionales and acta.observaciones_adicionales.strip():
        observaciones = f"{observaciones} {acta.observaciones_adicionales.strip()}"

    # Dividir limpiamente sin partir palabras a la mitad
    objeto_l1, objeto_l2 = dividir_texto_en_dos_lineas(objeto_completo, 35)
    cargas_l1, cargas_l2 = dividir_texto_en_dos_lineas(cargas_texto, 58)
    # Celda de 3.84 cm (10.5 pt) en Libro tras "relacionado/s": 3.68 cm útiles evitan pisar el texto y desbordar
    cargas_lib_l1, cargas_lib_l2 = dividir_texto_por_ancho_cm(
        cargas_texto_libro or cargas_texto, ancho_max_cm=3.68, font_size_pt=10.5, fallback_max_chars=21
    )
    # Hoja Verde: celda de 8.25 cm a 10.5 pt (8.10 cm útiles -> incluye "contenido" en la línea superior)
    obs_l1, obs_l2 = dividir_texto_por_ancho_cm(
        observaciones, ancho_max_cm=8.10, font_size_pt=10.5, fallback_max_chars=53
    )
    # Libro: celda de 9.34 cm a 10.5 pt tras "de la Resolución Nº 82/2009)." (9.15 cm útiles)
    obs_lib_l1, obs_lib_l2 = dividir_texto_por_ancho_cm(
        observaciones, ancho_max_cm=9.15, font_size_pt=10.5, fallback_max_chars=58
    )

    otorgantes_resumen = ", ".join(
        f"{c.persona.apellido.strip().title()} {c.persona.nombre.strip().title()}"
        for c in acta.comparecientes
    )

    advertencias = estimar_advertencias_desborde(texto_comparecientes_plano, objeto_completo, observaciones)

    # En el Libro, el nombre de la escribana va en negrita y el carácter normal (como el original)
    esc_l1_str = cfg.escribana_caracter_libro_l1
    if cfg.escribana_nombre in esc_l1_str:
        esc_l1_marcado = esc_l1_str.replace(cfg.escribana_nombre, f"**{cfg.escribana_nombre}**", 1)
    else:
        esc_l1_marcado = f"**{esc_l1_str}**"
    esc_libro_l1_rt = texto_a_richtext_con_negritas(
        esc_l1_marcado,
        font_name="Times New Roman",
        font_size_pt=11.0,
    )

    contexto: Dict[str, object] = {
        "acta_numero": str(acta.numero_acta),
        "folio_letras": numero_a_letras(acta.numero_acta),
        "libro": acta.libro.strip().upper(),
        "ciudad_linea1": f"{cfg.ciudad_defecto}, Departamento de {cfg.departamento_defecto},",
        "ciudad_linea2": f"Provincia de {cfg.provincia_defecto}",
        "ciudad_corta": f"{cfg.ciudad_defecto},",
        "departamento_texto": f"Departamento de {cfg.departamento_defecto},",
        "fecha_larga": fecha_larga(acta.fecha),
        "dia_letras": dia_a_letras(acta.fecha.day),
        "mes_letras": MESES_ES[acta.fecha.month],
        "anio": str(acta.fecha.year),
        "escribana_nombre": cfg.escribana_nombre,
        "escribana_caracter": cfg.escribana_caracter,
        "escribana_libro_l1": esc_libro_l1_rt,
        "escribana_libro_l2": cfg.escribana_caracter_libro_l2,
        "sede_linea1": cfg.sede_calle_linea1,
        "sede_linea2": cfg.sede_calle_linea2,
        "sede_libro": cfg.sede_libro,
        "texto_comparecientes": texto_comparecientes_rt,
        "objeto_linea1": objeto_l1,
        "objeto_linea2": objeto_l2,
        "ejemplares": str(acta.ejemplares),
        "contiene_blancos_si_no": "sí" if contiene_blancos else "no",
        "contiene_blancos_alcance": "parcialmente" if contiene_blancos else "totalmente",
        "cargas_linea1": cargas_l1,
        "cargas_linea2": cargas_l2,
        "cargas_libro_l1": cargas_lib_l1,
        "cargas_libro_l2": cargas_lib_l2,
        "obs_linea1": obs_l1,
        "obs_linea2": obs_l2,
        "obs_libro_linea1": obs_lib_l1,
        "obs_libro_linea2": obs_lib_l2,
        "observaciones_libro": observaciones,
        "folio_actuacion": acta.folio_actuacion.strip(),
        "lugar_y_fecha_pie": f"{cfg.ciudad_defecto}, {cfg.provincia_defecto}, {fecha_larga(acta.fecha)}.-",
    }

    return contexto, otorgantes_resumen, resumen_doc, advertencias


def generar_documentos_acta(
    acta: ActaCreate,
    cfg: ConfiguracionSistema,
    documentos_root: Path,
    solo_tipos: Optional[Set[str]] = None,
    rutas_ocupadas: Optional[Set[str]] = None,
) -> Tuple[List[ArchivoGenerado], str, str, List[str]]:
    """Genera los .docx de un Acta dentro de la carpeta de Google Drive.

    Si `solo_tipos` se indica, únicamente se generan/sobrescriben los documentos
    cuyo `tipo_archivo` esté incluido en ese conjunto, dejando intactos los demás.
    Si `rutas_ocupadas` se indica, nunca sobrescribe un .docx perteneciente a otra acta.
    """
    contexto, otorgantes_resumen, resumen_doc, advertencias = _armar_textos_acta(acta, cfg)
    anio_str = str(acta.fecha.year)
    libro_slug = _slug_archivo(acta.libro, 10)
    slug_personas = _slug_archivo(otorgantes_resumen, 36)
    slug_tipo = _slug_archivo(acta.tipo.value, 20)
    folio_slug = _slug_folio(acta.folio_actuacion)
    prefijo = f"Acta_{acta.numero_acta:03d}_{slug_tipo}_{slug_personas}"

    ocupadas: Set[str] = {r.replace("\\", "/") for r in (rutas_ocupadas or set())}
    generados: List[ArchivoGenerado] = []

    def debe_generar(tipo_archivo: str) -> bool:
        return solo_tipos is None or tipo_archivo in solo_tipos

    def registrar(etiqueta: str, subcarpeta: str, nombre: str, tipo_archivo: str, plantilla: str, ctx: Dict[str, object]):
        if not debe_generar(tipo_archivo):
            return
        nombre_final, rel = _resolver_nombre_unico(Path(anio_str) / subcarpeta, nombre, ocupadas)
        rel_str = str(rel).replace("\\", "/")
        destino = documentos_root / rel
        _render_plantilla(plantilla, ctx, destino)
        ocupadas.add(rel_str)
        generados.append(
            ArchivoGenerado(
                etiqueta=etiqueta,
                nombre_archivo=nombre_final,
                ruta_relativa=rel_str,
                tipo_archivo=tipo_archivo,
            )
        )

    # 1. Hoja de Certificación de Firma (A4) — siempre se genera (con N° de Foja para no pisar otras hojas del mismo Acta)
    nombre_cert = (
        f"{prefijo}_Foja_{folio_slug}_Certificacion.docx"
        if folio_slug
        else f"{prefijo}_Certificacion.docx"
    )
    registrar(
        "Hoja de Certificación (A4)",
        f"Certificaciones/Libro_{libro_slug}",
        nombre_cert,
        "certificacion",
        "certificacion_firma.docx",
        contexto,
    )

    # 2. Hoja de Libro de Requerimientos (solo si `generar_libro` está activo)
    if acta.generar_libro:
        if cfg.modo_impresion_libro in (ModoImpresionLibro.UNA_PASADA, ModoImpresionLibro.AMBOS):
            registrar(
                "Libro de Requerimientos (Completo)",
                f"Libro/Libro_{libro_slug}",
                f"{prefijo}_Libro_Completo.docx",
                "libro_completo",
                "libro_completo.docx",
                contexto,
            )

        if cfg.modo_impresion_libro in (ModoImpresionLibro.DOS_PASADAS, ModoImpresionLibro.AMBOS):
            registrar(
                "Libro — Pasada 1: Solo Cuerpo (sin cabecera)",
                f"Libro/Libro_{libro_slug}/Dos_Pasadas",
                f"{prefijo}_Libro_Pasada1_SoloCuerpo.docx",
                "certificacion_cuerpo",
                "certificacion_solo_cuerpo.docx",
                contexto,
            )
            registrar(
                "Libro — Pasada 2: Cabecera y 2da Página",
                f"Libro/Libro_{libro_slug}/Dos_Pasadas",
                f"{prefijo}_Libro_Pasada2_CabeceraPie.docx",
                "libro_cabecera",
                "libro_cabecera_pie.docx",
                contexto,
            )

    # 3. Contrato de Comodato o Locación (si corresponde)
    if (
        debe_generar("contrato")
        and acta.tipo in (TipoActa.COMODATO, TipoActa.LOCACION_VIVIENDA, TipoActa.LOCACION_COMERCIAL)
        and acta.datos_contrato
        and acta.datos_contrato.generar_contrato_docx
        and len(acta.comparecientes) >= 2
    ):
        c = acta.datos_contrato
        fecha_fin = c.fecha_fin or calcular_fecha_vencimiento(c.fecha_inicio, c.plazo_meses)
        p1 = acta.comparecientes[0].persona
        p2 = acta.comparecientes[1].persona

        if acta.tipo == TipoActa.COMODATO:
            g1 = _etiquetas_genero_parte(p1, "COMODANTE")
            g2 = _etiquetas_genero_parte(p2, "COMODATARIO")
            es_comercial = "comercial" in (c.destino or "").lower() or "local" in (c.destino or "").lower()
            contacto_partes = []
            if p2.email:
                contacto_partes.append(f"correo {p2.email}")
            if p2.telefono:
                contacto_partes.append(f"celular/WhatsApp {p2.telefono}")

            es_la_unica = c.modelo_comodato == ModeloComodato.LA_UNICA
            fuente_c = "Arial" if es_la_unica else "Times New Roman"
            tam_c = 11.0 if es_la_unica else 11.5

            ctx_contrato = {
                "ciudad": cfg.ciudad_defecto,
                "departamento": cfg.departamento_defecto,
                "provincia": cfg.provincia_defecto,
                "fecha_en_letras": fecha_en_letras_contrato(acta.fecha),
                "comodante_texto": texto_a_richtext_con_negritas(
                    redactar_persona_inline(p1, con_negritas=True), fuente_c, tam_c
                ),
                "comodatario_texto": texto_a_richtext_con_negritas(
                    redactar_persona_inline(p2, con_negritas=True), fuente_c, tam_c
                ),
                "comodante_rol": g1["rol"],
                "comodante_art": g1["art"],
                "comodante_al": g1["al"],
                "comodante_llamado": g1["llamado"],
                "comodatario_rol": g2["rol"],
                "comodatario_art": g2["art"],
                "comodatario_al": g2["al"],
                "comodatario_llamado": g2["llamado"],
                "comodatario_unico": g2["unico"],
                "direccion_inmueble": c.direccion_inmueble.strip(),
                "localidad_inmueble": c.localidad_inmueble.strip(),
                "adrema": (c.adrema or "").strip(),
                "descripcion_ambientes": (c.descripcion_ambientes or "").strip(),
                "inventario_muebles": (c.inventario_muebles or "").strip(),
                "plazo_letras": plazo_en_letras(c.plazo_meses),
                "fecha_inicio_larga": fecha_larga(c.fecha_inicio),
                "fecha_fin_larga": fecha_larga(fecha_fin),
                "fecha_inicio_barra": fecha_corta_barra(c.fecha_inicio),
                "fecha_fin_barra": fecha_corta_barra(fecha_fin),
                "preaviso_dias": str(c.preaviso_dias_comodato),
                "destino": c.destino.strip(),
                "servicios_a_cargo": c.servicios_a_cargo.strip(),
                "multa_diaria_letras": monto_en_letras(c.multa_diaria_comodato),
                "pintado_a_nuevo": c.pintado_a_nuevo,
                "capacidad_maxima_personas": c.capacidad_maxima_personas,
                "comodatario_contacto": " y ".join(contacto_partes),
                "es_comercial": es_comercial,
                "clausulas_extra": _armar_clausulas_extra_rt(c.clausula_extra, fuente_c, tam_c),
                "ejemplares_letras": numero_a_letras(acta.ejemplares),
            }
            plantilla_c = (
                "comodato_la_unica.docx"
                if c.modelo_comodato == ModeloComodato.LA_UNICA
                else "comodato_estandar.docx"
            )
            registrar(
                "Contrato de Comodato",
                "Contratos/Comodatos",
                f"{prefijo}_Contrato_Comodato.docx",
                "contrato",
                plantilla_c,
                ctx_contrato,
            )
        else:
            g1 = _etiquetas_genero_parte(p1, "LOCADOR")
            g2 = _etiquetas_genero_parte(p2, "LOCATARIO")
            garante = acta.comparecientes[2] if len(acta.comparecientes) >= 3 else None
            adv, adj, ini_let = periodicidad_ajuste_texto(c.ajuste_cada_meses)
            crono = calcular_cronograma_alquiler(
                canon_inicial=c.canon_mensual or 0,
                plazo_meses=c.plazo_meses,
                fecha_inicio=c.fecha_inicio,
                ajuste_cada_meses=c.ajuste_cada_meses,
                indice_ajuste=c.indice_ajuste,
                porcentaje_fijo=c.porcentaje_aumento_fijo,
            )
            if crono["es_porcentaje_fijo"] and c.porcentaje_aumento_fijo:
                pct_str = formatear_porcentaje(c.porcentaje_aumento_fijo)
                texto_ajuste = (
                    f", el mismo sufrirá un incremento del {pct_str} {adv}, quedando de la siguiente manera: "
                    f"{crono['detalle_texto']}."
                )
            elif c.indice_ajuste == "SIN_AUMENTO":
                texto_ajuste = ", fijo e inamovible durante toda la vigencia del presente contrato."
            else:
                texto_ajuste = (
                    f", durante los primeros {ini_let} meses iniciales de locación. El canon locativo mensual se ajustará "
                    f"{adv}, conforme al artículo 1199 del Código Civil y Comercial de la Nación modificado por el artículo 257 "
                    f"del DNU N° 70/2023, según el índice {c.indice_ajuste}; para ello {g1['art']} {g1['rol']} realizará el cálculo "
                    f"indexatorio con una anticipación no menor a cinco (5) días al vencimiento de cada período {adj} del contrato, "
                    f"informando el nuevo valor {g2['al']} {g2['rol']} en el domicilio objeto de este contrato o vía WhatsApp."
                )

            ctx_loc = {
                "ciudad": cfg.ciudad_defecto,
                "departamento": cfg.departamento_defecto,
                "provincia": cfg.provincia_defecto,
                "fecha_en_letras": fecha_en_letras_contrato(acta.fecha),
                "locador_texto": texto_a_richtext_con_negritas(
                    redactar_persona_inline(p1, con_negritas=True), "Times New Roman", 11.0
                ),
                "locatario_texto": texto_a_richtext_con_negritas(
                    redactar_persona_inline(p2, con_negritas=True), "Times New Roman", 11.0
                ),
                "locador_rol": g1["rol"],
                "locador_art": g1["art"],
                "locador_al": g1["al"],
                "locador_denominado": g1["denominado"],
                "locatario_rol": g2["rol"],
                "locatario_art": g2["art"],
                "locatario_al": g2["al"],
                "locatario_denominado": g2["denominado"],
                "direccion_inmueble": c.direccion_inmueble.strip(),
                "localidad_inmueble": c.localidad_inmueble.strip(),
                "manzana_lote": (c.manzana_lote or "").strip(),
                "adrema": (c.adrema or "").strip(),
                "descripcion_ambientes": (c.descripcion_ambientes or "").strip(),
                "inventario_muebles": (c.inventario_muebles or "").strip(),
                "canon_letras": monto_en_letras(c.canon_mensual or 0),
                "texto_clausula_segunda_ajuste": texto_ajuste,
                "forma_pago": c.forma_pago.strip(),
                "plazo_letras": plazo_en_letras(c.plazo_meses),
                "fecha_inicio_larga": fecha_larga(c.fecha_inicio),
                "fecha_fin_larga": fecha_larga(fecha_fin),
                "destino": c.destino.strip(),
                "servicios_a_cargo": c.servicios_a_cargo.strip(),
                "tiene_garante": garante is not None,
                "garante_texto": texto_a_richtext_con_negritas(
                    redactar_persona_inline(garante.persona, con_negritas=True), "Times New Roman", 11.0
                ) if garante else "",
                "recibo_sueldo_garante": (garante.recibo_sueldo_garante or "").strip() if garante else "",
                "en_venta_clausula": c.en_venta_clausula,
                "clausulas_extra": _armar_clausulas_extra_rt(c.clausula_extra, "Times New Roman", 11.0),
                "ejemplares_letras": numero_a_letras(acta.ejemplares),
            }
            es_com = acta.tipo == TipoActa.LOCACION_COMERCIAL
            registrar(
                "Contrato de Locación Comercial" if es_com else "Contrato de Locación de Vivienda",
                "Contratos/Comerciales" if es_com else "Contratos/Viviendas",
                f"{prefijo}_Contrato_Locacion.docx",
                "contrato",
                "locacion_comercial.docx" if es_com else "locacion_vivienda.docx",
                ctx_loc,
            )

    # 3B. Contrato de Arrendamiento Rural (Ley 13.246)
    if (
        debe_generar("contrato")
        and acta.tipo == TipoActa.ARRENDAMIENTO_RURAL
        and acta.datos_arrendamiento
        and acta.datos_arrendamiento.generar_contrato_docx
        and len(acta.comparecientes) >= 2
    ):
        ar = acta.datos_arrendamiento
        fecha_fin = ar.fecha_fin or calcular_fecha_vencimiento(ar.fecha_inicio, ar.plazo_anios * 12)
        p1 = acta.comparecientes[0].persona
        p2 = acta.comparecientes[1].persona
        g1 = _etiquetas_genero_parte(p1, "ARRENDADOR")
        g2 = _etiquetas_genero_parte(p2, "ARRENDATARIO")
        es_ganadera = ar.tipo_explotacion == "ganadera"

        sup_desc = (
            ar.superficie_texto.strip()
            if ar.superficie_texto and ar.superficie_texto.strip()
            else f"{hectareas_en_letras(ar.hectareas)} aproximadamente"
        )
        anios_let = (
            "UN (1) AÑO"
            if ar.plazo_anios == 1
            else f"{numero_a_letras(ar.plazo_anios).upper()} ({ar.plazo_anios}) AÑOS"
        )

        # Cláusula SEGUNDA — Destino
        if ar.destino_detalle and ar.destino_detalle.strip():
            txt_destino = ar.destino_detalle.strip()
        elif es_ganadera:
            txt_destino = (
                f"El campo será destinado por {g2['art']} {g2['rol']} para la explotación ganadera y el cuidado y atención "
                f"de animales bovinos, pudiendo las partes de común acuerdo combinar otro destino agropecuario."
            )
        elif ar.tipo_explotacion == "mixta":
            txt_destino = (
                f"El predio arrendado será destinado por {g2['art']} {g2['rol']} para la explotación agropecuaria mixta "
                f"(agrícola, hortícola y/o ganadera)."
            )
        else:
            txt_destino = (
                f"El predio arrendado será destinado por {g2['art']} {g2['rol']} para la producción de cultivos agrícolas "
                f"en general y especialmente producción hortícola"
            )
            if ar.permite_perforaciones_tendaleros:
                txt_destino += ", pudiendo efectuar perforaciones, construir tendaleros plásticos y demás construcciones indispensables para el cumplimiento de su objeto."
            else:
                txt_destino += "."

        # Cláusula CUARTA — Precio y ajuste
        res_ar = calcular_resumen_arrendamiento(
            hectareas=ar.hectareas,
            plazo_anios=ar.plazo_anios,
            modalidad_precio=ar.modalidad_precio,
            monto_pesos=ar.monto_pesos,
            ajuste_indice=ar.ajuste_indice,
            porcentaje_fijo=ar.porcentaje_aumento_fijo,
            cantidad_unidad=ar.cantidad_unidad,
            precio_referencia_unidad=ar.precio_referencia_unidad,
        )
        mes_pago = (ar.mes_pago_anual or MESES_ES[ar.fecha_inicio.month]).strip().upper()
        recibo_acto = (
            " En este acto se abona el primer período, sirviendo el presente de formal y eficaz recibo y carta de pago."
            if ar.abona_primer_periodo_en_acto
            else ""
        )

        if ar.modalidad_precio == "pesos_anual":
            txt_precio = (
                f"El precio del arrendamiento se establece en la suma de {monto_en_letras(ar.monto_pesos or 0)} POR AÑO, "
                f"abonado por año adelantado en el mes de {mes_pago} de cada año.{recibo_acto}"
            )
            if ar.ajuste_indice == "PORCENTAJE_FIJO" and ar.porcentaje_aumento_fijo:
                txt_precio += (
                    f" AJUSTE ANUAL: A partir del segundo año el canon anual sufrirá un incremento del "
                    f"{formatear_porcentaje(ar.porcentaje_aumento_fijo)} anual ({res_ar['detalle_tramos']})."
                )
            elif ar.ajuste_indice in ("IPC", "ICL"):
                fuente_ind = "los índices de inflación que arroje el INDEC (IPC)" if ar.ajuste_indice == "IPC" else "el Índice de Contratos de Locación (ICL)"
                txt_precio += f" AJUSTE ANUAL: Para los años subsiguientes el canon anual se actualizará anualmente conforme a {fuente_ind}."
        elif ar.modalidad_precio == "pesos_mensual":
            adv, adj, _ = periodicidad_ajuste_texto(ar.ajuste_cada_meses)
            txt_precio = (
                f"El precio del arrendamiento se fija en la suma de {monto_en_letras(ar.monto_pesos or 0)} por mes, "
                f"abonado por mes adelantado del 01 al 10 de cada mes.{recibo_acto}"
            )
            if ar.ajuste_indice == "PORCENTAJE_FIJO" and ar.porcentaje_aumento_fijo:
                txt_precio += f" El canon se incrementará en un {formatear_porcentaje(ar.porcentaje_aumento_fijo)} {adv}."
            elif ar.ajuste_indice in ("IPC", "ICL"):
                txt_precio += f" El canon se ajustará {adv} según el índice {ar.ajuste_indice}."
        elif ar.modalidad_precio == "kg_novillo":
            kg = ar.cantidad_unidad or 1.0
            pr_kg = formatear_monto_ar(ar.precio_referencia_unidad or 0)
            txt_precio = (
                f"El precio del arrendamiento se fija de acuerdo al valor de mercado equivalente a {kg:g} kg de Novillo "
                f"(valor de referencia al día de hoy: {pr_kg} por kg) por hectárea por mes, abonado por mes adelantado "
                f"entre los días 01 al 10 de cada mes en el domicilio de {g1['art']} {g1['rol']} o donde este indique.{recibo_acto}"
            )
        else:
            lts = ar.cantidad_unidad or 0.0
            lts_tot = round(lts * ar.hectareas, 2)
            prod = (ar.producto_referencia or "SHELL V-POWER DIESEL").strip()
            txt_precio = (
                f"El precio del arrendamiento se pacta por períodos anuales en una suma equivalente al valor de "
                f"{lts:g} litros de combustible {prod} por hectárea, haciendo un total de {lts_tot:g} litros anuales "
                f"según cotización oficial vigente al día hábil anterior a la fecha de pago, abonado en el mes de {mes_pago} de cada año.{recibo_acto}"
            )

        txt_mora = (
            "un interés punitorio equivalente al dos por ciento (2%) mensual sobre el monto adeudado"
            if es_ganadera
            else "una multa penal diaria del uno por ciento (1%) sobre el monto del arrendamiento adeudado"
        )
        txt_mejoras = (
            f"{g2['art']} {g2['rol']} queda facultado/a a efectuar las mejoras necesarias para la explotación ganadera, "
            f"pudiendo retirarlas al finalizar el contrato salvo aquellas fijas a la propiedad (alambrados, aguadas, etc.)."
            if es_ganadera
            else "En caso de autorizarse por escrito la realización de mejoras, las partes indicarán si serán objeto de compensación o si quedarán en beneficio de la propiedad."
        )

        ctx_ar = {
            "ciudad": cfg.ciudad_defecto,
            "departamento": cfg.departamento_defecto,
            "provincia": cfg.provincia_defecto,
            "fecha_en_letras": fecha_en_letras_contrato(acta.fecha),
            "arrendador_texto": texto_a_richtext_con_negritas(
                redactar_persona_inline(p1, con_negritas=True), "Times New Roman", 11.5
            ),
            "arrendatario_texto": texto_a_richtext_con_negritas(
                redactar_persona_inline(p2, con_negritas=True), "Times New Roman", 11.5
            ),
            "arrendador_rol": g1["rol"],
            "arrendador_art": g1["art"],
            "arrendador_llamado": g1["llamado"],
            "arrendatario_rol": g2["rol"],
            "arrendatario_art": g2["art"],
            "arrendatario_denominado": g2["denominado"],
            "arrendatario_unico": g2["unico"],
            "ubicacion_campo": ar.ubicacion_campo.strip(),
            "mensura_parcela": (ar.mensura_parcela or "").strip(),
            "superficie_descripcion": sup_desc,
            "linderos": (ar.linderos or "").strip(),
            "adrema": (ar.adrema or "").strip(),
            "es_ganadera": es_ganadera,
            "texto_clausula_destino": txt_destino,
            "plazo_anios_letras": anios_let,
            "fecha_inicio_larga": fecha_larga(ar.fecha_inicio),
            "fecha_fin_larga": fecha_larga(fecha_fin),
            "texto_clausula_precio": txt_precio,
            "texto_clausula_mora": txt_mora,
            "texto_clausula_mejoras": txt_mejoras,
            "incluye_bajada_luz": ar.incluye_bajada_luz,
            "clausula_extra": (ar.clausula_extra or "").strip(),
            "clausulas_extra": _armar_clausulas_extra_rt(ar.clausula_extra, "Times New Roman", 11.5),
            "ejemplares_letras": numero_a_letras(acta.ejemplares),
        }
        registrar(
            "Contrato de Arrendamiento Rural",
            "Contratos/Arrendamientos",
            f"{prefijo}_Contrato_Arrendamiento.docx",
            "contrato",
            "arrendamiento_rural.docx",
            ctx_ar,
        )

    # 4. Constancia de Tenencia en Trámite (opcional en Formulario 08)
    if (
        debe_generar("constancia")
        and acta.tipo == TipoActa.FORMULARIO_08
        and acta.datos_f08
        and acta.datos_f08.generar_constancia_tramite
    ):
        d = acta.datos_f08
        # Elegir comprador si existe, sino el primer compareciente
        comp = next(
            (c for c in acta.comparecientes if "COMPRADOR" in c.rol.upper()),
            acta.comparecientes[0],
        )
        ctx_const = {
            "escribana_nombre": cfg.escribana_nombre,
            "sede_completa": cfg.sede_completa,
            "telefono": cfg.telefono,
            "email": cfg.email,
            "ciudad": cfg.ciudad_defecto,
            "provincia": cfg.provincia_defecto,
            "fecha_larga": fecha_larga(acta.fecha),
            "tipo_rodado_mayus": "MOTOVEHÍCULO" if d.es_moto else "VEHÍCULO",
            "dominio": d.dominio.strip().upper(),
            "marca": d.marca.strip().upper(),
            "tipo_vehiculo": (d.tipo_vehiculo or "").strip().upper(),
            "modelo_vehiculo": (d.modelo_vehiculo or "").strip().upper(),
            "registro_seccional": d.registro_seccional.strip(),
            "texto_comprador": texto_a_richtext_con_negritas(
                redactar_persona_inline(comp.persona, con_negritas=True), "Times New Roman", 11.0
            ),
        }
        registrar(
            "Constancia de Tenencia en Trámite",
            "Constancias_Tramite",
            f"{prefijo}_Constancia_Tramite.docx",
            "constancia",
            "constancia_tramite.docx",
            ctx_const,
        )

    # 5. Autorización parental para menor (opcional en Cartilla)
    if (
        debe_generar("autorizacion")
        and acta.tipo == TipoActa.CARTILLA_INGRESO
        and acta.datos_cartilla
        and acta.datos_cartilla.es_menor_con_autorizacion
        and acta.datos_cartilla.generar_autorizacion_docx
    ):
        autorizantes = [c for c in acta.comparecientes if not c.es_menor]
        menores = [c for c in acta.comparecientes if c.es_menor]
        if autorizantes and menores:
            menor = menores[0]
            if len(autorizantes) == 1:
                a0 = autorizantes[0].persona
                art_abajo = "la abajo firmante" if a0.sexo == Sexo.FEMENINO else "el abajo firmante"
                aut_intro = f"{art_abajo} {redactar_persona_inline(a0, con_negritas=True)},"
                dicen_v = "DICE"
            else:
                aut_intro = "los abajo firmantes " + " y ".join(
                    redactar_persona_inline(a.persona, con_negritas=True) for a in autorizantes
                ) + ","
                dicen_v = "DICEN"

            ctx_aut = {
                "ciudad": cfg.ciudad_defecto,
                "departamento": cfg.departamento_defecto,
                "provincia": cfg.provincia_defecto,
                "fecha_en_letras": fecha_en_letras_contrato(acta.fecha),
                "autorizantes_intro": texto_a_richtext_con_negritas(aut_intro, "Times New Roman", 12.0),
                "dicen_verbo": dicen_v,
                "hijo_a_texto": "su hija" if menor.persona.sexo == Sexo.FEMENINO else "su hijo",
                "menor_texto": texto_a_richtext_con_negritas(
                    redactar_persona_inline(menor.persona, con_negritas=True), "Times New Roman", 12.0
                ),
                "menor_nombre_completo": f"{menor.persona.nombre.strip()} {menor.persona.apellido.strip()}",
                "institucion_destino": (
                    acta.datos_cartilla.institucion_destino_autorizacion
                    or acta.datos_cartilla.institucion
                ),
                "acta_nacimiento_texto": (menor.acta_nacimiento_texto or "el Acta de Nacimiento exhibida en este acto").strip(),
            }
            registrar(
                "Autorización Parental (Menor)",
                "Autorizaciones",
                f"{prefijo}_Autorizacion_Menor.docx",
                "autorizacion",
                "autorizacion_menor.docx",
                ctx_aut,
            )

    return generados, otorgantes_resumen, resumen_doc, advertencias


def generar_fotocopia_docx(
    req: FotocopiaRequest,
    cfg: ConfiguracionSistema,
    documentos_root: Path,
) -> ArchivoGenerado:
    """Genera el .docx calibrado de certificación de fotocopias (22.5 x 17.5 cm)."""
    prefijo = "A la fotocopia:" if req.cantidad_fojas == 1 else "A las fotocopias:"
    desc = req.descripcion.strip()
    if not desc.endswith("."):
        desc += "."

    ctx = {
        "cantidad_letras": numero_a_letras(req.cantidad_fojas),
        "caracter_fotocopia": cfg.escribana_caracter_fotocopia,
        "registro_numero": cfg.registro_numero,
        "departamento_fotocopia": cfg.departamento_fotocopia,
        "ciudad_fecha_fotocopia": f"{cfg.ciudad_defecto}, {cfg.provincia_defecto}, {fecha_larga(req.fecha)}.-",
        "prefijo_fotocopia": prefijo,
        "descripcion": desc,
    }

    slug = _slug_archivo(req.titular_referencia or desc, 36)
    nombre = f"Fotocopia_{req.fecha.isoformat()}_{slug}.docx"
    rel = Path(str(req.fecha.year)) / "Fotocopias" / nombre
    _render_plantilla("fotocopia.docx", ctx, documentos_root / rel)

    return ArchivoGenerado(
        etiqueta="Certificación de Fotocopia",
        nombre_archivo=nombre,
        ruta_relativa=str(rel).replace("\\", "/"),
        tipo_archivo="fotocopia",
    )


def ruta_relativa_indice_libro(libro: str, anio: Optional[int] = None) -> Path:
    anio_str = str(anio or date.today().year)
    nombre = f"INDICE_LIBRO_{_slug_archivo(libro, 10)}.docx"
    return Path(anio_str) / "Indices" / nombre


def generar_indice_libro_docx(
    libro: str,
    actas: list,
    cfg: ConfiguracionSistema,
    documentos_root: Path,
) -> ArchivoGenerado:
    """Genera el Índice actualizado del Libro de Certificaciones en .docx listo para imprimir."""
    ordenadas = sorted(actas, key=lambda a: (a.numero_acta, a.fecha, a.folio_actuacion or "", a.creado_en))
    filas = [
        {
            "numero_acta": f"{a.numero_acta:02d}",
            "fecha": fecha_corta_barra(a.fecha),
            "documento": a.resumen_documento,
            "otorgantes": a.resumen_otorgantes,
            "folio_obs": a.folio_actuacion,
        }
        for a in ordenadas
    ]
    ctx = {
        "libro": libro.upper(),
        "escribana_nombre": cfg.escribana_nombre,
        "escribana_caracter": cfg.escribana_caracter,
        "fecha_generacion": fecha_corta_barra(date.today()),
        "filas": filas,
    }
    rel = ruta_relativa_indice_libro(libro)
    nombre = rel.name
    _render_plantilla("indice_libro.docx", ctx, documentos_root / rel)

    return ArchivoGenerado(
        etiqueta=f"Índice del Libro {libro.upper()}",
        nombre_archivo=nombre,
        ruta_relativa=str(rel).replace("\\", "/"),
        tipo_archivo="indice",
    )
