export type Sexo = 'M' | 'F'
export type EstadoCivil = 'soltero' | 'casado' | 'divorciado' | 'viudo'
export type TipoActa =
  | 'formulario_08'
  | 'comodato'
  | 'locacion_vivienda'
  | 'locacion_comercial'
  | 'arrendamiento_rural'
  | 'cartilla_ingreso'
  | 'autorizacion'
  | 'boleto_otro'

export type VarianteF08 =
  | 'vendedor'
  | 'comprador'
  | 'vendedor_y_comprador'
  | 'vendedor_y_conyuge'

export type ModeloComodato = 'estandar' | 'la_unica'
export type ModoImpresionLibro = 'una_pasada' | 'dos_pasadas' | 'ambos'

export interface PersonaBase {
  apellido: string
  nombre: string
  dni: string
  cuil?: string | null
  fecha_nacimiento?: string | null
  sexo: Sexo
  estado_civil: EstadoCivil
  nupcias?: string | null
  conyuge_nombre?: string | null
  padres?: string | null
  nacionalidad: string
  domicilio: string
  localidad: string
  departamento: string
  provincia: string
  telefono?: string | null
  email?: string | null
  es_frecuente: boolean
  notas?: string | null
}

export interface Persona extends PersonaBase {
  id: string
  creado_en: string
  actualizado_en: string
}

export interface InmuebleBase {
  alias: string
  propietario_id?: string | null
  direccion: string
  localidad: string
  departamento: string
  provincia: string
  tipo_inmueble: string
  adrema?: string | null
  manzana_lote?: string | null
  descripcion_ambientes?: string | null
  inventario_muebles?: string | null
  capacidad_maxima?: number | null
  mensura_parcela?: string | null
  hectareas?: number | null
  superficie_texto?: string | null
  linderos?: string | null
  es_frecuente?: boolean
}

export interface Inmueble extends InmuebleBase {
  id: string
  creado_en: string
  actualizado_en: string
}

export interface ComparecienteActa {
  persona_id?: string | null
  persona: PersonaBase
  rol: string
  articulo_306: string
  es_menor: boolean
  acta_nacimiento_texto?: string | null
  recibo_sueldo_garante?: string | null
}

export interface DatosFormulario08 {
  variante: VarianteF08
  es_moto: boolean
  numero_f08: string
  dominio: string
  marca: string
  tipo_vehiculo?: string | null
  modelo_vehiculo?: string | null
  rubros_en_blanco: string[]
  incluir_f04: boolean
  numero_f04?: string | null
  rubros_blanco_f04: string[]
  generar_constancia_tramite: boolean
  registro_seccional: string
}

export interface DatosContrato {
  generar_contrato_docx: boolean
  no_es_de_autoria: boolean
  modelo_comodato: ModeloComodato
  inmueble_id?: string | null
  direccion_inmueble: string
  localidad_inmueble: string
  adrema?: string | null
  manzana_lote?: string | null
  descripcion_ambientes?: string | null
  inventario_muebles?: string | null
  destino: string
  plazo_meses: number
  fecha_inicio: string
  fecha_fin?: string | null
  preaviso_dias_comodato: number
  multa_diaria_comodato: number
  capacidad_maxima_personas?: number | null
  pintado_a_nuevo: boolean
  canon_mensual?: number | null
  ajuste_cada_meses: number
  indice_ajuste: string
  porcentaje_aumento_fijo?: number | null
  forma_pago: string
  sellado_dgr_monto?: number | null
  sellado_ya_pagado: boolean
  servicios_a_cargo: string
  en_venta_clausula: boolean
  clausula_extra?: string | null
}

