import React, { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  ExternalLink,
  FilePlus2,
  FolderOpen,
  Plus,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { api } from '../api/client'
import { PersonaFormCard, personaVacia } from '../components/PersonaFormCard'
import type {
  Acta,
  ActaCreate,
  ComparecienteActa,
  ConfiguracionSistema,
  CorrelativoSugerido,
  Inmueble,
  ModeloComodato,
  Persona,
  TipoActa,
  VarianteF08,
} from '../types'

interface NuevaActaProps {
  tipoInicial: TipoActa
  actaEditando?: Acta | null
  actaBaseOtraHoja?: Acta | null
  tipoArchivoInicial?: string | null
  config: ConfiguracionSistema | null
  correlativo: CorrelativoSugerido | null
  actasExistentes?: Acta[]
  personas: Persona[]
  inmuebles: Inmueble[]
  onActaCreada: (acta: Acta) => void
  onAgregarOtraCertificacion?: (acta: Acta) => void
  onLimpiarActaBase?: () => void
  onCancelarEdicion?: () => void
}

function siguienteFolioDesde(folio: string): string {
  const m = (folio || '').trim().match(/^(.*?)(\d+)$/)
  if (!m) return folio
  const pref = m[1]
  const numStr = m[2]
  const sig = String(Number(numStr) + 1).padStart(numStr.length, '0')
  return `${pref}${sig}`
}

const TODOS_RUBROS_08 = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O']
const RUBROS_DEFECTO_VENDEDOR = ['A', 'B', 'C', 'D', 'E', 'H', 'J', 'K', 'L', 'N', 'O']
const RUBROS_DEFECTO_COMPRADOR = ['B', 'C', 'E', 'H', 'J', 'L', 'N', 'O']
const TODOS_RUBROS_04 = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M']
const RUBROS_DEFECTO_04 = ['B', 'C', 'F', 'G', 'H', 'J', 'L', 'M']

function hoyISO(): string {
  const d = new Date()
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

const MESES_NOMBRE = [
  'Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio',
  'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre',
]

function formatearPesosAR(n: number): string {
  const esEntero = Math.abs(n - Math.round(n)) < 0.005
  return '$' + n.toLocaleString('es-AR', {
    minimumFractionDigits: esEntero ? 0 : 2,
    maximumFractionDigits: 2,
  })
}

function calcularResumenAlquiler(
  canonInicial: number,
  plazoMeses: number,
  fechaInicioISO: string,
  ajusteCadaMeses: number,
  indiceAjuste: string,
  porcentajeFijo: number,
) {
  const canon = Number(canonInicial) || 0
  const meses = Math.max(1, Number(plazoMeses) || 1)
  const cada = Math.max(1, Number(ajusteCadaMeses) || 3)
  const [yIni, mIni] = (fechaInicioISO || hoyISO()).split('-').map(Number)
  const anioBase = yIni || new Date().getFullYear()
  const mesBase = (mIni || 1) - 1

  if (indiceAjuste === 'PORCENTAJE_FIJO' && porcentajeFijo > 0) {
    const tramos: { etiqueta: string; monto: number; cant: number }[] = []
    let total = 0
    let montoActual = canon
    let cursor = 0
    let anioPrevio: number | null = null
    const factor = 1 + porcentajeFijo / 100

    while (cursor < meses) {
      const cant = Math.min(cada, meses - cursor)
      const nombres: string[] = []
      const anios: number[] = []
      for (let off = 0; off < cant; off++) {
        const idxAbs = mesBase + cursor + off
        anios.push(anioBase + Math.floor(idxAbs / 12))
        nombres.push(MESES_NOMBRE[idxAbs % 12])
      }
      const montoRed = Math.round(montoActual * 100) / 100
      total = Math.round((total + montoRed * cant) * 100) / 100
      const prefAnio = anioPrevio !== null && anios[0] !== anioPrevio ? `año ${anios[0]} ` : ''
      anioPrevio = anios[anios.length - 1]
      tramos.push({
        etiqueta: `${prefAnio}${nombres.join('-')}: ${formatearPesosAR(montoRed)}`,
        monto: montoRed,
        cant,
      })
      montoActual = montoActual * factor
      cursor += cant
    }
    return {
      tramos,
      totalContrato: total,
      retencionDgr: Math.round(total * 0.01 * 100) / 100,
    }
  }

  const total = Math.round(canon * meses * 100) / 100
  return {
    tramos: [] as { etiqueta: string; monto: number; cant: number }[],
    totalContrato: total,
    retencionDgr: Math.round(total * 0.01 * 100) / 100,
  }
}

function calcularResumenArrendamiento(
  hectareas: number,
  plazoAnios: number,
  modalidadPrecio: 'pesos_anual' | 'pesos_mensual' | 'kg_novillo' | 'litros_gasoil',
  montoPesos: number,
  ajusteIndice: string,
  porcentajeFijo: number,
  cantidadUnidad: number,
  precioRefUnidad: number,
) {
  const anios = Math.max(1, Number(plazoAnios) || 1)
  const meses = anios * 12
  const has = Number(hectareas) || 0

  if (modalidadPrecio === 'pesos_anual') {
    const canonAnual = Number(montoPesos) || 0
    if (ajusteIndice === 'PORCENTAJE_FIJO' && porcentajeFijo > 0) {
      let total = 0
      let actual = canonAnual
      const factor = 1 + porcentajeFijo / 100
      const tramos: string[] = []
      for (let i = 1; i <= anios; i++) {
        const mRed = Math.round(actual * 100) / 100
        total = Math.round((total + mRed) * 100) / 100
        tramos.push(`Año ${i}: ${formatearPesosAR(mRed)}`)
        actual *= factor
      }
      return {
        totalContrato: total,
        retencionDgr: Math.round(total * 0.01 * 100) / 100,
        tramos,
      }
    }
    const total = Math.round(canonAnual * anios * 100) / 100
    return {
      totalContrato: total,
      retencionDgr: Math.round(total * 0.01 * 100) / 100,
      tramos: [] as string[],
    }
  }

  if (modalidadPrecio === 'pesos_mensual') {
    const total = Math.round((Number(montoPesos) || 0) * meses * 100) / 100
    return { totalContrato: total, retencionDgr: Math.round(total * 0.01 * 100) / 100, tramos: [] as string[] }
  }

  if (modalidadPrecio === 'kg_novillo') {
    const total = Math.round(has * (Number(cantidadUnidad) || 0) * (Number(precioRefUnidad) || 0) * meses * 100) / 100
    return { totalContrato: total, retencionDgr: Math.round(total * 0.01 * 100) / 100, tramos: [] as string[] }
  }

  if (modalidadPrecio === 'litros_gasoil') {
    const total = Math.round(has * (Number(cantidadUnidad) || 0) * (Number(precioRefUnidad) || 0) * anios * 100) / 100
    return { totalContrato: total, retencionDgr: Math.round(total * 0.01 * 100) / 100, tramos: [] as string[] }
  }

  return { totalContrato: 0, retencionDgr: 0, tramos: [] as string[] }
}

function calcularVencimientoPreview(inicioISO: string, meses: number): string {
  if (!inicioISO || !meses) return ''
  const [y, m, d] = inicioISO.split('-').map(Number)
  if (!y || !m || !d) return ''
  const totalMeses = m - 1 + meses
  const anioFin = y + Math.floor(totalMeses / 12)
  const mesFin = (totalMeses % 12) + 1
  const ultimoDia = new Date(anioFin, mesFin, 0).getDate()
  const diaAniv = Math.min(d, ultimoDia)
  const dt = new Date(anioFin, mesFin - 1, diaAniv)
  dt.setDate(dt.getDate() - 1)
  return `${String(dt.getDate()).padStart(2, '0')}/${String(dt.getMonth() + 1).padStart(2, '0')}/${dt.getFullYear()}`
}

function crearComparecientesIniciales(tipo: TipoActa, varianteF08: VarianteF08 = 'vendedor', esMenor = false): ComparecienteActa[] {
  const vacio = (rol: string, menor = false): ComparecienteActa => ({
    persona: personaVacia(),
    rol,
    articulo_306: 'b',
    es_menor: menor,
    acta_nacimiento_texto: '',
    recibo_sueldo_garante: '',
  })

  if (tipo === 'formulario_08') {
    if (varianteF08 === 'vendedor') return [vacio('VENDEDOR')]
    if (varianteF08 === 'comprador') return [vacio('COMPRADOR')]
    if (varianteF08 === 'vendedor_y_comprador') return [vacio('VENDEDOR'), vacio('COMPRADOR')]
    return [vacio('VENDEDOR'), vacio('CÓNYUGE')]
  }
  if (tipo === 'comodato') return [vacio('COMODANTE'), vacio('COMODATARIO')]
  if (tipo === 'locacion_vivienda' || tipo === 'locacion_comercial') {
    return [vacio('LOCADOR'), vacio('LOCATARIO')]
  }
  if (tipo === 'arrendamiento_rural') {
    return [vacio('ARRENDADOR'), vacio('ARRENDATARIO')]
  }
  if (tipo === 'cartilla_ingreso') {
    if (esMenor) return [vacio('AUTORIZANTE'), vacio('SOLICITANTE', true)]
    return [vacio('SOLICITANTE')]
  }
  return [vacio('FIRMANTE')]
}

export const NuevaActa: React.FC<NuevaActaProps> = ({
  tipoInicial,
  actaEditando = null,
  actaBaseOtraHoja = null,
  tipoArchivoInicial = null,
  config,
  correlativo,
  actasExistentes = [],
  personas,
  inmuebles,
  onActaCreada,
  onAgregarOtraCertificacion,
  onLimpiarActaBase,
  onCancelarEdicion,
}) => {
  const [tipo, setTipo] = useState<TipoActa>(tipoInicial)
  const [numeroActa, setNumeroActa] = useState<number>(correlativo?.proximo_numero_acta || 120)
  const [libro, setLibro] = useState<string>(correlativo?.libro || config?.libro_actual || 'VIII')
  const [fecha, setFecha] = useState<string>(hoyISO())
  const [folioActuacion, setFolioActuacion] = useState<string>(
    correlativo?.folio_actuacion_sugerido || '“B”00418877',
  )
  const [ejemplares, setEjemplares] = useState<number>(2)
  const [generarLibro, setGenerarLibro] = useState<boolean>(true)
  const [comparecientes, setComparecientes] = useState<ComparecienteActa[]>(() =>
    crearComparecientesIniciales(tipoInicial),
  )
  const [observacionesAdicionales, setObservacionesAdicionales] = useState('')

  // Estado F08
  const [varianteF08, setVarianteF08] = useState<VarianteF08>('vendedor')
  const [esMoto, setEsMoto] = useState(false)
  const [numeroF08, setNumeroF08] = useState('')
  const [dominio, setDominio] = useState('')
  const [marca, setMarca] = useState('')
  const [tipoVehiculo, setTipoVehiculo] = useState('')
  const [modeloVehiculo, setModeloVehiculo] = useState('')
  const [rubros08, setRubros08] = useState<string[]>(RUBROS_DEFECTO_VENDEDOR)
  const [incluirF04, setIncluirF04] = useState(false)
  const [numeroF04, setNumeroF04] = useState('')
  const [rubros04, setRubros04] = useState<string[]>(RUBROS_DEFECTO_04)
  const [generarConstancia, setGenerarConstancia] = useState(false)

  // Estado Contrato (Comodato / Locación)
  const [generarContratoDocx, setGenerarContratoDocx] = useState(true)
  const [noEsDeAutoria, setNoEsDeAutoria] = useState(false)
  const [modeloComodato, setModeloComodato] = useState<ModeloComodato>('estandar')
  const [inmuebleId, setInmuebleId] = useState<string>('')
  const [direccionInmueble, setDireccionInmueble] = useState('')
  const [localidadInmueble, setLocalidadInmueble] = useState('Santa Lucía')
  const [adrema, setAdrema] = useState('')
  const [manzanaLote, setManzanaLote] = useState('')
  const [descripcionAmbientes, setDescripcionAmbientes] = useState('')
  const [inventarioMuebles, setInventarioMuebles] = useState('')
  const [destino, setDestino] = useState('VIVIENDA FAMILIAR')
  const [plazoMeses, setPlazoMeses] = useState(12)
  const [fechaInicio, setFechaInicio] = useState(hoyISO())
  const [multaDiaria, setMultaDiaria] = useState(20000)
  const [preavisoDias, setPreavisoDias] = useState(30)
  const [pintadoANuevo, setPintadoANuevo] = useState(false)
  const [canonMensual, setCanonMensual] = useState<number>(300000)
  const [ajusteCadaMeses, setAjusteCadaMeses] = useState<number>(3)
  const [indiceAjuste, setIndiceAjuste] = useState('ICL')
  const [porcentajeAumentoFijo, setPorcentajeAumentoFijo] = useState<number>(15)
  const [selladoDgr, setSelladoDgr] = useState<number>(36000)
  const [selladoEditadoManual, setSelladoEditadoManual] = useState(false)
  const [selladoYaPagado, setSelladoYaPagado] = useState(false)
  const [enVentaClausula, setEnVentaClausula] = useState(false)
  const [clausulaExtraContrato, setClausulaExtraContrato] = useState('')

  // Estado Arrendamiento Rural (Ley 13.246)
  const [arrTipoExplotacion, setArrTipoExplotacion] = useState<'horticola' | 'ganadera' | 'mixta'>('horticola')
  const [arrUbicacionCampo, setArrUbicacionCampo] = useState(
    'Paraje San José, Primera Sección del Departamento de Lavalle, Provincia de Corrientes',
  )
  const [arrMensuraParcela, setArrMensuraParcela] = useState('')
  const [arrHectareas, setArrHectareas] = useState<number>(2)
  const [arrSuperficieTexto, setArrSuperficieTexto] = useState('')
  const [arrLinderos, setArrLinderos] = useState('')
  const [arrAdrema, setArrAdrema] = useState('')
  const [arrDestinoDetalle, setArrDestinoDetalle] = useState('')
  const [arrPlazoAnios, setArrPlazoAnios] = useState<number>(3)
  const [arrFechaInicio, setArrFechaInicio] = useState<string>(hoyISO())
  const [arrModalidadPrecio, setArrModalidadPrecio] = useState<
    'pesos_anual' | 'pesos_mensual' | 'kg_novillo' | 'litros_gasoil'
  >('pesos_anual')
  const [arrMontoPesos, setArrMontoPesos] = useState<number>(1000000)
  const [arrMesPagoAnual, setArrMesPagoAnual] = useState('')
  const [arrAjusteIndice, setArrAjusteIndice] = useState('IPC')
  const [arrPorcentajeFijo, setArrPorcentajeFijo] = useState<number>(15)
  const [arrAjusteCadaMeses, setArrAjusteCadaMeses] = useState<number>(12)
  const [arrCantidadUnidad, setArrCantidadUnidad] = useState<number>(1)
  const [arrPrecioRefUnidad, setArrPrecioRefUnidad] = useState<number>(2500)
  const [arrProductoRef, setArrProductoRef] = useState('SHELL V-POWER DIESEL')
  const [arrAbonaPrimerPeriodo, setArrAbonaPrimerPeriodo] = useState(true)
  const [arrPermitePerforaciones, setArrPermitePerforaciones] = useState(true)
  const [arrIncluyeBajadaLuz, setArrIncluyeBajadaLuz] = useState(true)
  const [arrClausulaExtra, setArrClausulaExtra] = useState('')
  const [arrSelladoDgr, setArrSelladoDgr] = useState<number>(30000)
  const [arrSelladoManual, setArrSelladoManual] = useState(false)
  const [arrSelladoYaPagado, setArrSelladoYaPagado] = useState(false)

  // Estado Cartilla
  const [institucion, setInstitucion] = useState('cabo de Policía de la Provincia de Corrientes')
  const [promocionTexto, setPromocionTexto] = useState(config?.promocion_policia_actual || 'IX° PROMOCIÓN')
  const [anioIngreso, setAnioIngreso] = useState(config?.anio_policia_actual || 2027)
  const [descripcionCartilla, setDescripcionCartilla] = useState('')
  const [esMenorConAutorizacion, setEsMenorConAutorizacion] = useState(false)
  const [generarAutorizacionDocx, setGenerarAutorizacionDocx] = useState(true)

  // Estado Otro / Autorización
  const [tituloOtro, setTituloOtro] = useState('Autorización para conducir')
  const [descripcionOtro, setDescripcionOtro] = useState('')
  const [cargasOtro, setCargasOtro] = useState('No corresponde debido a la gratuidad del acto.')
  const [blancosOtro, setBlancosOtro] = useState(false)

  // Estado UI
  const [enviando, setEnviando] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [actaGenerada, setActaGenerada] = useState<Acta | null>(null)
  const [tiposARegenerar, setTiposARegenerar] = useState<string[]>([])
  const [ultimosTiposRegenerados, setUltimosTiposRegenerados] = useState<string[] | null>(null)

  useEffect(() => {
    if (actaEditando) {
      setTipo(actaEditando.tipo)
      setNumeroActa(actaEditando.numero_acta)
      setLibro(actaEditando.libro)
      setFecha(actaEditando.fecha)
      setFolioActuacion(actaEditando.folio_actuacion)
      setEjemplares(actaEditando.ejemplares)
      setGenerarLibro(actaEditando.generar_libro !== false)
      setComparecientes(
        actaEditando.comparecientes.map((c) => ({
          ...c,
          persona: { ...personaVacia(), ...c.persona },
        })),
      )
      setObservacionesAdicionales(actaEditando.observaciones_adicionales || '')
      setActaGenerada(null)
      setError(null)
      setUltimosTiposRegenerados(null)
      if (tipoArchivoInicial) {
        setTiposARegenerar([tipoArchivoInicial])
      } else {
        setTiposARegenerar(actaEditando.archivos_generados.map((a) => a.tipo_archivo))
      }

      if (actaEditando.datos_f08) {
        const d = actaEditando.datos_f08
        setVarianteF08(d.variante)
        setEsMoto(d.es_moto)
        setNumeroF08(d.numero_f08)
        setDominio(d.dominio)
        setMarca(d.marca)
        setTipoVehiculo(d.tipo_vehiculo || '')
        setModeloVehiculo(d.modelo_vehiculo || '')
        setRubros08(d.rubros_en_blanco || RUBROS_DEFECTO_VENDEDOR)
        setIncluirF04(d.incluir_f04)
        setNumeroF04(d.numero_f04 || '')
        setRubros04(d.rubros_blanco_f04 || RUBROS_DEFECTO_04)
        setGenerarConstancia(d.generar_constancia_tramite)
      }
      if (actaEditando.datos_contrato) {
        const c = actaEditando.datos_contrato
        setGenerarContratoDocx(c.generar_contrato_docx)
        setNoEsDeAutoria(c.no_es_de_autoria)
        setModeloComodato(c.modelo_comodato)
        setInmuebleId(c.inmueble_id || '')
        setDireccionInmueble(c.direccion_inmueble)
        setLocalidadInmueble(c.localidad_inmueble || 'Santa Lucía')
        setAdrema(c.adrema || '')
        setManzanaLote(c.manzana_lote || '')
        setDescripcionAmbientes(c.descripcion_ambientes || '')
        setInventarioMuebles(c.inventario_muebles || '')
        setDestino(c.destino)
        setPlazoMeses(c.plazo_meses)
        setFechaInicio(c.fecha_inicio)
        setMultaDiaria(c.multa_diaria_comodato)
        setPreavisoDias(c.preaviso_dias_comodato)
        setPintadoANuevo(c.pintado_a_nuevo)
        setCanonMensual(c.canon_mensual || 300000)
        setAjusteCadaMeses(c.ajuste_cada_meses)
        setIndiceAjuste(c.indice_ajuste)
        setPorcentajeAumentoFijo(c.porcentaje_aumento_fijo || 15)
        setSelladoDgr(c.sellado_dgr_monto || 0)
        setSelladoEditadoManual(Boolean(c.sellado_dgr_monto))
        setSelladoYaPagado(c.sellado_ya_pagado)
        setEnVentaClausula(c.en_venta_clausula)
        setClausulaExtraContrato(c.clausula_extra || '')
      }
      if (actaEditando.datos_arrendamiento) {
        const ar = actaEditando.datos_arrendamiento
        setGenerarContratoDocx(ar.generar_contrato_docx)
        setNoEsDeAutoria(ar.no_es_de_autoria)
        setInmuebleId(ar.inmueble_id || '')
        setArrTipoExplotacion(ar.tipo_explotacion)
        setArrUbicacionCampo(ar.ubicacion_campo)
        setArrMensuraParcela(ar.mensura_parcela || '')
        setArrHectareas(ar.hectareas)
        setArrSuperficieTexto(ar.superficie_texto || '')
        setArrLinderos(ar.linderos || '')
        setArrAdrema(ar.adrema || '')
        setArrDestinoDetalle(ar.destino_detalle || '')
        setArrPlazoAnios(ar.plazo_anios)
        setArrFechaInicio(ar.fecha_inicio)
        setArrModalidadPrecio(ar.modalidad_precio)
        setArrMontoPesos(ar.monto_pesos || 1000000)
        setArrMesPagoAnual(ar.mes_pago_anual || '')
        setArrAjusteIndice(ar.ajuste_indice || 'IPC')
        setArrPorcentajeFijo(ar.porcentaje_aumento_fijo || 15)
        setArrAjusteCadaMeses(ar.ajuste_cada_meses || 12)
        setArrCantidadUnidad(ar.cantidad_unidad || 1)
        setArrPrecioRefUnidad(ar.precio_referencia_unidad || 0)
        setArrProductoRef(ar.producto_referencia || 'SHELL V-POWER DIESEL')
        setArrAbonaPrimerPeriodo(ar.abona_primer_periodo_en_acto)
        setArrPermitePerforaciones(ar.permite_perforaciones_tendaleros)
        setArrIncluyeBajadaLuz(ar.incluye_bajada_luz)
        setArrClausulaExtra(ar.clausula_extra || '')
        setArrSelladoDgr(ar.sellado_dgr_monto || 0)
        setArrSelladoManual(Boolean(ar.sellado_dgr_monto))
        setArrSelladoYaPagado(ar.sellado_ya_pagado)
      }
      if (actaEditando.datos_cartilla) {
        const dc = actaEditando.datos_cartilla
        setInstitucion(dc.institucion)
        setPromocionTexto(dc.promocion_texto)
        setAnioIngreso(dc.anio_ingreso)
        setDescripcionCartilla(dc.descripcion_documento || '')
        setEsMenorConAutorizacion(dc.es_menor_con_autorizacion)
        setGenerarAutorizacionDocx(dc.generar_autorizacion_docx)
      }
      if (actaEditando.datos_otro) {
        const o = actaEditando.datos_otro
        setTituloOtro(o.titulo_documento)
        setDescripcionOtro(o.descripcion_objeto)
        setCargasOtro(o.cargas_fiscales)
        setBlancosOtro(o.contiene_blancos)
      }
      return
    }

    if (actaBaseOtraHoja) {
      setTipo(actaBaseOtraHoja.tipo)
      setNumeroActa(actaBaseOtraHoja.numero_acta)
      setLibro(actaBaseOtraHoja.libro)
      setFecha(actaBaseOtraHoja.fecha)
      setEjemplares(actaBaseOtraHoja.ejemplares)
      setGenerarLibro(false)

      // Sugerir la próxima Foja a partir de la más alta ya usada en este mismo N° de Acta
      const mismoActa = actasExistentes.filter(
        (a) =>
          a.numero_acta === actaBaseOtraHoja.numero_acta &&
          a.libro.trim().toUpperCase() === actaBaseOtraHoja.libro.trim().toUpperCase(),
      )
      let folioRef = actaBaseOtraHoja.folio_actuacion
      let maxNum = -1
      for (const a of [actaBaseOtraHoja, ...mismoActa]) {
        const m = (a.folio_actuacion || '').trim().match(/(\d+)$/)
        if (m) {
          const val = Number(m[1])
          if (val > maxNum) {
            maxNum = val
            folioRef = a.folio_actuacion
          }
        }
      }
      setFolioActuacion(siguienteFolioDesde(folioRef))

      setComparecientes(
        actaBaseOtraHoja.comparecientes.map((c) => ({
          ...c,
          persona: { ...personaVacia(), ...c.persona },
        })),
      )
      setObservacionesAdicionales(actaBaseOtraHoja.observaciones_adicionales || '')
      setActaGenerada(null)
      setError(null)
      setTiposARegenerar([])
      setUltimosTiposRegenerados(null)

      if (actaBaseOtraHoja.datos_otro) {
        setTituloOtro(actaBaseOtraHoja.datos_otro.titulo_documento)
        setDescripcionOtro(actaBaseOtraHoja.datos_otro.descripcion_objeto)
        setCargasOtro(actaBaseOtraHoja.datos_otro.cargas_fiscales)
        setBlancosOtro(actaBaseOtraHoja.datos_otro.contiene_blancos)
      }
      if (actaBaseOtraHoja.datos_contrato) {
        setGenerarContratoDocx(false)
        setNoEsDeAutoria(actaBaseOtraHoja.datos_contrato.no_es_de_autoria)
        setDireccionInmueble(actaBaseOtraHoja.datos_contrato.direccion_inmueble)
        setLocalidadInmueble(actaBaseOtraHoja.datos_contrato.localidad_inmueble || 'Santa Lucía')
        setAdrema(actaBaseOtraHoja.datos_contrato.adrema || '')
        setDestino(actaBaseOtraHoja.datos_contrato.destino)
        setPlazoMeses(actaBaseOtraHoja.datos_contrato.plazo_meses)
        setFechaInicio(actaBaseOtraHoja.datos_contrato.fecha_inicio)
      }
      if (actaBaseOtraHoja.datos_arrendamiento) {
        setGenerarContratoDocx(false)
        setNoEsDeAutoria(actaBaseOtraHoja.datos_arrendamiento.no_es_de_autoria)
        setArrUbicacionCampo(actaBaseOtraHoja.datos_arrendamiento.ubicacion_campo)
        setArrHectareas(actaBaseOtraHoja.datos_arrendamiento.hectareas)
        setArrPlazoAnios(actaBaseOtraHoja.datos_arrendamiento.plazo_anios)
        setArrFechaInicio(actaBaseOtraHoja.datos_arrendamiento.fecha_inicio)
      }
      return
    }

    setTipo(tipoInicial)
    setGenerarLibro(true)
    setInmuebleId('')
    setComparecientes(crearComparecientesIniciales(tipoInicial))
    setActaGenerada(null)
    setTiposARegenerar([])
    setUltimosTiposRegenerados(null)
    setClausulaExtraContrato('')
    setArrClausulaExtra('')
    if (tipoInicial === 'locacion_comercial') {
      setDestino('LOCAL COMERCIAL')
    } else if (tipoInicial === 'locacion_vivienda' || tipoInicial === 'comodato') {
      setDestino('VIVIENDA FAMILIAR')
    }
  }, [tipoInicial, actaEditando, tipoArchivoInicial, actaBaseOtraHoja])

  useEffect(() => {
    if (correlativo && !actaEditando && !actaBaseOtraHoja) {
      setNumeroActa(correlativo.proximo_numero_acta)
      setLibro(correlativo.libro)
      setFolioActuacion(correlativo.folio_actuacion_sugerido)
    }
  }, [correlativo, actaEditando, actaBaseOtraHoja])

  const cambiarTipo = (nuevoTipo: TipoActa) => {
    setTipo(nuevoTipo)
    setInmuebleId('')
    setComparecientes(crearComparecientesIniciales(nuevoTipo, varianteF08, esMenorConAutorizacion))
    setActaGenerada(null)
    if (nuevoTipo === 'locacion_comercial') setDestino('LOCAL COMERCIAL')
    else if (nuevoTipo === 'locacion_vivienda' || nuevoTipo === 'comodato') setDestino('VIVIENDA FAMILIAR')
  }

  const cambiarVarianteF08 = (v: VarianteF08) => {
    setVarianteF08(v)
    setComparecientes(crearComparecientesIniciales('formulario_08', v))
    setRubros08(
      v === 'comprador' || v === 'vendedor_y_comprador'
        ? RUBROS_DEFECTO_COMPRADOR
        : RUBROS_DEFECTO_VENDEDOR,
    )
  }

  const toggleMenorCartilla = (esMenor: boolean) => {
    setEsMenorConAutorizacion(esMenor)
    setComparecientes(crearComparecientesIniciales('cartilla_ingreso', varianteF08, esMenor))
  }

  const seleccionarInmuebleGuardado = (id: string) => {
    setInmuebleId(id)
    const inm = inmuebles.find((x) => x.id === id)
    if (!inm) return

    if (tipo === 'arrendamiento_rural') {
      setArrUbicacionCampo(inm.direccion)
      setArrAdrema(inm.adrema || '')
      setArrMensuraParcela(inm.mensura_parcela || '')
      if (inm.hectareas && inm.hectareas > 0) setArrHectareas(inm.hectareas)
      setArrSuperficieTexto(inm.superficie_texto || '')
      setArrLinderos(inm.linderos || '')
    } else {
      setDireccionInmueble(inm.direccion)
      setLocalidadInmueble(inm.localidad || 'Santa Lucía')
      setAdrema(inm.adrema || '')
      setManzanaLote(inm.manzana_lote || '')
      setDescripcionAmbientes(inm.descripcion_ambientes || '')
      setInventarioMuebles(inm.inventario_muebles || '')
    }

    // Si el inmueble tiene propietario habitual cargado, lo completamos en la parte 1!
    if (inm.propietario_id) {
      const prop = personas.find((p) => p.id === inm.propietario_id)
      if (prop && comparecientes.length > 0) {
        const copia = [...comparecientes]
        copia[0] = {
          ...copia[0],
          persona_id: prop.id,
          persona: { ...prop },
        }
        setComparecientes(copia)
      }
    }
  }

  const toggleGarante = () => {
    if (comparecientes.length >= 3) {
      setComparecientes(comparecientes.slice(0, 2))
    } else {
      setComparecientes([
        ...comparecientes,
        {
          persona: personaVacia(),
          rol: 'GARANTE',
          articulo_306: 'b',
          es_menor: false,
          recibo_sueldo_garante: '',
        },
      ])
    }
  }

  const toggleRubro = (lista: string[], setLista: (v: string[]) => void, letra: string) => {
    if (lista.includes(letra)) setLista(lista.filter((x) => x !== letra))
    else setLista([...lista, letra].sort())
  }

  const vencimientoTexto = useMemo(
    () => calcularVencimientoPreview(fechaInicio, plazoMeses),
    [fechaInicio, plazoMeses],
  )

  const resumenAlquiler = useMemo(
    () =>
      calcularResumenAlquiler(
        canonMensual,
        plazoMeses,
        fechaInicio,
        ajusteCadaMeses,
        indiceAjuste,
        porcentajeAumentoFijo,
      ),
    [canonMensual, plazoMeses, fechaInicio, ajusteCadaMeses, indiceAjuste, porcentajeAumentoFijo],
  )

  useEffect(() => {
    if (!selladoEditadoManual && (tipo === 'locacion_vivienda' || tipo === 'locacion_comercial')) {
      setSelladoDgr(resumenAlquiler.retencionDgr)
    }
  }, [resumenAlquiler.retencionDgr, selladoEditadoManual, tipo])

  const arrVencimientoTexto = useMemo(
    () => calcularVencimientoPreview(arrFechaInicio, arrPlazoAnios * 12),
    [arrFechaInicio, arrPlazoAnios],
  )

  const resumenArrendamiento = useMemo(
    () =>
      calcularResumenArrendamiento(
        arrHectareas,
        arrPlazoAnios,
        arrModalidadPrecio,
        arrMontoPesos,
        arrAjusteIndice,
        arrPorcentajeFijo,
        arrCantidadUnidad,
        arrPrecioRefUnidad,
      ),
    [
      arrHectareas,
      arrPlazoAnios,
      arrModalidadPrecio,
      arrMontoPesos,
      arrAjusteIndice,
      arrPorcentajeFijo,
      arrCantidadUnidad,
      arrPrecioRefUnidad,
    ],
  )

  useEffect(() => {
    if (!arrSelladoManual && tipo === 'arrendamiento_rural') {
      setArrSelladoDgr(resumenArrendamiento.retencionDgr)
    }
  }, [resumenArrendamiento.retencionDgr, arrSelladoManual, tipo])

  const documentosEditables = useMemo(() => {
    if (!actaEditando) return [] as { tipo_archivo: string; etiqueta: string; existe: boolean }[]
    const orden = [
      'certificacion',
      'libro_completo',
      'certificacion_cuerpo',
      'libro_cabecera',
      'contrato',
      'constancia',
      'autorizacion',
    ]
    const mapa = new Map<string, { tipo_archivo: string; etiqueta: string; existe: boolean }>()

    for (const arch of actaEditando.archivos_generados) {
      mapa.set(arch.tipo_archivo, {
        tipo_archivo: arch.tipo_archivo,
        etiqueta:
          arch.tipo_archivo === 'certificacion'
            ? `${arch.etiqueta} (Hoja Verde)`
            : arch.etiqueta,
        existe: true,
      })
    }

    const agregarSiFalta = (tipoArch: string, etiqueta: string) => {
      if (!mapa.has(tipoArch)) {
        mapa.set(tipoArch, { tipo_archivo: tipoArch, etiqueta, existe: false })
      }
    }

    agregarSiFalta('certificacion', 'Hoja de Certificación (A4) (Hoja Verde)')
    const modoLibro = config?.modo_impresion_libro || 'una_pasada'
    if (generarLibro) {
      if (modoLibro === 'una_pasada' || modoLibro === 'ambos') {
        agregarSiFalta('libro_completo', 'Libro de Requerimientos (Completo)')
      }
      if (modoLibro === 'dos_pasadas' || modoLibro === 'ambos') {
        agregarSiFalta('certificacion_cuerpo', 'Libro — Pasada 1: Solo Cuerpo (sin cabecera)')
        agregarSiFalta('libro_cabecera', 'Libro — Pasada 2: Cabecera y 2da Página')
      }
    }
    if (
      (tipo === 'comodato' ||
        tipo === 'locacion_vivienda' ||
        tipo === 'locacion_comercial' ||
        tipo === 'arrendamiento_rural') &&
      generarContratoDocx &&
      !noEsDeAutoria
    ) {
      const etiquetaContrato =
        tipo === 'comodato'
          ? 'Contrato de Comodato'
          : tipo === 'locacion_comercial'
            ? 'Contrato de Locación Comercial'
            : tipo === 'arrendamiento_rural'
              ? 'Contrato de Arrendamiento Rural'
              : 'Contrato de Locación de Vivienda'
      agregarSiFalta('contrato', etiquetaContrato)
    }
    if (tipo === 'formulario_08' && generarConstancia) {
      agregarSiFalta('constancia', 'Constancia de Tenencia en Trámite')
    }
    if (tipo === 'cartilla_ingreso' && esMenorConAutorizacion && generarAutorizacionDocx) {
      agregarSiFalta('autorizacion', 'Autorización Parental (Menor)')
    }

    return Array.from(mapa.values()).sort((a, b) => {
      const ia = orden.indexOf(a.tipo_archivo)
      const ib = orden.indexOf(b.tipo_archivo)
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib)
    })
  }, [
    actaEditando,
    config?.modo_impresion_libro,
    tipo,
    generarContratoDocx,
    noEsDeAutoria,
    generarConstancia,
    esMenorConAutorizacion,
    generarAutorizacionDocx,
    generarLibro,
  ])

  const actasMismoNumero = useMemo(() => {
    const libNorm = libro.trim().toUpperCase()
    return actasExistentes.filter(
      (a) =>
        a.numero_acta === Number(numeroActa) &&
        a.libro.trim().toUpperCase() === libNorm &&
        (!actaEditando || a.id !== actaEditando.id),
    )
  }, [actasExistentes, numeroActa, libro, actaEditando])

  const toggleTipoARegenerar = (tipoArch: string) => {
    setTiposARegenerar((prev) =>
      prev.includes(tipoArch) ? prev.filter((x) => x !== tipoArch) : [...prev, tipoArch],
    )
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setEnviando(true)
    try {
      const payload: ActaCreate = {
        tipo,
        numero_acta: Number(numeroActa),
        libro: libro.trim().toUpperCase(),
        fecha,
        folio_actuacion: folioActuacion.trim(),
        ejemplares: Number(ejemplares),
        generar_libro: generarLibro,
        comparecientes: comparecientes.map((c) => ({
          ...c,
          persona: {
            ...c.persona,
            fecha_nacimiento: c.persona.fecha_nacimiento || null,
          },
        })),
        observaciones_adicionales: observacionesAdicionales.trim() || null,
      }

      if (tipo === 'formulario_08') {
        payload.datos_f08 = {
          variante: varianteF08,
          es_moto: esMoto,
          numero_f08: numeroF08,
          dominio,
          marca,
          tipo_vehiculo: tipoVehiculo || null,
          modelo_vehiculo: modeloVehiculo || null,
          rubros_en_blanco: rubros08,
          incluir_f04: incluirF04,
          numero_f04: incluirF04 ? numeroF04 : null,
          rubros_blanco_f04: rubros04,
          generar_constancia_tramite: generarConstancia,
          registro_seccional:
            'Registro Seccional del Automotor N° 29004 de la ciudad de Goya, Provincia de Corrientes',
        }
      } else if (tipo === 'comodato' || tipo === 'locacion_vivienda' || tipo === 'locacion_comercial') {
        payload.datos_contrato = {
          generar_contrato_docx: generarContratoDocx && !noEsDeAutoria,
          no_es_de_autoria: noEsDeAutoria,
          modelo_comodato: modeloComodato,
          inmueble_id: inmuebleId || null,
          direccion_inmueble: direccionInmueble,
          localidad_inmueble: localidadInmueble,
          adrema: adrema || null,
          manzana_lote: manzanaLote || null,
          descripcion_ambientes: descripcionAmbientes || null,
          inventario_muebles: inventarioMuebles || null,
          destino: destino.trim(),
          plazo_meses: Number(plazoMeses),
          fecha_inicio: fechaInicio || fecha || hoyISO(),
          preaviso_dias_comodato: Number(preavisoDias),
          multa_diaria_comodato: Number(multaDiaria),
          pintado_a_nuevo: pintadoANuevo,
          canon_mensual: tipo === 'comodato' ? null : Number(canonMensual),
          ajuste_cada_meses: Number(ajusteCadaMeses),
          indice_ajuste: indiceAjuste,
          porcentaje_aumento_fijo:
            tipo !== 'comodato' && indiceAjuste === 'PORCENTAJE_FIJO'
              ? Number(porcentajeAumentoFijo)
              : null,
          forma_pago: 'en efectivo o por transferencia electrónica a la cuenta del locador/a',
          sellado_dgr_monto: tipo === 'comodato' ? null : Number(selladoDgr || resumenAlquiler.retencionDgr),
          sellado_ya_pagado: selladoYaPagado,
          servicios_a_cargo:
            'Aguas de Corrientes S.A., energía eléctrica (D.P.E.C.) y cualquier otro servicio que solicite voluntariamente',
          en_venta_clausula: enVentaClausula,
          clausula_extra: clausulaExtraContrato.trim() || null,
        }
      } else if (tipo === 'arrendamiento_rural') {
        const esPesos = arrModalidadPrecio === 'pesos_anual' || arrModalidadPrecio === 'pesos_mensual'
        payload.datos_arrendamiento = {
          generar_contrato_docx: generarContratoDocx && !noEsDeAutoria,
          no_es_de_autoria: noEsDeAutoria,
          inmueble_id: inmuebleId || null,
          tipo_explotacion: arrTipoExplotacion,
          ubicacion_campo: arrUbicacionCampo.trim(),
          mensura_parcela: arrMensuraParcela.trim() || null,
          hectareas: Number(arrHectareas),
          superficie_texto: arrSuperficieTexto.trim() || null,
          linderos: arrLinderos.trim() || null,
          adrema: arrAdrema.trim() || null,
          destino_detalle: arrDestinoDetalle.trim() || null,
          plazo_anios: Number(arrPlazoAnios),
          fecha_inicio: arrFechaInicio || fecha || hoyISO(),
          modalidad_precio: arrModalidadPrecio,
          monto_pesos: esPesos ? Number(arrMontoPesos) : null,
          mes_pago_anual: arrModalidadPrecio === 'pesos_anual' ? arrMesPagoAnual.trim() || null : null,
          ajuste_indice: arrAjusteIndice,
          porcentaje_aumento_fijo:
            esPesos && arrAjusteIndice === 'PORCENTAJE_FIJO' ? Number(arrPorcentajeFijo) : null,
          ajuste_cada_meses: Number(arrAjusteCadaMeses),
          cantidad_unidad: !esPesos ? Number(arrCantidadUnidad) : null,
          precio_referencia_unidad: !esPesos && arrPrecioRefUnidad > 0 ? Number(arrPrecioRefUnidad) : null,
          producto_referencia: arrModalidadPrecio === 'litros_gasoil' ? arrProductoRef.trim() || null : null,
          abona_primer_periodo_en_acto: arrAbonaPrimerPeriodo,
          permite_perforaciones_tendaleros: arrPermitePerforaciones,
          incluye_bajada_luz: arrIncluyeBajadaLuz,
          clausula_extra: arrClausulaExtra.trim() || null,
          sellado_dgr_monto: arrSelladoManual
            ? Number(arrSelladoDgr)
            : resumenArrendamiento.retencionDgr > 0
              ? resumenArrendamiento.retencionDgr
              : null,
          sellado_ya_pagado: arrSelladoYaPagado,
        }
      } else if (tipo === 'cartilla_ingreso') {
        payload.datos_cartilla = {
          institucion,
          promocion_texto: promocionTexto,
          anio_ingreso: Number(anioIngreso),
          descripcion_documento: descripcionCartilla.trim() || null,
          es_menor_con_autorizacion: esMenorConAutorizacion,
          generar_autorizacion_docx: esMenorConAutorizacion && generarAutorizacionDocx,
          institucion_destino_autorizacion: institucion,
        }
      } else {
        payload.datos_otro = {
          titulo_documento: tituloOtro,
          descripcion_objeto: descripcionOtro,
          cargas_fiscales: cargasOtro,
          contiene_blancos: blancosOtro,
        }
      }

      const resultado = actaEditando
        ? await api.actualizarActa(actaEditando.id, {
            ...payload,
            tipos_a_regenerar: tiposARegenerar,
          })
        : await api.crearActa(payload)
      setUltimosTiposRegenerados(actaEditando ? [...tiposARegenerar] : null)
      setActaGenerada(resultado)
      onActaCreada(resultado)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ocurrió un error al generar los documentos.')
    } finally {
      setEnviando(false)
    }
  }

  const abrirEnWord = async (ruta: string) => {
    try {
      await api.abrirEnWord(ruta)
    } catch (err) {
      alert(err instanceof Error ? err.message : 'No se pudo abrir Word')
    }
  }

  const ubicarArchivo = async (ruta: string) => {
    try {
      await api.ubicarArchivo(ruta)
    } catch (err) {
      alert(err instanceof Error ? err.message : 'No se pudo abrir la ubicación del archivo')
    }
  }

  // Pantalla de éxito con todos los archivos generados listos para abrir en Word
  if (actaGenerada) {
    const fueEdicionSelectiva = ultimosTiposRegenerados !== null
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border-2 border-emerald-300 bg-emerald-50 p-7 dark:border-emerald-700 dark:bg-emerald-950/40">
          <div className="flex items-start gap-4">
            <CheckCircle2 className="h-10 w-10 shrink-0 text-emerald-600 dark:text-emerald-400" />
            <div>
              <h2 className="text-2xl font-extrabold text-emerald-950 dark:text-emerald-200">
                {fueEdicionSelectiva
                  ? `¡Cambios guardados! Acta N° ${actaGenerada.numero_acta} (Libro ${actaGenerada.libro})`
                  : `¡Listo! Acta N° ${actaGenerada.numero_acta} (Libro ${actaGenerada.libro}) generada`}
              </h2>
              <p className="mt-1 text-base text-emerald-900 dark:text-emerald-300">
                {fueEdicionSelectiva
                  ? 'Solo se regeneraron los archivos Word que seleccionaste. Los demás conservaron intactas sus ediciones manuales.'
                  : 'Todos los archivos ya quedaron guardados en tu carpeta de Google Drive y el Índice del Libro se actualizó solo.'}
              </p>
            </div>
          </div>
        </div>

        {actaGenerada.advertencias.length > 0 && (
          <div className="rounded-2xl border border-amber-300 bg-amber-50 p-5 dark:border-amber-700 dark:bg-amber-950/40">
            <div className="flex items-center gap-2 font-bold text-amber-900 dark:text-amber-300">
              <AlertTriangle className="h-5 w-5 text-amber-600 dark:text-amber-400" />
              Recomendación antes de imprimir en foja numerada:
            </div>
            <ul className="mt-2 list-disc space-y-1 pl-6 text-sm text-amber-900 dark:text-amber-200">
              {actaGenerada.advertencias.map((adv, idx) => (
                <li key={idx}>{adv}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="tarjeta space-y-4">
          <h3 className="text-xl font-bold text-slate-900 dark:text-white">
            Documentos del acta ({actaGenerada.archivos_generados.length})
          </h3>
          <div className="grid grid-cols-1 gap-3">
            {actaGenerada.archivos_generados.map((arch) => {
              const regeneradoAhora =
                ultimosTiposRegenerados === null || ultimosTiposRegenerados.includes(arch.tipo_archivo)
              return (
                <div
                  key={arch.ruta_relativa}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-5 py-4 dark:border-slate-700 dark:bg-slate-800/70"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-lg font-bold text-slate-900 dark:text-white">{arch.etiqueta}</span>
                      {fueEdicionSelectiva && (
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                            regeneradoAhora
                              ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-300'
                              : 'bg-slate-200 text-slate-700 dark:bg-slate-700 dark:text-slate-300'
                          }`}
                        >
                          {regeneradoAhora ? 'Regenerado recién' : 'Conservado sin cambios'}
                        </span>
                      )}
                    </div>
                    <div className="text-sm text-slate-500 dark:text-slate-400">{arch.ruta_relativa}</div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => abrirEnWord(arch.ruta_relativa)}
                      className="btn-primario"
                    >
                      <ExternalLink className="h-5 w-5" />
                      Abrir en Word
                    </button>
                    <button
                      type="button"
                      onClick={() => ubicarArchivo(arch.ruta_relativa)}
                      className="btn-secundario"
                      title="Abrir la carpeta en Windows seleccionando este archivo"
                    >
                      <FolderOpen className="h-5 w-5" />
                      Ir al archivo
                    </button>
                    <a href={api.urlDescarga(arch.ruta_relativa)} className="btn-secundario">
                      <Download className="h-5 w-5" />
                      Descargar
                    </a>
                  </div>
                </div>
              )
            })}
          </div>

          <div className="flex flex-wrap justify-end gap-3 pt-3">
            {fueEdicionSelectiva && onCancelarEdicion && (
              <button
                type="button"
                onClick={() => {
                  setActaGenerada(null)
                  onCancelarEdicion()
                }}
                className="btn-secundario"
              >
                Volver al Historial
              </button>
            )}
            {onAgregarOtraCertificacion && (
              <button
                type="button"
                onClick={() => {
                  const base = actaGenerada
                  setActaGenerada(null)
                  onAgregarOtraCertificacion(base)
                }}
                className="btn-primario"
              >
                <Plus className="h-5 w-5" />
                Otra Hoja de Certificación (mismo Acta N° {actaGenerada.numero_acta})
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                setActaGenerada(null)
                onLimpiarActaBase?.()
                onCancelarEdicion?.()
                setComparecientes(crearComparecientesIniciales(tipo, varianteF08, esMenorConAutorizacion))
              }}
              className="btn-exito"
            >
              <FilePlus2 className="h-5 w-5" />
              Hacer otra acta nueva
            </button>
          </div>
        </div>
      </div>
    )
  }

  const esTipoContrato =
    tipo === 'comodato' ||
    tipo === 'locacion_vivienda' ||
    tipo === 'locacion_comercial' ||
    tipo === 'arrendamiento_rural'
  const generaContrato = generarContratoDocx && !noEsDeAutoria
  const mostrarCamposContrato =
    !esTipoContrato ||
    (generaContrato &&
      (!actaEditando || tiposARegenerar.length === 0 || tiposARegenerar.includes('contrato')))

  const tiposSeleccionadosVisibles = documentosEditables.filter((d) =>
    tiposARegenerar.includes(d.tipo_archivo),
  )
  const tiposConservadosVisibles = documentosEditables.filter(
    (d) => !tiposARegenerar.includes(d.tipo_archivo),
  )

  const textoBotonGuardar = (() => {
    if (enviando) return 'Guardando documentos Word...'
    if (!actaEditando) {
      if (!generarLibro) {
        return esTipoContrato && generaContrato
          ? 'Generar Contrato y Hoja de Certificación (sin Libro)'
          : 'Generar solo Hoja de Certificación en Word'
      }
      return esTipoContrato && !generaContrato
        ? 'Generar Certificación y Libro en Word'
        : 'Generar todos los documentos en Word'
    }
    if (tiposSeleccionadosVisibles.length === 0) return 'Guardar datos sin modificar los Word'
    if (tiposSeleccionadosVisibles.length === 1) {
      return `Guardar y regenerar solo: ${tiposSeleccionadosVisibles[0].etiqueta}`
    }
    if (tiposSeleccionadosVisibles.length === documentosEditables.length) {
      return 'Guardar cambios y regenerar todos los Word'
    }
    return `Guardar y regenerar ${tiposSeleccionadosVisibles.length} documentos seleccionados`
  })()

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">
            {actaEditando
              ? `Editando Acta N° ${actaEditando.numero_acta} (Libro ${actaEditando.libro})`
              : actaBaseOtraHoja
                ? `Otra Hoja de Certificación · Acta N° ${numeroActa} (Libro ${libro})`
                : 'Nueva Acta y Documentos'}
          </h2>
          <p className="mt-1 text-base text-slate-600 dark:text-slate-400">
            {actaEditando
              ? 'Elegí abajo qué documentos Word querés regenerar. Los que dejes desmarcados conservan tus modificaciones manuales.'
              : actaBaseOtraHoja
                ? 'Se cargaron los datos base del Acta sin generar otra hoja de Libro. Revisá la nueva Foja y la descripción del documento.'
                : 'Completá los 3 pasos. Las fechas en letras, el CUIL, los géneros y el Libro se completan solos.'}
          </p>
        </div>
        {(actaEditando || actaBaseOtraHoja) && onCancelarEdicion && (
          <button
            type="button"
            onClick={() => {
              onLimpiarActaBase?.()
              onCancelarEdicion()
            }}
            className="btn-secundario"
          >
            {actaEditando ? 'Cancelar edición' : 'Volver al Historial'}
          </button>
        )}
      </div>

      {/* Selector de documentos a regenerar (edición individual) */}
      {actaEditando && documentosEditables.length > 0 && (
        <div className="rounded-2xl border-2 border-amber-300 bg-amber-50/70 p-5 shadow-sm dark:border-amber-700 dark:bg-amber-950/30">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-start gap-3">
              <ShieldCheck className="mt-0.5 h-6 w-6 shrink-0 text-amber-600 dark:text-amber-400" />
              <div>
                <h3 className="text-base font-extrabold text-amber-950 dark:text-amber-200">
                  ¿Qué archivos Word querés regenerar al guardar?
                </h3>
                <p className="mt-0.5 text-sm text-amber-900/90 dark:text-amber-300/90">
                  Desmarcá los documentos que hayas editado manualmente en Word (por ejemplo el Contrato) para que NO se sobrescriban.
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => setTiposARegenerar(documentosEditables.map((d) => d.tipo_archivo))}
                className="rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-xs font-bold text-amber-900 hover:bg-amber-100 dark:border-amber-700 dark:bg-slate-800 dark:text-amber-200 dark:hover:bg-slate-700"
              >
                Marcar todos
              </button>
              {documentosEditables.some((d) => d.tipo_archivo === 'contrato') && (
                <button
                  type="button"
                  onClick={() =>
                    setTiposARegenerar(
                      documentosEditables
                        .filter((d) => d.tipo_archivo !== 'contrato')
                        .map((d) => d.tipo_archivo),
                    )
                  }
                  className="rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-xs font-bold text-amber-900 hover:bg-amber-100 dark:border-amber-700 dark:bg-slate-800 dark:text-amber-200 dark:hover:bg-slate-700"
                >
                  Todos menos Contrato
                </button>
              )}
              <button
                type="button"
                onClick={() => setTiposARegenerar([])}
                className="rounded-lg border border-amber-300 bg-white px-2.5 py-1 text-xs font-bold text-amber-900 hover:bg-amber-100 dark:border-amber-700 dark:bg-slate-800 dark:text-amber-200 dark:hover:bg-slate-700"
              >
                Ninguno
              </button>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {documentosEditables.map((doc) => {
              const marcado = tiposARegenerar.includes(doc.tipo_archivo)
              return (
                <label
                  key={doc.tipo_archivo}
                  className={`flex cursor-pointer items-start gap-3 rounded-xl border-2 px-3.5 py-3 transition ${
                    marcado
                      ? 'border-emerald-500 bg-white shadow-sm dark:border-emerald-500 dark:bg-slate-900'
                      : 'border-slate-200 bg-slate-50/80 opacity-85 hover:opacity-100 dark:border-slate-700 dark:bg-slate-900/50'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={marcado}
                    onChange={() => toggleTipoARegenerar(doc.tipo_archivo)}
                    className="mt-0.5 h-4 w-4 rounded accent-emerald-600"
                  />
                  <div className="min-w-0">
                    <div className="text-sm font-bold text-slate-900 dark:text-white">{doc.etiqueta}</div>
                    <div
                      className={`mt-0.5 text-xs font-semibold ${
                        marcado
                          ? 'text-emerald-700 dark:text-emerald-400'
                          : 'text-slate-500 dark:text-slate-400'
                      }`}
                    >
                      {marcado
                        ? doc.existe
                          ? 'Se regenerará al guardar'
                          : 'Se creará al guardar'
                        : 'Protegido (no se modifica)'}
                    </div>
                  </div>
                </label>
              )
            })}
          </div>
        </div>
      )}

      {/* Selector de tipo */}
      <div className="tarjeta">
        <div className="mb-3 text-sm font-bold uppercase tracking-wider text-notaria-600 dark:text-sky-400">
          Paso 1 · Elegí el tipo de trámite y verificá la numeración
        </div>
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-7">
          {(
            [
              ['formulario_08', 'Form. 08 / 04'],
              ['comodato', 'Comodato'],
              ['locacion_vivienda', 'Loc. Vivienda'],
              ['locacion_comercial', 'Loc. Comercial'],
              ['arrendamiento_rural', 'Arrendamiento'],
              ['cartilla_ingreso', 'Cartilla Policía'],
              ['autorizacion', 'Autoriz. / Otro'],
            ] as [TipoActa, string][]
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => cambiarTipo(id)}
              className={`rounded-xl border-2 px-3 py-3 text-sm font-bold transition ${
                tipo === id
                  ? 'border-notaria-600 bg-notaria-600 text-white shadow-sm dark:border-sky-500 dark:bg-sky-600'
                  : 'border-slate-200 bg-white text-slate-700 hover:border-notaria-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-sky-500'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="mt-5 grid grid-cols-2 gap-4 md:grid-cols-5">
          <div>
            <label className="etiqueta-campo">Acta N° *</label>
            <input
              type="number"
              required
              min={1}
              value={numeroActa}
              onChange={(e) => setNumeroActa(Number(e.target.value))}
              className="input-campo font-bold"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Libro *</label>
            <input
              type="text"
              required
              value={libro}
              onChange={(e) => setLibro(e.target.value)}
              className="input-campo uppercase"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Fecha *</label>
            <input
              type="date"
              required
              value={fecha}
              onChange={(e) => setFecha(e.target.value)}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Folio de Actuación *</label>
            <input
              type="text"
              required
              value={folioActuacion}
              onChange={(e) => setFolioActuacion(e.target.value)}
              placeholder="Ej: “B”00418877"
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Ejemplares</label>
            <input
              type="number"
              min={1}
              max={10}
              value={ejemplares}
              onChange={(e) => setEjemplares(Number(e.target.value))}
              className="input-campo"
            />
          </div>
        </div>

        {/* Opción: incluir o no Hoja de Libro (para múltiples Hojas Verdes con un mismo N° de Acta) */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 dark:border-slate-700 dark:bg-slate-800/60">
          <label className="flex cursor-pointer items-center gap-3 text-sm font-bold text-slate-800 dark:text-slate-100">
            <input
              type="checkbox"
              checked={generarLibro}
              onChange={(e) => setGenerarLibro(e.target.checked)}
              className="h-5 w-5 rounded accent-notaria-600"
            />
            <span>
              Generar también Hoja de Libro de Requerimientos
              <span className="block text-xs font-normal text-slate-500 dark:text-slate-400">
                Destildalo si hacés varias Hojas de Certificación con el mismo N° de Acta y una sola hoja de Libro.
              </span>
            </span>
          </label>
          {!generarLibro && (
            <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-extrabold text-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-300">
              Solo Hoja de Certificación (sin Libro)
            </span>
          )}
        </div>

        {actasMismoNumero.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-sky-300 bg-sky-50 px-4 py-3 text-sm text-sky-950 dark:border-sky-700 dark:bg-sky-950/40 dark:text-sky-200">
            <div>
              <strong>
                El Acta N° {numeroActa} (Libro {libro.trim().toUpperCase()}) ya tiene {actasMismoNumero.length}{' '}
                hoja{actasMismoNumero.length === 1 ? '' : 's'} guardada{actasMismoNumero.length === 1 ? '' : 's'}.
              </strong>{' '}
              Cada Hoja de Certificación se guarda por separado con su N° de Foja para{' '}
              <strong>no pisar</strong> las anteriores.
            </div>
            {generarLibro && (
              <button
                type="button"
                onClick={() => setGenerarLibro(false)}
                className="shrink-0 rounded-lg border border-sky-400 bg-white px-3 py-1.5 text-xs font-bold text-sky-800 hover:bg-sky-100 dark:border-sky-600 dark:bg-slate-800 dark:text-sky-200 dark:hover:bg-slate-700"
              >
                Destildar Libro (solo Hoja Verde)
              </button>
            )}
          </div>
        )}
      </div>

      {/* Paso 2: Datos específicos del trámite */}
      <div className="tarjeta space-y-5">
        <div className="text-sm font-bold uppercase tracking-wider text-notaria-600 dark:text-sky-400">
          Paso 2 · Datos del trámite
        </div>

        {tipo === 'formulario_08' && (
          <div className="space-y-5">
            <div>
              <label className="etiqueta-campo">¿Quién firma el Formulario 08?</label>
              <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4">
                {(
                  [
                    ['vendedor', 'Solo Vendedor'],
                    ['comprador', 'Solo Comprador'],
                    ['vendedor_y_comprador', 'Vendedor y Comprador'],
                    ['vendedor_y_conyuge', 'Vendedor y Cónyuge'],
                  ] as [VarianteF08, string][]
                ).map(([v, txt]) => (
                  <button
                    key={v}
                    type="button"
                    onClick={() => cambiarVarianteF08(v)}
                    className={`rounded-xl border-2 px-3 py-2.5 text-sm font-bold ${
                      varianteF08 === v
                        ? 'border-notaria-600 bg-notaria-50 text-notaria-800 dark:border-sky-500 dark:bg-sky-950/50 dark:text-sky-300'
                        : 'border-slate-200 bg-white text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
                    }`}
                  >
                    {txt}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
              <div>
                <label className="etiqueta-campo">Tipo de rodado</label>
                <select
                  value={esMoto ? 'moto' : 'auto'}
                  onChange={(e) => setEsMoto(e.target.value === 'moto')}
                  className="input-campo"
                >
                  <option value="auto">Vehículo / Auto</option>
                  <option value="moto">Motovehículo / Moto</option>
                </select>
              </div>
              <div>
                <label className="etiqueta-campo">N° Formulario 08 *</label>
                <input
                  type="text"
                  required
                  value={numeroF08}
                  onChange={(e) => setNumeroF08(e.target.value)}
                  placeholder="Ej: M 08797997 o 53989245"
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">Dominio (Patente) *</label>
                <input
                  type="text"
                  required
                  value={dominio}
                  onChange={(e) => setDominio(e.target.value.toUpperCase())}
                  placeholder="Ej: AC863AE"
                  className="input-campo uppercase"
                />
              </div>
              <div>
                <label className="etiqueta-campo">Marca *</label>
                <input
                  type="text"
                  required
                  value={marca}
                  onChange={(e) => setMarca(e.target.value.toUpperCase())}
                  placeholder="Ej: VOLKSWAGEN / HONDA"
                  className="input-campo uppercase"
                />
              </div>
            </div>

            {/* Rubros en blanco */}
            <div>
              <label className="etiqueta-campo">Rubros en blanco del Formulario 08 (hacé clic para tildar o destildar)</label>
              <div className="flex flex-wrap gap-2">
                {TODOS_RUBROS_08.map((letra) => {
                  const sel = rubros08.includes(letra)
                  return (
                    <button
                      key={letra}
                      type="button"
                      onClick={() => toggleRubro(rubros08, setRubros08, letra)}
                      className={`h-10 w-10 rounded-lg border-2 text-sm font-extrabold transition ${
                        sel
                          ? 'border-notaria-600 bg-notaria-600 text-white dark:border-sky-500 dark:bg-sky-600'
                          : 'border-slate-200 bg-white text-slate-500 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400'
                      }`}
                    >
                      {letra}
                    </button>
                  )
                })}
              </div>
            </div>

            {/* Opciones extra: F04 + Constancia en trámite */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-800/60">
                <label className="flex cursor-pointer items-center gap-3 text-base font-bold text-slate-800 dark:text-slate-200">
                  <input
                    type="checkbox"
                    checked={incluirF04}
                    onChange={(e) => setIncluirF04(e.target.checked)}
                    className="h-5 w-5 rounded text-notaria-600"
                  />
                  Incluir también Formulario 04 (cambio de radicación)
                </label>
                {incluirF04 && (
                  <div className="mt-3 space-y-3">
                    <input
                      type="text"
                      value={numeroF04}
                      onChange={(e) => setNumeroF04(e.target.value)}
                      placeholder="N° Formulario 04 (ej: 12869561)"
                      className="input-campo"
                    />
                    <div className="flex flex-wrap gap-1.5">
                      {TODOS_RUBROS_04.map((letra) => (
                        <button
                          key={letra}
                          type="button"
                          onClick={() => toggleRubro(rubros04, setRubros04, letra)}
                          className={`h-8 w-8 rounded-md border text-xs font-bold ${
                            rubros04.includes(letra)
                              ? 'border-notaria-600 bg-notaria-600 text-white'
                              : 'border-slate-300 bg-white text-slate-500'
                          }`}
                        >
                          {letra}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-800/60">
                <label className="flex cursor-pointer items-center gap-3 text-base font-bold text-slate-800 dark:text-slate-200">
                  <input
                    type="checkbox"
                    checked={generarConstancia}
                    onChange={(e) => setGenerarConstancia(e.target.checked)}
                    className="h-5 w-5 rounded text-notaria-600"
                  />
                  Generar también Constancia de Tenencia en Trámite
                </label>
                {generarConstancia && (
                  <div className="mt-3 grid grid-cols-2 gap-2">
                    <input
                      type="text"
                      value={tipoVehiculo}
                      onChange={(e) => setTipoVehiculo(e.target.value)}
                      placeholder="Tipo (ej: SEDAN 5 PTAS)"
                      className="input-campo"
                    />
                    <input
                      type="text"
                      value={modeloVehiculo}
                      onChange={(e) => setModeloVehiculo(e.target.value)}
                      placeholder="Modelo (ej: ECOSPORT 1.6)"
                      className="input-campo"
                    />
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {(tipo === 'comodato' || tipo === 'locacion_vivienda' || tipo === 'locacion_comercial') && (
          <div className="space-y-5">
            <div>
              <label className="etiqueta-campo">¿Qué documentos querés generar para este contrato?</label>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                <button
                  type="button"
                  onClick={() => {
                    setGenerarContratoDocx(true)
                    setNoEsDeAutoria(false)
                  }}
                  className={`rounded-xl border-2 p-3.5 text-left transition ${
                    generarContratoDocx && !noEsDeAutoria
                      ? 'border-notaria-600 bg-notaria-50 dark:border-sky-500 dark:bg-sky-950/40'
                      : 'border-slate-200 bg-white hover:border-notaria-300 dark:border-slate-700 dark:bg-slate-800 dark:hover:border-sky-600'
                  }`}
                >
                  <div className="font-bold text-slate-900 dark:text-white">Contrato + Certificación + Libro</div>
                  <div className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">
                    Redacta el contrato completo en Word junto con la certificación y el libro.
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setGenerarContratoDocx(false)
                    setNoEsDeAutoria(true)
                  }}
                  className={`rounded-xl border-2 p-3.5 text-left transition ${
                    noEsDeAutoria
                      ? 'border-notaria-600 bg-notaria-50 dark:border-sky-500 dark:bg-sky-950/40'
                      : 'border-slate-200 bg-white hover:border-notaria-300 dark:border-slate-700 dark:bg-slate-800 dark:hover:border-sky-600'
                  }`}
                >
                  <div className="font-bold text-slate-900 dark:text-white">Lo trajeron hecho (no es de autoría)</div>
                  <div className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">
                    Genera solo Certificación + Libro y agrega la aclaración de que no es de autoría.
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setGenerarContratoDocx(false)
                    setNoEsDeAutoria(false)
                  }}
                  className={`rounded-xl border-2 p-3.5 text-left transition ${
                    !generarContratoDocx && !noEsDeAutoria
                      ? 'border-notaria-600 bg-notaria-50 dark:border-sky-500 dark:bg-sky-950/40'
                      : 'border-slate-200 bg-white hover:border-notaria-300 dark:border-slate-700 dark:bg-slate-800 dark:hover:border-sky-600'
                  }`}
                >
                  <div className="font-bold text-slate-900 dark:text-white">Solo Certificación + Libro</div>
                  <div className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">
                    Si ya tenés el contrato impreso y solo necesitás la certificación y el libro.
                  </div>
                </button>
              </div>
            </div>

            {!mostrarCamposContrato && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 px-4 py-3 text-sm font-medium text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-200">
                <strong>Formulario simplificado:</strong> se muestran solo los datos que van en la Hoja Verde y el Libro de Requerimientos.
              </div>
            )}

            {/* Selector de inmueble guardado en agenda */}
            {inmuebles.filter((i) => i.tipo_inmueble !== 'campo rural').length > 0 && (
              <div className="rounded-xl border border-notaria-200 bg-notaria-50/70 p-4 dark:border-sky-800 dark:bg-sky-950/30">
                <label className="etiqueta-campo text-notaria-900 dark:text-sky-300">
                  <Sparkles className="mr-1 inline h-4 w-4" />
                  {mostrarCamposContrato
                    ? '¿Es un inmueble ya guardado en la agenda? (Completa dirección, Adrema, muebles y propietario)'
                    : '¿Es un inmueble ya guardado en la agenda? (Completa dirección, Adrema y propietario)'}
                </label>
                <select
                  value={inmuebleId}
                  onChange={(e) => seleccionarInmuebleGuardado(e.target.value)}
                  className="input-campo"
                >
                  <option value="">— Cargar inmueble manualmente (se guardará solo al generar) —</option>
                  {inmuebles
                    .filter((i) => i.tipo_inmueble !== 'campo rural')
                    .map((inm) => (
                      <option key={inm.id} value={inm.id}>
                        {inm.es_frecuente ? '★ ' : ''}
                        {inm.alias} ({inm.direccion})
                      </option>
                    ))}
                </select>
              </div>
            )}

            {tipo === 'comodato' && mostrarCamposContrato && (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div>
                  <label className="etiqueta-campo">Modelo de Comodato</label>
                  <select
                    value={modeloComodato}
                    onChange={(e) => setModeloComodato(e.target.value as ModeloComodato)}
                    className="input-campo"
                  >
                    <option value="estandar">Comodato Estándar (Escribanía)</option>
                    <option value="la_unica">Comodato con Plazo (Modelo La Única)</option>
                  </select>
                </div>
                <div>
                  <label className="etiqueta-campo">Multa diaria por demora ($)</label>
                  <input
                    type="number"
                    value={multaDiaria}
                    onChange={(e) => setMultaDiaria(Number(e.target.value))}
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Preaviso restitución (días)</label>
                  <input
                    type="number"
                    value={preavisoDias}
                    onChange={(e) => setPreavisoDias(Number(e.target.value))}
                    className="input-campo"
                  />
                </div>
              </div>
            )}

            {mostrarCamposContrato ? (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div className="md:col-span-2">
                  <label className="etiqueta-campo">Dirección del inmueble *</label>
                  <input
                    type="text"
                    required
                    value={direccionInmueble}
                    onChange={(e) => setDireccionInmueble(e.target.value)}
                    placeholder="Ej: calle Belgrano 823"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Adrema (opcional)</label>
                  <input
                    type="text"
                    value={adrema}
                    onChange={(e) => setAdrema(e.target.value)}
                    placeholder="Ej: L1-3789-1"
                    className="input-campo"
                  />
                </div>

                <div>
                  <label className="etiqueta-campo">Destino *</label>
                  <input
                    type="text"
                    required
                    value={destino}
                    onChange={(e) => setDestino(e.target.value)}
                    placeholder="Ej: VIVIENDA FAMILIAR / LOCAL COMERCIAL - PELUQUERÍA"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Fecha de inicio *</label>
                  <input
                    type="date"
                    required
                    value={fechaInicio}
                    onChange={(e) => setFechaInicio(e.target.value)}
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Plazo (en meses) *</label>
                  <input
                    type="number"
                    required
                    min={1}
                    value={plazoMeses}
                    onChange={(e) => setPlazoMeses(Number(e.target.value))}
                    className="input-campo"
                  />
                  {vencimientoTexto && (
                    <p className="mt-1 text-xs font-bold text-emerald-700">
                      Vence automáticamente el {vencimientoTexto}
                    </p>
                  )}
                </div>
              </div>
            ) : tipo === 'comodato' ? (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div className="md:col-span-2">
                  <label className="etiqueta-campo">Dirección del inmueble *</label>
                  <input
                    type="text"
                    required
                    value={direccionInmueble}
                    onChange={(e) => setDireccionInmueble(e.target.value)}
                    placeholder="Ej: calle Belgrano 823"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Adrema (opcional)</label>
                  <input
                    type="text"
                    value={adrema}
                    onChange={(e) => setAdrema(e.target.value)}
                    placeholder="Ej: L1-3789-1"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Plazo (en meses) *</label>
                  <input
                    type="number"
                    required
                    min={1}
                    value={plazoMeses}
                    onChange={(e) => setPlazoMeses(Number(e.target.value))}
                    className="input-campo"
                  />
                </div>
                <div className="md:col-span-2">
                  <label className="etiqueta-campo">Destino (opcional)</label>
                  <input
                    type="text"
                    value={destino}
                    onChange={(e) => setDestino(e.target.value)}
                    placeholder="Ej: VIVIENDA FAMILIAR"
                    className="input-campo"
                  />
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
                <div className="md:col-span-2">
                  <label className="etiqueta-campo">Dirección del inmueble *</label>
                  <input
                    type="text"
                    required
                    value={direccionInmueble}
                    onChange={(e) => setDireccionInmueble(e.target.value)}
                    placeholder="Ej: calle Belgrano 823"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Adrema (opcional)</label>
                  <input
                    type="text"
                    value={adrema}
                    onChange={(e) => setAdrema(e.target.value)}
                    placeholder="Ej: L1-3789-1"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Plazo (en meses) *</label>
                  <input
                    type="number"
                    required
                    min={1}
                    value={plazoMeses}
                    onChange={(e) => setPlazoMeses(Number(e.target.value))}
                    className="input-campo"
                  />
                </div>
              </div>
            )}

            {tipo !== 'comodato' && (
              <div className="space-y-4 rounded-xl border border-indigo-100 bg-indigo-50/50 p-4 dark:border-indigo-900 dark:bg-indigo-950/30">
                <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
                  <div>
                    <label className="etiqueta-campo">Alquiler mensual inicial ($) *</label>
                    <input
                      type="number"
                      required
                      min={1}
                      value={canonMensual}
                      onChange={(e) => setCanonMensual(Number(e.target.value))}
                      className="input-campo font-bold"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">Tipo de aumento</label>
                    <select
                      value={indiceAjuste}
                      onChange={(e) => setIndiceAjuste(e.target.value)}
                      className="input-campo"
                    >
                      <option value="ICL">ICL (Índice Contratos Locación)</option>
                      <option value="IPC">IPC (Inflación INDEC)</option>
                      <option value="PORCENTAJE_FIJO">Porcentaje fijo (ej. 15%)</option>
                      <option value="SIN_AUMENTO">Sin aumento (precio fijo)</option>
                    </select>
                  </div>

                  {indiceAjuste !== 'SIN_AUMENTO' && (
                    <div>
                      <label className="etiqueta-campo">Aumento cada (meses)</label>
                      <select
                        value={ajusteCadaMeses}
                        onChange={(e) => setAjusteCadaMeses(Number(e.target.value))}
                        className="input-campo"
                      >
                        <option value={2}>Cada 2 meses (Bimestral)</option>
                        <option value={3}>Cada 3 meses (Trimestral)</option>
                        <option value={4}>Cada 4 meses (Cuatrimestral)</option>
                        <option value={6}>Cada 6 meses (Semestral)</option>
                        <option value={12}>Cada 12 meses (Anual)</option>
                      </select>
                    </div>
                  )}

                  {indiceAjuste === 'PORCENTAJE_FIJO' && (
                    <div>
                      <label className="etiqueta-campo">Porcentaje de aumento (%) *</label>
                      <input
                        type="number"
                        required
                        min={0.01}
                        max={500}
                        step="any"
                        value={porcentajeAumentoFijo}
                        onChange={(e) => setPorcentajeAumentoFijo(Number(e.target.value))}
                        placeholder="Ej: 15"
                        className="input-campo font-bold"
                      />
                    </div>
                  )}

                  <div>
                    <label className="etiqueta-campo flex items-center justify-between">
                      <span>Retención D.G.R. (1%)</span>
                      {selladoEditadoManual && (
                        <button
                          type="button"
                          onClick={() => {
                            setSelladoEditadoManual(false)
                            setSelladoDgr(resumenAlquiler.retencionDgr)
                          }}
                          className="text-xs font-bold text-notaria-600 hover:underline"
                        >
                          Recalcular 1%
                        </button>
                      )}
                    </label>
                    <input
                      type="number"
                      min={0}
                      step="0.01"
                      value={selladoDgr}
                      onChange={(e) => {
                        setSelladoEditadoManual(true)
                        setSelladoDgr(Number(e.target.value))
                      }}
                      className="input-campo font-bold text-emerald-800 dark:text-emerald-300"
                    />
                  </div>
                </div>

                {/* Resumen en vivo de total del contrato, tramos y 1% DGR */}
                <div className="rounded-xl border border-indigo-200 bg-white p-3.5 text-sm dark:border-slate-700 dark:bg-slate-900">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-slate-700 dark:text-slate-300">
                      Monto total del contrato:{' '}
                      <strong className="text-slate-900 dark:text-white">
                        {formatearPesosAR(resumenAlquiler.totalContrato)}
                      </strong>
                    </span>
                    <span className="rounded-lg bg-emerald-100 px-3 py-1 font-bold text-emerald-900 dark:bg-emerald-900/60 dark:text-emerald-300">
                      Sellado D.G.R. automático (1%): {formatearPesosAR(resumenAlquiler.retencionDgr)}
                    </span>
                  </div>
                  {mostrarCamposContrato && resumenAlquiler.tramos.length > 0 && (
                    <div className="mt-2.5 border-t border-slate-100 pt-2 dark:border-slate-800">
                      <div className="mb-1.5 text-xs font-bold uppercase tracking-wide text-indigo-700 dark:text-indigo-400">
                        Cronograma con aumento compuesto del {porcentajeAumentoFijo}%:
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {resumenAlquiler.tramos.map((t, i) => (
                          <span
                            key={i}
                            className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                          >
                            {t.etiqueta}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {mostrarCamposContrato && (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div>
                  <label className="etiqueta-campo">Ambientes / compartimientos (opcional)</label>
                  <textarea
                    rows={2}
                    value={descripcionAmbientes}
                    onChange={(e) => setDescripcionAmbientes(e.target.value)}
                    placeholder="Ej: dos habitaciones, cocina comedor, baño y patio..."
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Muebles / artefactos incluidos (opcional)</label>
                  <textarea
                    rows={2}
                    value={inventarioMuebles}
                    onChange={(e) => setInventarioMuebles(e.target.value)}
                    placeholder="Ej: termotanque, bajo mesada, aire acondicionado..."
                    className="input-campo"
                  />
                </div>
              </div>
            )}

            {(mostrarCamposContrato || tipo !== 'comodato') && (
              <div className="flex flex-wrap gap-5">
                {tipo === 'comodato' && mostrarCamposContrato && (
                  <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-300">
                    <input
                      type="checkbox"
                      checked={pintadoANuevo}
                      onChange={(e) => setPintadoANuevo(e.target.checked)}
                      className="h-4 w-4 rounded"
                    />
                    Incluir obligación de devolver pintado a nuevo
                  </label>
                )}
                {tipo !== 'comodato' && (
                  <>
                    <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-300">
                      <input
                        type="checkbox"
                        checked={selladoYaPagado}
                        onChange={(e) => setSelladoYaPagado(e.target.checked)}
                        className="h-4 w-4 rounded"
                      />
                      Impuesto de sellos: se adjunta comprobante de pago
                    </label>
                    {mostrarCamposContrato && (
                      <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-300">
                        <input
                          type="checkbox"
                          checked={enVentaClausula}
                          onChange={(e) => setEnVentaClausula(e.target.checked)}
                          className="h-4 w-4 rounded"
                        />
                        Incluir cláusula de propiedad en venta
                      </label>
                    )}
                  </>
                )}
              </div>
            )}

            {mostrarCamposContrato && (
              <div>
                <label className="etiqueta-campo">
                  Cláusulas adicionales opcionales (podés agregar una o más, una por párrafo)
                </label>
                <textarea
                  rows={3}
                  value={clausulaExtraContrato}
                  onChange={(e) => setClausulaExtraContrato(e.target.value)}
                  placeholder={
                    tipo === 'comodato'
                      ? 'Ej: DÉCIMA TERCERA — MASCOTAS: Se autoriza la tenencia de una mascota doméstica...'
                      : 'Ej: DÉCIMA CUARTA — DEPÓSITO EN GARANTÍA: El locatario entrega en este acto la suma de...'
                  }
                  className="input-campo"
                />
              </div>
            )}
          </div>
        )}

        {tipo === 'arrendamiento_rural' && (
          <div className="space-y-5">
            {/* Modo de documentos */}
            <div>
              <label className="etiqueta-campo">¿Qué documentos querés generar para este arrendamiento?</label>
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                <button
                  type="button"
                  onClick={() => {
                    setGenerarContratoDocx(true)
                    setNoEsDeAutoria(false)
                  }}
                  className={`rounded-xl border-2 p-3.5 text-left transition ${
                    generarContratoDocx && !noEsDeAutoria
                      ? 'border-notaria-600 bg-notaria-50 dark:border-sky-500 dark:bg-sky-950/40'
                      : 'border-slate-200 bg-white hover:border-notaria-300 dark:border-slate-700 dark:bg-slate-800 dark:hover:border-sky-600'
                  }`}
                >
                  <div className="font-bold text-slate-900 dark:text-white">Contrato + Certificación + Libro</div>
                  <div className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">
                    Redacta el Contrato de Arrendamiento Rural (Ley 13.246) completo en Word + Certificación + Libro.
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setGenerarContratoDocx(false)
                    setNoEsDeAutoria(true)
                  }}
                  className={`rounded-xl border-2 p-3.5 text-left transition ${
                    noEsDeAutoria
                      ? 'border-notaria-600 bg-notaria-50 dark:border-sky-500 dark:bg-sky-950/40'
                      : 'border-slate-200 bg-white hover:border-notaria-300 dark:border-slate-700 dark:bg-slate-800 dark:hover:border-sky-600'
                  }`}
                >
                  <div className="font-bold text-slate-900 dark:text-white">Lo trajeron hecho (no es de autoría)</div>
                  <div className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">
                    Genera solo Certificación + Libro con la aclaración de que no es de autoría de la escribana.
                  </div>
                </button>

                <button
                  type="button"
                  onClick={() => {
                    setGenerarContratoDocx(false)
                    setNoEsDeAutoria(false)
                  }}
                  className={`rounded-xl border-2 p-3.5 text-left transition ${
                    !generarContratoDocx && !noEsDeAutoria
                      ? 'border-notaria-600 bg-notaria-50 dark:border-sky-500 dark:bg-sky-950/40'
                      : 'border-slate-200 bg-white hover:border-notaria-300 dark:border-slate-700 dark:bg-slate-800 dark:hover:border-sky-600'
                  }`}
                >
                  <div className="font-bold text-slate-900 dark:text-white">Solo Certificación + Libro</div>
                  <div className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">
                    Si ya tenés el contrato impreso y solo necesitás la certificación de firmas y el libro.
                  </div>
                </button>
              </div>
            </div>

            {!mostrarCamposContrato && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 px-4 py-3 text-sm font-medium text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-200">
                <strong>Formulario simplificado:</strong> se muestran solo los datos que van en la Hoja Verde y el Libro de Requerimientos.
              </div>
            )}

            {/* Selector de campo rural guardado en agenda */}
            {inmuebles.filter((i) => i.tipo_inmueble === 'campo rural').length > 0 && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 dark:border-emerald-800 dark:bg-emerald-950/30">
                <label className="etiqueta-campo text-emerald-900 dark:text-emerald-300">
                  <Sparkles className="mr-1 inline h-4 w-4" />
                  ¿Es un campo ya guardado en la agenda? (Completa ubicación, hectáreas, Adrema, mensura y arrendador)
                </label>
                <select
                  value={inmuebleId}
                  onChange={(e) => seleccionarInmuebleGuardado(e.target.value)}
                  className="input-campo"
                >
                  <option value="">— Cargar campo manualmente (se guardará solo al generar) —</option>
                  {inmuebles
                    .filter((i) => i.tipo_inmueble === 'campo rural')
                    .map((inm) => (
                      <option key={inm.id} value={inm.id}>
                        {inm.es_frecuente ? '★ ' : ''}
                        {inm.alias}
                        {inm.adrema ? ` · Adrema ${inm.adrema}` : ''}
                      </option>
                    ))}
                </select>
              </div>
            )}

            {/* Tipo de explotación */}
            {mostrarCamposContrato && (
              <div>
                <label className="etiqueta-campo">Tipo de explotación rural (ajusta cláusulas de mejoras, mora y personal)</label>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                  {(
                    [
                      ['horticola', 'Hortícola / Agrícola', 'Cultivos bajo cobertura, tendaleros, perforaciones, bajada de luz.'],
                      ['ganadera', 'Ganadera (Bovinos)', 'Cría / recría, alambrados, mejoras retirables, OSPRERA / RENATRE.'],
                      ['mixta', 'Agropecuaria Mixta', 'Explotación agrícola, hortícola y/o ganadera combinada.'],
                    ] as ['horticola' | 'ganadera' | 'mixta', string, string][]
                  ).map(([val, tit, desc]) => (
                    <button
                      key={val}
                      type="button"
                      onClick={() => {
                        setArrTipoExplotacion(val)
                        setArrPermitePerforaciones(val !== 'ganadera')
                      }}
                      className={`rounded-xl border-2 p-3.5 text-left transition ${
                        arrTipoExplotacion === val
                          ? 'border-emerald-600 bg-emerald-50 dark:border-emerald-500 dark:bg-emerald-950/40'
                          : 'border-slate-200 bg-white hover:border-emerald-300 dark:border-slate-700 dark:bg-slate-800 dark:hover:border-emerald-600'
                      }`}
                    >
                      <div className="font-bold text-slate-900 dark:text-white">{tit}</div>
                      <div className="mt-0.5 text-xs text-slate-600 dark:text-slate-400">{desc}</div>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Datos del predio rural */}
            {mostrarCamposContrato ? (
              <>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div className="md:col-span-2">
                    <label className="etiqueta-campo">Ubicación / Paraje del campo *</label>
                    <input
                      type="text"
                      required
                      value={arrUbicacionCampo}
                      onChange={(e) => setArrUbicacionCampo(e.target.value)}
                      placeholder="Ej: Paraje San José, Primera Sección del Departamento de Lavalle, Provincia de Corrientes"
                      className="input-campo"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">Adrema (opcional)</label>
                    <input
                      type="text"
                      value={arrAdrema}
                      onChange={(e) => setArrAdrema(e.target.value)}
                      placeholder="Ej: L1-1184-3"
                      className="input-campo"
                    />
                  </div>

                  <div>
                    <label className="etiqueta-campo">Superficie (Hectáreas) *</label>
                    <input
                      type="number"
                      required
                      min={0.1}
                      step="0.01"
                      value={arrHectareas}
                      onChange={(e) => setArrHectareas(Number(e.target.value))}
                      className="input-campo font-bold"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">Fecha de inicio *</label>
                    <input
                      type="date"
                      required
                      value={arrFechaInicio}
                      onChange={(e) => setArrFechaInicio(e.target.value)}
                      className="input-campo"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">Plazo (en años — Ley 13.246) *</label>
                    <input
                      type="number"
                      required
                      min={1}
                      max={30}
                      value={arrPlazoAnios}
                      onChange={(e) => setArrPlazoAnios(Number(e.target.value))}
                      className="input-campo font-bold"
                    />
                    {arrVencimientoTexto && (
                      <p className="mt-1 text-xs font-bold text-emerald-700 dark:text-emerald-400">
                        Vence automáticamente el {arrVencimientoTexto} ({arrPlazoAnios * 12} meses)
                      </p>
                    )}
                  </div>

                  <div>
                    <label className="etiqueta-campo">Mensura / Parcela (opcional)</label>
                    <input
                      type="text"
                      value={arrMensuraParcela}
                      onChange={(e) => setArrMensuraParcela(e.target.value)}
                      placeholder="Ej: Duplicado de Mensura N° 4.229-H, Parcela D"
                      className="input-campo"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">Superficie exacta en texto (opcional)</label>
                    <input
                      type="text"
                      value={arrSuperficieTexto}
                      onChange={(e) => setArrSuperficieTexto(e.target.value)}
                      placeholder="Solo si tiene áreas/centiáreas o 2 fracciones"
                      className="input-campo"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">Destino específico (opcional)</label>
                    <input
                      type="text"
                      value={arrDestinoDetalle}
                      onChange={(e) => setArrDestinoDetalle(e.target.value)}
                      placeholder="Si se deja vacío se arma según tipo de explotación"
                      className="input-campo"
                    />
                  </div>
                </div>

                <div>
                  <label className="etiqueta-campo">Linderos (Norte, Sur, Este, Oeste — opcional)</label>
                  <input
                    type="text"
                    value={arrLinderos}
                    onChange={(e) => setArrLinderos(e.target.value)}
                    placeholder="Ej: Al Norte con..., al Sur con..., al Este con..., al Oeste con..."
                    className="input-campo"
                  />
                </div>
              </>
            ) : (
              <div className="space-y-4">
                <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
                  <div className="md:col-span-2">
                    <label className="etiqueta-campo">Ubicación / Paraje del campo *</label>
                    <input
                      type="text"
                      required
                      value={arrUbicacionCampo}
                      onChange={(e) => setArrUbicacionCampo(e.target.value)}
                      placeholder="Ej: Paraje San José, Primera Sección del Departamento de Lavalle, Provincia de Corrientes"
                      className="input-campo"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">Superficie (Hectáreas) *</label>
                    <input
                      type="number"
                      required
                      min={0.1}
                      step="0.01"
                      value={arrHectareas}
                      onChange={(e) => setArrHectareas(Number(e.target.value))}
                      className="input-campo font-bold"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">Plazo (en años) *</label>
                    <input
                      type="number"
                      required
                      min={1}
                      max={30}
                      value={arrPlazoAnios}
                      onChange={(e) => setArrPlazoAnios(Number(e.target.value))}
                      className="input-campo font-bold"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                  <div>
                    <label className="etiqueta-campo">Adrema (opcional)</label>
                    <input
                      type="text"
                      value={arrAdrema}
                      onChange={(e) => setArrAdrema(e.target.value)}
                      placeholder="Ej: L1-1184-3"
                      className="input-campo"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">Mensura / Parcela (opcional)</label>
                    <input
                      type="text"
                      value={arrMensuraParcela}
                      onChange={(e) => setArrMensuraParcela(e.target.value)}
                      placeholder="Ej: Duplicado de Mensura N° 4.229-H, Parcela D"
                      className="input-campo"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">Superficie exacta en texto (opcional)</label>
                    <input
                      type="text"
                      value={arrSuperficieTexto}
                      onChange={(e) => setArrSuperficieTexto(e.target.value)}
                      placeholder="Solo si tiene áreas/centiáreas o 2 fracciones"
                      className="input-campo"
                    />
                  </div>
                </div>
              </div>
            )}

            {/* Precio del arrendamiento + Retención DGR 1% */}
            <div className="space-y-4 rounded-xl border border-emerald-200 bg-emerald-50/50 p-4 dark:border-emerald-900 dark:bg-emerald-950/30">
              <div>
                <label className="etiqueta-campo text-emerald-900 dark:text-emerald-300">
                  Modalidad de precio del arrendamiento
                </label>
                <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
                  {(
                    [
                      ['pesos_anual', 'Pesos por año'],
                      ['pesos_mensual', 'Pesos por mes'],
                      ['kg_novillo', 'Kg Novillo / ha / mes'],
                      ['litros_gasoil', 'Litros Gasoil / ha / año'],
                    ] as ['pesos_anual' | 'pesos_mensual' | 'kg_novillo' | 'litros_gasoil', string][]
                  ).map(([mod, lbl]) => (
                    <button
                      key={mod}
                      type="button"
                      onClick={() => {
                        setArrModalidadPrecio(mod)
                        if (mod === 'kg_novillo' && arrCantidadUnidad > 20) setArrCantidadUnidad(1)
                        if (mod === 'litros_gasoil' && arrCantidadUnidad < 50) setArrCantidadUnidad(1000)
                      }}
                      className={`rounded-xl border-2 px-3 py-2.5 text-sm font-bold transition ${
                        arrModalidadPrecio === mod
                          ? 'border-emerald-600 bg-emerald-600 text-white dark:border-emerald-500 dark:bg-emerald-600'
                          : 'border-slate-200 bg-white text-slate-700 hover:border-emerald-300 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                      }`}
                    >
                      {lbl}
                    </button>
                  ))}
                </div>
              </div>

              {(arrModalidadPrecio === 'pesos_anual' || arrModalidadPrecio === 'pesos_mensual') && (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
                  <div>
                    <label className="etiqueta-campo">
                      {arrModalidadPrecio === 'pesos_anual' ? 'Monto anual inicial ($) *' : 'Monto mensual inicial ($) *'}
                    </label>
                    <input
                      type="number"
                      required
                      min={1}
                      value={arrMontoPesos}
                      onChange={(e) => setArrMontoPesos(Number(e.target.value))}
                      className="input-campo font-bold"
                    />
                  </div>
                  {(mostrarCamposContrato || arrModalidadPrecio === 'pesos_anual') && (
                    <div>
                      <label className="etiqueta-campo">Ajuste de precio</label>
                      <select
                        value={arrAjusteIndice}
                        onChange={(e) => setArrAjusteIndice(e.target.value)}
                        className="input-campo"
                      >
                        <option value="IPC">IPC (Inflación INDEC)</option>
                        <option value="ICL">ICL (Índice BCRA)</option>
                        <option value="PORCENTAJE_FIJO">Porcentaje fijo anual</option>
                        <option value="SIN_AUMENTO">Sin aumento (precio fijo)</option>
                      </select>
                    </div>
                  )}

                  {(mostrarCamposContrato || arrModalidadPrecio === 'pesos_anual') &&
                    arrAjusteIndice === 'PORCENTAJE_FIJO' && (
                      <div>
                        <label className="etiqueta-campo">Porcentaje de aumento (%) *</label>
                        <input
                          type="number"
                          required
                          min={0.01}
                          max={500}
                          step="any"
                          value={arrPorcentajeFijo}
                          onChange={(e) => setArrPorcentajeFijo(Number(e.target.value))}
                          className="input-campo font-bold"
                        />
                      </div>
                    )}

                  {mostrarCamposContrato &&
                    (arrModalidadPrecio === 'pesos_anual' ? (
                      <div>
                        <label className="etiqueta-campo">Mes de pago anual (opcional)</label>
                        <input
                          type="text"
                          value={arrMesPagoAnual}
                          onChange={(e) => setArrMesPagoAnual(e.target.value)}
                          placeholder="Ej: MARZO, NOVIEMBRE"
                          className="input-campo uppercase"
                        />
                      </div>
                    ) : (
                      arrAjusteIndice !== 'SIN_AUMENTO' && (
                        <div>
                          <label className="etiqueta-campo">Ajuste cada (meses)</label>
                          <select
                            value={arrAjusteCadaMeses}
                            onChange={(e) => setArrAjusteCadaMeses(Number(e.target.value))}
                            className="input-campo"
                          >
                            <option value={3}>Cada 3 meses</option>
                            <option value={6}>Cada 6 meses</option>
                            <option value={12}>Cada 12 meses (Anual)</option>
                          </select>
                        </div>
                      )
                    ))}

                  <div>
                    <label className="etiqueta-campo flex items-center justify-between">
                      <span>Retención D.G.R. (1%)</span>
                      {arrSelladoManual && (
                        <button
                          type="button"
                          onClick={() => {
                            setArrSelladoManual(false)
                            setArrSelladoDgr(resumenArrendamiento.retencionDgr)
                          }}
                          className="text-xs font-bold text-notaria-600 hover:underline dark:text-sky-400"
                        >
                          Recalcular 1%
                        </button>
                      )}
                    </label>
                    <input
                      type="number"
                      min={0}
                      step="0.01"
                      value={arrSelladoDgr}
                      onChange={(e) => {
                        setArrSelladoManual(true)
                        setArrSelladoDgr(Number(e.target.value))
                      }}
                      className="input-campo font-bold text-emerald-800 dark:text-emerald-300"
                    />
                  </div>
                </div>
              )}

              {(arrModalidadPrecio === 'kg_novillo' || arrModalidadPrecio === 'litros_gasoil') && (
                <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
                  <div>
                    <label className="etiqueta-campo">
                      {arrModalidadPrecio === 'kg_novillo'
                        ? 'Kg de novillo por ha / mes *'
                        : 'Litros de gasoil por ha / año *'}
                    </label>
                    <input
                      type="number"
                      required
                      min={0.1}
                      step="0.1"
                      value={arrCantidadUnidad}
                      onChange={(e) => setArrCantidadUnidad(Number(e.target.value))}
                      className="input-campo font-bold"
                    />
                  </div>
                  <div>
                    <label className="etiqueta-campo">
                      {arrModalidadPrecio === 'kg_novillo'
                        ? 'Precio ref. kg novillo ($ — para sellado)'
                        : 'Precio ref. litro gasoil ($ — para sellado)'}
                    </label>
                    <input
                      type="number"
                      min={0}
                      step="0.01"
                      value={arrPrecioRefUnidad}
                      onChange={(e) => setArrPrecioRefUnidad(Number(e.target.value))}
                      placeholder="Ej: 2500"
                      className="input-campo font-bold"
                    />
                  </div>
                  {arrModalidadPrecio === 'litros_gasoil' && (
                    <div>
                      <label className="etiqueta-campo">Combustible de referencia</label>
                      <input
                        type="text"
                        value={arrProductoRef}
                        onChange={(e) => setArrProductoRef(e.target.value)}
                        placeholder="SHELL V-POWER DIESEL"
                        className="input-campo"
                      />
                    </div>
                  )}
                  <div>
                    <label className="etiqueta-campo flex items-center justify-between">
                      <span>Retención D.G.R. (1%)</span>
                      {arrSelladoManual && (
                        <button
                          type="button"
                          onClick={() => {
                            setArrSelladoManual(false)
                            setArrSelladoDgr(resumenArrendamiento.retencionDgr)
                          }}
                          className="text-xs font-bold text-notaria-600 hover:underline dark:text-sky-400"
                        >
                          Recalcular 1%
                        </button>
                      )}
                    </label>
                    <input
                      type="number"
                      min={0}
                      step="0.01"
                      value={arrSelladoDgr}
                      onChange={(e) => {
                        setArrSelladoManual(true)
                        setArrSelladoDgr(Number(e.target.value))
                      }}
                      className="input-campo font-bold text-emerald-800 dark:text-emerald-300"
                    />
                  </div>
                </div>
              )}

              {/* Resumen en vivo de total y 1% DGR */}
              <div className="rounded-xl border border-emerald-200 bg-white p-3.5 text-sm dark:border-slate-700 dark:bg-slate-900">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-slate-700 dark:text-slate-300">
                    Monto total estimado del contrato:{' '}
                    <strong className="text-slate-900 dark:text-white">
                      {formatearPesosAR(resumenArrendamiento.totalContrato)}
                    </strong>
                  </span>
                  <span className="rounded-lg bg-emerald-100 px-3 py-1 font-bold text-emerald-900 dark:bg-emerald-900/60 dark:text-emerald-300">
                    Retención D.G.R. automática (1%): {formatearPesosAR(resumenArrendamiento.retencionDgr)}
                  </span>
                </div>
                {mostrarCamposContrato && resumenArrendamiento.tramos.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-2 border-t border-slate-100 pt-2 dark:border-slate-800">
                    {resumenArrendamiento.tramos.map((t, i) => (
                      <span
                        key={i}
                        className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Opciones específicas del contrato rural */}
            <div className="flex flex-wrap gap-5">
              {mostrarCamposContrato && (
                <>
                  <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-300">
                    <input
                      type="checkbox"
                      checked={arrAbonaPrimerPeriodo}
                      onChange={(e) => setArrAbonaPrimerPeriodo(e.target.checked)}
                      className="h-4 w-4 rounded"
                    />
                    Abona el primer período en este acto (sirve de recibo)
                  </label>
                  {arrTipoExplotacion !== 'ganadera' && (
                    <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-300">
                      <input
                        type="checkbox"
                        checked={arrPermitePerforaciones}
                        onChange={(e) => setArrPermitePerforaciones(e.target.checked)}
                        className="h-4 w-4 rounded"
                      />
                      Autoriza perforaciones de agua y tendaleros plásticos
                    </label>
                  )}
                  <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-300">
                    <input
                      type="checkbox"
                      checked={arrIncluyeBajadaLuz}
                      onChange={(e) => setArrIncluyeBajadaLuz(e.target.checked)}
                      className="h-4 w-4 rounded"
                    />
                    Bajada de medidor de luz (D.P.E.C.) a cargo del arrendatario
                  </label>
                </>
              )}
              <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-300">
                <input
                  type="checkbox"
                  checked={arrSelladoYaPagado}
                  onChange={(e) => setArrSelladoYaPagado(e.target.checked)}
                  className="h-4 w-4 rounded"
                />
                Impuesto de sellos: se adjunta comprobante de pago
              </label>
            </div>

            {mostrarCamposContrato && (
              <div>
                <label className="etiqueta-campo">
                  Cláusulas adicionales opcionales (podés agregar una o más, una por párrafo)
                </label>
                <textarea
                  rows={3}
                  value={arrClausulaExtra}
                  onChange={(e) => setArrClausulaExtra(e.target.value)}
                  placeholder="Ej: La parte arrendadora facilita una electrobomba sumergible que deberá devolverse en funcionamiento..."
                  className="input-campo"
                />
              </div>
            )}
          </div>
        )}

        {tipo === 'cartilla_ingreso' && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div>
                <label className="etiqueta-campo">Institución / Carrera *</label>
                <input
                  type="text"
                  required
                  value={institucion}
                  onChange={(e) => setInstitucion(e.target.value)}
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">Promoción</label>
                <input
                  type="text"
                  value={promocionTexto}
                  onChange={(e) => setPromocionTexto(e.target.value)}
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">Año de ingreso</label>
                <input
                  type="number"
                  value={anioIngreso}
                  onChange={(e) => setAnioIngreso(Number(e.target.value))}
                  className="input-campo"
                />
              </div>
            </div>

            <div>
              <label className="etiqueta-campo">
                Texto personalizado del documento (dejar vacío para usar el texto estándar de Policía)
              </label>
              <input
                type="text"
                value={descripcionCartilla}
                onChange={(e) => setDescripcionCartilla(e.target.value)}
                placeholder="Opcional: ej. Ficha de Inscripción Ingreso Universitario UNNE..."
                className="input-campo"
              />
            </div>

            <div className="flex flex-wrap gap-6 rounded-xl border border-amber-200 bg-amber-50 p-4 dark:border-amber-800 dark:bg-amber-950/40">
              <label className="flex cursor-pointer items-center gap-2.5 text-base font-bold text-amber-950 dark:text-amber-200">
                <input
                  type="checkbox"
                  checked={esMenorConAutorizacion}
                  onChange={(e) => toggleMenorCartilla(e.target.checked)}
                  className="h-5 w-5 rounded"
                />
                El solicitante es menor de edad (firma madre/padre autorizando)
              </label>
              {esMenorConAutorizacion && (
                <label className="flex cursor-pointer items-center gap-2.5 text-base font-semibold text-amber-900">
                  <input
                    type="checkbox"
                    checked={generarAutorizacionDocx}
                    onChange={(e) => setGenerarAutorizacionDocx(e.target.checked)}
                    className="h-5 w-5 rounded"
                  />
                  Generar también el documento de Autorización en Word
                </label>
              )}
            </div>
          </div>
        )}

        {(tipo === 'autorizacion' || tipo === 'boleto_otro') && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label className="etiqueta-campo">Título corto (para el Índice del Libro) *</label>
                <input
                  type="text"
                  required
                  value={tituloOtro}
                  onChange={(e) => setTituloOtro(e.target.value)}
                  placeholder="Ej: Autorización para conducir / Boleto de Compraventa"
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">Cargas fiscales</label>
                <input
                  type="text"
                  value={cargasOtro}
                  onChange={(e) => setCargasOtro(e.target.value)}
                  className="input-campo"
                />
              </div>
            </div>
            <div>
              <label className="etiqueta-campo">
                Documento en el que ponen la firma ("Habiendo puesto en mi presencia la/s firma/s en...") *
              </label>
              <textarea
                rows={3}
                required
                value={descripcionOtro}
                onChange={(e) => setDescripcionOtro(e.target.value)}
                placeholder="Ej: Autorización para conducir el vehículo marca..., dominio..., otorgada a favor de..."
                className="input-campo"
              />
            </div>
            <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-300">
              <input
                type="checkbox"
                checked={blancosOtro}
                onChange={(e) => setBlancosOtro(e.target.checked)}
                className="h-4 w-4 rounded"
              />
              El documento contiene datos en blanco
            </label>
          </div>
        )}
      </div>

      {/* Paso 3: Comparecientes */}
      <div className="tarjeta space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm font-bold uppercase tracking-wider text-notaria-600 dark:text-sky-400">
            Paso 3 · Personas que firman ({comparecientes.length})
          </div>
          <div className="flex gap-2">
            {(tipo === 'locacion_vivienda' || tipo === 'locacion_comercial') && (
              <button type="button" onClick={toggleGarante} className="btn-secundario text-sm">
                <Plus className="h-4 w-4" />
                {comparecientes.length >= 3 ? 'Quitar Garante' : 'Agregar Garante'}
              </button>
            )}
            <button
              type="button"
              onClick={() =>
                setComparecientes([
                  ...comparecientes,
                  { persona: personaVacia(), rol: 'FIRMANTE', articulo_306: 'b', es_menor: false },
                ])
              }
              className="btn-secundario text-sm"
            >
              <Plus className="h-4 w-4" />
              Agregar otra persona
            </button>
          </div>
        </div>

        <div className="space-y-4">
          {comparecientes.map((comp, idx) => (
            <PersonaFormCard
              key={idx}
              titulo={`Persona ${idx + 1}: ${comp.rol || 'FIRMANTE'}`}
              valor={comp}
              personasAgenda={personas}
              puedeEliminar={comparecientes.length > 1}
              mostrarCamposMenor={tipo === 'cartilla_ingreso' && esMenorConAutorizacion}
              mostrarCampoGarante={mostrarCamposContrato && comp.rol.toUpperCase() === 'GARANTE'}
              onChange={(nuevo) => {
                const copia = [...comparecientes]
                copia[idx] = nuevo
                setComparecientes(copia)
              }}
              onEliminar={() => setComparecientes(comparecientes.filter((_, i) => i !== idx))}
            />
          ))}
        </div>

        <div>
          <label className="etiqueta-campo">Observaciones adicionales (opcional)</label>
          <input
            type="text"
            value={observacionesAdicionales}
            onChange={(e) => setObservacionesAdicionales(e.target.value)}
            placeholder="Si necesitás agregar alguna aclaración extra al final de Observaciones..."
            className="input-campo"
          />
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-300 bg-rose-50 px-5 py-4 font-semibold text-rose-800">
          {error}
        </div>
      )}

      {actaEditando && documentosEditables.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-100/80 px-4 py-3 text-sm dark:border-slate-700 dark:bg-slate-900">
          <div>
            <span className="font-bold text-emerald-700 dark:text-emerald-400">Se regenerará: </span>
            <span className="text-slate-700 dark:text-slate-200">
              {tiposSeleccionadosVisibles.length > 0
                ? tiposSeleccionadosVisibles.map((d) => d.etiqueta).join(', ')
                : 'Ningún archivo Word (solo se guardan los datos)'}
            </span>
          </div>
          {tiposConservadosVisibles.length > 0 && (
            <div>
              <span className="font-bold text-amber-700 dark:text-amber-400">Sin tocar: </span>
              <span className="text-slate-600 dark:text-slate-400">
                {tiposConservadosVisibles.map((d) => d.etiqueta).join(', ')}
              </span>
            </div>
          )}
        </div>
      )}

      <div className="flex justify-end gap-3">
        {actaEditando && onCancelarEdicion && (
          <button type="button" onClick={onCancelarEdicion} className="btn-secundario px-6 py-4 text-base">
            Cancelar
          </button>
        )}
        <button type="submit" disabled={enviando} className="btn-exito px-8 py-4 text-lg">
          <FilePlus2 className="h-6 w-6" />
          {textoBotonGuardar}
        </button>
      </div>
    </form>
  )
}
