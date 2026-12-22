"""Utilidades notariales argentinas: CUIL, DNI PDF417, números/fechas/montos a letras,
concordancia de género/plural y armado de comparecientes."""

from __future__ import annotations

import calendar
import math
import re
from datetime import date, timedelta
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

from num2words import num2words
from docxtpl import RichText

from backend.app.models.schemas import (
    ComparecienteActa,
    EstadoCivil,
    PersonaBase,
    Sexo,
)

MESES_ES = {
    1: "enero",
    2: "febrero",
    3: "marzo",
    4: "abril",
    5: "mayo",
    6: "junio",
    7: "julio",
    8: "agosto",
    9: "septiembre",
    10: "octubre",
    11: "noviembre",
    12: "diciembre",
}

PESOS_CUIL = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]


def limpiar_dni(dni: str) -> str:
    """Devuelve solo los dígitos del DNI."""
    return re.sub(r"\D", "", dni or "")


def formatear_dni(dni: str) -> str:
    """Formatea un DNI argentino con puntos. Ej: '45456802' -> '45.456.802'."""
    digitos = limpiar_dni(dni)
    if not digitos:
        return ""
    return f"{int(digitos):,}".replace(",", ".")


def calcular_cuil(dni: str, sexo: Sexo) -> str:
    """Calcula el CUIL argentino válido (módulo 11) a partir de DNI y sexo."""
    digitos = limpiar_dni(dni).zfill(8)
    if len(digitos) != 8:
        raise ValueError("El DNI debe tener entre 7 y 8 dígitos para calcular el CUIL.")

    prefijo = "20" if sexo == Sexo.MASCULINO else "27"
    base = prefijo + digitos
    suma = sum(int(d) * p for d, p in zip(base, PESOS_CUIL))
    resto = suma % 11

    if resto == 0:
        verificador = 0
    elif resto == 1:
        prefijo = "23"
        verificador = 9 if sexo == Sexo.MASCULINO else 4
    else:
        verificador = 11 - resto

    return f"{prefijo}-{digitos}-{verificador}"


def validar_cuil(cuil: str) -> bool:
    """Valida el dígito verificador de un CUIL/CUIT argentino."""
    digitos = re.sub(r"\D", "", cuil or "")
    if len(digitos) != 11:
        return False
    suma = sum(int(d) * p for d, p in zip(digitos[:10], PESOS_CUIL))
    resto = suma % 11
    esperado = 0 if resto == 0 else (9 if resto == 1 else 11 - resto)
    return int(digitos[10]) == esperado


def formatear_cuil(cuil: str) -> str:
    """Normaliza CUIL al formato XX-XXXXXXXX-X."""
    digitos = re.sub(r"\D", "", cuil or "")
    if len(digitos) == 11:
        return f"{digitos[:2]}-{digitos[2:10]}-{digitos[10]}"
    return cuil.strip()


def parsear_codigo_dni_argentino(codigo: str) -> Dict[str, Optional[str]]:
    """Parsea el texto leído del código de barras PDF417 del DNI argentino (formato nuevo y viejo).

    Formato nuevo (tarjeta actual):
      00456789123@APELLIDO@NOMBRE@M@45456802@A@19/10/2003@15/06/2020@209
    Formato viejo (empieza con @):
      @DNI@EJEMPLAR@...@APELLIDO@NOMBRE@NACIONALIDAD@DD/MM/YYYY@SEXO@...
    """
    raw = (codigo or "").strip()
    partes = raw.split("@")
    if len(partes) < 7:
        raise ValueError("El texto no parece un código de barras PDF417 de DNI argentino.")

    def parse_fecha_ddmmyyyy(txt: str) -> Optional[str]:
        m = re.match(r"^(\d{2})[/-](\d{2})[/-](\d{4})$", txt.strip())
        if not m:
            return None
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return date(y, mo, d).isoformat()

    # Formato viejo (primer elemento vacío porque inicia con '@')
    if partes[0] == "" and len(partes) >= 9:
        dni_raw = limpiar_dni(partes[1])
        apellido = partes[4].strip().upper()
        nombre = partes[5].strip().upper()
        fecha_nac = parse_fecha_ddmmyyyy(partes[7]) if len(partes) > 7 else None
        sexo_raw = partes[8].strip().upper() if len(partes) > 8 else "M"
    else:
        # Formato nuevo
        apellido = partes[1].strip().upper()
        nombre = partes[2].strip().upper()
        sexo_raw = partes[3].strip().upper()
        dni_raw = limpiar_dni(partes[4])
        fecha_nac = parse_fecha_ddmmyyyy(partes[6]) if len(partes) > 6 else None

    sexo = Sexo.FEMENINO if sexo_raw.startswith("F") else Sexo.MASCULINO
    cuil = None
    try:
        cuil = calcular_cuil(dni_raw, sexo)
    except ValueError:
        cuil = None

    return {
        "apellido": apellido,
        "nombre": nombre,
        "dni": formatear_dni(dni_raw),
        "cuil": cuil,
        "sexo": sexo.value,
        "fecha_nacimiento": fecha_nac,
        "nacionalidad": "argentina",
    }


