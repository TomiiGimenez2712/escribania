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


def test_observaciones_contenido_en_linea_superior(drive_temp: Path):
    """Tanto en Hoja Verde como en Libro, 'contenido' debe subir al renglón superior de Observaciones."""
    client = TestClient(app)
    payload = {
        "tipo": "comodato",
        "numero_acta": 140,
        "libro": "VIII",
        "fecha": "2026-12-17",
        "folio_actuacion": "“B”00418900",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "CAVEDON",
                    "nombre": "GLADYS MABEL",
                    "dni": "20432362",
                    "sexo": "F",
                    "estado_civil": "casado",
                    "domicilio": "Calle Santa Fe 960",
                },
                "rol": "COMODANTE",
            },
            {
                "persona": {
                    "apellido": "DE BORTOLI",
                    "nombre": "GERARDO DAVID",
                    "dni": "26645222",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "Calle Jose E Gomez 766",
                },
                "rol": "COMODATARIO",
            },
        ],
        "datos_contrato": {
            "generar_contrato_docx": False,
            "no_es_de_autoria": True,
            "direccion_inmueble": "Juan Pablo II N° 428 Planta Alta, departamento N° 4",
            "localidad_inmueble": "Santa Lucía",
            "destino": "VIVIENDA FAMILIAR",
            "plazo_meses": 12,
            "fecha_inicio": "2026-08-01",
        },
    }
    resp = client.post("/api/actas", json=payload)
    assert resp.status_code == 200, resp.text
    data = resp.json()

    cert_rel = next(a["ruta_relativa"] for a in data["archivos_generados"] if a["tipo_archivo"] == "certificacion")
    libro_rel = next(a["ruta_relativa"] for a in data["archivos_generados"] if a["tipo_archivo"] == "libro_completo")

    doc_cert = Document(str(drive_temp / "documentos" / cert_rel))
    t_cert = doc_cert.tables[0]
    cert_obs_l1 = [c.text.strip() for c in t_cert.rows[-2].cells]
    cert_obs_l2 = [c.text.strip() for c in t_cert.rows[-1].cells]
    assert "La presente certificación no juzga sobre el contenido" in cert_obs_l1
    assert any(txt.startswith("ni la forma del documento anexo.") for txt in cert_obs_l2)

    doc_lib = Document(str(drive_temp / "documentos" / libro_rel))
    t_lib = doc_lib.tables[0]
    lib_obs_l1 = [c.text.strip() for c in t_lib.rows[-2].cells]
    lib_obs_l2 = [c.text.strip() for c in t_lib.rows[-1].cells]
    assert any(
        txt.startswith("La presente certificación no juzga sobre el contenido") for txt in lib_obs_l1
    )
    assert not any(txt.startswith("contenido") for txt in lib_obs_l2)
    lib_cargas_l1 = [c.text.strip() for c in t_lib.rows[14].cells]
    assert "No corresponde, debido" in lib_cargas_l1


