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

export type TipoEscritura =
  | 'invico_cv_simple'
  | 'invico_cv_hipoteca'
  | 'invico_cancelacion_hipoteca'
  | 'donacion_simple'
  | 'cesion_derechos'
  | 'poder_general'
  | 'poder_especial'

export type EstadoExpediente =
  | 'pendiente_docs'
  | 'certificados_pedidos'
  | 'lista_para_firma'
  | 'firmada_en_rpi'
  | 'inscripta_terminada'
  | 'devuelta_invico'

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
  generar_libro?: boolean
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
  // Configuración Global Protocolar / IN.VI.CO. / Catastro (Fase 2)
  escribana_dni: string
  escribana_cuit: string
  escribana_cbu: string
  anio_protocolo_actual: number
  proximo_numero_escritura: number
  invico_interventor_nombre: string
  invico_interventor_tratamiento: string
  invico_interventor_dni: string
  invico_interventor_fecha_nac: string
  invico_interventor_estado_civil: string
  invico_decreto_numero: string
  invico_decreto_fecha: string
  invico_cuit: string
  invico_domicilio: string
  invico_escritura_personeria_num: string
  catastro_director: string
  catastro_zona_defecto: string
  catastro_gestora_texto: string
  rpi_destinatario: string
}

export interface EstadoSincronizacion {
  carpeta_activa: string
  carpeta_existe: boolean
  ultima_actualizacion: string | null
  conflictos_drive: string[]
  cantidad_personas: number
  cantidad_inmuebles: number
  cantidad_actas: number
  cantidad_escrituras?: number
}

export interface CorrelativoSugerido {
  libro: string
  proximo_numero_acta: number
  folio_actuacion_sugerido: string
  total_actas_en_libro: number
}

// --- FASE 2: PROTOCOLO Y EXPEDIENTES IN.VI.CO. ---

export interface DatosInmuebleProtocolar {
  inmueble_id?: string | null
  localidad: string
  departamento: string
  provincia: string
  barrio?: string | null
  manzana?: string | null
  casa_numero?: string | null
  lote_parcela?: string | null
  plano_mensura?: string | null
  agrimensor?: string | null
  fecha_inscripcion_catastro?: string | null
  frente_m?: number | null
  fondo_m?: number | null
  contrafrente_m?: number | null
  contrafondo_m?: number | null
  calle_frente?: string | null
  medidas_texto?: string | null
  superficie_m2?: number | null
  superficie_texto?: string | null
  lindero_norte?: string | null
  lindero_sur?: string | null
  lindero_este?: string | null
  lindero_oeste?: string | null
  linderos_texto?: string | null
  matricula_rpi?: string | null
  departamento_rpi?: string | null
  anio_inscripcion_rpi?: string | null
  en_mayor_extension: boolean
  adrema?: string | null
  nomenclatura_catastral?: string | null
  valuacion_fiscal?: number | null
  antecedente_dominio?: string | null
  descripcion_ubicacion_custom?: string | null
}

export interface DatosInvico {
  numero_expediente: string
  cantidad_fojas_expediente?: number | null
  numero_resolucion?: string | null
  fecha_resolucion?: string | null
  numero_minuta?: string | null
  fecha_minuta?: string | null
  precio_total?: number | null
  mes_valores_precio?: string | null
  plazo_anios: number
  cantidad_cuotas: number
  valor_cuota_actual?: number | null
  interes_anual: number
  interes_punitorio: number
  escritura_antecedente_numero?: number | null
  escritura_antecedente_fecha?: string | null
  escritura_antecedente_escribano?: string | null
  fecha_inscripcion_hipoteca?: string | null
  motivo_devolucion?: string | null
}

export interface DatosCertificadosProtocolo {
  fecha_pedido_catastro?: string | null
  zona_catastro: string
  fecha_pedido_rpi?: string | null
  numero_certificado_rpi?: string | null
  numero_certificado_rpi_2?: string | null
  fecha_certificado_rpi?: string | null
  escritura_agregado_certificados?: number | null
  dias_vigencia_rpi: number
}

export interface DatosConcuerda {
  folios_protocolo: string
  numero_testimonio: string
  fojas_testimonio: string
  cantidad_fojas_testimonio: number
  fojas_testimonio_hipoteca?: string | null
  cantidad_fojas_testimonio_hipoteca?: number | null
  fecha_expedicion?: string | null
  destinatario_custom?: string | null
}

export interface DatosPoder {
  apoderado_tratamiento: string
  apoderado_nombre: string
  apoderado_dni?: string | null
  apoderado_cuit?: string | null
  apoderado_domicilio?: string | null
  apoderado_matricula?: string | null
  caratula_expediente?: string | null
  numero_expediente_judicial?: string | null
  juzgado?: string | null
  facultades_extra?: string | null
}

export interface DatosDonacionCesion {
  es_gratuita: boolean
  monto_precio?: number | null
  con_asentimiento_conyugal: boolean
  conyuge_asentimiento?: PersonaBase | null
  con_reserva_usufructo: boolean
  es_cesion_hereditaria: boolean
  anios_posesion: number
  clausula_extra?: string | null
}

export interface ExpedienteEscrituraCreate {
  tipo: TipoEscritura
  estado: EstadoExpediente
  anio_protocolo: number
  numero_escritura?: number | null
  fecha_escritura?: string | null
  otorgantes: ComparecienteActa[]
  beneficiarios: ComparecienteActa[]
  datos_inmueble?: DatosInmuebleProtocolar | null
  datos_invico?: DatosInvico | null
  datos_certificados?: DatosCertificadosProtocolo | null
  datos_concuerda?: DatosConcuerda | null
  datos_poder?: DatosPoder | null
  datos_donacion_cesion?: DatosDonacionCesion | null
  notas_internas?: string | null
  tipos_a_generar?: string[] | null
}

export interface ExpedienteEscrituraUpdate extends ExpedienteEscrituraCreate {
  tipos_a_regenerar?: string[] | null
}

export interface ExpedienteEscritura extends ExpedienteEscrituraCreate {
  id: string
  resumen_otorgante: string
  resumen_a_favor_de: string
  resumen_objeto: string
  folios_resumen: string
  archivos_generados: ArchivoGenerado[]
  advertencias: string[]
  creado_en: string
  actualizado_en: string
}

export interface CorrelativoProtocoloSugerido {
  anio_protocolo: number
  proximo_numero_escritura: number
  total_escrituras_anio: number
}