def numero_a_letras(n: int) -> str:
    """Convierte un número entero a letras en español (ej. 119 -> 'ciento diecinueve')."""
    txt = num2words(n, lang="es")
    # Correcciones de estilo notarial argentino
    if n == 1:
        return "uno"
    return txt


def dia_a_letras(dia: int) -> str:
    """Convierte el día del mes a letras para redacción notarial."""
    if dia == 1:
        return "un"
    return num2words(dia, lang="es")


def anio_a_letras(anio: int) -> str:
    """Convierte el año a letras (ej. 2026 -> 'dos mil veintiséis')."""
    return num2words(anio, lang="es")


def fecha_corta_barra(f: date) -> str:
    """Ej: 14/12/2026."""
    return f.strftime("%d/%m/%Y")


def fecha_larga(f: date) -> str:
    """Ej: 14 de diciembre de 2026."""
    return f"{f.day:02d} de {MESES_ES[f.month]} de {f.year}"


def fecha_en_letras_contrato(f: date) -> str:
    """Ej: a los catorce días del mes de diciembre del año dos mil veintiséis."""
    if f.day == 1:
        return f"al primer día del mes de {MESES_ES[f.month]} del año {anio_a_letras(f.year)}"
    return f"a los {dia_a_letras(f.day)} días del mes de {MESES_ES[f.month]} del año {anio_a_letras(f.year)}"


def formatear_monto_ar(monto: float) -> str:
    """Formatea un número al estilo argentino con puntos de miles y coma decimal. Ej: 380218.75 -> '$380.218,75='."""
    entero = int(round(monto))
    if abs(monto - entero) < 0.005:
        return f"${entero:,}=".replace(",", ".")
    entero_part = int(math.floor(monto))
    centavos = int(round((monto - entero_part) * 100))
    if centavos == 100:
        entero_part += 1
        centavos = 0
    entero_fmt = f"{entero_part:,}".replace(",", ".")
    return f"${entero_fmt},{centavos:02d}="


def monto_en_letras(monto: float) -> str:
    """Ej: 500000 -> 'PESOS QUINIENTOS MIL ($500.000=)'."""
    entero = int(math.floor(monto))
    centavos = int(round((monto - entero) * 100))
    letras = num2words(entero, lang="es").upper()
    # "UN MIL" -> "MIL" si corresponde, y apócope "VEINTIUNO MIL" -> "VEINTIÚN MIL"
    letras = re.sub(r"\bUNO MIL\b", "UN MIL", letras)
    letras = re.sub(r"VEINTIUNO MIL\b", "VEINTIÚN MIL", letras)
    if centavos > 0:
        cent_letras = num2words(centavos, lang="es").upper()
        return f"PESOS {letras} CON {cent_letras} CENTAVOS ({formatear_monto_ar(monto)})"
    return f"PESOS {letras} ({formatear_monto_ar(monto)})"


def plazo_en_letras(meses: int) -> str:
    """Ej: 12 -> 'DOCE (12) MESES', 36 -> 'TREINTA Y SEIS (36) MESES'."""
    if meses % 12 == 0 and meses >= 24:
        anios = meses // 12
        return f"{num2words(anios, lang='es').upper()} ({anios}) AÑOS"
    return f"{num2words(meses, lang='es').upper()} ({meses}) MESES"


def periodicidad_ajuste_texto(cada_meses: int) -> Tuple[str, str, str]:
    """Devuelve (adverbio, adjetivo_periodo, cantidad_inicial_letras).
    Ej: 3 -> ('trimestralmente', 'trimestral', 'TRES (3)')
    """
    mapa = {
        1: ("mensualmente", "mensual", "UN (1)"),
        2: ("bimestralmente", "bimestral", "DOS (2)"),
        3: ("trimestralmente", "trimestral", "TRES (3)"),
        4: ("cuatrimestralmente", "cuatrimestral", "CUATRO (4)"),
        6: ("semestralmente", "semestral", "SEIS (6)"),
        12: ("anualmente", "anual", "DOCE (12)"),
    }
    if cada_meses in mapa:
        return mapa[cada_meses]
    return (
        f"cada {cada_meses} meses",
        f"de {cada_meses} meses",
        f"{num2words(cada_meses, lang='es').upper()} ({cada_meses})",
    )


def calcular_fecha_vencimiento(fecha_inicio: date, plazo_meses: int) -> date:
    """Calcula la fecha exacta de vencimiento: fecha_inicio + plazo_meses - 1 día."""
    total_meses = (fecha_inicio.month - 1) + plazo_meses
    anio = fecha_inicio.year + total_meses // 12
    mes = (total_meses % 12) + 1
    ultimo_dia_mes = calendar.monthrange(anio, mes)[1]
    dia = min(fecha_inicio.day, ultimo_dia_mes)
    fecha_aniversario = date(anio, mes, dia)
    return fecha_aniversario - timedelta(days=1)


def formatear_porcentaje(pct: float) -> str:
    """Ej: 15.0 -> '15%', 12.5 -> '12,5%'."""
    if abs(pct - round(pct)) < 1e-6:
        return f"{int(round(pct))}%"
    return f"{pct:.2f}".rstrip("0").rstrip(".").replace(".", ",") + "%"


