"""Tests automatizados para Fase 2: Protocolo, Expedientes IN.VI.CO., Certificados,
Concuerdas, Minutas RPI, Notas IN.VI.CO., Tablero de Estados e Índice de Protocolo."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import docx
from docx.oxml.ns import qn
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.models.schemas import (
    ComparecienteActa,
    DatosCertificadosProtocolo,
    DatosConcuerda,
    DatosDonacionCesion,
    DatosInmuebleProtocolar,
    DatosInvico,
    DatosPoder,
    EstadoCivil,
    EstadoExpediente,
    ExpedienteEscrituraCreate,
    PersonaBase,
    Sexo,
    TipoEscritura,
)
from backend.app.repositories.drive_json_repo import DriveJsonRepository
from backend.app.routers import escrituras as escrituras_router
from backend.app.services.argentine_utils import (
    armar_medidas_texto,
    metros_en_letras,
    monto_en_letras_protocolo,
    numero_escritura_en_letras,
    superficie_m2_en_letras,
)
from backend.app.services.protocolo_generator import (
    calcular_advertencias_expediente,
    generar_documentos_escritura,
    generar_indice_protocolo_docx,
)


def _persona_demo(
    apellido: str = "SANDOVAL",
    nombre: str = "AMALIO ISABELINO",
    dni: str = "16.958.776",
    sexo: Sexo = Sexo.MASCULINO,
    estado_civil: EstadoCivil = EstadoCivil.CASADO,
    conyuge: str = "Josefina Benítez",
    domicilio: str = "Barrio 30 Viviendas, casa 26",
) -> PersonaBase:
    return PersonaBase(
        apellido=apellido,
        nombre=nombre,
        dni=dni,
        sexo=sexo,
        estado_civil=estado_civil,
        conyuge_nombre=conyuge if estado_civil == EstadoCivil.CASADO else None,
        padres="Lorena Molivo y Pablo Luis Domínguez" if estado_civil == EstadoCivil.SOLTERO else None,
        fecha_nacimiento=date(1975, 7, 27),
        domicilio=domicilio,
        localidad="9 de Julio",
        departamento="San Roque",
        provincia="Corrientes",
    )


def _leer_texto_docx(ruta: Path) -> str:
    d = docx.Document(str(ruta))
    partes = [p.text for p in d.paragraphs if p.text]
    for t in d.tables:
        for r in t.rows:
            for c in r.cells:
                if c.text.strip():
                    partes.append(c.text.strip())
    return "\n".join(partes)


def test_utilidades_protocolares_letras():
    assert "nueve metros con sesenta y cinco centímetros (9,65 m.)" == metros_en_letras(9.65)
    assert "diez metros (10,00 m.)" == metros_en_letras(10.0)
    assert (
        "doscientos noventa y siete metros cuadrados con treinta y un decímetros cuadrados (297,31 m2.)"
        == superficie_m2_en_letras(297.31)
    )
    med = armar_medidas_texto(frente_m=10.0, fondo_m=21.0)
    assert "diez metros (10,00 m.) de frente" in med
    assert "veintiún metros (21,00 m.) de fondo e iguales medidas en sus lados opuestos" in med
    assert numero_escritura_en_letras(13) == "TRECE (13)"
    assert numero_escritura_en_letras(8) == "OCHO (08)"
    assert "Pesos cuarenta y siete mil ciento uno con cuarenta y cinco centavos ($47.101,45)" == monto_en_letras_protocolo(47101.45)


def test_generacion_invico_cv_simple_paquete_completo(tmp_path: Path):
    repo = DriveJsonRepository(base_dir=tmp_path)
    cfg = repo.obtener_config()

    exp = ExpedienteEscrituraCreate(
        tipo=TipoEscritura.INVICO_CV_SIMPLE,
        estado=EstadoExpediente.LISTA_PARA_FIRMA,
        anio_protocolo=2026,
        numero_escritura=13,
        fecha_escritura=date(2026, 7, 7),
        beneficiarios=[ComparecienteActa(persona=_persona_demo(), rol="COMPRADOR")],
        datos_inmueble=DatosInmuebleProtocolar(
            localidad="9 de Julio",
            departamento="San Roque",
            barrio="Barrio 30 Viviendas EPAM",
            manzana="41",
            casa_numero="26",
            lote_parcela="LOTE número veintiséis (26)",
            plano_mensura="1429-C",
            agrimensor="Mezzi Giuseppe",
            frente_m=9.65,
            contrafrente_m=9.91,
            fondo_m=30.40,
            calle_frente="calle San Martín (pav.)",
            superficie_m2=297.31,
            lindero_norte="Lote 27",
            lindero_sur="Calle San Martín",
            lindero_este="Lote 25",
            lindero_oeste="Calle Sargento Cabral",
            matricula_rpi="Folio Real Matrícula N° 1958",
            departamento_rpi="San Roque",
            anio_inscripcion_rpi="año 1995",
            adrema="V2-000604-1",
            valuacion_fiscal=38.71,
            antecedente_dominio="correspondió el inmueble en mayor extensión al IN.VI.CO. por donación de la Municipalidad de 9 de Julio",
        ),
        datos_invico=DatosInvico(
            numero_expediente="900-005004/2012",
            cantidad_fojas_expediente=31,
            numero_resolucion="0841",
            fecha_resolucion="24 de octubre de 2001",
            numero_minuta="37878",
            fecha_minuta="15 de mayo de 2025",
            precio_total=47101.45,
        ),
        datos_certificados=DatosCertificadosProtocolo(
            fecha_pedido_catastro=date(2026, 6, 23),
            fecha_pedido_rpi=date(2026, 6, 23),
            numero_certificado_rpi="21141",
            fecha_certificado_rpi=date.today() - timedelta(days=5),
        ),
        datos_concuerda=DatosConcuerda(
            folios_protocolo="26 y 27",
            numero_testimonio="Primer",
            fojas_testimonio="“T”00063936/37 (Fotocopiados)",
            cantidad_fojas_testimonio=3,
            fecha_expedicion=date(2026, 7, 7),
        ),
    )

    archivos, advs = generar_documentos_escritura(exp, cfg, repo.documentos_dir)
    tipos = {a.tipo_archivo for a in archivos}
    assert tipos == {
        "certificado_catastro",
        "certificado_rpi",
        "escritura_matriz",
        "concuerda",
        "minuta_rpi",
        "nota_invico_firma",
        "nota_invico_entrega_titulo",
        "nota_invico_cobro",
    }
    assert advs == []

    # Verificar MirrorMargins y contenido de la Escritura Matriz
    ruta_esc = repo.documentos_dir / next(a.ruta_relativa for a in archivos if a.tipo_archivo == "escritura_matriz")
    doc_esc = docx.Document(str(ruta_esc))
    assert doc_esc.settings.element.find(qn("w:mirrorMargins")) is not None
    txt_esc = _leer_texto_docx(ruta_esc)
    assert "ESCRITURA NÚMERO TRECE (13)" in txt_esc
    assert "AMALIO ISABELINO SANDOVAL" in txt_esc
    assert "900-005004/2012" in txt_esc
    assert "V2-000604-1" in txt_esc
    assert "Sana Lucía" not in txt_esc
    assert "procedo de capacidad" not in txt_esc

    # Verificar Nota Firma duplicada y Nota Cobro con CBU
    ruta_firma = repo.documentos_dir / next(a.ruta_relativa for a in archivos if a.tipo_archivo == "nota_invico_firma")
    txt_firma = _leer_texto_docx(ruta_firma)
    assert txt_firma.count("Al Sr. Interventor del IN.VI.CO.") == 2

    ruta_cobro = repo.documentos_dir / next(a.ruta_relativa for a in archivos if a.tipo_archivo == "nota_invico_cobro")
    txt_cobro = _leer_texto_docx(ruta_cobro)
    assert cfg.escribana_cbu in txt_cobro
    assert cfg.escribana_cuit in txt_cobro


def test_invico_cv_hipoteca_genera_doble_minuta_y_doble_concuerda(tmp_path: Path):
    repo = DriveJsonRepository(base_dir=tmp_path)
    cfg = repo.obtener_config()

    exp = ExpedienteEscrituraCreate(
        tipo=TipoEscritura.INVICO_CV_HIPOTECA,
        estado=EstadoExpediente.LISTA_PARA_FIRMA,
        anio_protocolo=2026,
        numero_escritura=23,
        fecha_escritura=date(2026, 10, 14),
        beneficiarios=[
            ComparecienteActa(
                persona=_persona_demo("VATALLANOS", "OCTAVIO", "95.546.576", Sexo.MASCULINO, EstadoCivil.SOLTERO),
                rol="COMPRADOR",
            ),
            ComparecienteActa(
                persona=_persona_demo("CASAFUS", "ROCIO DEL CIELO", "43.206.707", Sexo.FEMENINO, EstadoCivil.SOLTERO),
                rol="COMPRADORA",
            ),
        ],
        datos_inmueble=DatosInmuebleProtocolar(
            localidad="Santa Lucía",
            departamento="Lavalle",
            barrio="Barrio 50 Viviendas",
            manzana="C",
            casa_numero="11",
            plano_mensura="2250-H",
            frente_m=10.0,
            fondo_m=21.0,
            superficie_m2=210.0,
            matricula_rpi="Folio Real Matrícula N° 4197",
            adrema="L1-004077-1",
            antecedente_dominio="correspondió al IN.VI.CO. por escritura N° 145 del 29/11/2006",
        ),
        datos_invico=DatosInvico(
            numero_expediente="900-002786/2010",
            numero_resolucion="2436",
            fecha_resolucion="29 de septiembre de 2025",
            numero_minuta="41407",
            fecha_minuta="16 de abril de 2026",
            precio_total=11430496.10,
            plazo_anios=29,
            cantidad_cuotas=350,
            valor_cuota_actual=43131.32,
        ),
        datos_certificados=DatosCertificadosProtocolo(
            numero_certificado_rpi="34256",
            numero_certificado_rpi_2="34251",
            fecha_certificado_rpi=date.today(),
        ),
        datos_concuerda=DatosConcuerda(folios_protocolo="45 a 49", fojas_testimonio="“T”000100/104"),
    )

    archivos, _ = generar_documentos_escritura(exp, cfg, repo.documentos_dir)
    tipos = {a.tipo_archivo for a in archivos}
    assert "concuerda" in tipos
    assert "concuerda_hipoteca" in tipos
    assert "minuta_rpi" in tipos
    assert "minuta_hipoteca" in tipos

    ruta_min_h = repo.documentos_dir / next(a.ruta_relativa for a in archivos if a.tipo_archivo == "minuta_hipoteca")
    txt_mh = _leer_texto_docx(ruta_min_h)
    assert "MINUTA DE HIPOTECA EN PRIMER GRADO" in txt_mh
    assert "OCTAVIO VATALLANOS" in txt_mh
    assert "ROCIO DEL CIELO CASAFUS" in txt_mh


def test_invico_cancelacion_genero_femenino_y_sin_errores_heredados(tmp_path: Path):
    repo = DriveJsonRepository(base_dir=tmp_path)
    cfg = repo.obtener_config()

    exp = ExpedienteEscrituraCreate(
        tipo=TipoEscritura.INVICO_CANCELACION_HIPOTECA,
        estado=EstadoExpediente.LISTA_PARA_FIRMA,
        anio_protocolo=2026,
        numero_escritura=21,
        fecha_escritura=date(2026, 10, 14),
        beneficiarios=[
            ComparecienteActa(
                persona=_persona_demo("DOMINGUEZ", "NANCY LORENA", "24.851.785", Sexo.FEMENINO, EstadoCivil.SOLTERO),
                rol="DEUDORA",
            )
        ],
        datos_inmueble=DatosInmuebleProtocolar(
            localidad="Santa Lucía",
            departamento="Lavalle",
            barrio="Barrio 100 Viviendas",
            manzana="17",
            casa_numero="10",
            plano_mensura="1587-H",
            matricula_rpi="Folio Real Matrícula N° 3641",
            adrema="L1-002222-1",
        ),
        datos_invico=DatosInvico(
            numero_expediente="900-004462/2026",
            numero_minuta="42637",
            fecha_minuta="27 de agosto de 2026",
            precio_total=20043.88,
            escritura_antecedente_numero=53,
            escritura_antecedente_fecha="02/10/2002",
            escritura_antecedente_escribano="la escribana María de los Ángeles Davis de Dutto",
            fecha_inscripcion_hipoteca="16/10/2002",
        ),
    )

    archivos, _ = generar_documentos_escritura(exp, cfg, repo.documentos_dir)
    ruta_esc = repo.documentos_dir / next(a.ruta_relativa for a in archivos if a.tipo_archivo == "escritura_matriz")
    txt_esc = _leer_texto_docx(ruta_esc)
    assert "la señora Nancy Lorena Dominguez" in txt_esc or "la señora Nancy Lorena Domínguez" in txt_esc
    assert "del señor Nancy" not in txt_esc

    ruta_min = repo.documentos_dir / next(a.ruta_relativa for a in archivos if a.tipo_archivo == "minuta_rpi")
    txt_min = _leer_texto_docx(ruta_min)
    assert "DEUDORA:" in txt_min
    assert "25.246argentina" not in txt_min


def test_particulares_donacion_cesion_y_poderes(tmp_path: Path):
    repo = DriveJsonRepository(base_dir=tmp_path)
    cfg = repo.obtener_config()

    donante = _persona_demo("BOZZER", "ROGELIO ARMANDO", "5.753.370", Sexo.MASCULINO, EstadoCivil.CASADO, "Ana Isabel Pittón")
    conyuge = _persona_demo("PITTON", "ANA ISABEL", "6.021.989", Sexo.FEMENINO, EstadoCivil.CASADO, "Rogelio Armando Bozzer")
    donatario = _persona_demo("FERNANDEZ", "DARIO ORLANDO", "37.885.163", Sexo.MASCULINO, EstadoCivil.SOLTERO)

    exp_don = ExpedienteEscrituraCreate(
        tipo=TipoEscritura.DONACION_SIMPLE,
        anio_protocolo=2026,
        numero_escritura=16,
        fecha_escritura=date(2026, 9, 16),
        otorgantes=[ComparecienteActa(persona=donante, rol="DONANTE")],
        beneficiarios=[ComparecienteActa(persona=donatario, rol="DONATARIO")],
        datos_inmueble=DatosInmuebleProtocolar(
            localidad="Cruz de los Milagros",
            departamento="Lavalle",
            plano_mensura="5601-H",
            matricula_rpi="Folio Real Matrícula N° 988",
            adrema="L5-004739-2",
            antecedente_dominio="por compra judicial en autos sucesorios",
        ),
        datos_donacion_cesion=DatosDonacionCesion(
            con_asentimiento_conyugal=True,
            conyuge_asentimiento=conyuge,
        ),
        datos_certificados=DatosCertificadosProtocolo(numero_certificado_rpi="29613", fecha_certificado_rpi=date.today()),
    )
    archs_don, _ = generar_documentos_escritura(exp_don, cfg, repo.documentos_dir)
    assert {a.tipo_archivo for a in archs_don} == {
        "certificado_catastro",
        "certificado_rpi",
        "escritura_matriz",
        "concuerda",
        "minuta_rpi",
    }
    txt_don = _leer_texto_docx(repo.documentos_dir / next(a.ruta_relativa for a in archs_don if a.tipo_archivo == "escritura_matriz"))
    assert "ASENTIMIENTO CONYUGAL" in txt_don
    assert "artículo 470" in txt_don

    # Poder Especial
    exp_pod = ExpedienteEscrituraCreate(
        tipo=TipoEscritura.PODER_ESPECIAL,
        anio_protocolo=2026,
        numero_escritura=8,
        fecha_escritura=date(2026, 6, 9),
        otorgantes=[ComparecienteActa(persona=donante, rol="PODERDANTE")],
        datos_poder=DatosPoder(
            apoderado_tratamiento="la Doctora",
            apoderado_nombre="Selena Solange Ruiz",
            apoderado_dni="41.161.057",
            caratula_expediente="ZONI C/ OSDE S/ AMPARO",
            numero_expediente_judicial="FCT 582/2026",
            juzgado="Juzgado Federal de Corrientes",
        ),
    )
    archs_pod, _ = generar_documentos_escritura(exp_pod, cfg, repo.documentos_dir)
    assert {a.tipo_archivo for a in archs_pod} == {"escritura_matriz", "concuerda"}
    txt_pod = _leer_texto_docx(repo.documentos_dir / next(a.ruta_relativa for a in archs_pod if a.tipo_archivo == "escritura_matriz"))
    assert "ZONI C/ OSDE S/ AMPARO" in txt_pod


def test_alertas_vencimiento_rpi_y_antecedente():
    exp = ExpedienteEscrituraCreate(
        tipo=TipoEscritura.INVICO_CV_SIMPLE,
        anio_protocolo=2026,
        beneficiarios=[ComparecienteActa(persona=_persona_demo(), rol="COMPRADOR")],
        datos_inmueble=DatosInmuebleProtocolar(localidad="Santa Lucía"),
        datos_invico=DatosInvico(numero_expediente=""),
        datos_certificados=DatosCertificadosProtocolo(
            numero_certificado_rpi="99999",
            fecha_certificado_rpi=date.today() - timedelta(days=35),
            dias_vigencia_rpi=30,
        ),
    )
    advs = calcular_advertencias_expediente(exp)
    joined = " | ".join(advs)
    assert "Antecedente de Dominio" in joined
    assert "Adrema" in joined
    assert "supera la vigencia" in joined


def test_api_escrituras_crud_regeneracion_selectiva_estado_e_indice(tmp_path: Path, monkeypatch):
    repo = DriveJsonRepository(base_dir=tmp_path)
    monkeypatch.setattr(escrituras_router, "get_repo", lambda: repo)
    client = TestClient(app)

    # 1. Crear expediente generando solo Catastro y RPI al inicio
    payload = {
        "tipo": "invico_cv_simple",
        "estado": "certificados_pedidos",
        "anio_protocolo": 2026,
        "numero_escritura": 13,
        "fecha_escritura": "2026-07-07",
        "beneficiarios": [
            {
                "persona": {
                    "apellido": "SANDOVAL",
                    "nombre": "AMALIO",
                    "dni": "16.958.776",
                    "sexo": "M",
                    "estado_civil": "casado",
                    "conyuge_nombre": "Josefina Benítez",
                    "domicilio": "Barrio 30 Viviendas casa 26",
                    "localidad": "9 de Julio",
                    "departamento": "San Roque",
                    "provincia": "Corrientes",
                },
                "rol": "COMPRADOR",
            }
        ],
        "datos_inmueble": {
            "localidad": "9 de Julio",
            "departamento": "San Roque",
            "adrema": "V2-000604-1",
            "matricula_rpi": "Folio Real Matrícula N° 1958",
            "antecedente_dominio": "Donación Municipalidad 9 de Julio",
        },
        "datos_invico": {
            "numero_expediente": "900-005004/2012",
            "numero_resolucion": "0841",
            "precio_total": 47101.45,
        },
        "datos_concuerda": {"folios_protocolo": "26 y 27"},
        "tipos_a_generar": ["certificado_catastro", "certificado_rpi"],
    }
    r_create = client.post("/api/escrituras", json=payload)
    assert r_create.status_code == 200, r_create.text
    creado = r_create.json()
    assert len(creado["archivos_generados"]) == 2

    # 2. Edición selectiva: agregar solo escritura_matriz sin pisar certificado_catastro
    ruta_cat = repo.documentos_dir / creado["archivos_generados"][0]["ruta_relativa"]
    marca = b"EDICION_MANUAL_CONSERVADA"
    ruta_cat.write_bytes(marca)

    payload_upd = {**payload, "estado": "lista_para_firma", "tipos_a_regenerar": ["escritura_matriz"]}
    r_upd = client.put(f"/api/escrituras/{creado['id']}", json=payload_upd)
    assert r_upd.status_code == 200, r_upd.text
    actualizado = r_upd.json()
    assert len(actualizado["archivos_generados"]) == 3
    assert ruta_cat.read_bytes() == marca

    # 3. Cambio rápido de estado (PATCH)
    r_patch = client.patch(
        f"/api/escrituras/{creado['id']}/estado",
        json={"estado": "firmada_en_rpi", "notas_internas": "Ingresada al RPI"},
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["estado"] == "firmada_en_rpi"

    # 4. Crear segunda escritura (Otorgante 'Bozzer') para verificar orden alfabético en Índice Protocolo
    payload_don = {
        "tipo": "donacion_simple",
        "estado": "inscripta_terminada",
        "anio_protocolo": 2026,
        "numero_escritura": 16,
        "fecha_escritura": "2026-09-16",
        "otorgantes": [
            {
                "persona": {
                    "apellido": "BOZZER",
                    "nombre": "ROGELIO",
                    "dni": "5.753.370",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "Paraje Algarrobos",
                },
                "rol": "DONANTE",
            }
        ],
        "beneficiarios": [
            {
                "persona": {
                    "apellido": "FERNANDEZ",
                    "nombre": "DARIO",
                    "dni": "37.885.163",
                    "sexo": "M",
                    "estado_civil": "soltero",
                    "domicilio": "Av. General Paz",
                },
                "rol": "DONATARIO",
            }
        ],
        "datos_inmueble": {"localidad": "Cruz de los Milagros", "departamento": "Lavalle", "adrema": "L5-004739-2"},
        "datos_concuerda": {"folios_protocolo": "35 y 36"},
    }
    assert client.post("/api/escrituras", json=payload_don).status_code == 200

    # 5. Generar Índice de Protocolo y verificar orden alfabético (Bozzer antes de IN.VI.CO.)
    r_ind = client.post("/api/escrituras/generar-indice?anio=2026")
    assert r_ind.status_code == 200
    ruta_ind = repo.documentos_dir / r_ind.json()["archivo"]["ruta_relativa"]
    assert ruta_ind.exists()
    txt_ind = _leer_texto_docx(ruta_ind)
    assert txt_ind.index("Bozzer") < txt_ind.index("IN.VI.CO.")