def test_editar_acta_individual_conserva_cambios_manuales_en_contrato(drive_temp: Path):
    """Al editar solo la Hoja Verde (certificacion), el Contrato y el Libro no deben modificarse ni borrarse."""
    client = TestClient(app)
    payload = {
        "tipo": "comodato",
        "numero_acta": 150,
        "libro": "VIII",
        "fecha": "2026-12-18",
        "folio_actuacion": "“B”00418910",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "PEREZ",
                    "nombre": "JUAN",
                    "dni": "30111222",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "Calle San Martín 100",
                },
                "rol": "COMODANTE",
            },
            {
                "persona": {
                    "apellido": "GOMEZ",
                    "nombre": "MARIA",
                    "dni": "32333444",
                    "sexo": "F",
                    "estado_civil": "soltero",
                    "domicilio": "Calle Belgrano 200",
                },
                "rol": "COMODATARIO",
            },
        ],
        "datos_contrato": {
            "generar_contrato_docx": True,
            "direccion_inmueble": "Calle Belgrano 200",
            "localidad_inmueble": "Santa Lucía",
            "destino": "VIVIENDA FAMILIAR",
            "plazo_meses": 12,
            "fecha_inicio": "2026-12-18",
        },
    }

    r_create = client.post("/api/actas", json=payload)
    assert r_create.status_code == 200, r_create.text
    creada = r_create.json()

    cert_orig = next(a for a in creada["archivos_generados"] if a["tipo_archivo"] == "certificacion")
    libro_orig = next(a for a in creada["archivos_generados"] if a["tipo_archivo"] == "libro_completo")
    contrato_orig = next(a for a in creada["archivos_generados"] if a["tipo_archivo"] == "contrato")

    contrato_path = drive_temp / "documentos" / contrato_orig["ruta_relativa"]
    libro_path = drive_temp / "documentos" / libro_orig["ruta_relativa"]

    # Simular edición manual en Word sobre el Contrato (agregamos una cláusula manual)
    doc_contrato = Document(str(contrato_path))
    doc_contrato.add_paragraph("CLAUSULA MANUAL PERSONALIZADA POR LA ESCRIBANA")
    doc_contrato.save(str(contrato_path))
    contrato_bytes_antes = contrato_path.read_bytes()
    libro_bytes_antes = libro_path.read_bytes()

    # Editar SOLO la Hoja Verde (certificacion), incluso cambiando un apellido (lo que cambia el nombre del archivo)
    payload_edit = {
        **payload,
        "folio_actuacion": "“B”00419999",
        "observaciones_adicionales": "Corrección manual solo en hoja verde.",
        "comparecientes": [
            {
                **payload["comparecientes"][0],
                "persona": {**payload["comparecientes"][0]["persona"], "apellido": "PEREZ LOPEZ"},
            },
            payload["comparecientes"][1],
        ],
        "tipos_a_regenerar": ["certificacion"],
    }
    r_edit = client.put(f"/api/actas/{creada['id']}", json=payload_edit)
    assert r_edit.status_code == 200, r_edit.text
    editada = r_edit.json()

    # Deben seguir los 3 archivos en el registro
    tipos_finales = [a["tipo_archivo"] for a in editada["archivos_generados"]]
    assert tipos_finales == ["certificacion", "libro_completo", "contrato"]

    # La Hoja Verde SÍ se actualizó y reemplazó el archivo viejo renombrado
    cert_nueva = next(a for a in editada["archivos_generados"] if a["tipo_archivo"] == "certificacion")
    cert_nueva_path = drive_temp / "documentos" / cert_nueva["ruta_relativa"]
    assert cert_nueva_path.exists()
    assert not (drive_temp / "documentos" / cert_orig["ruta_relativa"]).exists()
    txt_cert = _leer_todo_docx(cert_nueva_path)
    assert "Corrección manual solo en hoja verde." in txt_cert
    assert "PEREZ LOPEZ" in txt_cert
    assert editada["folio_actuacion"] == "“B”00419999"

    # El Contrato y el Libro NO fueron tocados ni borrados y conservan sus rutas y bytes exactos
    contrato_despues = next(a for a in editada["archivos_generados"] if a["tipo_archivo"] == "contrato")
    libro_despues = next(a for a in editada["archivos_generados"] if a["tipo_archivo"] == "libro_completo")
    assert contrato_despues["ruta_relativa"] == contrato_orig["ruta_relativa"]
    assert libro_despues["ruta_relativa"] == libro_orig["ruta_relativa"]
    assert contrato_path.exists()
    assert libro_path.exists()
    assert contrato_path.read_bytes() == contrato_bytes_antes
    assert libro_path.read_bytes() == libro_bytes_antes
    assert "CLAUSULA MANUAL PERSONALIZADA POR LA ESCRIBANA" in _leer_todo_docx(contrato_path)