def calcular_cronograma_alquiler(
    canon_inicial: float,
    plazo_meses: int,
    fecha_inicio: date,
    ajuste_cada_meses: int,
    indice_ajuste: str,
    porcentaje_fijo: Optional[float] = None,
) -> Dict[str, object]:
    """Calcula el total del contrato, la retención D.G.R. Corrientes (1%) y el detalle por tramos
    cuando se pacta aumento por porcentaje fijo compuesto (tal como en los contratos reales de la escribanía).
    """
    canon = float(canon_inicial or 0.0)
    meses = max(1, int(plazo_meses or 1))
    cada = max(1, int(ajuste_cada_meses or 3))

    if indice_ajuste == "PORCENTAJE_FIJO" and porcentaje_fijo and porcentaje_fijo > 0:
        tramos = []
        total = 0.0
        monto_actual = canon
        mes_cursor = 0
        anio_previo: Optional[int] = None
        factor = 1.0 + (float(porcentaje_fijo) / 100.0)

        while mes_cursor < meses:
            cant = min(cada, meses - mes_cursor)
            nombres_meses = []
            anios_tramo = []
            for offset in range(cant):
                idx_abs = (fecha_inicio.month - 1) + mes_cursor + offset
                anio_m = fecha_inicio.year + (idx_abs // 12)
                mes_m = (idx_abs % 12) + 1
                nombres_meses.append(MESES_ES[mes_m].capitalize())
                anios_tramo.append(anio_m)

            monto_red = round(monto_actual, 2)
            subtotal = round(monto_red * cant, 2)
            total = round(total + subtotal, 2)

            anio_ini = anios_tramo[0]
            prefijo_anio = f"año {anio_ini} " if (anio_previo is not None and anio_ini != anio_previo) else ""
            anio_previo = anios_tramo[-1]
            etiqueta = f"{prefijo_anio}{'-'.join(nombres_meses)}: {formatear_monto_ar(monto_red)}"

            tramos.append(
                {
                    "meses": nombres_meses,
                    "anio": anio_ini,
                    "cantidad_meses": cant,
                    "monto_mensual": monto_red,
                    "subtotal": subtotal,
                    "etiqueta": etiqueta,
                }
            )
            monto_actual = monto_actual * factor
            mes_cursor += cant

        detalle_texto = "; ".join(t["etiqueta"] for t in tramos)
        retencion_dgr = round(total * 0.01, 2)
        return {
            "es_porcentaje_fijo": True,
            "tramos": tramos,
            "detalle_texto": detalle_texto,
            "total_contrato": total,
            "retencion_dgr": retencion_dgr,
        }

    total = round(canon * meses, 2)
    retencion_dgr = round(total * 0.01, 2)
    return {
        "es_porcentaje_fijo": False,
        "tramos": [],
        "detalle_texto": "",
        "total_contrato": total,
        "retencion_dgr": retencion_dgr,
    }


# --- CONCORDANCIA DE GÉNERO Y REDACCIÓN DE PERSONAS ---

def rol_con_genero(rol: str, sexo: Sexo) -> str:
    """Ajusta un rol notarial al género de la persona."""
    r = rol.strip().upper()
    femeninos = {
        "VENDEDOR": "VENDEDORA",
        "COMPRADOR": "COMPRADORA",
        "COMODANTE": "COMODANTE",
        "COMODATARIO": "COMODATARIA",
        "LOCADOR": "LOCADORA",
        "LOCATARIO": "LOCATARIA",
        "GARANTE": "GARANTE",
        "SOLICITANTE": "SOLICITANTE",
        "AUTORIZANTE": "AUTORIZANTE",
        "COMPRADOR-SOLICITANTE": "COMPRADORA-SOLICITANTE",
        "CEDENTE": "CEDENTE",
        "CESIONARIO": "CESIONARIA",
        "DONANTE": "DONANTE",
        "DONATARIO": "DONATARIA",
        "ARRENDADOR": "ARRENDADORA",
        "ARRENDATARIO": "ARRENDATARIA",
    }
    if sexo == Sexo.FEMENINO and r in femeninos:
        return femeninos[r]
    return r


def estado_civil_texto(persona: PersonaBase) -> str:
    """Arma el texto de estado civil con concordancia de género, nupcias, cónyuge o padres."""
    es_f = persona.sexo == Sexo.FEMENINO
    base_map = {
        EstadoCivil.SOLTERO: "soltera" if es_f else "soltero",
        EstadoCivil.CASADO: "casada" if es_f else "casado",
        EstadoCivil.DIVORCIADO: "divorciada" if es_f else "divorciado",
        EstadoCivil.VIUDO: "viuda" if es_f else "viudo",
    }
    txt = base_map[persona.estado_civil]
    if persona.estado_civil == EstadoCivil.CASADO and persona.conyuge_nombre:
        nup = persona.nupcias or "primeras nupcias"
        txt += f" en {nup} con {persona.conyuge_nombre.strip()}"
    elif persona.estado_civil == EstadoCivil.DIVORCIADO and persona.conyuge_nombre:
        txt += f" de {persona.conyuge_nombre.strip()}"
    elif persona.estado_civil == EstadoCivil.SOLTERO and persona.padres:
        hijo_a = "hija" if es_f else "hijo"
        txt += f", {hijo_a} de {persona.padres.strip()}"
    return txt


def nacionalidad_con_genero(persona: PersonaBase) -> str:
    """Normaliza la nacionalidad en femenino para acompañar 'de nacionalidad ...', preservando mayúscula inicial."""
    nac_raw = (persona.nacionalidad or "argentina").strip()
    nac_sin_prefijo = re.sub(r"^de\s+nacionalidad\s+", "", nac_raw, flags=re.IGNORECASE).strip()
    if not nac_sin_prefijo:
        return "argentina"

    nac_low = nac_sin_prefijo.lower()
    mapa_f = {
        "argentino": "argentina",
        "boliviano": "boliviana",
        "paraguayo": "paraguaya",
        "uruguayo": "uruguaya",
        "brasileño": "brasileña",
        "brasileno": "brasileña",
        "chileno": "chilena",
        "peruano": "peruana",
        "venezolano": "venezolana",
        "colombiano": "colombiana",
        "ecuatoriano": "ecuatoriana",
        "italiano": "italiana",
        "español": "española",
        "espanol": "española",
        "mexicano": "mexicana",
    }
    if nac_low in mapa_f:
        fem = mapa_f[nac_low]
        if nac_sin_prefijo[0].isupper():
            return fem[0].upper() + fem[1:]
        return fem
    return nac_sin_prefijo


def hectareas_en_letras(hectareas: float) -> str:
    """Ej: 2.0 -> 'DOS (2) HECTÁREAS', 1.5 -> 'UNA HECTÁREA Y MEDIA (1,5 has.)'."""
    if abs(hectareas - 1.0) < 1e-6:
        return "UNA (1) HECTÁREA"
    if abs(hectareas - 1.5) < 1e-6:
        return "UNA HECTÁREA Y MEDIA (1,5 has.)"
    if abs(hectareas - round(hectareas)) < 1e-6:
        n = int(round(hectareas))
        letras = num2words(n, lang="es").upper()
        letras = re.sub(r"\bVEINTIUNO\b", "VEINTIÚN", letras)
        return f"{letras} ({n}) HECTÁREAS"
    fmt = f"{hectareas:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    return f"{fmt} HECTÁREAS ({fmt} has.)"


def calcular_resumen_arrendamiento(
    hectareas: float,
    plazo_anios: int,
    modalidad_precio: str,
    monto_pesos: Optional[float] = None,
    ajuste_indice: str = "IPC",
    porcentaje_fijo: Optional[float] = None,
    cantidad_unidad: Optional[float] = None,
    precio_referencia_unidad: Optional[float] = None,
) -> Dict[str, object]:
    """Calcula el monto total del contrato de arrendamiento rural y la retención D.G.R. Corrientes (1%)."""
    anios = max(1, int(plazo_anios or 1))
    meses = anios * 12
    has = float(hectareas or 0.0)

    if modalidad_precio == "pesos_anual":
        canon_anual = float(monto_pesos or 0.0)
        if ajuste_indice == "PORCENTAJE_FIJO" and porcentaje_fijo and porcentaje_fijo > 0:
            total = 0.0
            actual = canon_anual
            factor = 1.0 + float(porcentaje_fijo) / 100.0
            tramos = []
            for i in range(1, anios + 1):
                m_red = round(actual, 2)
                total = round(total + m_red, 2)
                tramos.append(f"Año {i}: {formatear_monto_ar(m_red)}")
                actual *= factor
            return {
                "total_contrato": total,
                "retencion_dgr": round(total * 0.01, 2),
                "detalle_tramos": "; ".join(tramos),
            }
        total = round(canon_anual * anios, 2)
        return {
            "total_contrato": total,
            "retencion_dgr": round(total * 0.01, 2),
            "detalle_tramos": "",
        }

    if modalidad_precio == "pesos_mensual":
        canon_mensual = float(monto_pesos or 0.0)
        total = round(canon_mensual * meses, 2)
        return {
            "total_contrato": total,
            "retencion_dgr": round(total * 0.01, 2),
            "detalle_tramos": "",
        }

    if modalidad_precio == "kg_novillo":
        kg = float(cantidad_unidad or 1.0)
        precio_kg = float(precio_referencia_unidad or 0.0)
        total = round(has * kg * precio_kg * meses, 2)
        return {
            "total_contrato": total,
            "retencion_dgr": round(total * 0.01, 2),
            "detalle_tramos": "",
        }

    if modalidad_precio == "litros_gasoil":
        lts = float(cantidad_unidad or 0.0)
        precio_lt = float(precio_referencia_unidad or 0.0)
        total = round(has * lts * precio_lt * anios, 2)
        return {
            "total_contrato": total,
            "retencion_dgr": round(total * 0.01, 2),
            "detalle_tramos": "",
        }

    return {"total_contrato": 0.0, "retencion_dgr": 0.0, "detalle_tramos": ""}


def domicilio_completo(persona: PersonaBase) -> str:
    """Arma el domicilio usando solo los campos cargados, evitando duplicar localidad/departamento/provincia."""
    dom = persona.domicilio.strip().rstrip(",.")
    loc = (persona.localidad or "").strip()
    depto = (persona.departamento or "").strip()
    prov = (persona.provincia or "").strip()

    dom_low = dom.lower()
    if loc and prov and loc.lower() in dom_low and prov.lower() in dom_low:
        return dom

    partes = [dom]
    if loc and loc.lower() not in dom_low:
        partes.append(f"de la ciudad de {loc}")
    if depto and depto.lower() not in dom_low:
        partes.append(f"Departamento de {depto}")
    if prov and prov.lower() not in dom_low:
        partes.append(f"Provincia de {prov}")
    return ", ".join(partes)


def texto_a_richtext_con_negritas(
    texto_marcado: str,
    font_name: str = "Times New Roman",
    font_size_pt: float = 10.5,
) -> RichText:
    """Convierte texto con marcadores `**negrita**` en un objeto RichText de docxtpl."""
    rt = RichText()
    size_hp = int(round(font_size_pt * 2))
    partes = re.split(r"(\*\*.*?\*\*)", texto_marcado or "")
    for parte in partes:
        if not parte:
            continue
        if parte.startswith("**") and parte.endswith("**") and len(parte) > 4:
            rt.add(parte[2:-2], bold=True, font=font_name, size=size_hp)
        else:
            rt.add(parte, bold=False, font=font_name, size=size_hp)
    return rt


def quitar_marcadores_negrita(texto_marcado: str) -> str:
    """Elimina marcadores `**...**` dejando texto plano limpio."""
    return re.sub(r"\*\*(.*?)\*\*", r"\1", texto_marcado or "")


def redactar_persona_inline(
    persona: PersonaBase,
    incluir_rol: Optional[str] = None,
    con_negritas: bool = False,
) -> str:
    """Redacta la identificación completa de una persona según el estilo de la Escribanía López.

    Si `con_negritas=True`, envuelve el nombre y el rol con `**...**` para convertir a RichText.
    """
    es_f = persona.sexo == Sexo.FEMENINO
    nombre_completo = f"{persona.apellido.strip().upper()}, {persona.nombre.strip().upper()}"
    dni_fmt = formatear_dni(persona.dni)

    cuil_str = ""
    if persona.cuil and persona.cuil.strip():
        cuil_str = f", C.U.I.L. N° {formatear_cuil(persona.cuil)}"
    else:
        try:
            cuil_str = f", C.U.I.L. N° {calcular_cuil(persona.dni, persona.sexo)}"
        except ValueError:
            cuil_str = ""

    nac_str = ""
    if persona.fecha_nacimiento:
        nacido_a = "nacida" if es_f else "nacido"
        nac_str = f", {nacido_a} el {fecha_corta_barra(persona.fecha_nacimiento)}"

    ec = estado_civil_texto(persona)
    nacionalidad = nacionalidad_con_genero(persona)
    domiciliado_a = "domiciliada" if es_f else "domiciliado"
    dom = domicilio_completo(persona)

    nombre_fmt = f"**{nombre_completo}**" if con_negritas else nombre_completo
    texto = f"{nombre_fmt}: D.N.I. N° {dni_fmt}{cuil_str}{nac_str}, {ec}, de nacionalidad {nacionalidad}, {domiciliado_a} en {dom}"
    if incluir_rol:
        rol_ok = rol_con_genero(incluir_rol, persona.sexo)
        rol_fmt = f"**{rol_ok}**" if con_negritas else rol_ok
        texto += f", (como {rol_fmt})"
    return texto


def redactar_bloque_comparecientes(
    comparecientes: List[ComparecienteActa],
    es_vendedor_y_conyuge: bool = False,
    es_menor_con_autorizacion: bool = False,
    con_negritas: bool = False,
) -> str:
    """Arma el párrafo completo de comparecientes con concordancia exacta de género y número."""
    if not comparecientes:
        return ""

    def b(txt: str) -> str:
        return f"**{txt}**" if con_negritas else txt

    # Caso especial: Menor con autorización parental (Art. 645 CCCN)
    if es_menor_con_autorizacion and len(comparecientes) >= 2:
        autorizantes = [c for c in comparecientes if not c.es_menor]
        menores = [c for c in comparecientes if c.es_menor]
        if autorizantes and menores:
            menor = menores[0]
            hijo_a = "su hija" if menor.persona.sexo == Sexo.FEMENINO else "su hijo"
            partes_aut = [redactar_persona_inline(a.persona, con_negritas=con_negritas) for a in autorizantes]
            txt_aut = " y ".join(partes_aut)
            txt_menor = redactar_persona_inline(menor.persona, con_negritas=con_negritas)
            rol_menor = rol_con_genero(menor.rol or "SOLICITANTE", menor.persona.sexo)
            este_esta = "esta última" if menor.persona.sexo == Sexo.FEMENINO else "este último"
            inciso = autorizantes[0].articulo_306 or "b"
            return (
                f"{txt_aut}; en ejercicio de la {b('RESPONSABILIDAD PARENTAL')} de {hijo_a} {txt_menor}, "
                f"interviene {este_esta} por sí (como {b(rol_menor)}); doy fe en los términos del artículo 306 "
                f"inciso {inciso}) del Código Civil y Comercial de la Nación, realizando la presente conforme "
                f"al Reglamento de Actuación Notarial de Certificación de Firmas e Impresiones Digitales "
                f"(Resolución 67/15 del Colegio de Escribanos de la Provincia de Corrientes) y artículo 645 del CCCN; "
                f"y manifiestan que son hábiles para este acto, que no se encuentran comprendidos en los términos "
                f"de los artículos 44 y 45; todos los artículos relacionados del Código Civil y Comercial de la Nación."
            )

    # Caso especial: Vendedor y su cónyuge (Art. 470 CCCN)
    if es_vendedor_y_conyuge and len(comparecientes) == 2:
        c1, c2 = comparecientes[0], comparecientes[1]
        p1 = redactar_persona_inline(c1.persona, con_negritas=con_negritas)
        p2 = redactar_persona_inline(c2.persona, con_negritas=con_negritas)
        rol_v = rol_con_genero("VENDEDOR", c1.persona.sexo)
        inciso = c1.articulo_306 or "b"
        return (
            f"Los cónyuges: {p1}; y {p2}, (como {b(rol_v)} y su {b('CÓNYUGE')} prestando el asentimiento en los términos "
            f"del artículo 470 del C.C.C.N.); intervienen por sí, los datos personales y los domicilios surgen "
            f"de los D.N.I. que tengo a la vista para este acto, doy fe en los términos del artículo 306 inciso {inciso}); "
            f"y manifiestan que son hábiles para este acto, que no se encuentran comprendidos en los términos "
            f"de los artículos 44 y 45; todos los artículos relacionados del Código Civil y Comercial de la Nación."
        )

    # Caso general (1 o más personas)
    items = [redactar_persona_inline(c.persona, incluir_rol=c.rol, con_negritas=con_negritas) for c in comparecientes]
    if len(items) == 1:
        cuerpo = items[0]
        es_f = comparecientes[0].persona.sexo == Sexo.FEMENINO
        comprendido_a = "comprendida" if es_f else "comprendido"
        inciso = comparecientes[0].articulo_306 or "b"
        cierre = (
            f"; interviene por sí, los datos personales y el domicilio surgen del D.N.I. que tengo a la vista "
            f"para este acto, doy fe en los términos del artículo 306 inciso {inciso}); y manifiesta que es hábil "
            f"para este acto, que no se encuentra {comprendido_a} en los términos de los artículos 44 y 45; "
            f"todos los artículos relacionados del Código Civil y Comercial de la Nación."
        )
        return cuerpo + cierre

    # Plural (2 o más personas)
    if len(items) == 2:
        cuerpo = f"{items[0]}; y {items[1]}"
    else:
        cuerpo = "; ".join(items[:-1]) + f"; y {items[-1]}"

    todos_fem = all(c.persona.sexo == Sexo.FEMENINO for c in comparecientes)
    comprendidos_as = "comprendidas" if todos_fem else "comprendidos"
    inciso = comparecientes[0].articulo_306 or "b"
    cierre = (
        f"; intervienen por sí, los datos personales y los domicilios surgen de los D.N.I. que tengo a la vista "
        f"para este acto, doy fe en los términos del artículo 306 inciso {inciso}); y manifiestan que son hábiles "
        f"para este acto, que no se encuentran {comprendidos_as} en los términos de los artículos 44 y 45; "
        f"todos los artículos relacionados del Código Civil y Comercial de la Nación."
    )
    return cuerpo + cierre


def dividir_texto_en_dos_lineas(texto: str, max_primera_linea: int) -> Tuple[str, str]:
    """Divide un texto en dos líneas sin cortar palabras por la mitad (evita errores tipo 'de transfe- del')."""
    limpio = " ".join((texto or "").split())
    if len(limpio) <= max_primera_linea:
        return limpio, ""
    corte = limpio.rfind(" ", 0, max_primera_linea + 1)
    if corte == -1:
        corte = max_primera_linea
    return limpio[:corte].strip(), limpio[corte:].strip()


@lru_cache(maxsize=8)
def _cargar_fuente_medicion(font_name: str, font_size_pt: float):
    try:
        from PIL import ImageFont

        return ImageFont.truetype(font_name, int(round(font_size_pt * 10)))
    except Exception:
        return None


def dividir_texto_por_ancho_cm(
    texto: str,
    ancho_max_cm: float,
    font_size_pt: float = 11.0,
    fallback_max_chars: int = 53,
    font_name: str = "times.ttf",
) -> Tuple[str, str]:
    """Divide un texto en dos líneas según el ancho real renderizado en cm sin partir palabras."""
    limpio = " ".join((texto or "").split())
    if not limpio:
        return "", ""

    fuente = _cargar_fuente_medicion(font_name, font_size_pt)
    if fuente is None:
        return dividir_texto_en_dos_lineas(limpio, fallback_max_chars)

    palabras = limpio.split(" ")
    primera: List[str] = []
    for idx, palabra in enumerate(palabras):
        candidato = " ".join(primera + [palabra])
        ancho_cm = (fuente.getlength(candidato) / 10.0) * 2.54 / 72.0
        if ancho_cm <= ancho_max_cm:
            primera.append(palabra)
        else:
            if not primera:
                return dividir_texto_en_dos_lineas(limpio, fallback_max_chars)
            return " ".join(primera), " ".join(palabras[idx:])
    return limpio, ""


def estimar_advertencias_desborde(
    texto_comparecientes: str,
    objeto_completo: str,
    observaciones: str,
) -> List[str]:
    """Advierte antes de imprimir si algún campo podría desbordar el recuadro preimpreso."""
    advertencias: List[str] = []
    if len(texto_comparecientes) > 1050:
        advertencias.append(
            "El bloque de comparecientes es extenso (más de 1050 caracteres). "
            "Verifique la vista previa en Word antes de imprimir en foja numerada (puede bajar fuente a 9.5pt si hace falta)."
        )
    if len(objeto_completo) > 260:
        advertencias.append(
            "La descripción del documento/objeto es larga. Verifique que no corra las filas inferiores de la foja."
        )
    if len(observaciones) > 260:
        advertencias.append(
            "El texto de Observaciones es extenso. Verifique en Word que no pase a una hoja extra."
        )
    return advertencias


# --- UTILIDADES PROTOCOLARES Y ESCRITURAS (FASE 2) ---

def _limpiar_apocope_es(texto: str, antes_de_sustantivo_masc: bool = False) -> str:
    """Corrige apócopes del español notarial (veintiuno -> veintiún, treinta y uno -> treinta y un, uno mil -> un mil)."""
    t = re.sub(r"\buno mil\b", "un mil", texto, flags=re.IGNORECASE)
    t = re.sub(r"\bveintiuno mil\b", "veintiún mil", t, flags=re.IGNORECASE)
    if antes_de_sustantivo_masc:
        t = re.sub(r"\bveintiuno$", "veintiún", t, flags=re.IGNORECASE)
        t = re.sub(r"\by uno$", "y un", t, flags=re.IGNORECASE)
        if t.lower() == "uno":
            t = "un"
    return t


def numero_escritura_en_letras(n: int) -> str:
    """Ej: 13 -> 'TRECE (13)', 8 -> 'OCHO (08)'."""
    letras = num2words(n, lang="es").upper()
    num_fmt = f"{n:02d}" if n < 10 else str(n)
    return f"{letras} ({num_fmt})"


def monto_en_letras_protocolo(monto: float) -> str:
    """Estilo de escrituras públicas e IN.VI.CO.:
    Ej: 47101.45 -> 'Pesos cuarenta y siete mil ciento uno con cuarenta y cinco centavos ($47.101,45)'.
    """
    entero = int(math.floor(monto))
    centavos = int(round((monto - entero) * 100))
    if centavos == 100:
        entero += 1
        centavos = 0
    letras = _limpiar_apocope_es(num2words(entero, lang="es"))
    entero_fmt = f"{entero:,}".replace(",", ".")
    if centavos > 0:
        cent_letras = _limpiar_apocope_es(num2words(centavos, lang="es"), antes_de_sustantivo_masc=True)
        return f"Pesos {letras} con {cent_letras} centavos (${entero_fmt},{centavos:02d})"
    return f"Pesos {letras} (${entero_fmt}=)"


def metros_en_letras(valor: float) -> str:
    """Convierte una medida en metros a redacción notarial exacta.
    Ej: 9.65 -> 'nueve metros con sesenta y cinco centímetros (9,65 m.)'
        10.0 -> 'diez metros (10,00 m.)'
    """
    entero = int(math.floor(valor))
    cm = int(round((valor - entero) * 100))
    if cm == 100:
        entero += 1
        cm = 0
    m_txt = (
        "un metro"
        if entero == 1
        else f"{_limpiar_apocope_es(num2words(entero, lang='es'), antes_de_sustantivo_masc=True)} metros"
    )
    num_fmt = f"{entero},{cm:02d}"
    if cm == 0:
        return f"{m_txt} ({num_fmt} m.)"
    cm_txt = (
        "un centímetro"
        if cm == 1
        else f"{_limpiar_apocope_es(num2words(cm, lang='es'), antes_de_sustantivo_masc=True)} centímetros"
    )
    return f"{m_txt} con {cm_txt} ({num_fmt} m.)"


def superficie_m2_en_letras(valor: float) -> str:
    """Convierte una superficie en m² a redacción notarial exacta.
    Ej: 297.31 -> 'doscientos noventa y siete metros cuadrados con treinta y un decímetros cuadrados (297,31 m2.)'
        210.0  -> 'doscientos diez metros cuadrados (210,00 m2.)'
    """
    entero = int(math.floor(valor))
    dm = int(round((valor - entero) * 100))
    if dm == 100:
        entero += 1
        dm = 0
    m2_txt = (
        "un metro cuadrado"
        if entero == 1
        else f"{_limpiar_apocope_es(num2words(entero, lang='es'), antes_de_sustantivo_masc=True)} metros cuadrados"
    )
    num_fmt = f"{entero:,}".replace(",", ".") + f",{dm:02d}"
    if dm == 0:
        return f"{m2_txt} ({num_fmt} m2.)"
    dm_txt = (
        "un decímetro cuadrado"
        if dm == 1
        else f"{_limpiar_apocope_es(num2words(dm, lang='es'), antes_de_sustantivo_masc=True)} decímetros cuadrados"
    )
    return f"{m2_txt} con {dm_txt} ({num_fmt} m2.)"


def armar_medidas_texto(
    frente_m: Optional[float] = None,
    fondo_m: Optional[float] = None,
    contrafrente_m: Optional[float] = None,
    contrafondo_m: Optional[float] = None,
    calle_frente: Optional[str] = None,
) -> str:
    """Asistente para construir el texto notarial de medidas lineales de un lote urbano."""
    if not frente_m or not fondo_m:
        return ""
    calle_str = f" sobre {calle_frente.strip()}" if calle_frente and calle_frente.strip() else ""
    cf = contrafrente_m if contrafrente_m and contrafrente_m > 0 else None
    cfon = contrafondo_m if contrafondo_m and contrafondo_m > 0 else None

    if (cf is None or abs(cf - frente_m) < 1e-4) and (cfon is None or abs(cfon - fondo_m) < 1e-4):
        return (
            f"{metros_en_letras(frente_m)} de frente{calle_str}, "
            f"por {metros_en_letras(fondo_m)} de fondo e iguales medidas en sus lados opuestos"
        )
    partes = [f"{metros_en_letras(frente_m)} de frente{calle_str}"]
    if cf is not None and abs(cf - frente_m) >= 1e-4:
        partes.append(f"por {metros_en_letras(cf)} de contrafrente")
    if cfon is not None and abs(cfon - fondo_m) >= 1e-4:
        partes.append(f"por {metros_en_letras(fondo_m)} de fondo")
        partes.append(f"y {metros_en_letras(cfon)} de contrafondo")
    else:
        partes.append(f"por {metros_en_letras(fondo_m)} de fondo e igual contrafondo")
    return "; ".join(partes)


def fecha_protocolo_larga(f: date) -> str:
    """Ej: '14 de octubre de 2026' (sin cero inicial para estilo protocolar)."""
    return f"{f.day} de {MESES_ES[f.month]} de {f.year}"


def anio_con_punto(anio: int) -> str:
    """Ej: 2026 -> '2.026.-' (formato Concuerda)."""
    return f"{anio:,}".replace(",", ".") + ".-"


def tratamiento_persona(persona: PersonaBase, minuscula: bool = True) -> str:
    """Devuelve 'la señora' / 'el señor' según sexo."""
    if persona.sexo == Sexo.FEMENINO:
        return "la señora" if minuscula else "La señora"
    return "el señor" if minuscula else "El señor"


def nombre_civil_persona(persona: PersonaBase, mayusculas: bool = False) -> str:
    """Devuelve 'Nombre Apellido' en formato civil (ej. 'Amalio Isabelino Sandoval')."""
    raw = f"{persona.nombre.strip()} {persona.apellido.strip()}".strip()
    if mayusculas:
        return raw.upper()
    return " ".join(w.capitalize() if w.isupper() else w for w in raw.split())


def redactar_persona_protocolo(
    persona: PersonaBase,
    incluir_domicilio: bool = True,
    incluir_nacionalidad: bool = False,
    con_negritas: bool = False,
) -> str:
    """Redacta la comparecencia de una persona en estilo de Escritura Pública / Minuta RPI."""
    es_f = persona.sexo == Sexo.FEMENINO
    nombre_may = nombre_civil_persona(persona, mayusculas=True)
    nombre_fmt = f"**{nombre_may}**" if con_negritas else nombre_may
    dni_fmt = formatear_dni(persona.dni)

    cuil_str = ""
    if persona.cuil and persona.cuil.strip():
        cuil_str = f", C.U.I.L. N° {formatear_cuil(persona.cuil)}"
    else:
        try:
            cuil_str = f", C.U.I.L. N° {calcular_cuil(persona.dni, persona.sexo)}"
        except ValueError:
            cuil_str = ""

    nac_str = ""
    if persona.fecha_nacimiento:
        nacido_a = "nacida" if es_f else "nacido"
        nac_str = f", {nacido_a} el {fecha_protocolo_larga(persona.fecha_nacimiento)}"

    ec = estado_civil_texto(persona)
    partes = [f"{nombre_fmt}, Documento Nacional de Identidad número {dni_fmt}{cuil_str}{nac_str}, {ec}"]

    if incluir_domicilio and persona.domicilio:
        domiciliado_a = "domiciliada" if es_f else "domiciliado"
        partes.append(f"{domiciliado_a} en {domicilio_completo(persona)}")

    if incluir_nacionalidad:
        nac = nacionalidad_con_genero(persona)
        if nac.lower() == "argentina":
            partes.append("argentina nativa" if es_f else "argentino nativo")
        else:
            partes.append(f"de nacionalidad {nac}")

    return ", ".join(partes)
