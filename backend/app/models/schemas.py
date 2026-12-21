"""Modelos de datos Pydantic para el Sistema de Gestión Notarial."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class Sexo(str, Enum):
    MASCULINO = "M"
    FEMENINO = "F"


class EstadoCivil(str, Enum):
    SOLTERO = "soltero"
    CASADO = "casado"
    DIVORCIADO = "divorciado"
    VIUDO = "viudo"


class TipoActa(str, Enum):
    FORMULARIO_08 = "formulario_08"
    COMODATO = "comodato"
    LOCACION_VIVIENDA = "locacion_vivienda"
    LOCACION_COMERCIAL = "locacion_comercial"
    ARRENDAMIENTO_RURAL = "arrendamiento_rural"
    CARTILLA_INGRESO = "cartilla_ingreso"
    AUTORIZACION = "autorizacion"
    BOLETO_OTRO = "boleto_otro"


class VarianteF08(str, Enum):
    VENDEDOR = "vendedor"
    COMPRADOR = "comprador"
    VENDEDOR_Y_COMPRADOR = "vendedor_y_comprador"
    VENDEDOR_Y_CONYUGE = "vendedor_y_conyuge"


class ModeloComodato(str, Enum):
    ESTANDAR = "estandar"
    LA_UNICA = "la_unica"


class ModoImpresionLibro(str, Enum):
    UNA_PASADA = "una_pasada"
    DOS_PASADAS = "dos_pasadas"
    AMBOS = "ambos"


# --- PERSONAS ---

class PersonaBase(BaseModel):
    apellido: str = Field(..., min_length=1, description="Apellido/s en mayúsculas o formato normal")
    nombre: str = Field(..., min_length=1, description="Nombre/s")
    dni: str = Field(..., min_length=6, max_length=15, description="Número de DNI")
    cuil: Optional[str] = Field(default=None, description="CUIL/CUIT (se autocalcula si se deja vacío)")
    fecha_nacimiento: Optional[date] = Field(default=None, description="Fecha de nacimiento")
    sexo: Sexo = Field(default=Sexo.MASCULINO)
    estado_civil: EstadoCivil = Field(default=EstadoCivil.SOLTERO)
    nupcias: Optional[str] = Field(default="primeras nupcias", description="Ej: primeras nupcias, segundas nupcias")
    conyuge_nombre: Optional[str] = Field(default=None, description="Nombre del cónyuge si es casado/a o divorciado/a")
    padres: Optional[str] = Field(default=None, description="Ej: Rosa Dominga Molina y Juan Carlos Galarza")
    nacionalidad: str = Field(default="argentina")
    domicilio: str = Field(..., min_length=2, description="Calle/Barrio y altura")
    localidad: str = Field(default="")
    departamento: str = Field(default="")
    provincia: str = Field(default="")
    telefono: Optional[str] = Field(default=None)
    email: Optional[str] = Field(default=None)
    es_frecuente: bool = Field(default=False, description="Destacar como propietario/cliente habitual")
    notas: Optional[str] = Field(default=None)


class PersonaCreate(PersonaBase):
    pass


class Persona(PersonaBase):
    id: str
    creado_en: datetime
    actualizado_en: datetime


class DniBarcodeRequest(BaseModel):
    codigo: str = Field(..., min_length=10, description="Cadena cruda leída del código de barras PDF417 del DNI")


# --- INMUEBLES ---

class InmuebleBase(BaseModel):
    alias: str = Field(..., min_length=2, description="Nombre corto para identificarlo rápido. Ej: Local Belgrano 823 - Chaín")
    propietario_id: Optional[str] = Field(default=None, description="ID de la persona propietaria habitual")
    direccion: str = Field(..., min_length=2)
    localidad: str = Field(default="Santa Lucía")
    departamento: str = Field(default="Lavalle")
    provincia: str = Field(default="Corrientes")
    tipo_inmueble: str = Field(default="vivienda", description="vivienda, departamento, local comercial, campo rural, etc.")
    adrema: Optional[str] = Field(default=None, description="Ej: L1-3789-1")
    manzana_lote: Optional[str] = Field(default=None, description="Ej: Manzana 36, Lote 1b")
    descripcion_ambientes: Optional[str] = Field(default=None, description="Compartimientos / ambientes")
    inventario_muebles: Optional[str] = Field(default=None, description="Bienes muebles y artefactos incluidos")
    capacidad_maxima: Optional[int] = Field(default=None, description="Capacidad máxima de personas (modelo La Única)")
    mensura_parcela: Optional[str] = Field(default=None, description="Para campos rurales: Mensura / Parcela")
    hectareas: Optional[float] = Field(default=None, description="Para campos rurales: Superficie en hectáreas")
    superficie_texto: Optional[str] = Field(default=None, description="Para campos rurales: Superficie exacta en texto")
    linderos: Optional[str] = Field(default=None, description="Para campos rurales: Linderos")
    es_frecuente: bool = Field(default=False, description="Destacar como inmueble habitual")


class InmuebleCreate(InmuebleBase):
    pass


class Inmueble(InmuebleBase):
    id: str
    creado_en: datetime
    actualizado_en: datetime


# --- COMPARECIENTE EN UN ACTA ---

class ComparecienteActa(BaseModel):
    persona_id: Optional[str] = None
    persona: PersonaBase
    rol: str = Field(..., description="Ej: VENDEDOR, COMPRADOR, COMODANTE, COMODATARIO, LOCADOR, LOCATARIO, GARANTE, SOLICITANTE, AUTORIZANTE")
    articulo_306: str = Field(default="b", description="Inciso art. 306 CCCN: 'a' o 'b'")
    es_menor: bool = Field(default=False)
    acta_nacimiento_texto: Optional[str] = Field(default=None, description="Para menores: Acta N°, Tomo, Folio, año, delegación")
    recibo_sueldo_garante: Optional[str] = Field(default=None, description="Para garantes en locación")


# --- DETALLES ESPECÍFICOS POR TIPO DE ACTA ---

class DatosFormulario08(BaseModel):
    variante: VarianteF08 = VarianteF08.VENDEDOR
    es_moto: bool = False
    numero_f08: str = Field(..., description="Ej: M 08797997 o 53989245")
    dominio: str = Field(..., description="Patente. Ej: AC863AE o 117KQH")
    marca: str = Field(..., description="Ej: VOLKSWAGEN, YAMAHA, HONDA")
    tipo_vehiculo: Optional[str] = Field(default=None, description="Para constancia en trámite. Ej: SEDAN 5 PTAS")
    modelo_vehiculo: Optional[str] = Field(default=None, description="Para constancia en trámite. Ej: ECOSPORT 1.6")
    rubros_en_blanco: List[str] = Field(default_factory=lambda: ["A", "B", "C", "D", "E", "H", "J", "K", "L", "N", "O"])
    incluir_f04: bool = False
    numero_f04: Optional[str] = None
    rubros_blanco_f04: List[str] = Field(default_factory=lambda: ["B", "C", "F", "G", "H", "J", "L", "M"])
    generar_constancia_tramite: bool = False
    registro_seccional: str = Field(default="Registro Seccional del Automotor N° 29004 de la ciudad de Goya, Provincia de Corrientes")


class DatosContrato(BaseModel):
    generar_contrato_docx: bool = True
    no_es_de_autoria: bool = Field(default=False, description="Si el contrato lo trajeron ya redactado")
    modelo_comodato: ModeloComodato = ModeloComodato.ESTANDAR
    inmueble_id: Optional[str] = None
    direccion_inmueble: str
    localidad_inmueble: str = "Santa Lucía"
    adrema: Optional[str] = None
    manzana_lote: Optional[str] = None
    descripcion_ambientes: Optional[str] = None
    inventario_muebles: Optional[str] = None
    destino: str = Field(default="VIVIENDA FAMILIAR")
    plazo_meses: int = Field(default=12, ge=1, le=240)
    fecha_inicio: date
    fecha_fin: Optional[date] = None  # Se calcula automáticamente si no se envía
    preaviso_dias_comodato: int = Field(default=30)
    multa_diaria_comodato: float = Field(default=20000.0)
    capacidad_maxima_personas: Optional[int] = Field(default=None)
    pintado_a_nuevo: bool = Field(default=False)
    # Campos exclusivos de Locación
    canon_mensual: Optional[float] = Field(default=None)
    ajuste_cada_meses: int = Field(default=3, description="3=trimestral, 4=cuatrimestral, 6=semestral")
    indice_ajuste: str = Field(default="ICL", description="ICL, IPC, PORCENTAJE_FIJO o SIN_AUMENTO")
    porcentaje_aumento_fijo: Optional[float] = Field(default=None, ge=0, le=500, description="Ej: 15 para aumento del 15% por período")
    forma_pago: str = Field(default="en efectivo o por transferencia electrónica a la cuenta del locador/a")
    sellado_dgr_monto: Optional[float] = Field(default=None, description="Monto retenido a cuenta de DGR Corrientes (por defecto 1% del total del contrato)")
    sellado_ya_pagado: bool = Field(default=False, description="Si se adjunta comprobante de pago de sellos")
    servicios_a_cargo: str = Field(default="Aguas de Corrientes S.A., energía eléctrica (D.P.E.C.) y cualquier otro servicio que solicite voluntariamente")
    en_venta_clausula: bool = Field(default=False)
    clausula_extra: Optional[str] = Field(
        default=None,
        description="Cláusula(s) adicional(es) opcional(es) para agregar al contrato",
    )


class DatosArrendamiento(BaseModel):
    generar_contrato_docx: bool = True
    no_es_de_autoria: bool = False
    inmueble_id: Optional[str] = None
    tipo_explotacion: str = Field(default="horticola", description="horticola, ganadera o mixta")
    ubicacion_campo: str = Field(
        default="Paraje San José, Primera Sección del Departamento de Lavalle, Provincia de Corrientes"
    )
    mensura_parcela: Optional[str] = Field(default=None, description="Ej: Duplicado de Mensura N° 4.229-H, Parcela D")
    hectareas: float = Field(default=2.0, gt=0)
    superficie_texto: Optional[str] = Field(default=None, description="Texto opcional si hay áreas/centiáreas o 2 fracciones")
    linderos: Optional[str] = Field(default=None, description="Norte, Sur, Este, Oeste")
    adrema: Optional[str] = Field(default=None, description="Ej: L1-1184-3")
    destino_detalle: Optional[str] = Field(default=None)
    plazo_anios: int = Field(default=3, ge=1, le=30)
    fecha_inicio: date
    fecha_fin: Optional[date] = None
    modalidad_precio: str = Field(
        default="pesos_anual",
        description="pesos_anual, pesos_mensual, kg_novillo o litros_gasoil",
    )
    monto_pesos: Optional[float] = Field(default=None, description="Canon en pesos (anual o mensual según modalidad)")
    mes_pago_anual: Optional[str] = Field(default=None, description="Ej: MARZO, NOVIEMBRE")
    ajuste_indice: str = Field(default="IPC", description="IPC, ICL, PORCENTAJE_FIJO o SIN_AUMENTO")
    porcentaje_aumento_fijo: Optional[float] = Field(default=None, ge=0, le=500)
    ajuste_cada_meses: int = Field(default=12)
    cantidad_unidad: Optional[float] = Field(default=None, description="Ej: 1 (kg novillo/ha/mes) o 1000 (litros gasoil/ha/año)")
    precio_referencia_unidad: Optional[float] = Field(default=None, description="Precio de referencia en $ del kg de novillo o litro de gasoil")
    producto_referencia: Optional[str] = Field(default="SHELL V-POWER DIESEL")
    abona_primer_periodo_en_acto: bool = True
    permite_perforaciones_tendaleros: bool = True
    incluye_bajada_luz: bool = True
    clausula_extra: Optional[str] = None
    sellado_dgr_monto: Optional[float] = None
    sellado_ya_pagado: bool = False


class DatosCartilla(BaseModel):
    institucion: str = Field(default="Policía de la Provincia de Corrientes")
    promocion_texto: str = Field(default="IX° PROMOCIÓN")
    anio_ingreso: int = Field(default=2027)
    descripcion_documento: Optional[str] = Field(default=None, description="Si se deja vacío se arma automáticamente según institución/promoción")
    es_menor_con_autorizacion: bool = Field(default=False)
    generar_autorizacion_docx: bool = Field(default=False)
    institucion_destino_autorizacion: Optional[str] = Field(default=None)


class DatosAutorizacionOtro(BaseModel):
    titulo_documento: str = Field(..., description="Ej: Autorización para conducir / Boleto de Compraventa / Nota")
    descripcion_objeto: str = Field(..., description="Texto que irá en 'Habiendo puesto en mi presencia la/s firma/s en ...'")
    cargas_fiscales: str = Field(default="No corresponde debido a la gratuidad del acto.")
    contiene_blancos: bool = False
    observaciones_extra: Optional[str] = None


# --- ACTA COMPLETA ---

class ActaCreate(BaseModel):
    tipo: TipoActa
    numero_acta: int = Field(..., ge=1)
    libro: str = Field(default="VIII")
    fecha: date
    folio_actuacion: str = Field(default="“B”004188", description="N° de foja de actuación notarial")
    ejemplares: int = Field(default=2, ge=1, le=10)
    comparecientes: List[ComparecienteActa] = Field(..., min_length=1)
    datos_f08: Optional[DatosFormulario08] = None
    datos_contrato: Optional[DatosContrato] = None
    datos_arrendamiento: Optional[DatosArrendamiento] = None
    datos_cartilla: Optional[DatosCartilla] = None
    datos_otro: Optional[DatosAutorizacionOtro] = None
    observaciones_adicionales: Optional[str] = None


class ActaUpdate(ActaCreate):
    tipos_a_regenerar: Optional[List[str]] = Field(
        default=None,
        description=(
            "Lista opcional de tipo_archivo a regenerar (ej: ['certificacion'], ['contrato']). "
            "Si es None, se regeneran todos los documentos del acta."
        ),
    )


class ArchivoGenerado(BaseModel):
    etiqueta: str
    nombre_archivo: str
    ruta_relativa: str
    tipo_archivo: str  # certificacion, libro_completo, libro_cabecera, certificacion_cuerpo, contrato, constancia, autorizacion


class Acta(ActaCreate):
    id: str
    resumen_otorgantes: str
    resumen_documento: str
    archivos_generados: List[ArchivoGenerado] = Field(default_factory=list)
    advertencias: List[str] = Field(default_factory=list)
    creado_en: datetime
    actualizado_en: datetime


# --- FOTOCOPIAS ---

class FotocopiaRequest(BaseModel):
    cantidad_fojas: int = Field(..., ge=1, le=500)
    fecha: date
    descripcion: str = Field(..., min_length=3, description="Ej: del Título de Profesora..., perteneciente a...")
    titular_referencia: Optional[str] = Field(default=None, description="Nombre corto para el archivo generado")


class FotocopiaRegistro(FotocopiaRequest):
    id: str
    archivo_generado: ArchivoGenerado
    creado_en: datetime


# --- CONFIGURACIÓN GLOBAL ---

class ConfiguracionSistema(BaseModel):
    escribana_nombre: str = "SILVANA LORENA LOPEZ"
    escribana_caracter: str = "Adscripta al Registro N° 478"
    escribana_caracter_libro_l1: str = "SILVANA LORENA LOPEZ, Adscripta al Registro"
    escribana_caracter_libro_l2: str = "Notarial Número 478"
    escribana_caracter_fotocopia: str = "ADSCRITA REG."
    registro_numero: str = "478"
    departamento_fotocopia: str = "LAVALLE"
    sede_calle_linea1: str = "Calle San"
    sede_calle_linea2: str = "Martín N° 861, Santa Lucía.-"
    sede_libro: str = "San Martín 861 de esta ciudad.-"
    sede_completa: str = "Avenida San Martín 861 - CP: 3440 - Santa Lucía"
    ciudad_defecto: str = "Santa Lucía"
    departamento_defecto: str = "Lavalle"
    provincia_defecto: str = "Corrientes"
    telefono: str = "3777-643300"
    email: str = "escsilvanalopez1976@hotmail.com"
    libro_actual: str = "VIII"
    proximo_numero_acta: int = 120
    prefijo_folio_actuacion: str = "“B”00418"
    ultimo_folio_actuacion_num: int = 876
    promocion_policia_actual: str = "IX° PROMOCIÓN"
    anio_policia_actual: int = 2027
    modo_impresion_libro: ModoImpresionLibro = ModoImpresionLibro.UNA_PASADA
    carpeta_datos_drive: str = Field(
        default="",
        description="Ruta local de la carpeta sincronizada con Google Drive donde se guardan datos y documentos",
    )