def test_ubicar_archivo_y_ubicar_indice(drive_temp: Path, monkeypatch):
    """Los endpoints de ubicación abren explorer.exe /select apuntando exactamente al archivo."""
    import backend.app.routers.actas as actas_router

    llamadas = []

    def fake_popen(cmd, *args, **kwargs):
        llamadas.append(cmd)
        return None

    monkeypatch.setattr(actas_router.subprocess, "Popen", fake_popen)

    client = TestClient(app)
    payload = {
        "tipo": "autorizacion",
        "numero_acta": 151,
        "libro": "VIII",
        "fecha": "2026-12-18",
        "folio_actuacion": "“B”00418911",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "LOPEZ",
                    "nombre": "CARLOS",
                    "dni": "28555666",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "Calle San Martín 300",
                },
                "rol": "FIRMANTE",
            }
        ],
        "datos_otro": {
            "titulo_documento": "Autorización para conducir",
            "descripcion_objeto": "Autorización de manejo de vehículo",
            "cargas_fiscales": "No corresponde debido a la gratuidad del acto.",
            "contiene_blancos": False,
        },
    }
    creada = client.post("/api/actas", json=payload).json()
    cert = creada["archivos_generados"][0]

    # Ubicar archivo puntual
    r_ub = client.post("/api/actas/archivos/ubicar", params={"ruta": cert["ruta_relativa"]})
    assert r_ub.status_code == 200, r_ub.text
    assert r_ub.json()["archivo"] == cert["nombre_archivo"]
    if os.name == "nt":
        assert r_ub.json()["ok"] is True
        assert any("explorer.exe /select," in str(c) and cert["nombre_archivo"] in str(c) for c in llamadas)

    # Rechazar path traversal
    r_bad = client.post("/api/actas/archivos/ubicar", params={"ruta": "../../etc/passwd"})
    assert r_bad.status_code in (400, 404)

    # Ubicar Índice sin sobrescribirlo si ya existe
    indice_path = drive_temp / "documentos" / str(date.today().year) / "Indices" / "INDICE_LIBRO_VIII.docx"
    assert indice_path.exists()
    doc_idx = Document(str(indice_path))
    doc_idx.add_paragraph("MARCA MANUAL EN INDICE")
    doc_idx.save(str(indice_path))
    idx_bytes_antes = indice_path.read_bytes()

    r_idx = client.post("/api/actas/indice/ubicar", params={"libro": "VIII"})
    assert r_idx.status_code == 200, r_idx.text
    assert r_idx.json()["archivo"] == "INDICE_LIBRO_VIII.docx"
    assert indice_path.read_bytes() == idx_bytes_antes


def test_contratos_margenes_simetricos_y_clausulas_extra(drive_temp: Path):
    """Todos los contratos deben tener márgenes simétricos (mirrorMargins) y renderizar cláusulas adicionales."""
    from docx.oxml.ns import qn

    client = TestClient(app)
    personas_base = [
        {
            "persona": {
                "apellido": "RUIZ",
                "nombre": "MARTIN",
                "dni": "27111222",
                "sexo": "M",
                "estado_civil": "soltero",
                "domicilio": "Calle San Martín 200",
            },
            "rol": "LOCADOR",
        },
        {
            "persona": {
                "apellido": "SOSA",
                "nombre": "LAURA",
                "dni": "33444555",
                "sexo": "F",
                "estado_civil": "soltero",
                "domicilio": "Calle Belgrano 300",
            },
            "rol": "LOCATARIO",
        },
    ]

    clausulas_txt = (
        "**DÉCIMA CUARTA — MASCOTAS:** Se autoriza una mascota pequeña.\n"
        "DÉCIMA QUINTA — COCHERA: Incluye espacio para un automóvil."
    )

    casos = [
        (
            "comodato",
            160,
            {
                "datos_contrato": {
                    "generar_contrato_docx": True,
                    "modelo_comodato": "estandar",
                    "direccion_inmueble": "Calle Belgrano 300",
                    "localidad_inmueble": "Santa Lucía",
                    "destino": "VIVIENDA FAMILIAR",
                    "plazo_meses": 12,
                    "fecha_inicio": "2026-12-18",
                    "clausula_extra": clausulas_txt,
                }
            },
        ),
        (
            "comodato",
            161,
            {
                "datos_contrato": {
                    "generar_contrato_docx": True,
                    "modelo_comodato": "la_unica",
                    "direccion_inmueble": "Calle Belgrano 300",
                    "localidad_inmueble": "Santa Lucía",
                    "destino": "VIVIENDA FAMILIAR",
                    "plazo_meses": 12,
                    "fecha_inicio": "2026-12-18",
                    "clausula_extra": clausulas_txt,
                }
            },
        ),
        (
            "locacion_vivienda",
            162,
            {
                "datos_contrato": {
                    "generar_contrato_docx": True,
                    "direccion_inmueble": "Calle Belgrano 300",
                    "localidad_inmueble": "Santa Lucía",
                    "destino": "VIVIENDA FAMILIAR",
                    "plazo_meses": 12,
                    "fecha_inicio": "2026-12-18",
                    "canon_mensual": 300000,
                    "clausula_extra": clausulas_txt,
                }
            },
        ),
        (
            "locacion_comercial",
            163,
            {
                "datos_contrato": {
                    "generar_contrato_docx": True,
                    "direccion_inmueble": "Calle Belgrano 300",
                    "localidad_inmueble": "Santa Lucía",
                    "destino": "LOCAL COMERCIAL",
                    "plazo_meses": 12,
                    "fecha_inicio": "2026-12-18",
                    "canon_mensual": 400000,
                    "clausula_extra": clausulas_txt,
                }
            },
        ),
        (
            "arrendamiento_rural",
            164,
            {
                "datos_arrendamiento": {
                    "generar_contrato_docx": True,
                    "tipo_explotacion": "horticola",
                    "ubicacion_campo": "Paraje San José",
                    "hectareas": 2,
                    "plazo_anios": 3,
                    "fecha_inicio": "2026-12-18",
                    "modalidad_precio": "pesos_anual",
                    "monto_pesos": 1000000,
                    "clausula_extra": clausulas_txt,
                }
            },
        ),
    ]

    for tipo, num, extra in casos:
        payload = {
            "tipo": tipo,
            "numero_acta": num,
            "libro": "VIII",
            "fecha": "2026-12-18",
            "folio_actuacion": f"“B”00419{num}",
            "ejemplares": 2,
            "comparecientes": personas_base,
            **extra,
        }
        r = client.post("/api/actas", json=payload)
        assert r.status_code == 200, f"{tipo}: {r.text}"
        cont_arch = next(a for a in r.json()["archivos_generados"] if a["tipo_archivo"] == "contrato")
        cont_path = drive_temp / "documentos" / cont_arch["ruta_relativa"]
        doc = Document(str(cont_path))

        # Márgenes simétricos (mirrorMargins) activos
        assert doc.settings.element.find(qn("w:mirrorMargins")) is not None, f"Falta mirrorMargins en {tipo}"

        txt = _leer_todo_docx(cont_path)
        assert "{{" not in txt and "{%" not in txt
        assert "**" not in txt
        assert "DÉCIMA CUARTA — MASCOTAS: Se autoriza una mascota pequeña." in txt
        assert "DÉCIMA QUINTA — COCHERA: Incluye espacio para un automóvil." in txt
        # Verificar que las dos líneas quedaron como párrafos separados (sin párrafos vacíos)
        parrafos_texto = [p.text.strip() for p in doc.paragraphs]
        assert "" not in parrafos_texto
        assert any("DÉCIMA CUARTA — MASCOTAS:" in p for p in parrafos_texto)
        assert any("DÉCIMA QUINTA — COCHERA:" in p for p in parrafos_texto)


