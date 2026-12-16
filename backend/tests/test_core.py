"""Tests automatizados del núcleo notarial, repositorio Drive y generación de .docx."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.models.schemas import Sexo
from backend.app.services.argentine_utils import (
    calcular_cuil,
    calcular_fecha_vencimiento,
    formatear_dni,
    monto_en_letras,
    numero_a_letras,
    parsear_codigo_dni_argentino,
    validar_cuil,
)


def _extraer_negritas_docx(path: Path) -> list[str]:
    doc = Document(str(path))
    negritas = []
    for p in doc.paragraphs:
        for r in p.runs:
            if r.bold and r.text.strip():
                negritas.append(r.text.strip())
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for r in p.runs:
                        if r.bold and r.text.strip():
                            negritas.append(r.text.strip())
    return negritas


def _leer_todo_docx(path: Path) -> str:
    doc = Document(str(path))
    partes = [p.text for p in doc.paragraphs]
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                partes.append(cell.text)
    return "\n".join(partes)


def test_cuil_y_dni():
    assert formatear_dni("45456802") == "45.456.802"
    cuil_m = calcular_cuil("45.456.802", Sexo.MASCULINO)
    assert cuil_m == "20-45456802-9"
    assert validar_cuil(cuil_m)

    cuil_f = calcular_cuil("23.871.635", Sexo.FEMENINO)
    assert cuil_f == "27-23871635-2"
    assert validar_cuil(cuil_f)


def test_parser_pdf417_dni():
    codigo_nuevo = "00456789123@FERNANDEZ@RODRIGO EMANUEL@M@45456802@A@19/10/2003@15/06/2020@209"
    res = parsear_codigo_dni_argentino(codigo_nuevo)
    assert res["apellido"] == "FERNANDEZ"
    assert res["nombre"] == "RODRIGO EMANUEL"
    assert res["dni"] == "45.456.802"
    assert res["cuil"] == "20-45456802-9"
    assert res["sexo"] == "M"
    assert res["fecha_nacimiento"] == "2003-10-19"


def test_letras_montos_y_vencimientos():
    assert numero_a_letras(119) == "ciento diecinueve"
    assert monto_en_letras(500000) == "PESOS QUINIENTOS MIL ($500.000=)"
    # Caso real donde antes hubo un error manual de un mes: 14/11/2026 + 24 meses -> 13/11/2028
    assert calcular_fecha_vencimiento(date(2026, 11, 14), 24) == date(2028, 11, 13)
    assert calcular_fecha_vencimiento(date(2026, 10, 1), 12) == date(2027, 9, 30)


@pytest.fixture()
def drive_temp(tmp_path, monkeypatch):
    monkeypatch.setenv("ESCRIBANIA_DRIVE_DIR", str(tmp_path))
    return tmp_path


def test_flujo_completo_f08_y_constancia(drive_temp: Path):
    client = TestClient(app)

    # 1. Sugerir correlativo inicial
    r_corr = client.get("/api/actas/sugerir-correlativo")
    assert r_corr.status_code == 200
    assert r_corr.json()["proximo_numero_acta"] == 120

    # 2. Crear Acta F08 Vendedor + Constancia en trámite
    payload = {
        "tipo": "formulario_08",
        "numero_acta": 120,
        "libro": "VIII",
        "fecha": "2026-12-15",
        "folio_actuacion": "“B”00418877",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "FERNANDEZ",
                    "nombre": "RODRIGO EMANUEL",
                    "dni": "45456802",
                    "fecha_nacimiento": "2003-10-19",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "calle Lavalle 1050",
                    "localidad": "Santa Lucía",
                    "departamento": "Lavalle",
                    "provincia": "Corrientes",
                },
                "rol": "VENDEDOR",
            }
        ],
        "datos_f08": {
            "variante": "vendedor",
            "es_moto": True,
            "numero_f08": "M 08797997",
            "dominio": "117KQH",
            "marca": "YAMAHA",
            "rubros_en_blanco": ["A", "B", "C", "D", "E", "H", "J", "K", "L", "N", "O"],
            "generar_constancia_tramite": True,
        },
    }
    r = client.post("/api/actas", json=payload)
    assert r.status_code == 200, r.text
    acta = r.json()
    # Por defecto (UNA_PASADA): Certificación + 1 único Libro Completo + Constancia = 3
    assert len(acta["archivos_generados"]) == 3
    tipos_gen = [a["tipo_archivo"] for a in acta["archivos_generados"]]
    assert tipos_gen == ["certificacion", "libro_completo", "constancia"]

    for arch in acta["archivos_generados"]:
        ruta = drive_temp / "documentos" / arch["ruta_relativa"]
        assert ruta.exists(), f"Falta archivo {ruta}"
        texto = _leer_todo_docx(ruta)
        assert "{{" not in texto, f"Quedó variable Jinja sin renderizar en {arch['nombre_archivo']}"
        assert "**" not in texto, f"Quedó marcador ** sin convertir en {arch['nombre_archivo']}"
        assert "Sana Lucía" not in texto
        if arch["tipo_archivo"] == "certificacion":
            assert "Santa Lucía.-" in texto
            assert "ciento veinte" in texto
            assert "no se encuentra comprendido" in texto  # Género masculino correcto!
            assert "117KQH" in texto
            negritas = " ".join(_extraer_negritas_docx(ruta))
            assert "SILVANA LORENA LOPEZ" in negritas
            assert "FERNANDEZ, RODRIGO EMANUEL" in negritas
            assert "VENDEDOR" in negritas
        if arch["tipo_archivo"] == "libro_completo":
            negritas = " ".join(_extraer_negritas_docx(ruta))
            assert "SILVANA LORENA LOPEZ" in negritas
            assert "FERNANDEZ, RODRIGO EMANUEL" in negritas

    # 3. Verificar que el correlativo ahora sugiere 121 y la persona quedó agendada
    assert client.get("/api/actas/sugerir-correlativo").json()["proximo_numero_acta"] == 121
    personas = client.get("/api/personas?buscar=45456802").json()
    assert len(personas) == 1
    assert personas[0]["cuil"] == "20-45456802-9"


def test_flujo_comodato_y_locacion_con_garante(drive_temp: Path):
    client = TestClient(app)

    # Comodato estándar
    payload_comodato = {
        "tipo": "comodato",
        "numero_acta": 121,
        "libro": "VIII",
        "fecha": "2026-12-15",
        "folio_actuacion": "“B”00418878",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "VELOZO",
                    "nombre": "MARIA LADISLADA",
                    "dni": "12360745",
                    "fecha_nacimiento": "1955-01-23",
                    "sexo": "F",
                    "estado_civil": "divorciado",
                    "conyuge_nombre": "José Carlos Escobar",
                    "domicilio": "Chacabuco 651",
                    "localidad": "Buenos Aires",
                    "departamento": "Capital",
                    "provincia": "CABA",
                },
                "rol": "COMODANTE",
            },
            {
                "persona": {
                    "apellido": "GALARZA",
                    "nombre": "JUAN EDGARDO",
                    "dni": "37065199",
                    "fecha_nacimiento": "1993-06-11",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "Barrio San Cayetano, manzana A, casa 7",
                },
                "rol": "COMODATARIO",
            },
        ],
        "datos_contrato": {
            "generar_contrato_docx": True,
            "modelo_comodato": "estandar",
            "direccion_inmueble": "Barrio San Cayetano, manzana A, casa 1",
            "localidad_inmueble": "Santa Lucía",
            "destino": "VIVIENDA FAMILIAR",
            "plazo_meses": 24,
            "fecha_inicio": "2026-11-14",
            "multa_diaria_comodato": 25000,
        },
    }
    r1 = client.post("/api/actas", json=payload_comodato)
    assert r1.status_code == 200, r1.text
    contrato_arch = next(a for a in r1.json()["archivos_generados"] if a["tipo_archivo"] == "contrato")
    contrato_path = drive_temp / "documentos" / contrato_arch["ruta_relativa"]
    txt_c = _leer_todo_docx(contrato_path)
    assert "{{" not in txt_c
    assert "**" not in txt_c
    assert "13 de noviembre de 2028" in txt_c  # Fecha vencimiento exacta!
    assert "LA COMODANTE" in txt_c
    assert "EL COMODATARIO" in txt_c
    assert "LOCATARIO" not in txt_c  # Cero mezcla con locación!
    negritas_c = " ".join(_extraer_negritas_docx(contrato_path))
    assert "VELOZO, MARIA LADISLADA" in negritas_c
    assert "PRIMERA — OBJETO:" in negritas_c
    assert "EN PRUEBA DE CONFORMIDAD" in negritas_c

    # Locación vivienda con garante
    payload_loc = {
        "tipo": "locacion_vivienda",
        "numero_acta": 122,
        "libro": "VIII",
        "fecha": "2026-12-15",
        "folio_actuacion": "“B”00418879",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "FONSECA",
                    "nombre": "MARCELA ALEJANDRA",
                    "dni": "25606576",
                    "sexo": "F",
                    "estado_civil": "soltero",
                    "domicilio": "Barrio San Expedito, Manzana A, casa 5",
                },
                "rol": "LOCADOR",
            },
            {
                "persona": {
                    "apellido": "ROBLEDO",
                    "nombre": "JUAN ANDRES",
                    "dni": "43064520",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "Barrio 100 Viviendas, Manzana A, casa 8",
                },
                "rol": "LOCATARIO",
            },
            {
                "persona": {
                    "apellido": "LAGO",
                    "nombre": "MARINA YANET",
                    "dni": "40284387",
                    "sexo": "F",
                    "estado_civil": "soltero",
                    "domicilio": "Juan Pujol 276",
                    "localidad": "Goya",
                    "departamento": "Goya",
                },
                "rol": "GARANTE",
                "recibo_sueldo_garante": "Municipalidad de Santa Lucía",
            },
        ],
        "datos_contrato": {
            "generar_contrato_docx": True,
            "direccion_inmueble": "Barrio San Expedito, Manzana A, casa 5",
            "localidad_inmueble": "Santa Lucía",
            "adrema": "L1-3789-1",
            "destino": "VIVIENDA FAMILIAR",
            "plazo_meses": 12,
            "fecha_inicio": "2026-09-02",
            "canon_mensual": 500000,
            "ajuste_cada_meses": 3,
            "indice_ajuste": "ICL",
            "sellado_dgr_monto": 30000,
        },
    }
    r2 = client.post("/api/actas", json=payload_loc)
    assert r2.status_code == 200, r2.text
    loc_arch = next(a for a in r2.json()["archivos_generados"] if a["tipo_archivo"] == "contrato")
    txt_l = _leer_todo_docx(drive_temp / "documentos" / loc_arch["ruta_relativa"])
    assert "{{" not in txt_l
    assert "PESOS QUINIENTOS MIL ($500.000=)" in txt_l
    assert "GARANTÍA" in txt_l
    assert "LAGO, MARINA YANET" in txt_l
    assert "dos por ciento (2%)" in txt_l


def test_fotocopia_y_conflicto_drive(drive_temp: Path):
    client = TestClient(app)

    r_f = client.post(
        "/api/fotocopias",
        json={
            "cantidad_fojas": 3,
            "fecha": "2026-12-15",
            "descripcion": "del Título de Profesora perteneciente a García Estefanía, D.N.I. N° 38.877.115",
            "titular_referencia": "Garcia Estefania",
        },
    )
    assert r_f.status_code == 200
    ruta_f = drive_temp / "documentos" / r_f.json()["archivo_generado"]["ruta_relativa"]
    assert ruta_f.exists()
    txt = _leer_todo_docx(ruta_f)
    assert "tres" in txt
    assert "A las fotocopias:" in txt

    # Simular un archivo de conflicto de Google Drive y verificar detección
    conflicto = drive_temp / "datos" / "personas" / "per_abc (1).json"
    conflicto.parent.mkdir(parents=True, exist_ok=True)
    conflicto.write_text("{}", encoding="utf-8")
    sync = client.get("/api/configuracion/sincronizacion").json()
    assert len(sync["conflictos_drive"]) == 1


def test_editar_acta_y_ancho_fijo_tabla(drive_temp: Path):
    from docx.oxml.ns import qn

    client = TestClient(app)
    payload = {
        "tipo": "comodato",
        "numero_acta": 125,
        "libro": "VIII",
        "fecha": "2026-12-16",
        "folio_actuacion": "“B”00418880",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "GIMENEZ",
                    "nombre": "TOMAS",
                    "dni": "44574265",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "Barrio San Expedito Mz A Casa 3",
                },
                "rol": "COMODANTE",
            },
            {
                "persona": {
                    "apellido": "ROMERO",
                    "nombre": "PEDRO ALFONZO",
                    "dni": "24384732",
                    "sexo": "F",  # Cargado mal inicialmente a propósito
                    "estado_civil": "soltero",
                    "domicilio": "Calle Belgrano 500",
                },
                "rol": "COMODATARIO",
            },
        ],
        "datos_contrato": {
            "generar_contrato_docx": True,
            "direccion_inmueble": "Calle Belgrano 500",
            "localidad_inmueble": "Santa Lucía",
            "destino": "VIVIENDA FAMILIAR",
            "plazo_meses": 12,
            "fecha_inicio": "2026-12-16",
        },
    }
    creada = client.post("/api/actas", json=payload).json()

    # Ahora editamos el acta corrigiendo el sexo de Pedro a Masculino
    payload["comparecientes"][1]["persona"]["sexo"] = "M"
    payload["comparecientes"][1]["persona"]["cuil"] = ""
    r_edit = client.put(f"/api/actas/{creada['id']}", json=payload)
    assert r_edit.status_code == 200
    editada = r_edit.json()

    cert_arch = next(a for a in editada["archivos_generados"] if a["tipo_archivo"] == "certificacion")
    cert_path = drive_temp / "documentos" / cert_arch["ruta_relativa"]
    doc = Document(str(cert_path))
    assert len(doc.tables) == 1
    assert doc.settings.element.find(qn("w:mirrorMargins")) is not None
    tblW_cm = int(doc.tables[0]._tbl.tblPr.find(qn("w:tblW")).get(qn("w:w"))) / 566.929
    assert tblW_cm <= 14.85, f"Tabla desbordada: {tblW_cm:.2f}cm"

    txt = _leer_todo_docx(cert_path)
    assert "soltera" not in txt
    assert "nacida" not in txt
    assert "20-24384732-" in txt


def test_locacion_porcentaje_fijo_y_dgr_automatico_1pct(drive_temp: Path):
    client = TestClient(app)

    # Caso real Acta N° 78: $250.000/mes, 12 meses, aumento 15% trimestral compuesto
    # Sin enviar sellado_dgr_monto -> debe calcular 1% automático sobre $3.745.031,25 = $37.450,31
    payload = {
        "tipo": "locacion_comercial",
        "numero_acta": 130,
        "libro": "VIII",
        "fecha": "2026-07-01",
        "folio_actuacion": "“B”00418890",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "GUTIERREZ",
                    "nombre": "NANCY",
                    "dni": "25111222",
                    "sexo": "F",
                    "estado_civil": "soltero",
                    "domicilio": "Calle Alvear 968",
                },
                "rol": "LOCADOR",
            },
            {
                "persona": {
                    "apellido": "POZZER",
                    "nombre": "BETIANA",
                    "dni": "35333444",
                    "sexo": "F",
                    "estado_civil": "soltero",
                    "domicilio": "Calle San Martín 400",
                },
                "rol": "LOCATARIO",
            },
        ],
        "datos_contrato": {
            "generar_contrato_docx": True,
            "direccion_inmueble": "Calle Alvear 968",
            "localidad_inmueble": "Santa Lucía",
            "adrema": "L1-4613-1",
            "destino": "LOCAL COMERCIAL",
            "plazo_meses": 12,
            "fecha_inicio": "2026-07-01",
            "canon_mensual": 250000,
            "ajuste_cada_meses": 3,
            "indice_ajuste": "PORCENTAJE_FIJO",
            "porcentaje_aumento_fijo": 15,
            "sellado_dgr_monto": None,
        },
    }
    r = client.post("/api/actas", json=payload)
    assert r.status_code == 200, r.text
    data = r.json()

    cert_arch = next(a for a in data["archivos_generados"] if a["tipo_archivo"] == "certificacion")
    cont_arch = next(a for a in data["archivos_generados"] if a["tipo_archivo"] == "contrato")

    txt_cert = _leer_todo_docx(drive_temp / "documentos" / cert_arch["ruta_relativa"])
    txt_cont = _leer_todo_docx(drive_temp / "documentos" / cont_arch["ruta_relativa"])

    assert "15%" in txt_cert
    assert "Precio Total $3.745.031,25=" in txt_cert
    assert "Julio-Agosto-Septiembre" not in txt_cert  # En Certificación no va el desglose mes a mes entre paréntesis
    assert "$37.450,31=" in txt_cert  # 1% exacto automático sobre $3.745.031,25

    assert "incremento del 15% trimestralmente" in txt_cont
    assert "Julio-Agosto-Septiembre: $250.000=" in txt_cont
    assert "año 2027 Enero-Febrero-Marzo: $330.625=" in txt_cont


def test_arrendamiento_rural_horticola_y_ganadero(drive_temp: Path):
    client = TestClient(app)

    # Caso 1: Arrendamiento hortícola (2 has, 5 años, $400.000/año adelantado, ajuste IPC, arrendataria boliviana)
    # Total = $2.000.000 -> Retención DGR 1% automática = $20.000=
    payload_hort = {
        "tipo": "arrendamiento_rural",
        "numero_acta": 135,
        "libro": "VIII",
        "fecha": "2026-12-16",
        "folio_actuacion": "“B”00418895",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "ANTONIAZZI",
                    "nombre": "PATRICIA",
                    "dni": "24111222",
                    "sexo": "F",
                    "estado_civil": "soltero",
                    "nacionalidad": "argentina",
                    "domicilio": "Calle San Martín 500",
                },
                "rol": "ARRENDADOR",
            },
            {
                "persona": {
                    "apellido": "TOLABA",
                    "nombre": "MARIA ELENA",
                    "dni": "94123456",
                    "sexo": "F",
                    "estado_civil": "soltero",
                    "nacionalidad": "boliviana",
                    "domicilio": "Paraje San José",
                },
                "rol": "ARRENDATARIO",
            },
        ],
        "datos_arrendamiento": {
            "generar_contrato_docx": True,
            "tipo_explotacion": "horticola",
            "ubicacion_campo": "Paraje San José, Primera Sección del Departamento de Lavalle, Provincia de Corrientes",
            "mensura_parcela": "Duplicado de Mensura N° 4.229-H, Parcela D",
            "hectareas": 2,
            "adrema": "L1-1184-3",
            "plazo_anios": 5,
            "fecha_inicio": "2026-12-16",
            "modalidad_precio": "pesos_anual",
            "monto_pesos": 400000,
            "mes_pago_anual": "MARZO",
            "ajuste_indice": "IPC",
            "abona_primer_periodo_en_acto": True,
            "permite_perforaciones_tendaleros": True,
            "incluye_bajada_luz": True,
            "sellado_dgr_monto": None,
        },
    }
    r1 = client.post("/api/actas", json=payload_hort)
    assert r1.status_code == 200, r1.text
    d1 = r1.json()
    tipos1 = {a["tipo_archivo"] for a in d1["archivos_generados"]}
    assert {"certificacion", "libro_completo", "contrato"}.issubset(tipos1)

    cont_path1 = drive_temp / "documentos" / next(
        a["ruta_relativa"] for a in d1["archivos_generados"] if a["tipo_archivo"] == "contrato"
    )
    cert_path1 = drive_temp / "documentos" / next(
        a["ruta_relativa"] for a in d1["archivos_generados"] if a["tipo_archivo"] == "certificacion"
    )
    txt_cont1 = _leer_todo_docx(cont_path1)
    txt_cert1 = _leer_todo_docx(cert_path1)

    assert "{{" not in txt_cont1
    assert "{{" not in txt_cert1
    assert "CONTRATO DE ARRENDAMIENTO RURAL" in txt_cont1
    assert "Ley N° 13.246" in txt_cont1
    assert "ARRENDADORA" in txt_cont1
    assert "ARRENDATARIA" in txt_cont1
    assert "boliviana" in txt_cont1
    assert "DOS (2) HECTÁREAS" in txt_cont1
    assert "tendaleros" in txt_cont1
    assert "$20.000=" in txt_cert1  # 1% de $2.000.000

    # Verificar que los nombres y roles llevan negrita real en el contrato Word
    doc_cont1 = Document(str(cont_path1))
    runs_negrita = [r.text for p in doc_cont1.paragraphs for r in p.runs if r.bold]
    assert any("ANTONIAZZI, PATRICIA" in t for t in runs_negrita)
    assert any("TOLABA, MARIA ELENA" in t for t in runs_negrita)
    assert any("PRIMERA — OBJETO:" in t for t in runs_negrita)

    # Caso 2: Arrendamiento ganadero por kg de novillo (100 has, 3 años, 1 kg/ha/mes, $2.000/kg)
    # Total = 100 * 1 * 2000 * 36 = $7.200.000 -> Retención DGR 1% = $72.000=
    payload_gan = {
        "tipo": "arrendamiento_rural",
        "numero_acta": 136,
        "libro": "VIII",
        "fecha": "2026-12-16",
        "folio_actuacion": "“B”00418896",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "PENZO",
                    "nombre": "EUGENIA",
                    "dni": "20111222",
                    "sexo": "F",
                    "estado_civil": "soltero",
                    "domicilio": "Calle Belgrano 300",
                },
                "rol": "ARRENDADOR",
            },
            {
                "persona": {
                    "apellido": "PENZO",
                    "nombre": "GERARDO",
                    "dni": "28333444",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "Calle Sarmiento 200",
                },
                "rol": "ARRENDATARIO",
            },
        ],
        "datos_arrendamiento": {
            "generar_contrato_docx": True,
            "tipo_explotacion": "ganadera",
            "ubicacion_campo": "Cuarta Sección del Departamento de Lavalle, Provincia de Corrientes",
            "hectareas": 100,
            "plazo_anios": 3,
            "fecha_inicio": "2026-12-16",
            "modalidad_precio": "kg_novillo",
            "cantidad_unidad": 1,
            "precio_referencia_unidad": 2000,
            "permite_perforaciones_tendaleros": False,
            "incluye_bajada_luz": False,
            "sellado_dgr_monto": None,
        },
    }
    r2 = client.post("/api/actas", json=payload_gan)
    assert r2.status_code == 200, r2.text
    d2 = r2.json()
    txt_cont2 = _leer_todo_docx(
        drive_temp / "documentos" / next(
            a["ruta_relativa"] for a in d2["archivos_generados"] if a["tipo_archivo"] == "contrato"
        )
    )
    txt_cert2 = _leer_todo_docx(
        drive_temp / "documentos" / next(
            a["ruta_relativa"] for a in d2["archivos_generados"] if a["tipo_archivo"] == "certificacion"
        )
    )
    assert "novillo" in txt_cont2.lower()
    assert "OSPRERA" in txt_cont2
    assert "RENATRE" in txt_cont2
    assert "$72.000=" in txt_cert2  # 1% de $7.200.000



