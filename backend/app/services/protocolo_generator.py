"""Motor de generación de documentos Word (.docx) para Fase 2: Protocolo y Expedientes IN.VI.CO.

Genera en un clic todo el paquete sincronizado de una escritura (o un subconjunto elegido
para edición selectiva sin pisar retoques manuales hechos en Word):
- Pedido de Certificado Valuatorio a Catastro
- Pedido de Certificado de Dominio e Inhibiciones al RPI
- Escritura Matriz calibrada a 25 líneas por carilla (MirrorMargins)
- Concuerda / Testimonio (y 2da Concuerda de Hipoteca en CV con Hipoteca)
- Minuta para RPI (y 2da Minuta de Hipoteca en Primer Grado en CV con Hipoteca)
- Notas a IN.VI.CO. (Firma duplicada, Entrega de Título duplicada, Cobro con CBU y Devolución)
- Índice de Protocolo (A4 apaisada, ordenado alfabéticamente por Otorgante)
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from docxtpl import DocxTemplate

from backend.app.config import TEMPLATES_DIR
from backend.app.models.schemas import (
    ArchivoGenerado,
    ComparecienteActa,
    ConfiguracionSistema,
    DatosCertificadosProtocolo,
    DatosConcuerda,
    DatosDonacionCesion,
    DatosInmuebleProtocolar,
    DatosInvico,
    DatosPoder,
    ExpedienteEscritura,
    ExpedienteEscrituraCreate,
    Sexo,
    TipoEscritura,
)
from backend.app.services.argentine_utils import (
    MESES_ES,
    anio_con_punto,
    armar_medidas_texto,
    dia_a_letras,
    fecha_corta_barra,
    fecha_en_letras_contrato,
    fecha_protocolo_larga,
    formatear_dni,
    formatear_monto_ar,
    monto_en_letras_protocolo,
    nombre_civil_persona,
    numero_a_letras,
    numero_escritura_en_letras,
    redactar_persona_protocolo,
    superficie_m2_en_letras,
    texto_a_richtext_con_negritas,
    tratamiento_persona,
)


TIPOS_INVICO = {
    TipoEscritura.INVICO_CV_SIMPLE,
    TipoEscritura.INVICO_CV_HIPOTECA,
    TipoEscritura.INVICO_CANCELACION_HIPOTECA,
}

TIPOS_CON_INMUEBLE = {
    TipoEscritura.INVICO_CV_SIMPLE,
    TipoEscritura.INVICO_CV_HIPOTECA,
    TipoEscritura.INVICO_CANCELACION_HIPOTECA,
    TipoEscritura.DONACION_SIMPLE,
    TipoEscritura.CESION_DERECHOS,
}

TIPOS_INSCRIBIBLES_RPI = {
    TipoEscritura.INVICO_CV_SIMPLE,
    TipoEscritura.INVICO_CV_HIPOTECA,
    TipoEscritura.INVICO_CANCELACION_HIPOTECA,
    TipoEscritura.DONACION_SIMPLE,
}


def _slug_seguro(texto: str) -> str:
    limpio = re.sub(r"[^A-Za-z0-9ÁÉÍÓÚáéíóúÑñ_-]+", "_", (texto or "").strip())
    return limpio.strip("_")[:48] or "SinNombre"


def _render_plantilla(nombre_plantilla: str, contexto: dict, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tpl_path = TEMPLATES_DIR / nombre_plantilla
    if not tpl_path.exists():
        raise FileNotFoundError(
            f"Falta la plantilla '{nombre_plantilla}'. Ejecute `python backend/templates/build_templates.py`."
        )
    doc = DocxTemplate(str(tpl_path))
    doc.render(contexto)
    doc.save(str(destino))


def _nombre_corto_personas(lista: List[ComparecienteActa]) -> str:
    if not lista:
        return ""
    primero = nombre_civil_persona(lista[0].persona)
    if len(lista) == 1:
        return primero
    if len(lista) == 2:
        otro = "otra" if lista[1].persona.sexo == Sexo.FEMENINO else "otro"
        return f"{primero} y {otro}"
    return f"{primero} y otros"


def _nombres_completos_y(lista: List[ComparecienteActa], con_tratamiento: bool = False) -> str:
    if not lista:
        return ""
    partes = []
    for c in lista:
        nom = nombre_civil_persona(c.persona)
        if con_tratamiento:
            partes.append(f"{tratamiento_persona(c.persona)} {nom}")
        else:
            partes.append(nom)
    if len(partes) == 1:
        return partes[0]
    if len(partes) == 2:
        return f"{partes[0]} y {partes[1]}"
    return ", ".join(partes[:-1]) + f" y {partes[-1]}"


def _nombres_con_dni(lista: List[ComparecienteActa]) -> str:
    partes = [
        f"{nombre_civil_persona(c.persona, mayusculas=True)}, D.N.I. N° {formatear_dni(c.persona.dni)}"
        for c in lista
    ]
    if len(partes) == 1:
        return partes[0]
    if len(partes) == 2:
        return f"{partes[0]} y {partes[1]}"
    return "; ".join(partes[:-1]) + f" y {partes[-1]}"


def _armar_linderos(inm: DatosInmuebleProtocolar) -> str:
    if inm.linderos_texto and inm.linderos_texto.strip():
        return inm.linderos_texto.strip().rstrip(".")
    partes = []
    if inm.lindero_norte:
        partes.append(f"Norte: {inm.lindero_norte.strip()}")
    if inm.lindero_sur:
        partes.append(f"Sur: {inm.lindero_sur.strip()}")
    if inm.lindero_este:
        partes.append(f"Este: {inm.lindero_este.strip()}")
    if inm.lindero_oeste:
        partes.append(f"Oeste: {inm.lindero_oeste.strip()}")
    return ", ".join(partes)


def _armar_medidas(inm: DatosInmuebleProtocolar) -> str:
    if inm.medidas_texto and inm.medidas_texto.strip():
        return inm.medidas_texto.strip().rstrip(".")
    return armar_medidas_texto(
        frente_m=inm.frente_m,
        fondo_m=inm.fondo_m,
        contrafrente_m=inm.contrafrente_m,
        contrafondo_m=inm.contrafondo_m,
        calle_frente=inm.calle_frente,
    )


def _armar_superficie(inm: DatosInmuebleProtocolar) -> str:
    if inm.superficie_texto and inm.superficie_texto.strip():
        return inm.superficie_texto.strip().rstrip(".")
    if inm.superficie_m2 and inm.superficie_m2 > 0:
        return superficie_m2_en_letras(inm.superficie_m2)
    return ""


def _redactar_inmueble_invico(inm: DatosInmuebleProtocolar) -> str:
    """Redacta la descripción completa del inmueble de unidad habitacional IN.VI.CO."""
    partes_ubic: List[str] = [
        f"una Unidad Habitacional UBICADA en la Localidad de {inm.localidad}, "
        f"Departamento de {inm.departamento}, Provincia de {inm.provincia}"
    ]
    det_vivienda: List[str] = []
    if inm.casa_numero:
        c_raw = inm.casa_numero.strip()
        if c_raw.isdigit():
            det_vivienda.append(f"que lleva el número {numero_a_letras(int(c_raw))} ({c_raw})")
        else:
            det_vivienda.append(f"Casa N° {c_raw}")
    if inm.manzana:
        det_vivienda.append(f'Manzana "{inm.manzana.strip()}"')
    if inm.barrio:
        det_vivienda.append(inm.barrio.strip())
    if det_vivienda:
        partes_ubic.append(", ".join(det_vivienda))
    texto = ", ".join(partes_ubic)

    if inm.plano_mensura:
        agr_txt = f", confeccionado por el Agrimensor Nacional {inm.agrimensor.strip()}" if inm.agrimensor else ""
        lote_txt = f", como {inm.lote_parcela.strip()}" if inm.lote_parcela else ""
        mza_txt = f', Manzana "{inm.manzana.strip()}"' if (inm.manzana and "manzana" not in (inm.lote_parcela or "").lower()) else ""
        texto += f"; e INDIVIDUALIZADO según Duplicado de Mensura número {inm.plano_mensura.strip()}{agr_txt}{lote_txt}{mza_txt}"

    medidas = _armar_medidas(inm)
    if medidas:
        texto += f", CONSTANTE de {medidas}"

    sup = _armar_superficie(inm)
    if sup:
        texto += f"; SUPERFICIE TOTAL: {sup}"

    linderos = _armar_linderos(inm)
    if linderos:
        texto += f"; LINDEROS: {linderos}; todo del mismo Plano de Mensura"
    return texto


def _redactar_inmueble_particular(inm: DatosInmuebleProtocolar) -> str:
    """Redacta la descripción completa del inmueble para Donación o Cesión."""
    if inm.descripcion_ubicacion_custom and inm.descripcion_ubicacion_custom.strip():
        texto = inm.descripcion_ubicacion_custom.strip().rstrip(".,;")
    else:
        texto = (
            f"un inmueble ubicado en la localidad de {inm.localidad}, "
            f"Departamento de {inm.departamento}, Provincia de {inm.provincia}"
        )
        if inm.barrio:
            texto += f", {inm.barrio.strip()}"
        if inm.manzana:
            texto += f', Manzana "{inm.manzana.strip()}"'
        if inm.casa_numero:
            texto += f", Casa {inm.casa_numero.strip()}"

    if inm.plano_mensura:
        agr_txt = f", efectuado por el Agrimensor Nacional {inm.agrimensor.strip()}" if inm.agrimensor else ""
        f_cat = f", inscripto en la Dirección General de Catastro el {inm.fecha_inscripcion_catastro.strip()}" if inm.fecha_inscripcion_catastro else ""
        lote_txt = f", como {inm.lote_parcela.strip()}" if inm.lote_parcela else ""
        texto += f", INDIVIDUALIZADO en el Plano de Mensura N° {inm.plano_mensura.strip()}{agr_txt}{f_cat}{lote_txt}"

    medidas = _armar_medidas(inm)
    if medidas:
        texto += f", CONSTANTE de {medidas}"

    sup = _armar_superficie(inm)
    if sup:
        texto += f"; SUPERFICIE TOTAL: {sup}"

    linderos = _armar_linderos(inm)
    if linderos:
        texto += f"; LINDEROS: {linderos}; todo según mensura mencionada"
    return texto


def _armar_registraciones_texto(inm: DatosInmuebleProtocolar) -> str:
    depto_rpi = (inm.departamento_rpi or inm.departamento or "Lavalle").strip()
    mayor = " en mayor extensión," if inm.en_mayor_extension else ""
    mat = (inm.matricula_rpi or "[COMPLETAR MATRÍCULA RPI]").strip()
    anio_txt = f", {inm.anio_inscripcion_rpi.strip()}" if inm.anio_inscripcion_rpi else ""
    txt = f"el inmueble se encuentra inscripto en el Registro de la Propiedad Inmueble,{mayor} al {mat}, Departamento de {depto_rpi}{anio_txt}"
    if inm.adrema:
        txt += f", y en la Dirección General de Catastro bajo ADREMA - Partida Inmobiliaria: {inm.adrema.strip()}"
    if inm.nomenclatura_catastral:
        txt += f", Nomenclatura Catastral: {inm.nomenclatura_catastral.strip()}"
    return txt + "."


def _armar_certificados_texto_invico(
    cert: Optional[DatosCertificadosProtocolo],
    inm: DatosInmuebleProtocolar,
    beneficiarios: List[ComparecienteActa],
    incluir_compradores_inhibicion: bool = False,
) -> str:
    num1 = cert.numero_certificado_rpi.strip() if (cert and cert.numero_certificado_rpi) else "[N° CERT. RPI]"
    num2 = cert.numero_certificado_rpi_2.strip() if (cert and cert.numero_certificado_rpi_2) else None
    fecha_c = fecha_protocolo_larga(cert.fecha_certificado_rpi) if (cert and cert.fecha_certificado_rpi) else "[FECHA CERT. RPI]"
    val_txt = formatear_monto_ar(inm.valuacion_fiscal) if inm.valuacion_fiscal is not None else "$[COMPLETAR]="

    if incluir_compradores_inhibicion:
        nums = f"números {num1} y {num2}" if num2 else f"número {num1}"
        pers_inhib = f"el IN.VI.CO. y {_nombres_completos_y(beneficiarios, con_tratamiento=True)}"
        agreg = (
            f"documentos que en originales se hallan agregados a la escritura N° {cert.escritura_agregado_certificados} del presente protocolo"
            if (cert and cert.escritura_agregado_certificados)
            else "documentos que en originales agrego a la presente"
        )
        parte_a = (
            f"a) de los expedidos por el Registro de la Propiedad Inmueble {nums}, de fecha {fecha_c}, resulta: "
            f"que sobre {pers_inhib} no existen registros de inhibiciones, y que el inmueble de referencia se halla "
            f"inscripto a nombre del IN.VI.CO.{' en mayor extensión' if inm.en_mayor_extension else ''}, "
            f"no ha sufrido modificaciones de dominio y no reconoce gravámenes, {agreg};"
        )
    else:
        agreg = (
            f"que en original se halla agregado a la escritura N° {cert.escritura_agregado_certificados} del presente protocolo"
            if (cert and cert.escritura_agregado_certificados)
            else "que en original agrego a la presente"
        )
        parte_a = (
            f"a) del expedido por el Registro de la Propiedad Inmueble número {num1}, de fecha {fecha_c}, {agreg}, resulta: "
            f"que el IN.VI.CO. tiene la libre disposición de sus bienes, y que el inmueble de referencia se halla inscripto "
            f"a nombre del IN.VI.CO.{' en mayor extensión' if inm.en_mayor_extension else ''}, no ha sufrido modificaciones de dominio y no reconoce gravámenes;"
        )
    return f"{parte_a} b) Valuación Fiscal: {val_txt}"


def _personeria_invico_texto(cfg: ConfiguracionSistema) -> str:
    return (
        f"el {cfg.invico_interventor_tratamiento} {cfg.invico_interventor_nombre.title()}, representa al IN.VI.CO., "
        f"CUIT: {cfg.invico_cuit}, con domicilio legal en {cfg.invico_domicilio}, en su carácter de Interventor, "
        f"cuya personería y habilidad para este acto acredita con el Decreto N° {cfg.invico_decreto_numero}, "
        f"de fecha {cfg.invico_decreto_fecha}, del Poder Ejecutivo Provincial, el que en original tengo a la vista y "
        f"en fotocopia por mí autenticada se halla agregado a la escritura N° {cfg.invico_escritura_personeria_num} del presente protocolo. "
        f'La existencia jurídica del "Instituto de Vivienda de Corrientes" se acredita con las Leyes números 3411, 3437 y 3488 modificatorias de la primera.'
    )


def _comparecencia_interventor(cfg: ConfiguracionSistema) -> str:
    return (
        f"**{cfg.invico_interventor_nombre.upper()}**, Documento Nacional de Identidad número {cfg.invico_interventor_dni}, "
        f"nacido el {cfg.invico_interventor_fecha_nac}, {cfg.invico_interventor_estado_civil}, "
        f"domiciliado legalmente en {cfg.invico_domicilio}"
    )


def _redactar_lista_comparecientes_escritura(lista: List[ComparecienteActa]) -> str:
    items = [redactar_persona_protocolo(c.persona, incluir_domicilio=True, con_negritas=True) for c in lista]
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]}; y {items[1]}"
    return "; ".join(items[:-1]) + f"; y {items[-1]}"


def _encabezado_protocolo(
    epigrafe: str,
    numero_escritura: Optional[int],
    fecha_esc: date,
    cfg: ConfiguracionSistema,
    constituida_en_invico: bool = False,
) -> str:
    num_txt = numero_escritura_en_letras(numero_escritura) if numero_escritura else "[NÚMERO PENDIENTE]"
    fecha_txt = fecha_en_letras_contrato(fecha_esc)
    sede_invico = (
        f', constituida especialmente, a los efectos de este otorgamiento, en la sede del "Instituto de Vivienda de Corrientes", '
        f"sito en {cfg.invico_domicilio}"
        if constituida_en_invico
        else ""
    )
    return (
        f"**{epigrafe}. ESCRITURA NÚMERO {num_txt}.** "
        f"En la ciudad de {cfg.ciudad_defecto}, Departamento de {cfg.departamento_defecto}, Provincia de {cfg.provincia_defecto}, "
        f"República Argentina, {fecha_txt}, ante mí, **{cfg.escribana_nombre}**, Escribana Pública Autorizante, "
        f"Adscripta al Registro Notarial número {cfg.registro_numero} con asiento en la ciudad de {cfg.ciudad_defecto} "
        f"y jurisdicción en todo el territorio de la Provincia de {cfg.provincia_defecto}{sede_invico}, "
    )


# =============================================================================
# REDACTORES DE CUERPO DE ESCRITURA POR TIPO
# =============================================================================

def _construir_escritura_invico_cv_simple(exp: ExpedienteEscrituraCreate, cfg: ConfiguracionSistema) -> str:
    inm = exp.datos_inmueble or DatosInmuebleProtocolar()
    inv = exp.datos_invico or DatosInvico()
    fecha_esc = exp.fecha_escritura or date.today()
    benefs = exp.beneficiarios
    plural = len(benefs) > 1
    benef_corto = _nombre_corto_personas(benefs) or "[COMPRADOR/A]"
    benef_nombres = _nombres_completos_y(benefs, con_tratamiento=True) or "[COMPRADOR/A]"
    benef_sin_trat = _nombres_completos_y(benefs, con_tratamiento=False) or "[COMPRADOR/A]"
    el_la_comprador = (
        "los compradores"
        if plural
        else ("la compradora" if (benefs and benefs[0].persona.sexo == Sexo.FEMENINO) else "el comprador")
    )
    al_adquirente = "a los adquirentes" if plural else ("a la adquirente" if (benefs and benefs[0].persona.sexo == Sexo.FEMENINO) else "al adquirente")
    el_adquirente = "los adjudicatarios" if plural else ("la adjudicataria" if (benefs and benefs[0].persona.sexo == Sexo.FEMENINO) else "el adjudicatario")
    acepta_v = "ACEPTAN" if plural else "ACEPTA"
    declara_v = "DECLARAN" if plural else "DECLARA"
    su_sus = "su" if not plural else "sus"
    conoce_v = "conocen y aceptan" if plural else "conoce y acepta"
    encuentra_v = "encuentran" if plural else "encuentra"
    toma_v = "toman" if plural else "toma"
    libera_v = "liberan" if plural else "libera"
    le_les = "les" if plural else "le"
    adquiere_v = "adquieren" if plural else "adquiere"
    renuncia_v = "renunciando los adjudicatarios" if plural else f"renunciando {el_adquirente}"
    turbados_v = "sean turbados" if plural else ("sea turbada" if (benefs and benefs[0].persona.sexo == Sexo.FEMENINO) else "sea turbado")

    fojas_txt = (
        f" de {numero_a_letras(inv.cantidad_fojas_expediente)} ({inv.cantidad_fojas_expediente}) fojas útiles"
        if inv.cantidad_fojas_expediente
        else ""
    )
    precio_txt = monto_en_letras_protocolo(inv.precio_total) if inv.precio_total is not None else "Pesos [COMPLETAR]"
    interv_titulo = f"{cfg.invico_interventor_tratamiento} {cfg.invico_interventor_nombre.title()}"
    inm_txt = _redactar_inmueble_invico(inm)
    antecedente = (inm.antecedente_dominio or "[COMPLETAR ANTECEDENTE DE DOMINIO]").strip().rstrip(".")
    cert_txt = _armar_certificados_texto_invico(exp.datos_certificados, inm, benefs, incluir_compradores_inhibicion=False)
    reg_txt = _armar_registraciones_texto(inm)

    epigrafe = f"COMPRAVENTA otorga el IN.VI.CO. a favor de {benef_corto}"
    encab = _encabezado_protocolo(epigrafe, exp.numero_escritura, fecha_esc, cfg, constituida_en_invico=True)

    return (
        f"{encab}"
        f"**COMPARECEN:** por una parte {_comparecencia_interventor(cfg)}; y por la otra parte "
        f"{_redactar_lista_comparecientes_escritura(benefs)}; los comparecientes mayores de edad, hábiles, "
        f"doy fe en los términos del artículo 306 inciso b) del Código Civil y Comercial de la Nación, y manifiestan "
        f"bajo declaración jurada que son hábiles para este acto, que no se encuentran comprendidos en los supuestos "
        f"de los artículos 44 y 45 del Código Civil y Comercial y que no están inmersos en un proceso de capacidad restringida. "
        f'**INTERVIENEN:** el nombrado en primer término en nombre y representación del "Instituto de Vivienda de Corrientes" '
        f"(IN.VI.CO.), CUIT N° {cfg.invico_cuit}, en su carácter de Interventor, cuya personería y habilidad para este otorgamiento "
        f"acreditará al final, y {benef_nombres} por {su_sus} propios derechos, y en los caracteres invocados **EXPRESAN:** "
        f"Que formalizan por este acto un contrato de compraventa, que tienen convenido, sujeto a las siguientes cláusulas: "
        f"**PRIMERO:** Que conforme al Expediente administrativo tramitado por el Instituto de Vivienda de Corrientes número "
        f"{inv.numero_expediente or '[N° EXPEDIENTE]'}{fojas_txt} y a la Resolución número {inv.numero_resolucion or '[N° RES.]'} "
        f"de fecha {inv.fecha_resolucion or '[FECHA RES.]'}, cuyo original tengo a la vista y en copia autenticada agrego a la presente, "
        f"y a las demás disposiciones legales en vigencia; el {interv_titulo} en nombre y representación del Instituto de Vivienda de Corrientes "
        f"**TRANSFIERE EL DOMINIO A TÍTULO DE VENTA** a favor de **{benef_sin_trat}**, un inmueble propiedad de su mandante consistente en "
        f"{inm_txt}. "
        f"**SEGUNDO:** La presente venta se efectúa por el precio total y convenido de {precio_txt}, según Constancia de la Gerencia "
        f"Económica Financiera (Departamento de Recupero), Minuta N° {inv.numero_minuta or '[N° MINUTA]'}, de fecha {inv.fecha_minuta or '[FECHA MINUTA]'}, "
        f"que tengo a la vista y en fotocopia autenticada agrego a la presente, abonado en su totalidad antes de este acto y por cuyo importe "
        f"el representante de la Institución vendedora otorga {al_adquirente} el más formal recibo y carta de pago. "
        f"**TERCERO:** El {interv_titulo}, en la representación invocada, transmite a {el_la_comprador} todos los derechos inherentes al dominio, "
        f"propiedad y posesión sobre el inmueble transferido y declara: a) Que el IN.VI.CO. no se obliga al saneamiento por evicción y vicios "
        f"redhibitorios, quedando expresamente convenido que en caso de producirse la evicción, este no restituirá el precio o la parte del mismo "
        f"que se haya abonado, {renuncia_v}, por el presente acto, a repetirlo salvo que {turbados_v} por terceros en la titularidad del dominio adquirido; "
        f"b) Que la institución que representa no está inhibida para disponer de sus bienes y el inmueble objeto de esta venta consta inscripto a nombre "
        f"del IN.VI.CO., no está afectado por embargos ni reconoce gravámenes de ninguna naturaleza; c) Que se ha efectuado con anterioridad a este acto "
        f"la tradición del inmueble, ratificando {al_adquirente} en la posesión real y material del mismo; d) Que el mandato que ejerce se encuentra "
        f"plenamente válido, conteniendo facultades suficientes para este acto y que no ha sido revocado ni limitado. "
        f"**CUARTO:** Por su parte {el_la_comprador} {benef_sin_trat} **{acepta_v}** la transferencia efectuada a {su_sus} favor en las condiciones "
        f"preestablecidas, y **{declara_v}:** a) que {conoce_v} el estado material de la vivienda que {adquiere_v}, en cuya posesión se {encuentra_v} "
        f"por la tradición que se {le_les} efectuó antes de ahora; b) que {toma_v} a {su_sus} cargo el pago de todos los impuestos, tasas y contribuciones "
        f"que gravan la propiedad, liberando al organismo vendedor y a la escribana autorizante de tales obligaciones y responsabilidades, al tiempo que "
        f"también {libera_v} a esta última de producir y agregar los pertinentes certificados de libre deuda. "
        f"**CONSTANCIAS NOTARIALES:** Yo, la autorizante, hago constar, conforme a la documentación presentada por las partes y a los certificados de ley "
        f"producidos que en originales agrego a la presente: **1) Antecedentes de Dominio:** {antecedente}. "
        f"**2) Certificados:** {cert_txt} "
        f"**3) Registraciones:** {reg_txt} "
        f"**4) Resolución 348/99 AFIP - ARCA:** se da cumplimiento a lo prescripto en la misma; la constancia de C.U.I.T. correspondiente al IN.VI.CO. "
        f"se halla agregada a la escritura N° {cfg.invico_escritura_personeria_num} del presente protocolo. "
        f"**5) Personería y Representación:** {_personeria_invico_texto(cfg)} "
        f"**6) Observaciones:** I) Impuesto al acto: El presente acto no se encuentra alcanzado por el pago del impuesto al acto en virtud de la Ley Provincial "
        f"N° 4.228/88. II) Disposición de la UIF: Los comparecientes declaran bajo juramento: a) que conocen lo prescripto en la Ley 25.246 y sus modificatorias; "
        f"b) que no son personas políticamente expuestas, a excepción del Interventor del IN.VI.CO. que sí es persona expuesta políticamente; "
        f"c) que se obligan a notificar las modificaciones futuras en tal carácter; y d) que los valores establecidos en el inmueble relacionado en esta operación "
        f"provienen de actividades lícitas. III) Declaración Jurada UIF: doy cumplimiento con las disposiciones vigentes en materia de Prevención del Lavado de Activos "
        f"y Financiación del Terrorismo dictadas por la Unidad de Información Financiera (UIF), en mi carácter de sujeto obligado, artículo 20, inciso 12 de la Ley N° 25.246. "
        f"LEO a los comparecientes quienes la otorgan y firman de conformidad ante mí, escribana autorizante, doy fe."
    )


def _construir_escritura_invico_cv_hipoteca(exp: ExpedienteEscrituraCreate, cfg: ConfiguracionSistema) -> str:
    inm = exp.datos_inmueble or DatosInmuebleProtocolar()
    inv = exp.datos_invico or DatosInvico()
    fecha_esc = exp.fecha_escritura or date.today()
    benefs = exp.beneficiarios
    plural = len(benefs) > 1
    benef_corto = _nombre_corto_personas(benefs) or "[COMPRADOR/A]"
    benef_nombres = _nombres_completos_y(benefs, con_tratamiento=True) or "[COMPRADOR/A]"
    benef_sin_trat = _nombres_completos_y(benefs, con_tratamiento=False) or "[COMPRADOR/A]"
    el_los_compradores = "los compradores" if plural else ("la compradora" if (benefs and benefs[0].persona.sexo == Sexo.FEMENINO) else "el comprador")
    el_los_deudores = "los deudores" if plural else ("la deudora" if (benefs and benefs[0].persona.sexo == Sexo.FEMENINO) else "el deudor")
    al_los_adquirentes = "a los adquirentes" if plural else ("a la adquirente" if (benefs and benefs[0].persona.sexo == Sexo.FEMENINO) else "al adquirente")
    grava_v = "gravan" if plural else "grava"
    adquiere_v = "adquieren" if plural else "adquiere"
    acepta_v = "ACEPTAN" if plural else "ACEPTA"
    declara_v = "DECLARAN" if plural else "DECLARA"
    obliga_v = "obligan" if plural else "obliga"
    autoriza_v = "autorizan y consienten" if plural else "autoriza y consiente"
    confiere_v = "confieren" if plural else "confiere"

    fojas_txt = (
        f", con {numero_a_letras(inv.cantidad_fojas_expediente)} ({inv.cantidad_fojas_expediente}) fojas útiles"
        if inv.cantidad_fojas_expediente
        else ""
    )
    precio_txt = monto_en_letras_protocolo(inv.precio_total) if inv.precio_total is not None else "Pesos [COMPLETAR]"
    cuota_txt = monto_en_letras_protocolo(inv.valor_cuota_actual) if inv.valor_cuota_actual is not None else "Pesos [COMPLETAR]"
    mes_val = inv.mes_valores_precio or f"{MESES_ES[fecha_esc.month]} de {fecha_esc.year}"
    plazo_a_txt = f"{numero_a_letras(inv.plazo_anios)} ({inv.plazo_anios}) años"
    cuotas_txt = f"{numero_a_letras(inv.cantidad_cuotas)} ({inv.cantidad_cuotas}) cuotas mensuales, consecutivas y reajustables"
    int_anual_txt = f"{numero_a_letras(int(round(inv.interes_anual)))} por ciento ({int(round(inv.interes_anual))}%)"
    int_pun_txt = f"{numero_a_letras(int(round(inv.interes_punitorio)))} por ciento ({int(round(inv.interes_punitorio))}%)"
    interv_titulo = f"{cfg.invico_interventor_tratamiento} {cfg.invico_interventor_nombre.title()}"
    inm_txt = _redactar_inmueble_invico(inm)
    antecedente = (inm.antecedente_dominio or "[COMPLETAR ANTECEDENTE DE DOMINIO]").strip().rstrip(".")
    cert_txt = _armar_certificados_texto_invico(exp.datos_certificados, inm, benefs, incluir_compradores_inhibicion=True)
    reg_txt = _armar_registraciones_texto(inm)

    epigrafe = f"COMPRAVENTA CON HIPOTECA otorga el Instituto de Vivienda de Corrientes a favor de {benef_corto}"
    encab = _encabezado_protocolo(epigrafe, exp.numero_escritura, fecha_esc, cfg, constituida_en_invico=True)

    return (
        f"{encab}"
        f"**COMPARECEN:** por una parte {_comparecencia_interventor(cfg)}; y por la otra parte "
        f"{_redactar_lista_comparecientes_escritura(benefs)}; todos mayores de edad, hábiles y de mi conocimiento "
        f"en los términos del artículo 306, inciso b) del Código Civil y Comercial de la Nación; y manifiestan bajo "
        f"declaración jurada que no se encuentran comprendidos en los términos de los artículos 44 y 45 del Código Civil "
        f"y Comercial de la Nación y que no se hallan inmersos en un proceso de capacidad restringida. "
        f'**INTERVIENEN:** el nombrado en primer término en nombre y representación del "Instituto de Vivienda de Corrientes" '
        f"(IN.VI.CO.), CUIT N° {cfg.invico_cuit}, en su carácter de INTERVENTOR, cuya personería y habilidad para este otorgamiento "
        f"acreditará al final; y {benef_nombres} por sus propios derechos, y en los caracteres invocados **EXPRESAN:** "
        f"Que formalizan por este acto un contrato de compraventa con hipoteca, que tienen convenido, sujeto a las siguientes cláusulas: "
        f"**I- COMPRAVENTA:** **PRIMERO:** Que conforme al Expediente administrativo tramitado por el Instituto de Vivienda de Corrientes "
        f"número {inv.numero_expediente or '[N° EXPEDIENTE]'}{fojas_txt}, a la Resolución número {inv.numero_resolucion or '[N° RES.]'} "
        f"de fecha {inv.fecha_resolucion or '[FECHA RES.]'}, documento que en original tengo a la vista y en copia autenticada agrego a la presente, "
        f"y a las demás disposiciones legales en vigencia; el {interv_titulo} en nombre y representación del Instituto de Vivienda de Corrientes "
        f"**TRANSFIERE A TÍTULO DE VENTA** a favor de **{benef_sin_trat}**, un inmueble propiedad de su mandante consistente en {inm_txt}. "
        f"**SEGUNDO:** La presente venta se efectúa por el Precio Total de {precio_txt}, expresados a valores del mes de {mes_val}, "
        f"amortizables en un plazo de {plazo_a_txt}, en {cuotas_txt} en la forma que se determinará más adelante; resultando en consecuencia "
        f"un saldo de {precio_txt} al mes de {mes_val}, según la Minuta N° {inv.numero_minuta or '[N° MINUTA]'} de fecha {inv.fecha_minuta or '[FECHA MINUTA]'}, "
        f"de la Gerencia Económica Financiera (Departamento de Recupero), la que en fotocopia autenticada agrego a la presente, otorgándose "
        f"formal recibo y carta de pago a favor de {el_los_compradores} por los importes percibidos a la fecha. "
        f"**TERCERO:** El {interv_titulo}, en la representación invocada, transmite a {el_los_compradores} {benef_sin_trat} todos los derechos "
        f"inherentes al dominio y posesión sobre el inmueble transferido y declara: a) Que el IN.VI.CO. no se obliga al saneamiento por evicción "
        f"y vicios redhibitorios, quedando expresamente convenido que en caso de producirse la evicción, este no restituirá el precio o la parte "
        f"del mismo que se haya abonado, renunciando {el_los_compradores} por el presente acto a repetirlo salvo que sean turbados por terceros "
        f"en la titularidad del dominio adquirido; b) Que la institución a la que representa no está inhibida para disponer de sus bienes y el inmueble "
        f"objeto de esta venta no está afectado por embargos ni reconoce gravámenes de ninguna naturaleza; c) Que se ha efectuado con anterioridad "
        f"a este acto la tradición del inmueble, ratificando {al_los_adquirentes} en la posesión real y material del mismo; d) Que el mandato que ejerce "
        f"se encuentra plenamente válido, conteniendo facultades suficientes para este acto y que no ha sido revocado ni limitado. "
        f"**CUARTO:** Por su parte {benef_sin_trat} **{acepta_v}** la transferencia efectuada a su favor en las condiciones preestablecidas y "
        f"**{declara_v}:** a) que conoce/n y acepta/n el estado material de la vivienda que {adquiere_v}, en cuya posesión se encuentra/n por la tradición "
        f"que se efectuó antes de ahora; b) que toma/n a su cargo el pago de todos los impuestos, tasas y contribuciones que gravan la propiedad, "
        f"liberando al organismo vendedor y a la escribana autorizante de tales obligaciones y responsabilidades, al tiempo que también libera/n "
        f"a esta última de producir y agregar los pertinentes certificados de libre deuda. "
        f"**II- CONTRATO HIPOTECARIO:** En garantía del pago del préstamo que se otorga y que se efectivizará en la forma indicada precedentemente "
        f"y sin perjuicio de responder con los demás bienes, {benef_nombres} {grava_v} con derecho real de **HIPOTECA en primer grado de privilegio** "
        f"a favor del **INSTITUTO DE VIVIENDA DE CORRIENTES** el inmueble que {adquiere_v} por el presente acto, cuyas medidas, linderos, superficie "
        f"y demás características constan en el apartado I- COMPRAVENTA, punto PRIMERO de la presente Escritura y se dan aquí por íntegramente reproducidos, "
        f"quedando configurado el presente contrato hipotecario bajo las siguientes cláusulas: "
        f"**Primera:** La hipoteca se constituye por la suma de {precio_txt}. "
        f"**Segunda:** Los saldos deudores deberán amortizarse en el término de {plazo_a_txt} en {cuotas_txt} conforme al sistema de amortización francés "
        f"establecido en la Comunicación A 6278 del Banco Central de la República Argentina, siendo el valor de la cuota actual de {cuota_txt}, "
        f"y devengará un interés de hasta el {int_anual_txt} anual sobre saldo. Las cuotas y los servicios de amortización serán actualizados en forma "
        f"semestral en función de la variación porcentual semestral del Salario Mínimo Vital y Móvil conforme la Resolución INVICO 1412 del 13 de noviembre de 2018. "
        f"**Tercera:** Conjuntamente con el pago del servicio hipotecario se abonarán en forma separada las cuotas de la prima de seguro de incendio y de vida, "
        f"si correspondiere por resolución fundada del Instituto, conforme a la liquidación que efectúe el IN.VI.CO. "
        f"**Cuarta:** {el_los_deudores.capitalize()} se {obliga_v} a abonar los servicios con el interés pactado por mes vencido, debiendo efectivizarse "
        f"del 1 al 10 de cada mes o en su defecto la liquidación de lo que corresponda por pago fuera de término que correrá a partir del primer día de mora, "
        f"prestando conformidad a toda modificación general que introduzca el Instituto en cuanto a intereses comunes y punitorios durante la vigencia de la deuda. "
        f"**Quinta:** La falta de pago en tiempo y forma constituirá a {el_los_deudores} en mora de pleno derecho. La mora en el pago de dos cuotas consecutivas "
        f"o tres alternadas dará derecho al Instituto, sin necesidad de interpelación judicial o extrajudicial alguna, a rescindir el presente contrato, solicitar "
        f"la devolución del crédito adeudado de una sola vez y ejecutar la garantía. Desde el día primero del mes en que se hubiere incurrido en mora hasta el "
        f"efectivo pago los servicios impagos devengarán un interés punitorio de hasta el {int_pun_txt} anual sobre saldos. "
        f"**Sexta:** {el_los_deudores.capitalize()} declara/n bajo juramento que no ha/n sido beneficiario/s de otros planes de vivienda nacional, provincial o "
        f"municipal destinados a vivienda familiar y se {obliga_v} a utilizar la vivienda en forma permanente para uso exclusivo de su grupo familiar declarado, "
        f"salvo autorización fundada del Instituto. "
        f"**Séptima:** {el_los_deudores.capitalize()} se {obliga_v} a mantener el inmueble en perfectas condiciones, facilitar las inspecciones del IN.VI.CO., "
        f"no gravar, arrendar, ceder ni transferir el bien sin consentimiento expreso del Instituto, mantener al día impuestos, tasas y servicios, suministrar "
        f"información a requerimiento del acreedor (notificando dentro de las 48 horas cualquier cambio sustancial, gravamen o afectación a vivienda familiar "
        f"del art. 244 y ss. CCCN) y levantar cualquier medida cautelar en la primera oportunidad procesal disponible. "
        f"**Octava:** El IN.VI.CO. podrá autorizar amortizaciones o la cancelación anticipada total conforme Ley 21.581 art. 12 y normativa FONAVI vigente, "
        f"no pudiendo inscribirse nuevamente en planes FONAVI por el término de diez (10) años desde la cancelación. "
        f"**Novena:** El inmueble podrá ser transferido a un tercero con traspaso del gravamen hipotecario previa autorización fundada del IN.VI.CO., "
        f"rigiendo igual plazo de diez (10) años para acceder a otro plan FONAVI. "
        f"**Décima:** {el_los_deudores.capitalize()} acepta/n expresamente la cesión total o parcial del crédito y la hipoteca (titulación, art. 72 inc. a, Ley 24.441) "
        f"sin necesidad de notificación previa. "
        f"**Décima Primera:** La totalidad de los gastos, honorarios, impuestos y tasas de la presente escritura y su cancelación son a cargo de {el_los_deudores}, "
        f"quien/es {confiere_v} por el presente acto Poder Irrevocable a favor del acreedor para reinscribir la hipoteca cuantas veces fuera necesario. "
        f"**Décima Segunda:** Lugar de pago: Banco de Corrientes S.A. o donde el acreedor indicare fehacientemente. "
        f"**Décima Tercera:** Las partes constituyen domicilios especiales en los indicados ab-initio, modificables únicamente mediante carta documento. "
        f"**Décima Cuarta:** Depósito del título de propiedad: {el_los_deudores} {autoriza_v} expresamente que el título de propiedad y el de la garantía "
        f"hipotecaria queden depositados en el IN.VI.CO. hasta la extinción de la obligación. El {interv_titulo}, en representación del Instituto de Vivienda "
        f"de Corrientes, **ACEPTA** en todos sus términos la hipoteca constituida a favor del Organismo. "
        f"**CONSTANCIAS NOTARIALES:** Yo, la autorizante, hago constar: **1) Antecedentes de dominio:** {antecedente}. "
        f"**2) Certificados:** {cert_txt} "
        f"**3) Registraciones:** {reg_txt} "
        f"**4) Resolución 348/99 AFIP - ARCA:** se da cumplimiento a lo prescripto en la misma; la constancia de C.U.I.T. correspondiente al IN.VI.CO. "
        f"se halla agregada a la escritura N° {cfg.invico_escritura_personeria_num} del presente protocolo. "
        f"**5) Personería y representación:** {_personeria_invico_texto(cfg)} "
        f"**6) Observaciones:** I) Impuesto al acto: El presente acto no se encuentra alcanzado por el pago del impuesto al acto en virtud de la Ley Provincial N° 4.228/88. "
        f"II) Disposición de la UIF: Los comparecientes declaran bajo juramento: a) que conocen lo prescripto en la Ley 25.246 y sus modificatorias; "
        f"b) que no son personas políticamente expuestas, a excepción del Interventor del IN.VI.CO. que sí es persona expuesta políticamente; "
        f"c) que se obligan a notificar las modificaciones futuras en tal carácter; y d) que los valores establecidos provienen de actividades lícitas. "
        f"III) Declaración Jurada UIF: doy cumplimiento con las disposiciones vigentes dictadas por la UIF, en mi carácter de sujeto obligado, art. 20 inc. 12 Ley N° 25.246. "
        f"LEO a los comparecientes, quienes la otorgan y firman de conformidad ante mí, escribana autorizante, doy fe."
    )


def _construir_escritura_invico_cancelacion(exp: ExpedienteEscrituraCreate, cfg: ConfiguracionSistema) -> str:
    inm = exp.datos_inmueble or DatosInmuebleProtocolar()
    inv = exp.datos_invico or DatosInvico()
    fecha_esc = exp.fecha_escritura or date.today()
    benefs = exp.beneficiarios
    plural = len(benefs) > 1
    benef_corto = _nombre_corto_personas(benefs) or "[TITULAR]"
    benef_trat = _nombres_completos_y(benefs, con_tratamiento=True) or "[TITULAR]"
    benef_detalle = "; y ".join(
        redactar_persona_protocolo(c.persona, incluir_domicilio=True, incluir_nacionalidad=True, con_negritas=True)
        for c in benefs
    )
    gravo_v = "GRAVARON" if plural else "GRAVÓ"
    interv_titulo = f"{cfg.invico_interventor_tratamiento} {cfg.invico_interventor_nombre.title()}"
    esc_ant_num = (
        numero_escritura_en_letras(inv.escritura_antecedente_numero).lower()
        if inv.escritura_antecedente_numero
        else "[N° ESC. ANTECEDENTE]"
    )
    esc_ant_fecha = inv.escritura_antecedente_fecha or "[FECHA ESC. ANTECEDENTE]"
    esc_ant_escr = inv.escritura_antecedente_escribano or "[ESCRIBANO/A ANTECEDENTE]"
    precio_txt = monto_en_letras_protocolo(inv.precio_total) if inv.precio_total is not None else "Pesos [COMPLETAR]"
    inm_txt = _redactar_inmueble_invico(inm)
    depto_rpi = (inm.departamento_rpi or inm.departamento or "Lavalle").strip()
    mat = (inm.matricula_rpi or "[MATRÍCULA RPI]").strip()
    f_insc = inv.fecha_inscripcion_hipoteca or inm.anio_inscripcion_rpi or "[FECHA INSCRIPCIÓN]"

    antecedente = (inm.antecedente_dominio or "").strip()
    if not antecedente:
        antecedente = (
            f"le corresponde el inmueble a {benef_trat} por compra al IN.VI.CO., formalizada por escritura número "
            f"{esc_ant_num} de fecha {esc_ant_fecha}, autorizada por {esc_ant_escr}"
        )
    antecedente = antecedente.rstrip(".")

    epigrafe = f"CANCELACIÓN DE HIPOTECA otorga el IN.VI.CO. a favor de {benef_corto}"
    encab = _encabezado_protocolo(epigrafe, exp.numero_escritura, fecha_esc, cfg, constituida_en_invico=True)

    return (
        f"{encab}"
        f"**COMPARECE:** {_comparecencia_interventor(cfg)}, argentino nativo, mayor de edad, hábil, doy fe en los términos "
        f"del artículo 306 inciso b) del Código Civil y Comercial de la Nación, y manifiesta bajo declaración jurada que es "
        f"hábil para este acto, que no se encuentra comprendido en los supuestos de los artículos 44 y 45 del Código Civil "
        f"y Comercial y que no está inmerso en un proceso de capacidad restringida. "
        f'**INTERVIENE:** en nombre y representación del "Instituto de Vivienda de Corrientes" (IN.VI.CO.), CUIT N° {cfg.invico_cuit}, '
        f"en su carácter de INTERVENTOR, cuya personería y habilidad para este otorgamiento se acreditará al final y, en el carácter invocado "
        f"**EXPRESA:** Que el Instituto de Vivienda de Corrientes, por escritura número {esc_ant_num} de fecha {esc_ant_fecha}, "
        f"autorizada por {esc_ant_escr}, transfirió en venta a favor de {benef_detalle}; el inmueble consistente en {inm_txt}; "
        f"**PRECIO DE VENTA:** {precio_txt}. Que en garantía del saldo del precio y de las demás obligaciones contraídas, "
        f"{benef_trat} **{gravo_v} CON DERECHO REAL DE HIPOTECA EN PRIMER GRADO DE PRIVILEGIO A FAVOR DEL INSTITUTO DE VIVIENDA DE CORRIENTES**, "
        f"por la suma de {precio_txt}, amortizable en el término de {inv.plazo_anios} años en {inv.cantidad_cuotas} cuotas mensuales y consecutivas "
        f"con un interés del {int(round(inv.interes_anual))}% anual y punitorio del {int(round(inv.interes_punitorio))}% anual; "
        f"INSCRIPTO en el Registro de la Propiedad Inmueble al {mat}, del Departamento de {depto_rpi}, el {f_insc}. "
        f'Y CONTINÚA DICIENDO el exponente que por ante el "Instituto de Vivienda de Corrientes" (IN.VI.CO.) se tramitó el expediente administrativo '
        f"N° {inv.numero_expediente or '[N° EXPEDIENTE]'}, y que habiéndose producido la extinción de las obligaciones amparadas por la hipoteca "
        f"conforme lo acredita con Minuta N° {inv.numero_minuta or '[N° MINUTA]'} de fecha {inv.fecha_minuta or '[FECHA MINUTA]'}, de la Gerencia "
        f"Económica Financiera del Departamento de Recupero del IN.VI.CO., que tengo a la vista y en copia certificada agrego a la presente, "
        f"se dispone **EL LEVANTAMIENTO DE LA GARANTÍA HIPOTECARIA** de referencia. "
        f"**EN CONSECUENCIA:** {interv_titulo}, en representación del IN.VI.CO., **DECLARA TOTALMENTE EXTINGUIDAS** las obligaciones amparadas "
        f"por la hipoteca de referencia, cancelada la garantía hipotecaria y liberado el inmueble gravado, autorizando a la escribana interviniente "
        f"a expedir testimonio de la presente y proceder a su toma de razón ante el Registro de la Propiedad Inmueble. "
        f"**CONSTANCIAS NOTARIALES:** **1) Antecedente de dominio:** {antecedente}. "
        f"**2) Personería y Representación:** {_personeria_invico_texto(cfg)} "
        f"**3) Resolución 348/99 AFIP - ARCA:** se da cumplimiento a lo prescripto en la misma; la constancia de C.U.I.T. correspondiente al IN.VI.CO. "
        f"se halla agregada a la escritura N° {cfg.invico_escritura_personeria_num} del presente protocolo. "
        f"**4) Disposición de la UIF:** El compareciente declara bajo juramento: a) que conoce lo prescripto en la Ley 25.246 y sus modificatorias; "
        f"b) que como representante del IN.VI.CO. sí es persona políticamente expuesta; c) que se obliga a notificar las modificaciones futuras en tal carácter. "
        f"**5) Declaración Jurada UIF:** doy cumplimiento con las disposiciones vigentes en materia de Prevención del Lavado de Activos y Financiación del Terrorismo "
        f"dictadas por la Unidad de Información Financiera (UIF), en mi carácter de sujeto obligado, artículo 20, inciso 12 de la Ley N° 25.246. "
        f"LEO al compareciente, quien así la otorga y firma ante mí, doy fe."
    )


def _construir_escritura_donacion(exp: ExpedienteEscrituraCreate, cfg: ConfiguracionSistema) -> str:
    inm = exp.datos_inmueble or DatosInmuebleProtocolar()
    dc = exp.datos_donacion_cesion or DatosDonacionCesion()
    cert = exp.datos_certificados
    fecha_esc = exp.fecha_escritura or date.today()
    otorg = exp.otorgantes
    benefs = exp.beneficiarios

    otorg_corto = _nombre_corto_personas(otorg) or "[DONANTE]"
    benef_corto = _nombre_corto_personas(benefs) or "[DONATARIO/A]"
    otorg_trat = _nombres_completos_y(otorg, con_tratamiento=True) or "[DONANTE]"
    benef_trat = _nombres_completos_y(benefs, con_tratamiento=True) or "[DONATARIO/A]"
    benef_sin_trat = _nombres_completos_y(benefs, con_tratamiento=False) or "[DONATARIO/A]"

    titulo_don = "DONACIÓN CON RESERVA DE USUFRUCTO" if dc.con_reserva_usufructo else "DONACIÓN SIMPLE"
    clausula_usuf = (
        ", con reserva de usufructo gratuito y vitalicio a favor de la parte donante,"
        if dc.con_reserva_usufructo
        else ", sin reserva, condición ni cargo alguno,"
    )
    asent_comparecencia = ""
    asent_declaracion = ""
    if dc.con_asentimiento_conyugal and dc.conyuge_asentimiento:
        cony = dc.conyuge_asentimiento
        asent_comparecencia = (
            f"; comparece asimismo {redactar_persona_protocolo(cony, incluir_domicilio=True, con_negritas=True)}, "
            f"quien concurre a los efectos de prestar el asentimiento conyugal en los términos del artículo 470 del Código Civil y Comercial de la Nación"
        )
        asent_declaracion = (
            f" **DECLARACIONES COMPLEMENTARIAS — ASENTIMIENTO CONYUGAL:** Presente en este acto "
            f"{tratamiento_persona(cony)} {nombre_civil_persona(cony)}, cuyos datos personales constan en la comparecencia, "
            f"manifiesta su conformidad y aceptación de todo el contenido del presente contrato en los términos del artículo 470 del Código Civil y Comercial de la Nación."
        )

    num_rpi = cert.numero_certificado_rpi.strip() if (cert and cert.numero_certificado_rpi) else "[N° CERT. RPI]"
    fecha_rpi = fecha_protocolo_larga(cert.fecha_certificado_rpi) if (cert and cert.fecha_certificado_rpi) else "[FECHA CERT. RPI]"
    val_txt = formatear_monto_ar(inm.valuacion_fiscal) if inm.valuacion_fiscal is not None else "$[COMPLETAR]="
    antecedente = (inm.antecedente_dominio or "[COMPLETAR ANTECEDENTE DE DOMINIO]").strip().rstrip(".")
    inm_txt = _redactar_inmueble_particular(inm)
    reg_txt = _armar_registraciones_texto(inm)
    extra = f" {dc.clausula_extra.strip()}" if (dc.clausula_extra and dc.clausula_extra.strip()) else ""

    epigrafe = f"{titulo_don} otorga {otorg_corto.upper()} a favor de {benef_corto.upper()}"
    encab = _encabezado_protocolo(epigrafe, exp.numero_escritura, fecha_esc, cfg, constituida_en_invico=False)

    return (
        f"{encab}"
        f"**COMPARECEN:** por una parte {_redactar_lista_comparecientes_escritura(otorg)}{asent_comparecencia}; "
        f"y por la otra parte {_redactar_lista_comparecientes_escritura(benefs)}; los comparecientes mayores de edad y hábiles, "
        f"doy fe en los términos del artículo 306 inciso b) del Código Civil y Comercial de la Nación, y manifiestan bajo declaración "
        f"jurada que no se encuentran comprendidos en los términos de los artículos 44 y 45 del Código Civil y Comercial de la Nación "
        f"y que no se hallan inmersos en un proceso de capacidad restringida. **INTERVIENEN:** por sus propios derechos y **EXPRESAN:** "
        f"**PRIMERO:** {otorg_trat} transmite el dominio a **TÍTULO DE DONACIÓN GRATUITA**{clausula_usuf} a favor de **{benef_sin_trat}** "
        f"sobre {inm_txt}. "
        f"**SEGUNDO:** La parte donante transmite a favor de {benef_trat} todos los derechos inherentes al dominio, propiedad y posesión "
        f"sobre el inmueble precedentemente mencionado y **DECLARA:** a) que no está inhibida para disponer de sus bienes; b) que el inmueble "
        f"que transfiere consta inscripto a su nombre y no reconoce gravamen de ninguna naturaleza; c) que la donación se efectúa pura y simple; "
        f"d) que ha efectuado con anterioridad a este acto la tradición del inmueble dando a la parte donataria la posesión real, material y efectiva del mismo. "
        f"**TERCERO:** La parte donataria **ACEPTA** la donación hecha a su favor en todos sus términos y declara: a) que se encuentra en la posesión "
        f"real y efectiva del inmueble por la tradición operada antes de este acto; b) que asume en los términos del artículo 139 de la Ley Provincial N° 1.482 "
        f"y sus modificatorias toda deuda que reconozca el inmueble donado en concepto de impuestos que lo graven, liberando a la autorizante de producir "
        f"los correspondientes certificados de libre deuda.{extra}{asent_declaracion} "
        f"**CONSTANCIAS NOTARIALES:** Yo, la autorizante, hago constar conforme a la documentación presentada y los certificados de ley producidos "
        f"que en originales agrego a la presente: **1) Antecedentes de dominio:** {antecedente}. "
        f"**2) Certificados:** A) del expedido por el Registro de la Propiedad Inmueble número {num_rpi}, de fecha {fecha_rpi}, resulta que la parte donante "
        f"tiene la libre disposición de sus bienes, no posee anotaciones personales vigentes y el inmueble consta inscripto a su nombre sin modificaciones de dominio "
        f"ni gravámenes; B) Valuación Fiscal: {val_txt}; C) No se incorporan certificados de libre deuda conforme al artículo 139 de la Ley Notarial Provincial N° 1.482. "
        f"**3) Registraciones:** {reg_txt} "
        f"**4) Resolución 348/99 AFIP - ARCA:** se da cumplimiento a lo prescripto en la misma. "
        f"**5) Observaciones:** a) Impuesto al acto: no se retiene por no corresponder; b) Disposición de la UIF: Los comparecientes declaran bajo juramento "
        f"que conocen la Ley 25.246 y sus modificatorias, que no son personas políticamente expuestas y que se obligan a notificar cualquier modificación futura; "
        f"c) Declaración jurada UIF: doy cumplimiento como sujeto obligado conforme art. 20 inc. 12 Ley N° 25.246; d) REIBP: Las partes declaran bajo juramento "
        f"que no se hallan adheridas al Régimen Especial de Ingreso del Impuesto sobre los Bienes Personales previsto por la Ley N° 27.743. "
        f"LEO a los comparecientes, quienes la otorgan y firman de conformidad ante mí, escribana autorizante, doy fe."
    )


def _construir_escritura_cesion(exp: ExpedienteEscrituraCreate, cfg: ConfiguracionSistema) -> str:
    inm = exp.datos_inmueble or DatosInmuebleProtocolar()
    dc = exp.datos_donacion_cesion or DatosDonacionCesion()
    fecha_esc = exp.fecha_escritura or date.today()
    otorg = exp.otorgantes
    benefs = exp.beneficiarios

    otorg_corto = _nombre_corto_personas(otorg) or "[CEDENTE]"
    benef_corto = _nombre_corto_personas(benefs) or "[CESIONARIO/A]"
    otorg_trat = _nombres_completos_y(otorg, con_tratamiento=True) or "[CEDENTE]"
    benef_sin_trat = _nombres_completos_y(benefs, con_tratamiento=False) or "[CESIONARIO/A]"

    titulo_ces = "CESIÓN DE DERECHOS HEREDITARIOS Y POSESORIOS" if dc.es_cesion_hereditaria else "CESIÓN DE DERECHOS POSESORIOS"
    tipo_derechos = "DERECHOS Y ACCIONES HEREDITARIOS Y POSESORIOS" if dc.es_cesion_hereditaria else "DERECHOS Y ACCIONES POSESORIOS"
    inm_txt = _redactar_inmueble_particular(inm)
    reg_str = f" **REGISTRACIONES:** {_armar_registraciones_texto(inm)}" if inm.matricula_rpi else ""

    if dc.es_gratuita or not dc.monto_precio:
        clausula_precio = "**SEGUNDO:** La presente cesión se realiza en forma totalmente gratuita."
        sellos_txt = "no corresponde por la gratuidad del acto"
    else:
        precio_txt = monto_en_letras_protocolo(dc.monto_precio)
        clausula_precio = (
            f"**SEGUNDO:** La presente cesión se realiza por el precio total y convenido de {precio_txt}, "
            f"suma que la parte cedente recibe íntegramente antes de este acto, otorgando a la parte cesionaria el más formal recibo y carta de pago."
        )
        sellos_txt = "se da cumplimiento conforme normativa tributaria vigente de la D.G.R. Corrientes"

    anios_pos = dc.anios_posesion or 30
    anios_txt = f"{numero_a_letras(anios_pos)} ({anios_pos}) años"
    extra = f" {dc.clausula_extra.strip()}" if (dc.clausula_extra and dc.clausula_extra.strip()) else ""

    epigrafe = f"{titulo_ces} otorga {otorg_corto.upper()} a favor de {benef_corto.upper()}"
    encab = _encabezado_protocolo(epigrafe, exp.numero_escritura, fecha_esc, cfg, constituida_en_invico=False)

    return (
        f"{encab}"
        f"**COMPARECEN:** por una parte como CEDENTE {_redactar_lista_comparecientes_escritura(otorg)}; "
        f"y por la otra parte como CESIONARIO/A {_redactar_lista_comparecientes_escritura(benefs)}; los comparecientes son "
        f"mayores de edad y hábiles, doy fe en los términos del artículo 306 inciso b) del Código Civil y Comercial de la Nación, "
        f"y manifiestan bajo declaración jurada que no se encuentran comprendidos en los términos de los artículos 44 y 45 del mencionado código, "
        f"ni se hallan inmersos en un proceso de capacidad restringida. **INTERVIENEN:** por sus propios derechos y **DICEN:** "
        f"Que vienen a celebrar por este acto un contrato de {titulo_ces.title()}, sujeto a las siguientes cláusulas: "
        f"**PRIMERO:** {otorg_trat}, por este acto A TÍTULO DE CESIÓN, **TRANSFIERE** a favor de **{benef_sin_trat}**, todos los "
        f"**{tipo_derechos}** que tiene y le corresponden o pudieran corresponder sobre {inm_txt}.{reg_str} "
        f"{clausula_precio} "
        f"**TERCERO:** La parte cedente transmite a favor de {benef_sin_trat} todos los derechos de posesión que sobre el inmueble tenía y le correspondían, "
        f"subrogando a la parte cesionaria en todos los derechos y acciones posesorios con las más amplias facultades hasta obtener la regularización del dominio "
        f"a su nombre en legal forma; y **DECLARA:** a) que es capaz y no se encuentra inhibida para disponer de sus bienes; b) que se responsabiliza de cualquier "
        f"reclamo o derecho que pudiere surgir; c) que responde por evicción y vicios redhibitorios conforme a derecho; d) que otorgó la posesión real y efectiva "
        f"del inmueble antes de ahora; e) que ostenta la posesión pública, pacífica, ininterrumpida y no viciosa del inmueble por el plazo de más de {anios_txt}; "
        f"f) que no tiene conocimiento de ninguna acción real intentada sobre el inmueble, no ha iniciado juicio de usucapión y el inmueble no constituye hogar conyugal "
        f"ni de menores o incapaces. Asimismo la parte cedente se obliga a prestar declaración y colaborar en un futuro juicio de usucapión o defensa posesoria. "
        f"**CUARTO:** Esta cesión se efectúa a los fines de unir las posesiones de ambas partes con las anteriores, en los términos del artículo 1901 del Código Civil y Comercial de la Nación. "
        f"**QUINTO:** Por su parte, la parte cesionaria **ACEPTA** la cesión efectuada a su favor y asume el mismo lugar, grado y prelación que la parte cedente, "
        f"declarando: a) que se encuentra en posesión efectiva del inmueble por la tradición operada antes de ahora; b) que será a su exclusivo cargo el pago de los gastos "
        f"que demande la regularización del dominio; c) que conoce el alcance de esta cesión que requerirá ulterior pronunciamiento judicial en un proceso de usucapión "
        f"para obtener el título de propiedad; d) que asume en los términos del artículo 139 de la Ley Provincial N° 1.482 toda deuda impositiva que reconozca el inmueble, "
        f"liberando a la autorizante de producir certificados de libre deuda.{extra} "
        f"**OBSERVACIONES:** I) Impuesto de sellos: {sellos_txt}; II) Disposición de la UIF: Los comparecientes declaran bajo juramento que conocen lo prescripto en la "
        f"Ley 25.246 y sus modificatorias, que no son personas políticamente expuestas y que se obligan a notificar modificaciones futuras; "
        f"III) Declaración Jurada UIF: doy cumplimiento con las disposiciones vigentes en mi carácter de sujeto obligado, art. 20 inc. 12 Ley N° 25.246. "
        f"LEO a los comparecientes, quienes la otorgan y firman de conformidad ante mí, escribana autorizante, doy fe."
    )


def _construir_escritura_poder(exp: ExpedienteEscrituraCreate, cfg: ConfiguracionSistema) -> str:
    pod = exp.datos_poder or DatosPoder()
    fecha_esc = exp.fecha_escritura or date.today()
    otorg = exp.otorgantes
    es_especial = exp.tipo == TipoEscritura.PODER_ESPECIAL
    plural = len(otorg) > 1
    otorg_corto = _nombre_corto_personas(otorg) or "[PODERDANTE]"
    apod_nombre = (pod.apoderado_nombre or "[APODERADO/A]").strip()
    apod_trat = (pod.apoderado_tratamiento or "la Doctora").strip()
    es_apod_f = any(w in apod_trat.lower() for w in ("la ", "doctora", "dra", "señora", "sra"))
    el_la_apod = "la apoderada" if es_apod_f else "el apoderado"
    la_lo_faculta = "la faculta" if es_apod_f else "lo faculta"

    apod_detalles = [f"{apod_trat} **{apod_nombre.upper()}**"]
    if pod.apoderado_dni:
        apod_detalles.append(f"Documento Nacional de Identidad número {formatear_dni(pod.apoderado_dni)}")
    if pod.apoderado_cuit:
        apod_detalles.append(f"C.U.I.T. N° {pod.apoderado_cuit.strip()}")
    if pod.apoderado_domicilio:
        apod_detalles.append(f"con domicilio en {pod.apoderado_domicilio.strip()}")
    if pod.apoderado_matricula:
        apod_detalles.append(pod.apoderado_matricula.strip())
    apod_bloque = ", ".join(apod_detalles)

    comparece_v = "COMPARECEN" if plural else "COMPARECE"
    interviene_v = "INTERVIENEN" if plural else "INTERVIENE"
    expresa_v = "EXPRESAN" if plural else "EXPRESA"
    confiere_v = "CONFIEREN" if plural else "CONFIERE"
    manifiesta_v = "manifiestan" if plural else "manifiesta"
    encuentra_v = "encuentran comprendidos" if plural else (
        "encuentra comprendida" if (otorg and otorg[0].persona.sexo == Sexo.FEMENINO) else "encuentra comprendido"
    )
    solicita_v = "Los otorgantes me solicitan" if plural else "El/La otorgante me solicita"
    suscribe_v = "suscriben" if plural else "suscribe"

    tipo_tit = "PODER ESPECIAL PARA ASUNTOS JUDICIALES Y ADMINISTRATIVOS" if es_especial else "PODER GENERAL PARA ASUNTOS JUDICIALES Y ADMINISTRATIVOS"
    epigrafe = f"{tipo_tit} otorga {otorg_corto.upper()} a favor de {apod_trat} {apod_nombre.upper()}"
    encab = _encabezado_protocolo(epigrafe, exp.numero_escritura, fecha_esc, cfg, constituida_en_invico=False)

    caratula_txt = ""
    if pod.caratula_expediente:
        exp_num = f", Expediente N° {pod.numero_expediente_judicial.strip()}" if pod.numero_expediente_judicial else ""
        juzg = f", en trámite ante {pod.juzgado.strip()}" if pod.juzgado else ""
        if es_especial:
            caratula_txt = (
                f"para que en su nombre y representación INICIE, INTERVENGA Y PROSIGA hasta su total terminación el juicio "
                f'en autos caratulados "{pod.caratula_expediente.strip()}"{exp_num}{juzg} y en todas las instancias superiores. '
            )
        else:
            caratula_txt = (
                f'especialmente se presente en los autos caratulados "{pod.caratula_expediente.strip()}"{exp_num}{juzg}. '
            )
    elif es_especial:
        caratula_txt = "para que en su nombre y representación INICIE, INTERVENGA Y PROSIGA hasta su total terminación las actuaciones judiciales y administrativas correspondientes. "

    cuerpo_objeto = (
        caratula_txt
        if es_especial
        else (
            "para que en su nombre y representación INICIE, INTERVENGA Y PROSIGA hasta su total terminación en todos los asuntos, "
            "causas y cuestiones judiciales y administrativas que al presente tenga pendientes o se le susciten en lo sucesivo en materia "
            "Civil, Comercial, Laboral, Criminal, Contencioso-Administrativa o de cualquier otra naturaleza en que sea parte legítima, "
            f"ya sea como actor, demandado, tercerista o en cualquier otro carácter; {caratula_txt}"
        )
    )
    fac_extra = f" {pod.facultades_extra.strip()}" if (pod.facultades_extra and pod.facultades_extra.strip()) else ""

    return (
        f"{encab}"
        f"**{comparece_v}:** {_redactar_lista_comparecientes_escritura(otorg)}; mayor/es de edad y hábil/es, doy fe en los términos "
        f"del artículo 306 inciso b) del Código Civil y Comercial de la Nación, y {manifiesta_v} bajo declaración jurada que no se "
        f"{encuentra_v} en los supuestos de los artículos 44 y 45 del Código Civil y Comercial de la Nación ni se halla/n inmerso/s "
        f"en un proceso de capacidad restringida. **{interviene_v}:** por derecho propio y **{expresa_v}:** Que por el presente "
        f"instrumento notarial **{confiere_v} {tipo_tit}** a favor de {apod_bloque}, {cuerpo_objeto}"
        f"**FACULTADES:** A tales efectos {la_lo_faculta} para ejecutar todos los actos procesales y administrativos conducentes al "
        f"ejercicio del presente mandato y en particular para que se presente ante los Señores Jueces, Tribunales Superiores e Inferiores, "
        f"Corte Suprema de Justicia de la Nación y autoridades administrativas con escritos, escrituras, documentos y probanzas; entable y "
        f"conteste demandas y contrademandas; prorrogue y decline jurisdicción; reconvenga; ponga y absuelva posiciones; oponga excepciones; "
        f"diga de nulidad o falsedad; tache y recuse; apele y deduzca todo tipo de recursos legales ordinarios y extraordinarios; solicite "
        f"embargos preventivos y definitivos, inhibiciones y sus cancelaciones, testimonios, inscripciones y protocolizaciones; asista a "
        f"audiencias de conciliación y mediación; celebre acuerdos y transacciones; conceda esperas o quitas; solicite nombramiento de peritos "
        f"y produzca toda clase de pruebas; ofrezca y exija fianzas o cauciones; diligencie exhortos, oficios y mandamientos; y realice cuantos "
        f"más trámites y diligencias sean necesarios para el mejor desempeño del presente mandato, cuyas cláusulas son meramente enunciativas "
        f"y no limitativas, el que podrá sustituir en todo o en parte.{fac_extra} {solicita_v} expida copia del presente a favor de {el_la_apod}. "
        f"Leída y ratificada, {suscribe_v} de conformidad por ante mí, escribana autorizante, doy fe."
    )


# =============================================================================
# MINUTAS RPI, CERTIFICADOS, CONCUERDAS Y NOTAS IN.VI.CO.
# =============================================================================

def _bloques_minuta_cv(exp: ExpedienteEscrituraCreate, cfg: ConfiguracionSistema) -> Tuple[str, List[str]]:
    inm = exp.datos_inmueble or DatosInmuebleProtocolar()
    inv = exp.datos_invico or DatosInvico()
    fecha_esc = exp.fecha_escritura or date.today()
    benefs = exp.beneficiarios
    es_hip = exp.tipo == TipoEscritura.INVICO_CV_HIPOTECA
    adq_txt = "; y ".join(
        redactar_persona_protocolo(c.persona, incluir_domicilio=True, incluir_nacionalidad=True) for c in benefs
    )
    num_esc = numero_escritura_en_letras(exp.numero_escritura) if exp.numero_escritura else "[PENDIENTE]"
    precio_txt = monto_en_letras_protocolo(inv.precio_total) if inv.precio_total is not None else "Pesos [COMPLETAR]"
    cert_txt = _armar_certificados_texto_invico(exp.datos_certificados, inm, benefs, incluir_compradores_inhibicion=es_hip)
    fecha_exp = (
        fecha_corta_barra(exp.datos_concuerda.fecha_expedicion)
        if (exp.datos_concuerda and exp.datos_concuerda.fecha_expedicion)
        else fecha_corta_barra(fecha_esc)
    )
    bloques = [
        f"**ADQUIRENTE{'S' if len(benefs) > 1 else ''}:** {adq_txt}.",
        f"**TRANSMITENTE:** INSTITUTO DE VIVIENDA DE CORRIENTES (IN.VI.CO.), CUIT: {cfg.invico_cuit}, con domicilio legal en {cfg.invico_domicilio}.",
        f"**LUGAR Y FECHA DE OTORGAMIENTO:** {cfg.ciudad_defecto}, Departamento de {cfg.departamento_defecto}, Provincia de {cfg.provincia_defecto}, República Argentina, el {fecha_protocolo_larga(fecha_esc)}.",
        f"**ESCRITURA NÚMERO:** {num_esc}.-",
        f"**ESCRIBANA AUTORIZANTE:** {cfg.escribana_nombre}, {cfg.escribana_caracter}, con asiento en esta ciudad.",
        f"**REFERENCIAS DEL INMUEBLE:** {_redactar_inmueble_invico(inm)}.",
        f"**PRECIO:** {precio_txt}, según Minuta N° {inv.numero_minuta or '[N° MINUTA]'} de fecha {inv.fecha_minuta or '[FECHA MINUTA]'} (Expediente N° {inv.numero_expediente or '[N° EXP]'} — Resolución N° {inv.numero_resolucion or '[N° RES]'}).",
        f"**ANTECEDENTES DE DOMINIO:** {(inm.antecedente_dominio or '[COMPLETAR ANTECEDENTE DE DOMINIO]').strip().rstrip('.')}.",
        f"**CERTIFICADOS:** {cert_txt}",
        f"**REGISTRACIONES:** {_armar_registraciones_texto(inm)}",
        f"**RESOLUCIÓN 348/99 AFIP - ARCA:** Se da cumplimiento a lo prescripto en la misma; constancia de CUIT del IN.VI.CO. agregada a la escritura N° {cfg.invico_escritura_personeria_num} del presente protocolo.",
        f"**PERSONERÍA Y REPRESENTACIÓN:** {_personeria_invico_texto(cfg)}",
        "**OBSERVACIONES:** I) Impuesto al acto: Exento por Ley Provincial N° 4.228/88. II) Disposición UIF: Los comparecientes declaran bajo juramento conocer la Ley 25.246, no ser PEP (salvo el Interventor del IN.VI.CO. que sí es PEP) y origen lícito de los fondos. III) Declaración Jurada UIF: Sujeto obligado art. 20 inc. 12 Ley N° 25.246.",
        f"**LUGAR Y FECHA DE EXPEDICIÓN DEL TESTIMONIO:** {cfg.ciudad_defecto} ({cfg.provincia_defecto}), {fecha_exp}.",
    ]
    return "MINUTA DE DOMINIO POR COMPRAVENTA", bloques


def _bloques_minuta_hipoteca(exp: ExpedienteEscrituraCreate, cfg: ConfiguracionSistema) -> Tuple[str, List[str]]:
    inm = exp.datos_inmueble or DatosInmuebleProtocolar()
    inv = exp.datos_invico or DatosInvico()
    fecha_esc = exp.fecha_escritura or date.today()
    benefs = exp.beneficiarios
    deud_txt = "; y ".join(
        redactar_persona_protocolo(c.persona, incluir_domicilio=True, incluir_nacionalidad=True) for c in benefs
    )
    num_esc = numero_escritura_en_letras(exp.numero_escritura) if exp.numero_escritura else "[PENDIENTE]"
    precio_txt = monto_en_letras_protocolo(inv.precio_total) if inv.precio_total is not None else "Pesos [COMPLETAR]"
    cuota_txt = monto_en_letras_protocolo(inv.valor_cuota_actual) if inv.valor_cuota_actual is not None else "Pesos [COMPLETAR]"
    plazo_a_txt = f"{numero_a_letras(inv.plazo_anios)} ({inv.plazo_anios}) años"
    cuotas_txt = f"{numero_a_letras(inv.cantidad_cuotas)} ({inv.cantidad_cuotas}) cuotas mensuales y consecutivas"
    cert_txt = _armar_certificados_texto_invico(exp.datos_certificados, inm, benefs, incluir_compradores_inhibicion=True)
    fecha_exp = (
        fecha_protocolo_larga(exp.datos_concuerda.fecha_expedicion)
        if (exp.datos_concuerda and exp.datos_concuerda.fecha_expedicion)
        else fecha_protocolo_larga(fecha_esc)
    )
    bloques = [
        f"**DEUDOR{'ES' if len(benefs) > 1 else ''}:** {deud_txt}.",
        f"**ACREEDOR:** INSTITUTO DE VIVIENDA DE CORRIENTES (IN.VI.CO.), CUIT: {cfg.invico_cuit}, con domicilio legal en {cfg.invico_domicilio}.",
        f"**LUGAR Y FECHA DE OTORGAMIENTO:** {cfg.ciudad_defecto}, Departamento de {cfg.departamento_defecto}, Provincia de {cfg.provincia_defecto}, República Argentina, el {fecha_protocolo_larga(fecha_esc)}.",
        f"**ESCRITURA NÚMERO:** {num_esc}.-",
        f"**ESCRIBANA AUTORIZANTE:** {cfg.escribana_nombre}, {cfg.escribana_caracter}, con asiento en esta ciudad.",
        f"**CANTIDAD:** La hipoteca se constituye por la suma de {precio_txt}.-",
        f"**PLAZO E INTERESES:** Los saldos deudores deberán amortizarse en el término de {plazo_a_txt} en {cuotas_txt} conforme al sistema de amortización francés (Comunicación A 6278 BCRA), siendo el valor de la cuota actual de {cuota_txt}, devengando un interés de hasta el {int(round(inv.interes_anual))}% anual sobre saldo y punitorio de hasta el {int(round(inv.interes_punitorio))}% anual, actualizable semestralmente por SMVM (Resolución INVICO 1412).",
        "**MOTIVO DEL CRÉDITO:** Adjudicación de Vivienda.",
        f"**REFERENCIAS DEL INMUEBLE:** {_redactar_inmueble_invico(inm)}.",
        f"**1) ANTECEDENTES DE DOMINIO:** {(inm.antecedente_dominio or '[COMPLETAR ANTECEDENTE DE DOMINIO]').strip().rstrip('.')}.",
        f"**2) CERTIFICADOS:** {cert_txt}",
        f"**3) REGISTRACIONES:** {_armar_registraciones_texto(inm)}",
        f"**4) PERSONERÍA Y REPRESENTACIÓN:** {_personeria_invico_texto(cfg)}",
        "**5) OBSERVACIONES:** I) Exento Ley Provincial N° 4.228/88. II) Disposición y Declaración Jurada UIF (Ley N° 25.246, art. 20 inc. 12). III) Transferencia condicionada a autorización previa del IN.VI.CO. y restricción FONAVI por 10 años.",
        f"**LUGAR Y FECHA DE EXPEDICIÓN DEL TESTIMONIO:** {cfg.ciudad_defecto} ({cfg.provincia_defecto}), {fecha_exp}.-",
    ]
    return "MINUTA DE HIPOTECA EN PRIMER GRADO", bloques


def _bloques_minuta_cancelacion(exp: ExpedienteEscrituraCreate, cfg: ConfiguracionSistema) -> Tuple[str, List[str]]:
    inm = exp.datos_inmueble or DatosInmuebleProtocolar()
    inv = exp.datos_invico or DatosInvico()
    fecha_esc = exp.fecha_escritura or date.today()
    benefs = exp.beneficiarios
    deud_label = (
        "DEUDORES"
        if len(benefs) > 1
        else ("DEUDORA" if (benefs and benefs[0].persona.sexo == Sexo.FEMENINO) else "DEUDOR")
    )
    deud_txt = "; y ".join(
        redactar_persona_protocolo(c.persona, incluir_domicilio=True, incluir_nacionalidad=True) for c in benefs
    )
    benef_trat = _nombres_completos_y(benefs, con_tratamiento=True)
    num_esc = numero_escritura_en_letras(exp.numero_escritura) if exp.numero_escritura else "[PENDIENTE]"
    precio_txt = monto_en_letras_protocolo(inv.precio_total) if inv.precio_total is not None else "Pesos [COMPLETAR]"
    depto_rpi = (inm.departamento_rpi or inm.departamento or "Lavalle").strip()
    mat = (inm.matricula_rpi or "[MATRÍCULA RPI]").strip()
    f_insc = inv.fecha_inscripcion_hipoteca or inm.anio_inscripcion_rpi or "[FECHA INSCRIPCIÓN]"
    esc_ant_num = (
        numero_escritura_en_letras(inv.escritura_antecedente_numero).lower()
        if inv.escritura_antecedente_numero
        else "[N° ESC. ANTECEDENTE]"
    )
    antecedente = (inm.antecedente_dominio or "").strip() or (
        f"le corresponde el inmueble a {benef_trat} por compra al IN.VI.CO., formalizada por escritura número "
        f"{esc_ant_num} de fecha {inv.escritura_antecedente_fecha or '[FECHA]'}, autorizada por {inv.escritura_antecedente_escribano or '[ESCRIBANO/A]'}"
    )
    fecha_exp = (
        fecha_protocolo_larga(exp.datos_concuerda.fecha_expedicion)
        if (exp.datos_concuerda and exp.datos_concuerda.fecha_expedicion)
        else fecha_protocolo_larga(fecha_esc)
    )
    num_test = (exp.datos_concuerda.numero_testimonio if exp.datos_concuerda else "Primer") or "Primer"

    bloques = [
        f"**{deud_label}:** {deud_txt}.",
        f"**ACREEDOR:** INSTITUTO DE VIVIENDA DE CORRIENTES (IN.VI.CO.), CUIT: {cfg.invico_cuit}, con domicilio legal en {cfg.invico_domicilio}.",
        f"**LUGAR Y FECHA DEL OTORGAMIENTO:** {cfg.ciudad_defecto}, {cfg.provincia_defecto}, {fecha_protocolo_larga(fecha_esc)}.",
        f"**ESCRIBANA AUTORIZANTE:** Escribana {cfg.escribana_nombre}, {cfg.escribana_caracter} de la localidad de {cfg.ciudad_defecto}.",
        f"**ESCRITURA:** N° {num_esc}.",
        f"**INMUEBLE:** {_redactar_inmueble_invico(inm)}.",
        f"**CANTIDAD - PRECIO DE VENTA E HIPOTECA:** {precio_txt}. Hipoteca en primer grado de privilegio a favor del IN.VI.CO., amortizable en {inv.plazo_anios} años ({inv.cantidad_cuotas} cuotas), interés {int(round(inv.interes_anual))}% anual, punitorio {int(round(inv.interes_punitorio))}% anual.",
        f"**INSCRIPCIÓN:** Inscripto en el Registro de la Propiedad Inmueble al {mat}, del Departamento de {depto_rpi}, el {f_insc}.",
        f"**LEVANTAMIENTO:** Expediente administrativo N° {inv.numero_expediente or '[N° EXP]'} — Minuta N° {inv.numero_minuta or '[N° MINUTA]'} de fecha {inv.fecha_minuta or '[FECHA MINUTA]'} (Gerencia Económica Financiera — Depto. de Recupero del IN.VI.CO.). El Interventor declara totalmente extinguidas las obligaciones, cancelada la garantía hipotecaria y liberado el inmueble gravado.",
        f"**ANTECEDENTE DE DOMINIO:** {antecedente.rstrip('.')}.",
        f"**PERSONERÍA Y REPRESENTACIÓN:** {_personeria_invico_texto(cfg)}",
        f"**RESOLUCIÓN 348/99 AFIP - ARCA:** Se da cumplimiento; constancia de CUIT del IN.VI.CO. agregada a la escritura N° {cfg.invico_escritura_personeria_num} del presente protocolo.",
        "**OBSERVACIONES UIF:** El compareciente declara conocer la Ley N° 25.246 y sus modificatorias y revestir carácter de PEP como Interventor del IN.VI.CO. Doy cumplimiento como sujeto obligado conforme art. 20 inc. 12 Ley N° 25.246.",
        f"**NÚMERO Y FECHA DE EXPEDICIÓN DEL TESTIMONIO:** {num_test} Testimonio, expedido el {fecha_exp}.-",
        f"{cfg.ciudad_defecto}, {cfg.provincia_defecto}, {fecha_exp}.",
    ]
    return "MINUTA DE CANCELACIÓN DE HIPOTECA", bloques


def _bloques_minuta_donacion(exp: ExpedienteEscrituraCreate, cfg: ConfiguracionSistema) -> Tuple[str, List[str]]:
    inm = exp.datos_inmueble or DatosInmuebleProtocolar()
    dc = exp.datos_donacion_cesion or DatosDonacionCesion()
    cert = exp.datos_certificados
    fecha_esc = exp.fecha_escritura or date.today()
    otorg_txt = "; y ".join(
        redactar_persona_protocolo(c.persona, incluir_domicilio=True, incluir_nacionalidad=True) for c in exp.otorgantes
    )
    benef_txt = "; y ".join(
        redactar_persona_protocolo(c.persona, incluir_domicilio=True, incluir_nacionalidad=True) for c in exp.beneficiarios
    )
    num_esc = numero_escritura_en_letras(exp.numero_escritura) if exp.numero_escritura else "[PENDIENTE]"
    num_rpi = cert.numero_certificado_rpi.strip() if (cert and cert.numero_certificado_rpi) else "[N° CERT. RPI]"
    fecha_rpi = fecha_corta_barra(cert.fecha_certificado_rpi) if (cert and cert.fecha_certificado_rpi) else "[FECHA]"
    val_txt = formatear_monto_ar(inm.valuacion_fiscal) if inm.valuacion_fiscal is not None else "$[COMPLETAR]="
    fecha_exp = (
        fecha_protocolo_larga(exp.datos_concuerda.fecha_expedicion)
        if (exp.datos_concuerda and exp.datos_concuerda.fecha_expedicion)
        else fecha_protocolo_larga(fecha_esc)
    )
    tit = "MINUTA: DONACIÓN CON RESERVA DE USUFRUCTO" if dc.con_reserva_usufructo else "MINUTA: DONACIÓN SIMPLE"

    bloques = [
        f"**DONATARIO{'S' if len(exp.beneficiarios) > 1 else ''}:** {benef_txt}.",
        f"**DONANTE{'S' if len(exp.otorgantes) > 1 else ''}:** {otorg_txt}.",
        f"**LUGAR Y FECHA DE OTORGAMIENTO:** En la ciudad de {cfg.ciudad_defecto}, Departamento de {cfg.departamento_defecto}, Provincia de {cfg.provincia_defecto}, República Argentina, el {fecha_protocolo_larga(fecha_esc)}.",
        f"**ESCRIBANA AUTORIZANTE:** {cfg.escribana_nombre}, {cfg.escribana_caracter}, con asiento en esta ciudad.",
        f"**ESCRITURA NÚMERO:** {num_esc}.",
        f"**REFERENCIAS DEL INMUEBLE:** {_redactar_inmueble_particular(inm)}.",
    ]
    if dc.con_asentimiento_conyugal and dc.conyuge_asentimiento:
        cony = dc.conyuge_asentimiento
        bloques.append(
            f"**DECLARACIONES COMPLEMENTARIAS — ASENTIMIENTO CONYUGAL:** Presente {tratamiento_persona(cony)} "
            f"{nombre_civil_persona(cony)} (D.N.I. N° {formatear_dni(cony.dni)}), presta conformidad en los términos del artículo 470 del CCCN."
        )
    bloques.extend([
        f"**ANTECEDENTES DE DOMINIO:** {(inm.antecedente_dominio or '[COMPLETAR ANTECEDENTE DE DOMINIO]').strip().rstrip('.')}.",
        f"**CERTIFICADOS:** A) Certificado RPI N° {num_rpi} de fecha {fecha_rpi}: sin inhibiciones, dominio vigente sin gravámenes. B) Valuación Fiscal: {val_txt}. C) Liberación de certificados de libre deuda art. 139 Ley Provincial N° 1.482.",
        f"**REGISTRACIONES:** {_armar_registraciones_texto(inm)}",
        "**OBSERVACIONES:** a) Impuesto al acto: no corresponde. b) Disposición y Declaración Jurada UIF (Ley N° 25.246, art. 20 inc. 12). c) REIBP: Las partes declaran no hallarse adheridas al régimen de la Ley N° 27.743.",
        f"**LUGAR Y FECHA DE EXPEDICIÓN DEL TESTIMONIO:** {cfg.ciudad_defecto} ({cfg.provincia_defecto}), {fecha_exp}.",
    ])
    return tit, bloques


# =============================================================================
# ADVERTENCIAS / CHECKLIST ANTI-OLVIDOS Y RESÚMENES
# =============================================================================

def calcular_advertencias_expediente(exp: ExpedienteEscrituraCreate) -> List[str]:
    """Checklist automático anti-olvidos y alertas de vencimiento de certificados RPI."""
    advs: List[str] = []
    inm = exp.datos_inmueble
    cert = exp.datos_certificados
    inv = exp.datos_invico

    if exp.tipo in TIPOS_INSCRIBIBLES_RPI:
        if not inm or not (inm.antecedente_dominio and inm.antecedente_dominio.strip()):
            if exp.tipo != TipoEscritura.INVICO_CANCELACION_HIPOTECA or not (inv and inv.escritura_antecedente_numero):
                advs.append("Falta cargar el Antecedente de Dominio (obligatorio en Escritura y Minuta RPI).")
        if not inm or not (inm.adrema and inm.adrema.strip()):
            advs.append("Falta el número de Adrema / Partida Inmobiliaria (requerido para Catastro y Registraciones).")
        if not inm or not (inm.matricula_rpi and inm.matricula_rpi.strip()):
            advs.append("Falta la Matrícula / Folio Real del Registro de la Propiedad Inmueble.")

    if exp.tipo in {TipoEscritura.INVICO_CV_SIMPLE, TipoEscritura.INVICO_CV_HIPOTECA, TipoEscritura.DONACION_SIMPLE}:
        if not cert or not (cert.numero_certificado_rpi and cert.numero_certificado_rpi.strip()):
            advs.append("Todavía no se cargó el N° de Certificado RPI (necesario antes de firmar la escritura).")
        elif cert.fecha_certificado_rpi:
            dias = (date.today() - cert.fecha_certificado_rpi).days
            vigencia = cert.dias_vigencia_rpi or 30
            if dias > vigencia:
                advs.append(
                    f"ATENCIÓN: El Certificado RPI N° {cert.numero_certificado_rpi} fue emitido hace {dias} días "
                    f"(supera la vigencia habitual de {vigencia} días). Verificar ampliación o nuevo certificado."
                )
            elif dias >= vigencia - 7:
                advs.append(
                    f"El Certificado RPI N° {cert.numero_certificado_rpi} vence pronto: lleva {dias} de {vigencia} días."
                )

    if exp.tipo in TIPOS_INVICO:
        if not inv or not (inv.numero_expediente and inv.numero_expediente.strip()):
            advs.append("Falta el N° de Expediente administrativo del IN.VI.CO.")
        if exp.tipo in {TipoEscritura.INVICO_CV_SIMPLE, TipoEscritura.INVICO_CV_HIPOTECA}:
            if not inv or not (inv.numero_resolucion and inv.numero_resolucion.strip()):
                advs.append("Falta el N° de Resolución de adjudicación del IN.VI.CO.")

    if exp.numero_escritura is None:
        advs.append("N° de Escritura pendiente (el expediente está en etapa previa a la firma).")

    return advs


def construir_resumenes_expediente(exp: ExpedienteEscrituraCreate) -> Tuple[str, str, str, str]:
    """Devuelve (resumen_otorgante, resumen_a_favor_de, resumen_objeto, folios_resumen)."""
    if exp.tipo in TIPOS_INVICO:
        otorgante = "IN.VI.CO."
        a_favor = _nombre_corto_personas(exp.beneficiarios) or "Sin asignar"
    elif exp.tipo in {TipoEscritura.PODER_GENERAL, TipoEscritura.PODER_ESPECIAL}:
        if exp.otorgantes:
            p0 = exp.otorgantes[0].persona
            otorgante = f"{p0.apellido.strip().title()}, {p0.nombre.strip().title()}"
            if len(exp.otorgantes) > 1:
                otorgante += " y otros"
        else:
            otorgante = "Sin asignar"
        pod = exp.datos_poder
        a_favor = f"{pod.apoderado_tratamiento} {pod.apoderado_nombre}".strip() if (pod and pod.apoderado_nombre) else "Sin asignar"
    else:
        if exp.otorgantes:
            p0 = exp.otorgantes[0].persona
            otorgante = f"{p0.apellido.strip().title()}, {p0.nombre.strip().title()}"
            if len(exp.otorgantes) > 1:
                otorgante += " y otros"
        else:
            otorgante = "Sin asignar"
        a_favor = _nombre_corto_personas(exp.beneficiarios) or "Sin asignar"

    inv = exp.datos_invico
    dc = exp.datos_donacion_cesion
    precio_sufijo = ""
    if inv and inv.precio_total:
        precio_sufijo = f" ({formatear_monto_ar(inv.precio_total).rstrip('=')})"
    elif dc and not dc.es_gratuita and dc.monto_precio:
        precio_sufijo = f" ({formatear_monto_ar(dc.monto_precio).rstrip('=')})"

    mapa_obj = {
        TipoEscritura.INVICO_CV_SIMPLE: f"Compraventa{precio_sufijo}",
        TipoEscritura.INVICO_CV_HIPOTECA: f"Compraventa con Hipoteca{precio_sufijo}",
        TipoEscritura.INVICO_CANCELACION_HIPOTECA: "Cancelación de Hipoteca",
        TipoEscritura.DONACION_SIMPLE: (
            "Donación con Reserva de Usufructo" if (dc and dc.con_reserva_usufructo) else "Donación Simple"
        ),
        TipoEscritura.CESION_DERECHOS: (
            f"Cesión de Derechos Hereditarios y Posesorios{precio_sufijo}"
            if (dc and dc.es_cesion_hereditaria)
            else f"Cesión de Derechos Posesorios{precio_sufijo}"
        ),
        TipoEscritura.PODER_GENERAL: "Poder General para Asuntos Judiciales y Administrativos",
        TipoEscritura.PODER_ESPECIAL: "Poder Especial para Asuntos Judiciales y Administrativos",
    }
    objeto = mapa_obj[exp.tipo]
    folios = (exp.datos_concuerda.folios_protocolo.strip() if exp.datos_concuerda else "") or ""
    return otorgante, a_favor, objeto, folios


def tipos_documentos_disponibles(tipo: TipoEscritura) -> List[Tuple[str, str]]:
    """Devuelve lista de (tipo_archivo, etiqueta_humana) disponibles para cada tipo de escritura."""
    if tipo == TipoEscritura.INVICO_CV_SIMPLE:
        return [
            ("certificado_catastro", "Pedido Catastro"),
            ("certificado_rpi", "Pedido RPI"),
            ("escritura_matriz", "Escritura Matriz"),
            ("concuerda", "Concuerda / Testimonio"),
            ("minuta_rpi", "Minuta Dominio CV (RPI)"),
            ("nota_invico_firma", "Nota IN.VI.CO. Firma (duplicada)"),
            ("nota_invico_entrega_titulo", "Nota IN.VI.CO. Entrega Título"),
            ("nota_invico_cobro", "Notas Cobro Honorarios (CBU)"),
            ("nota_invico_devolucion", "Nota IN.VI.CO. Devolución"),
        ]
    if tipo == TipoEscritura.INVICO_CV_HIPOTECA:
        return [
            ("certificado_catastro", "Pedido Catastro"),
            ("certificado_rpi", "Pedido RPI (Dominio + Inhibiciones)"),
            ("escritura_matriz", "Escritura Matriz (CV + Hipoteca)"),
            ("concuerda", "Concuerda Compraventa"),
            ("concuerda_hipoteca", "Concuerda Hipoteca"),
            ("minuta_rpi", "Minuta Dominio CV (RPI)"),
            ("minuta_hipoteca", "Minuta Hipoteca 1er Grado (RPI)"),
            ("nota_invico_firma", "Nota IN.VI.CO. Firma (duplicada)"),
            ("nota_invico_entrega_titulo", "Nota IN.VI.CO. Entrega Título"),
            ("nota_invico_cobro", "Notas Cobro Honorarios (CBU)"),
            ("nota_invico_devolucion", "Nota IN.VI.CO. Devolución"),
        ]
    if tipo == TipoEscritura.INVICO_CANCELACION_HIPOTECA:
        return [
            ("escritura_matriz", "Escritura Matriz (Cancelación)"),
            ("concuerda", "Concuerda / Testimonio"),
            ("minuta_rpi", "Minuta Cancelación Hipoteca (RPI)"),
            ("nota_invico_firma", "Nota IN.VI.CO. Firma (duplicada)"),
            ("nota_invico_entrega_titulo", "Nota IN.VI.CO. Entrega Título"),
            ("nota_invico_cobro", "Notas Cobro Honorarios (CBU)"),
            ("nota_invico_devolucion", "Nota IN.VI.CO. Devolución"),
        ]
    if tipo == TipoEscritura.DONACION_SIMPLE:
        return [
            ("certificado_catastro", "Pedido Catastro"),
            ("certificado_rpi", "Pedido RPI"),
            ("escritura_matriz", "Escritura Matriz (Donación)"),
            ("concuerda", "Concuerda / Testimonio"),
            ("minuta_rpi", "Minuta Donación (RPI)"),
        ]
    if tipo == TipoEscritura.CESION_DERECHOS:
        return [
            ("escritura_matriz", "Escritura Matriz (Cesión)"),
            ("concuerda", "Concuerda / Testimonio"),
        ]
    return [
        ("escritura_matriz", "Escritura Matriz (Poder)"),
        ("concuerda", "Concuerda / Testimonio"),
    ]


# =============================================================================
# FUNCIÓN PRINCIPAL DE GENERACIÓN DEL PAQUETE DE UN EXPEDIENTE
# =============================================================================

def generar_documentos_escritura(
    exp: ExpedienteEscrituraCreate,
    cfg: ConfiguracionSistema,
    documentos_dir: Path,
    solo_tipos: Optional[Set[str]] = None,
) -> Tuple[List[ArchivoGenerado], List[str]]:
    """Genera los .docx del expediente protocolar/IN.VI.CO. (todos o solo `solo_tipos`)."""
    anio = exp.anio_protocolo
    num_tag = f"Esc_{exp.numero_escritura:02d}" if exp.numero_escritura else "SinNum"
    _, a_favor, _, _ = construir_resumenes_expediente(exp)
    slug = _slug_seguro(a_favor)
    prefijo = f"{anio}_{num_tag}_{exp.tipo.value}_{slug}"

    inm = exp.datos_inmueble or DatosInmuebleProtocolar()
    inv = exp.datos_invico or DatosInvico()
    cert = exp.datos_certificados or DatosCertificadosProtocolo()
    conc = exp.datos_concuerda or DatosConcuerda()
    fecha_esc = exp.fecha_escritura or date.today()

    base_proto = documentos_dir / str(anio) / "Protocolo"
    disponibles = [t for t, _ in tipos_documentos_disponibles(exp.tipo)]
    # Por defecto no generamos Nota de Devolución salvo que tenga motivo/estado devolución o se pida explícitamente
    por_defecto = [
        t for t in disponibles
        if t != "nota_invico_devolucion"
        or (inv.motivo_devolucion and inv.motivo_devolucion.strip())
        or exp.estado.value == "devuelta_invico"
    ]
    if solo_tipos is not None:
        a_generar = [t for t in disponibles if t in solo_tipos]
    elif exp.tipos_a_generar is not None:
        elegidos = set(exp.tipos_a_generar)
        a_generar = [t for t in disponibles if t in elegidos]
    else:
        a_generar = por_defecto

    archivos: List[ArchivoGenerado] = []

    def registrar(etiqueta: str, ruta: Path, tipo_archivo: str) -> None:
        archivos.append(
            ArchivoGenerado(
                etiqueta=etiqueta,
                nombre_archivo=ruta.name,
                ruta_relativa=str(ruta.relative_to(documentos_dir)).replace("\\", "/"),
                tipo_archivo=tipo_archivo,
            )
        )

    # 1. Pedido de Certificado Valuatorio a Catastro
    if "certificado_catastro" in a_generar:
        f_cat = cert.fecha_pedido_catastro or date.today()
        det_corto = ", ".join(
            p for p in [
                f"Casa {inm.casa_numero}" if inm.casa_numero else "",
                f"Mza. {inm.manzana}" if inm.manzana else "",
                inm.barrio or "",
                inm.localidad or "",
            ] if p
        )
        obj_cat = (
            "Efectuar Escritura de Donación ante el Registro a mi cargo."
            if exp.tipo == TipoEscritura.DONACION_SIMPLE
            else "Efectuar Escritura de Transferencia del dominio a Título de Compraventa ante el Registro a mi cargo."
        )
        ctx_cat = {
            "zona_catastro": cert.zona_catastro or cfg.catastro_zona_defecto,
            "fecha_pedido_larga": fecha_protocolo_larga(f_cat),
            "catastro_director": cfg.catastro_director,
            "adrema": inm.adrema or "[COMPLETAR ADREMA]",
            "detalle_inmueble_corto": det_corto,
            "objeto_catastro": obj_cat,
            "escribana_nombre": cfg.escribana_nombre,
            "escribana_dni": cfg.escribana_dni,
            "escribana_caracter": cfg.escribana_caracter,
            "sede_completa": cfg.sede_completa,
            "email": cfg.email,
            "telefono": cfg.telefono,
            "catastro_gestora_texto": cfg.catastro_gestora_texto,
        }
        ruta = base_proto / "Certificados" / f"{prefijo}_Catastro.docx"
        _render_plantilla("certificado_catastro.docx", ctx_cat, ruta)
        registrar("Pedido Catastro", ruta, "certificado_catastro")

    # 2. Pedido de Certificado de Dominio e Inhibiciones al RPI
    if "certificado_rpi" in a_generar:
        f_rpi = cert.fecha_pedido_rpi or date.today()
        if exp.tipo in TIPOS_INVICO:
            titular = "el INSTITUTO DE VIVIENDA DE CORRIENTES (IN.VI.CO.)"
            if exp.tipo == TipoEscritura.INVICO_CV_HIPOTECA and exp.beneficiarios:
                inhib = (
                    f"si el INSTITUTO DE VIVIENDA DE CORRIENTES (IN.VI.CO.), C.U.I.T.: {cfg.invico_cuit}, "
                    f"y {_nombres_con_dni(exp.beneficiarios)} tienen la libre disposición de sus bienes "
                    f"y no registran inhibiciones generales de bienes."
                )
            else:
                inhib = (
                    f"si el INSTITUTO DE VIVIENDA DE CORRIENTES (IN.VI.CO.), C.U.I.T.: {cfg.invico_cuit}, "
                    f"tiene la libre disposición de sus bienes."
                )
            desc_inm = _redactar_inmueble_invico(inm)
            obj_rpi = (
                "Efectuar escritura de Compraventa con Hipoteca ante el Registro a mi cargo."
                if exp.tipo == TipoEscritura.INVICO_CV_HIPOTECA
                else "Efectuar escritura de Compraventa ante el Registro a mi cargo."
            )
        else:
            titular = _nombres_completos_y(exp.otorgantes, con_tratamiento=True) or "[TITULAR]"
            inhib = f"si {_nombres_con_dni(exp.otorgantes)} tiene/n la libre disposición de sus bienes y no registra/n inhibiciones."
            desc_inm = _redactar_inmueble_particular(inm)
            obj_rpi = "Efectuar escritura de Donación ante el Registro a mi cargo."

        ctx_rpi = {
            "fecha_pedido_larga": fecha_protocolo_larga(f_rpi),
            "rpi_destinatario": cfg.rpi_destinatario,
            "texto_inhibiciones_rpi": inhib,
            "descripcion_inmueble_rpi": desc_inm,
            "titular_registral": titular,
            "texto_inscripcion_rpi": _armar_registraciones_texto(inm),
            "objeto_rpi": obj_rpi,
            "escribana_nombre": cfg.escribana_nombre,
            "escribana_caracter": cfg.escribana_caracter,
            "sede_completa": cfg.sede_completa,
        }
        ruta = base_proto / "Certificados" / f"{prefijo}_RPI.docx"
        _render_plantilla("certificado_rpi.docx", ctx_rpi, ruta)
        registrar("Pedido RPI", ruta, "certificado_rpi")

    # 3. Escritura Matriz (calibrada a 25 líneas por carilla con MirrorMargins)
    if "escritura_matriz" in a_generar:
        if exp.tipo == TipoEscritura.INVICO_CV_SIMPLE:
            cuerpo_md = _construir_escritura_invico_cv_simple(exp, cfg)
        elif exp.tipo == TipoEscritura.INVICO_CV_HIPOTECA:
            cuerpo_md = _construir_escritura_invico_cv_hipoteca(exp, cfg)
        elif exp.tipo == TipoEscritura.INVICO_CANCELACION_HIPOTECA:
            cuerpo_md = _construir_escritura_invico_cancelacion(exp, cfg)
        elif exp.tipo == TipoEscritura.DONACION_SIMPLE:
            cuerpo_md = _construir_escritura_donacion(exp, cfg)
        elif exp.tipo == TipoEscritura.CESION_DERECHOS:
            cuerpo_md = _construir_escritura_cesion(exp, cfg)
        else:
            cuerpo_md = _construir_escritura_poder(exp, cfg)

        ctx_esc = {
            "cuerpo_escritura": texto_a_richtext_con_negritas(cuerpo_md, font_name="Times New Roman", font_size_pt=10.5),
        }
        ruta = base_proto / "Escrituras" / f"{prefijo}_Escritura.docx"
        _render_plantilla("escritura_protocolo.docx", ctx_esc, ruta)
        registrar("Escritura Matriz", ruta, "escritura_matriz")

    # 4. Concuerda / Testimonio (y 2da Concuerda para Hipoteca en CV con Hipoteca)
    f_exp = conc.fecha_expedicion or fecha_esc
    caracter_corto = "Adscripta" if "adscript" in cfg.escribana_caracter.lower() else cfg.escribana_caracter

    def _contexto_concuerda(destinatario: str, fojas_test: str, cant_fojas: int) -> dict:
        return {
            "folios_protocolo": conc.folios_protocolo or "[FOLIOS]",
            "registro_numero": cfg.registro_numero,
            "ciudad_sede": f"{cfg.ciudad_defecto}, {cfg.provincia_defecto}",
            "escribana_nombre": cfg.escribana_nombre,
            "destinatario_concuerda": destinatario,
            "caracter_corto": caracter_corto,
            "numero_testimonio": conc.numero_testimonio or "Primer",
            "fojas_testimonio": fojas_test or "[FOJAS TESTIMONIO]",
            "cantidad_fojas_testimonio": str(cant_fojas),
            "lugar_concuerda": f"{cfg.ciudad_defecto}, ({cfg.provincia_defecto})",
            "dia_letras": dia_a_letras(f_exp.day),
            "mes_nombre": MESES_ES[f_exp.month].capitalize(),
            "anio_con_punto": anio_con_punto(f_exp.year),
        }

    if "concuerda" in a_generar:
        if conc.destinatario_custom and conc.destinatario_custom.strip():
            dest_1 = conc.destinatario_custom.strip()
        elif exp.tipo in {TipoEscritura.INVICO_CV_SIMPLE, TipoEscritura.INVICO_CV_HIPOTECA}:
            lbl = "Compradores" if len(exp.beneficiarios) > 1 else (
                "Compradora" if (exp.beneficiarios and exp.beneficiarios[0].persona.sexo == Sexo.FEMENINO) else "Comprador"
            )
            dest_1 = f"{lbl}: {_nombres_completos_y(exp.beneficiarios)}"
        elif exp.tipo == TipoEscritura.INVICO_CANCELACION_HIPOTECA:
            dest_1 = f"Titular: {_nombres_completos_y(exp.beneficiarios)}"
        elif exp.tipo == TipoEscritura.DONACION_SIMPLE:
            dest_1 = f"Donatario/a: {_nombres_completos_y(exp.beneficiarios)}"
        elif exp.tipo == TipoEscritura.CESION_DERECHOS:
            dest_1 = f"Cesionario/a: {_nombres_completos_y(exp.beneficiarios)}"
        else:
            pod = exp.datos_poder or DatosPoder()
            dest_1 = f"Apoderado/a: {pod.apoderado_tratamiento} {pod.apoderado_nombre}".strip()

        ruta = base_proto / "Concuerdas" / f"{prefijo}_Concuerda.docx"
        _render_plantilla(
            "concuerda_testimonio.docx",
            _contexto_concuerda(dest_1, conc.fojas_testimonio, conc.cantidad_fojas_testimonio),
            ruta,
        )
        etiq_c = "Concuerda Compraventa" if exp.tipo == TipoEscritura.INVICO_CV_HIPOTECA else "Concuerda / Testimonio"
        registrar(etiq_c, ruta, "concuerda")

    if "concuerda_hipoteca" in a_generar and exp.tipo == TipoEscritura.INVICO_CV_HIPOTECA:
        dest_h = "Acreedor Hipotecario: Instituto de Vivienda de Corrientes (IN.VI.CO.)"
        fojas_h = conc.fojas_testimonio_hipoteca or conc.fojas_testimonio
        cant_h = conc.cantidad_fojas_testimonio_hipoteca or conc.cantidad_fojas_testimonio
        ruta = base_proto / "Concuerdas" / f"{prefijo}_Concuerda_Hipoteca.docx"
        _render_plantilla("concuerda_testimonio.docx", _contexto_concuerda(dest_h, fojas_h, cant_h), ruta)
        registrar("Concuerda Hipoteca", ruta, "concuerda_hipoteca")

    # 5. Minutas para RPI
    if "minuta_rpi" in a_generar and exp.tipo in TIPOS_INSCRIBIBLES_RPI:
        if exp.tipo in {TipoEscritura.INVICO_CV_SIMPLE, TipoEscritura.INVICO_CV_HIPOTECA}:
            tit_m, bloques_m = _bloques_minuta_cv(exp, cfg)
            etiq_m = "Minuta Dominio CV (RPI)"
        elif exp.tipo == TipoEscritura.INVICO_CANCELACION_HIPOTECA:
            tit_m, bloques_m = _bloques_minuta_cancelacion(exp, cfg)
            etiq_m = "Minuta Cancelación (RPI)"
        else:
            tit_m, bloques_m = _bloques_minuta_donacion(exp, cfg)
            etiq_m = "Minuta Donación (RPI)"

        ctx_m = {
            "titulo_minuta": tit_m,
            "bloques_minuta": [
                texto_a_richtext_con_negritas(b, font_name="Times New Roman", font_size_pt=10.5) for b in bloques_m
            ],
        }
        ruta = base_proto / "Minutas" / f"{prefijo}_Minuta_RPI.docx"
        _render_plantilla("minuta_rpi.docx", ctx_m, ruta)
        registrar(etiq_m, ruta, "minuta_rpi")

    if "minuta_hipoteca" in a_generar and exp.tipo == TipoEscritura.INVICO_CV_HIPOTECA:
        tit_h, bloques_h = _bloques_minuta_hipoteca(exp, cfg)
        ctx_h = {
            "titulo_minuta": tit_h,
            "bloques_minuta": [
                texto_a_richtext_con_negritas(b, font_name="Times New Roman", font_size_pt=10.5) for b in bloques_h
            ],
        }
        ruta = base_proto / "Minutas" / f"{prefijo}_Minuta_Hipoteca_RPI.docx"
        _render_plantilla("minuta_rpi.docx", ctx_h, ruta)
        registrar("Minuta Hipoteca (RPI)", ruta, "minuta_hipoteca")

    # 6. Notas a IN.VI.CO.
    if exp.tipo in TIPOS_INVICO:
        mapa_acto_inv = {
            TipoEscritura.INVICO_CV_SIMPLE: ("COMPRAVENTA", "Compraventa"),
            TipoEscritura.INVICO_CV_HIPOTECA: ("COMPRAVENTA CON HIPOTECA", "Compraventa con Hipoteca"),
            TipoEscritura.INVICO_CANCELACION_HIPOTECA: ("CANCELACIÓN DE HIPOTECA", "Cancelación de Hipoteca"),
        }
        acto_mayus, acto_tit = mapa_acto_inv[exp.tipo]
        det_viv = ", ".join(
            p for p in [
                f"Casa N° {inm.casa_numero}" if inm.casa_numero else "",
                f'Manzana "{inm.manzana}"' if inm.manzana else "",
                inm.barrio or "",
            ] if p
        ) or "Unidad Habitacional"
        benef_txt = _nombres_completos_y(exp.beneficiarios) or "[ADJUDICATARIO/A]"
        benef_dni = _nombres_con_dni(exp.beneficiarios) or "[ADJUDICATARIO/A]"
        plural_b = len(exp.beneficiarios) > 1
        es_f_b = (not plural_b) and bool(exp.beneficiarios) and exp.beneficiarios[0].persona.sexo == Sexo.FEMENINO

        base_nota = {
            "fecha_nota_larga": fecha_protocolo_larga(fecha_esc),
            "interventor_tratamiento": cfg.invico_interventor_tratamiento,
            "interventor_nombre": cfg.invico_interventor_nombre.upper(),
            "escribana_nombre": cfg.escribana_nombre,
            "escribana_caracter": cfg.escribana_caracter,
            "escribana_cuit": cfg.escribana_cuit,
            "escribana_cbu": cfg.escribana_cbu,
            "ciudad_defecto": cfg.ciudad_defecto,
            "registro_numero": cfg.registro_numero,
            "numero_expediente": inv.numero_expediente or "[N° EXPEDIENTE]",
            "numero_escritura": str(exp.numero_escritura) if exp.numero_escritura else "[PENDIENTE]",
            "fecha_escritura_corta": fecha_corta_barra(fecha_esc),
            "tipo_acto_mayus": acto_mayus,
            "tipo_acto_titulo": acto_tit,
            "beneficiarios_texto": benef_txt,
            "beneficiarios_con_dni": benef_dni,
            "localidad_inmueble": inm.localidad or cfg.ciudad_defecto,
            "departamento_inmueble": inm.departamento or cfg.departamento_defecto,
            "detalle_vivienda_nota": det_viv,
            "motivo_devolucion": (inv.motivo_devolucion or "no posee adjudicación de Adrema / documentación completa, lo que imposibilita realizar la escritura").strip().rstrip("."),
            "encabezado_adjudicatario": "LOS que suscriben" if plural_b else ("LA que suscribe" if es_f_b else "EL que suscribe"),
            "adjudicatario_rol": "adjudicatarios" if plural_b else ("adjudicataria" if es_f_b else "adjudicatario"),
        }

        if "nota_invico_firma" in a_generar:
            ruta = base_proto / "Notas_INVICO" / f"{prefijo}_Nota_Firma.docx"
            _render_plantilla("nota_invico_firma.docx", base_nota, ruta)
            registrar("Nota IN.VI.CO. Firma", ruta, "nota_invico_firma")

        if "nota_invico_entrega_titulo" in a_generar:
            ruta = base_proto / "Notas_INVICO" / f"{prefijo}_Nota_Entrega_Titulo.docx"
            _render_plantilla("nota_invico_entrega_titulo.docx", base_nota, ruta)
            registrar("Nota IN.VI.CO. Entrega Título", ruta, "nota_invico_entrega_titulo")

        if "nota_invico_cobro" in a_generar:
            ruta = base_proto / "Notas_INVICO" / f"{prefijo}_Notas_Cobro.docx"
            _render_plantilla("nota_invico_cobro.docx", base_nota, ruta)
            registrar("Notas Cobro (Adjud. + CBU)", ruta, "nota_invico_cobro")

        if "nota_invico_devolucion" in a_generar:
            ruta = base_proto / "Notas_INVICO" / f"{prefijo}_Nota_Devolucion.docx"
            _render_plantilla("nota_invico_devolucion.docx", base_nota, ruta)
            registrar("Nota IN.VI.CO. Devolución", ruta, "nota_invico_devolucion")

    advertencias = calcular_advertencias_expediente(exp)
    return archivos, advertencias


# =============================================================================
# ÍNDICE DE PROTOCOLO (ORDENADO ALFABÉTICAMENTE POR OTORGANTE)
# =============================================================================

def ruta_relativa_indice_protocolo(anio: int) -> str:
    return f"{anio}/Protocolo/Indices/Indice_Protocolo_{anio}.docx"


def generar_indice_protocolo_docx(
    expedientes: List[ExpedienteEscritura],
    anio: int,
    documentos_dir: Path,
) -> ArchivoGenerado:
    """Genera el Índice de Protocolo en A4 apaisada, ordenado alfabéticamente por Otorgante."""
    # Solo incluimos expedientes que tienen número de escritura o fecha (o todos los no devueltos)
    activos = [e for e in expedientes if e.estado.value != "devuelta_invico"]
    ordenados = sorted(
        activos,
        key=lambda e: (
            (e.resumen_otorgante or "").strip().lower(),
            e.numero_escritura or 9999,
            (e.resumen_a_favor_de or "").strip().lower(),
        ),
    )

    filas = [
        {
            "otorgante": "---------------------------",
            "a_favor_de": "---------------------------",
            "objeto": "ACTA DE APERTURA",
            "fecha": f"02/01/{str(anio)[-2:]}",
            "numero_escritura": "Acta de Apertura",
            "folio": "01",
        }
    ]
    for e in ordenados:
        num_str = f"{e.numero_escritura:02d}" if e.numero_escritura is not None else "Pend."
        fecha_str = e.fecha_escritura.strftime("%d/%m/%y") if e.fecha_escritura else "—"
        filas.append(
            {
                "otorgante": e.resumen_otorgante,
                "a_favor_de": e.resumen_a_favor_de,
                "objeto": e.resumen_objeto,
                "fecha": fecha_str,
                "numero_escritura": num_str,
                "folio": e.folios_resumen or "—",
            }
        )

    ruta = documentos_dir / str(anio) / "Protocolo" / "Indices" / f"Indice_Protocolo_{anio}.docx"
    _render_plantilla("indice_protocolo.docx", {"anio": anio, "filas": filas}, ruta)
    return ArchivoGenerado(
        etiqueta=f"Índice Protocolo {anio}",
        nombre_archivo=ruta.name,
        ruta_relativa=str(ruta.relative_to(documentos_dir)).replace("\\", "/"),
        tipo_archivo="indice_protocolo",
    )