def test_cargas_dgr_corto_en_libro_y_completo_en_hoja_verde(drive_temp: Path):
    """En el Libro el texto de retención termina en 'vigentes.'; en Hoja Verde conserva el texto completo de D.G.R."""
    client = TestClient(app)
    personas_base = [
        {
            "persona": {
                "apellido": "RUIZ",
                "nombre": "MARTIN",
                "dni": "27111222",
                "sexo": "M",
                "estado_civil": "soltero",
                "domicilio": "Calle San Martín 200",
            },
            "rol": "LOCADOR",
        },
        {
            "persona": {
                "apellido": "SOSA",
                "nombre": "LAURA",
                "dni": "33444555",
                "sexo": "F",
                "estado_civil": "soltero",
                "domicilio": "Calle Belgrano 300",
            },
            "rol": "LOCATARIO",
        },
    ]

    casos = [
        (
            "locacion_vivienda",
            170,
            "$72.000=",
            {
                "datos_contrato": {
                    "generar_contrato_docx": False,
                    "direccion_inmueble": "Calle Belgrano 300",
                    "localidad_inmueble": "Santa Lucía",
                    "destino": "VIVIENDA FAMILIAR",
                    "plazo_meses": 24,
                    "fecha_inicio": "2026-12-18",
                    "canon_mensual": 300000,
                    "indice_ajuste": "SIN_AUMENTO",
                }
            },
        ),
        (
            "arrendamiento_rural",
            171,
            "$30.000=",
            {
                "datos_arrendamiento": {
                    "generar_contrato_docx": False,
                    "tipo_explotacion": "horticola",
                    "ubicacion_campo": "Paraje San José",
                    "hectareas": 2,
                    "plazo_anios": 3,
                    "fecha_inicio": "2026-12-18",
                    "modalidad_precio": "pesos_anual",
                    "monto_pesos": 1000000,
                }
            },
        ),
    ]

    for tipo, num, monto_esperado, extra in casos:
        payload = {
            "tipo": tipo,
            "numero_acta": num,
            "libro": "VIII",
            "fecha": "2026-12-18",
            "folio_actuacion": f"“B”00419{num}",
            "ejemplares": 2,
            "comparecientes": personas_base,
            **extra,
        }
        r = client.post("/api/actas", json=payload)
        assert r.status_code == 200, f"{tipo}: {r.text}"
        archivos = r.json()["archivos_generados"]

        cert_rel = next(a["ruta_relativa"] for a in archivos if a["tipo_archivo"] == "certificacion")
        libro_rel = next(a["ruta_relativa"] for a in archivos if a["tipo_archivo"] == "libro_completo")

        doc_cert = Document(str(drive_temp / "documentos" / cert_rel))
        t_cert = doc_cert.tables[0]

        def _texto_unico_filas(tabla, indices):
            vistos = set()
            partes = []
            for idx in indices:
                for cell in tabla.rows[idx].cells:
                    if cell._tc in vistos:
                        continue
                    vistos.add(cell._tc)
                    t = cell.text.strip()
                    if t:
                        partes.append(t)
            return " ".join(partes)

        cert_cargas = _texto_unico_filas(t_cert, (11, 12))
        assert (
            f"Se retiene la suma de {monto_esperado}, conforme a las normas legales vigentes, "
            f"para ser abonado a cuenta de la D.G.R. Corrientes, dentro del plazo legal."
        ) in cert_cargas

        doc_lib = Document(str(drive_temp / "documentos" / libro_rel))
        t_lib = doc_lib.tables[0]
        lib_cargas = _texto_unico_filas(t_lib, (14, 15))
        assert f"Se retiene la suma de {monto_esperado}, conforme a las normas legales vigentes." in lib_cargas
        assert "D.G.R." not in lib_cargas
        assert "para ser abonado" not in lib_cargas