export interface DatosArrendamiento {
  generar_contrato_docx: boolean
  no_es_de_autoria: boolean
  inmueble_id?: string | null
  tipo_explotacion: 'horticola' | 'ganadera' | 'mixta'
  ubicacion_campo: string
  mensura_parcela?: string | null
  hectareas: number
  superficie_texto?: string | null
  linderos?: string | null
  adrema?: string | null
  destino_detalle?: string | null
  plazo_anios: number
  fecha_inicio: string
  fecha_fin?: string | null
  modalidad_precio: 'pesos_anual' | 'pesos_mensual' | 'kg_novillo' | 'litros_gasoil'
  monto_pesos?: number | null
  mes_pago_anual?: string | null
  ajuste_indice: string
  porcentaje_aumento_fijo?: number | null
  ajuste_cada_meses: number
  cantidad_unidad?: number | null
  precio_referencia_unidad?: number | null
  producto_referencia?: string | null
  abona_primer_periodo_en_acto: boolean
  permite_perforaciones_tendaleros: boolean
  incluye_bajada_luz: boolean
  clausula_extra?: string | null
  sellado_dgr_monto?: number | null
  sellado_ya_pagado: boolean
}

export interface DatosCartilla {
  institucion: string
  promocion_texto: string
  anio_ingreso: number
  descripcion_documento?: string | null
  es_menor_con_autorizacion: boolean
  generar_autorizacion_docx: boolean
  institucion_destino_autorizacion?: string | null
}

export interface DatosAutorizacionOtro {
  titulo_documento: string
  descripcion_objeto: string
  cargas_fiscales: string
  contiene_blancos: boolean
  observaciones_extra?: string | null
}

export interface ArchivoGenerado {
  etiqueta: string
  nombre_archivo: string
  ruta_relativa: string
  tipo_archivo: string
}

export interface ActaCreate {
  tipo: TipoActa
  numero_acta: number
  libro: string
  fecha: string
  folio_actuacion: string
  ejemplares: number
  comparecientes: ComparecienteActa[]
  datos_f08?: DatosFormulario08 | null
  datos_contrato?: DatosContrato | null
  datos_arrendamiento?: DatosArrendamiento | null
  datos_cartilla?: DatosCartilla | null
  datos_otro?: DatosAutorizacionOtro | null
  observaciones_adicionales?: string | null
}

export interface ActaUpdate extends ActaCreate {
  tipos_a_regenerar?: string[] | null
}

export interface Acta extends ActaCreate {
  id: string
  resumen_otorgantes: string
  resumen_documento: string
  archivos_generados: ArchivoGenerado[]
  advertencias: string[]
  creado_en: string
  actualizado_en: string
}

export interface FotocopiaRequest {
  cantidad_fojas: number
  fecha: string
  descripcion: string
  titular_referencia?: string | null
}

export interface FotocopiaRegistro extends FotocopiaRequest {
  id: string
  archivo_generado: ArchivoGenerado
  creado_en: string
}

export interface ConfiguracionSistema {
  escribana_nombre: string
  escribana_caracter: string
  escribana_caracter_libro_l1: string
  escribana_caracter_libro_l2: string
  escribana_caracter_fotocopia: string
  registro_numero: string
  departamento_fotocopia: string
  sede_calle_linea1: string
  sede_calle_linea2: string
  sede_libro: string
  sede_completa: string
  ciudad_defecto: string
  departamento_defecto: string
  provincia_defecto: string
  telefono: string
  email: string
  libro_actual: string
  proximo_numero_acta: number
  prefijo_folio_actuacion: string
  ultimo_folio_actuacion_num: number
  promocion_policia_actual: string
  anio_policia_actual: number
  modo_impresion_libro: ModoImpresionLibro
  carpeta_datos_drive: string
}

export interface EstadoSincronizacion {
  carpeta_activa: string
  carpeta_existe: boolean
  ultima_actualizacion: string | null
  conflictos_drive: string[]
  cantidad_personas: number
  cantidad_inmuebles: number
  cantidad_actas: number
}

export interface CorrelativoSugerido {
  libro: string
  proximo_numero_acta: number
  folio_actuacion_sugerido: string
  total_actas_en_libro: number
}