def test_domicilio_sin_santa_lucia_por_defecto_y_de_nacionalidad():
    """El domicilio no debe forzar Santa Lucía/Lavalle si vienen vacíos, y la nacionalidad debe decir 'de nacionalidad ...'."""
    from backend.app.models.schemas import PersonaBase
    from backend.app.services.argentine_utils import domicilio_completo, redactar_persona_inline

    # 1. Domicilio de otra ciudad sin localidad/depto/provincia cargados -> no agrega Santa Lucía ni Lavalle
    p_libre = PersonaBase(
        apellido="DE BORTOLI",
        nombre="GERARDO DAVID",
        dni="26645222",
        sexo=Sexo.MASCULINO,
        domicilio="calle Jose E Gomez 766, 4to B, Goya, Corrientes",
        nacionalidad="Argentina",
    )
    assert domicilio_completo(p_libre) == "calle Jose E Gomez 766, 4to B, Goya, Corrientes"
    txt_libre = redactar_persona_inline(p_libre)
    assert "Santa Lucía" not in txt_libre
    assert "Lavalle" not in txt_libre
    assert ", de nacionalidad Argentina, domiciliado en calle Jose E Gomez 766, 4to B, Goya, Corrientes" in txt_libre

    # 2. Domicilio con ciudad/departamento/provincia distintos a Santa Lucía
    p_goya = PersonaBase(
        apellido="CAZON",
        nombre="CHOQUE YONI",
        dni="96059589",
        sexo=Sexo.MASCULINO,
        domicilio="Paraje La Loma S/N",
        localidad="Goya",
        departamento="Goya",
        provincia="Corrientes",
        nacionalidad="Boliviana",
    )
    txt_goya = redactar_persona_inline(p_goya)
    assert ", de nacionalidad Boliviana, " in txt_goya
    assert "de la ciudad de Goya, Departamento de Goya, Provincia de Corrientes" in txt_goya
    assert "Santa Lucía" not in txt_goya
    assert "Lavalle" not in txt_goya

    # 3. Compatibilidad con registros viejos en masculino ("Boliviano" -> "de nacionalidad Boliviana") y prefijo duplicado
    p_viejo = PersonaBase(
        apellido="PEREZ",
        nombre="JUAN",
        dni="30111222",
        sexo=Sexo.MASCULINO,
        domicilio="Calle 1",
        nacionalidad="Boliviano",
    )
    assert ", de nacionalidad Boliviana, " in redactar_persona_inline(p_viejo)

    p_prefijo = PersonaBase(
        apellido="GOMEZ",
        nombre="ANA",
        dni="32333444",
        sexo=Sexo.FEMENINO,
        domicilio="Calle 2",
        nacionalidad="de nacionalidad Paraguaya",
    )
    txt_prefijo = redactar_persona_inline(p_prefijo)
    assert ", de nacionalidad Paraguaya, " in txt_prefijo
    assert "de nacionalidad de nacionalidad" not in txt_prefijo


def test_guardado_automatico_inmuebles_y_deduplicacion(drive_temp: Path):
    """Al crear o editar contratos/arrendamientos, el inmueble se guarda solo en agenda sin duplicados y sin pisar datos previos."""
    client = TestClient(app)

    # 1. Crear una locación comercial -> el inmueble debe guardarse solo con propietario, adrema y tipo inferido
    payload_comercial = {
        "tipo": "locacion_comercial",
        "numero_acta": 200,
        "libro": "VIII",
        "fecha": "2026-12-20",
        "folio_actuacion": "“B”00419100",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "ZALAZAR",
                    "nombre": "CYNTIA",
                    "dni": "30123456",
                    "sexo": "F",
                    "estado_civil": "soltero",
                    "domicilio": "Calle San Martín 880",
                },
                "rol": "LOCADOR",
            },
            {
                "persona": {
                    "apellido": "MARTINEZ",
                    "nombre": "LUIS",
                    "dni": "35987654",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "Calle Mitre 200",
                },
                "rol": "LOCATARIO",
            },
        ],
        "datos_contrato": {
            "generar_contrato_docx": True,
            "direccion_inmueble": "Calle San Martín 880",
            "localidad_inmueble": "Santa Lucía",
            "adrema": "L1-2309-1",
            "descripcion_ambientes": "Local de 4m x 3m con baño instalado",
            "inventario_muebles": "Aire acondicionado 2500 frigorías",
            "destino": "LOCAL COMERCIAL - PELUQUERÍA",
            "plazo_meses": 12,
            "fecha_inicio": "2026-12-20",
            "canon_mensual": 300000,
        },
    }
    r1 = client.post("/api/actas", json=payload_comercial)
    assert r1.status_code == 200, r1.text
    acta1 = r1.json()
    inm_id = acta1["datos_contrato"]["inmueble_id"]
    assert inm_id and inm_id.startswith("inm_")

    inmuebles = client.get("/api/inmuebles").json()
    assert len(inmuebles) == 1
    inm = inmuebles[0]
    assert inm["id"] == inm_id
    assert inm["tipo_inmueble"] == "local comercial"
    assert inm["adrema"] == "L1-2309-1"
    assert inm["descripcion_ambientes"] == "Local de 4m x 3m con baño instalado"
    assert inm["inventario_muebles"] == "Aire acondicionado 2500 frigorías"
    assert inm["propietario_id"] == acta1["comparecientes"][0]["persona_id"]
    assert "Zalazar" in inm["alias"]

    # Personalizar alias y marcar como frecuente desde la agenda
    r_upd_inm = client.put(
        f"/api/inmuebles/{inm_id}",
        json={**inm, "alias": "Local Peluquería Cyntia", "es_frecuente": True},
    )
    assert r_upd_inm.status_code == 200

    # 2. Crear otro contrato para la misma dirección (sin 'Calle ', sin ambientes/muebles) -> NO duplica y conserva alias/frecuente/muebles
    payload_simplificado = {
        **payload_comercial,
        "numero_acta": 201,
        "folio_actuacion": "“B”00419101",
        "datos_contrato": {
            "generar_contrato_docx": False,
            "no_es_de_autoria": True,
            "direccion_inmueble": "san martin 880",
            "localidad_inmueble": "Santa Lucía",
            "destino": "LOCAL COMERCIAL",
            "plazo_meses": 12,
            "fecha_inicio": "2026-12-21",
            "canon_mensual": 350000,
        },
    }
    r2 = client.post("/api/actas", json=payload_simplificado)
    assert r2.status_code == 200, r2.text
    assert r2.json()["datos_contrato"]["inmueble_id"] == inm_id

    inmuebles_despues = client.get("/api/inmuebles").json()
    assert len(inmuebles_despues) == 1
    assert inmuebles_despues[0]["alias"] == "Local Peluquería Cyntia"
    assert inmuebles_despues[0]["es_frecuente"] is True
    assert inmuebles_despues[0]["adrema"] == "L1-2309-1"
    assert inmuebles_despues[0]["inventario_muebles"] == "Aire acondicionado 2500 frigorías"

    # 3. Arrendamientos rurales en el mismo Paraje pero distinta Adrema/Mensura -> deben guardarse como dos campos distintos
    payload_arr_1 = {
        "tipo": "arrendamiento_rural",
        "numero_acta": 202,
        "libro": "VIII",
        "fecha": "2026-12-21",
        "folio_actuacion": "“B”00419102",
        "ejemplares": 2,
        "comparecientes": [
            {
                "persona": {
                    "apellido": "ANTONIAZZI",
                    "nombre": "PATRICIA",
                    "dni": "24111222",
                    "sexo": "F",
                    "estado_civil": "soltero",
                    "domicilio": "Calle San Martín 500",
                },
                "rol": "ARRENDADOR",
            },
            {
                "persona": {
                    "apellido": "TOLABA",
                    "nombre": "MARIA",
                    "dni": "94123456",
                    "sexo": "F",
                    "estado_civil": "soltero",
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
            "linderos": "Al Norte con camino vecinal",
            "plazo_anios": 3,
            "fecha_inicio": "2026-12-21",
            "modalidad_precio": "pesos_anual",
            "monto_pesos": 500000,
        },
    }
    r_arr1 = client.post("/api/actas", json=payload_arr_1)
    assert r_arr1.status_code == 200, r_arr1.text
    arr1_inm_id = r_arr1.json()["datos_arrendamiento"]["inmueble_id"]
    assert arr1_inm_id

    payload_arr_2 = {
        **payload_arr_1,
        "numero_acta": 203,
        "folio_actuacion": "“B”00419103",
        "datos_arrendamiento": {
            **payload_arr_1["datos_arrendamiento"],
            "mensura_parcela": "Mensura N° 9.999-H, Parcela A",
            "adrema": "L1-9999-1",
            "hectareas": 5,
        },
    }
    r_arr2 = client.post("/api/actas", json=payload_arr_2)
    assert r_arr2.status_code == 200, r_arr2.text
    arr2_inm_id = r_arr2.json()["datos_arrendamiento"]["inmueble_id"]
    assert arr2_inm_id and arr2_inm_id != arr1_inm_id

    # Editar el primer arrendamiento -> actualiza el mismo campo sin duplicar
    payload_arr_1_edit = {
        **payload_arr_1,
        "datos_arrendamiento": {
            **payload_arr_1["datos_arrendamiento"],
            "linderos": "Al Norte con camino vecinal, al Sur con arroyo",
        },
        "tipos_a_regenerar": [],
    }
    r_arr1_edit = client.put(f"/api/actas/{r_arr1.json()['id']}", json=payload_arr_1_edit)
    assert r_arr1_edit.status_code == 200, r_arr1_edit.text
    assert r_arr1_edit.json()["datos_arrendamiento"]["inmueble_id"] == arr1_inm_id

    todos = client.get("/api/inmuebles").json()
    assert len(todos) == 3
    # El inmueble frecuente debe aparecer primero en la lista
    assert todos[0]["id"] == inm_id
    assert todos[0]["es_frecuente"] is True
    campo1 = next(i for i in todos if i["id"] == arr1_inm_id)
    assert campo1["tipo_inmueble"] == "campo rural"
    assert campo1["hectareas"] == 2
    assert campo1["linderos"] == "Al Norte con camino vecinal, al Sur con arroyo"


def test_multiples_certificaciones_mismo_acta_sin_pisar_ni_duplicar_libro(drive_temp: Path):
    """Múltiples Hojas de Certificación con el mismo N° de Acta y 1 sola Hoja de Libro nunca se pisan."""
    client = TestClient(app)

    base_persona = {
        "apellido": "ZONI DELVAUX",
        "nombre": "NESTOR FABRICIO",
        "dni": "41842932",
        "sexo": "M",
        "estado_civil": "soltero",
        "domicilio": "Calle San Luis 485",
        "localidad": "Santa Lucía",
        "departamento": "Lavalle",
        "provincia": "Corrientes",
    }

    # 1. Primera hoja del Acta 127: genera Hoja de Certificación + Hoja de Libro
    payload_1 = {
        "tipo": "autorizacion",
        "numero_acta": 127,
        "libro": "VIII",
        "fecha": "2026-12-23",
        "folio_actuacion": "“B”00472861",
        "ejemplares": 2,
        "generar_libro": True,
        "comparecientes": [{"persona": base_persona, "rol": "FIRMANTE"}],
        "datos_otro": {
            "titulo_documento": "Acuerdo academico ISP",
            "descripcion_objeto": "Acuerdo específico ISP.",
            "cargas_fiscales": "No corresponde debido a la gratuidad del acto.",
            "contiene_blancos": False,
        },
    }
    r1 = client.post("/api/actas", json=payload_1)
    assert r1.status_code == 200, r1.text
    a1 = r1.json()
    assert [a["tipo_archivo"] for a in a1["archivos_generados"]] == ["certificacion", "libro_completo"]
    cert1_rel = a1["archivos_generados"][0]["ruta_relativa"]
    libro1_rel = a1["archivos_generados"][1]["ruta_relativa"]
    assert "Foja_B00472861" in cert1_rel
    libro1_bytes = (drive_temp / "documentos" / libro1_rel).read_bytes()

    # 2. Segunda hoja del mismo Acta 127 (distinta Foja, generar_libro=False -> solo Hoja Verde)
    payload_2 = {
        **payload_1,
        "folio_actuacion": "“B”00472863",
        "generar_libro": False,
        "datos_otro": {
            "titulo_documento": "Acuerdo UBP",
            "descripcion_objeto": "Acuerdo específico con Fundación Universidad Pascal.",
            "cargas_fiscales": "No corresponde debido a la gratuidad del acto.",
            "contiene_blancos": False,
        },
    }
    r2 = client.post("/api/actas", json=payload_2)
    assert r2.status_code == 200, r2.text
    a2 = r2.json()
    assert a2["generar_libro"] is False
    assert [a["tipo_archivo"] for a in a2["archivos_generados"]] == ["certificacion"]
    cert2_rel = a2["archivos_generados"][0]["ruta_relativa"]
    assert "Foja_B00472863" in cert2_rel
    assert cert2_rel != cert1_rel

    # 3. Tercera hoja del mismo Acta 127 incluso repitiendo misma Foja -> sufijo _2 para nunca pisar
    payload_3 = {
        **payload_2,
        "datos_otro": {
            "titulo_documento": "Anexo I UBP",
            "descripcion_objeto": "Anexo I del acuerdo UBP.",
            "cargas_fiscales": "No corresponde debido a la gratuidad del acto.",
            "contiene_blancos": False,
        },
    }
    r3 = client.post("/api/actas", json=payload_3)
    assert r3.status_code == 200, r3.text
    a3 = r3.json()
    assert [a["tipo_archivo"] for a in a3["archivos_generados"]] == ["certificacion"]
    cert3_rel = a3["archivos_generados"][0]["ruta_relativa"]
    assert cert3_rel not in (cert1_rel, cert2_rel)
    assert cert3_rel.endswith("_2.docx")

    # Verificar que los 3 Word de Certificación y el único Word de Libro coexisten intactos
    p_c1 = drive_temp / "documentos" / cert1_rel
    p_c2 = drive_temp / "documentos" / cert2_rel
    p_c3 = drive_temp / "documentos" / cert3_rel
    p_lib = drive_temp / "documentos" / libro1_rel
    assert p_c1.exists() and p_c2.exists() and p_c3.exists() and p_lib.exists()
    assert "Acuerdo específico ISP." in _leer_todo_docx(p_c1)
    txt_c2 = _leer_todo_docx(p_c2)
    assert "Fundación" in txt_c2 and "Universidad Pascal." in txt_c2
    assert "Anexo I del acuerdo UBP." in _leer_todo_docx(p_c3)
    # El Libro original del Acta 127 no fue tocado ni pisado
    assert p_lib.read_bytes() == libro1_bytes

    # 4. Editar la segunda hoja no borra ni pisa las demás
    payload_2_edit = {
        **payload_2,
        "folio_actuacion": "“B”00472864",
        "tipos_a_regenerar": ["certificacion"],
    }
    r2_ed = client.put(f"/api/actas/{a2['id']}", json=payload_2_edit)
    assert r2_ed.status_code == 200, r2_ed.text
    cert2_nueva_rel = r2_ed.json()["archivos_generados"][0]["ruta_relativa"]
    assert "Foja_B00472864" in cert2_nueva_rel
    assert (drive_temp / "documentos" / cert2_nueva_rel).exists()
    assert p_c1.exists()
    assert p_c3.exists()
    assert p_lib.exists()










