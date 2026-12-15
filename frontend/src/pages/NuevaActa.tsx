import React, { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  ExternalLink,
  FilePlus2,
  Plus,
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
  config: ConfiguracionSistema | null
  correlativo: CorrelativoSugerido | null
  personas: Persona[]
  inmuebles: Inmueble[]
  onActaCreada: (acta: Acta) => void
  onCancelarEdicion?: () => void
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
  if (tipo === 'cartilla_ingreso') {
    if (esMenor) return [vacio('AUTORIZANTE'), vacio('SOLICITANTE', true)]
    return [vacio('SOLICITANTE')]
  }
  return [vacio('FIRMANTE')]
}

export const NuevaActa: React.FC<NuevaActaProps> = ({
  tipoInicial,
  actaEditando = null,
  config,
  correlativo,
  personas,
  inmuebles,
  onActaCreada,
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

  useEffect(() => {
    if (actaEditando) {
      setTipo(actaEditando.tipo)
      setNumeroActa(actaEditando.numero_acta)
      setLibro(actaEditando.libro)
      setFecha(actaEditando.fecha)
      setFolioActuacion(actaEditando.folio_actuacion)
      setEjemplares(actaEditando.ejemplares)
      setComparecientes(
        actaEditando.comparecientes.map((c) => ({
          ...c,
          persona: { ...personaVacia(), ...c.persona },
        })),
      )
      setObservacionesAdicionales(actaEditando.observaciones_adicionales || '')
      setActaGenerada(null)
      setError(null)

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

    setTipo(tipoInicial)
    setComparecientes(crearComparecientesIniciales(tipoInicial))
    setActaGenerada(null)
    if (tipoInicial === 'locacion_comercial') {
      setDestino('LOCAL COMERCIAL')
    } else if (tipoInicial === 'locacion_vivienda' || tipoInicial === 'comodato') {
      setDestino('VIVIENDA FAMILIAR')
    }
  }, [tipoInicial, actaEditando])

  useEffect(() => {
    if (correlativo && !actaEditando) {
      setNumeroActa(correlativo.proximo_numero_acta)
      setLibro(correlativo.libro)
      setFolioActuacion(correlativo.folio_actuacion_sugerido)
    }
  }, [correlativo, actaEditando])

  const cambiarTipo = (nuevoTipo: TipoActa) => {
    setTipo(nuevoTipo)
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
    setDireccionInmueble(inm.direccion)
    setLocalidadInmueble(inm.localidad || 'Santa Lucía')
    setAdrema(inm.adrema || '')
    setManzanaLote(inm.manzana_lote || '')
    setDescripcionAmbientes(inm.descripcion_ambientes || '')
    setInventarioMuebles(inm.inventario_muebles || '')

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
          destino,
          plazo_meses: Number(plazoMeses),
          fecha_inicio: fechaInicio,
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
        ? await api.actualizarActa(actaEditando.id, payload)
        : await api.crearActa(payload)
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

  // Pantalla de éxito con todos los archivos generados listos para abrir en Word
  if (actaGenerada) {
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border-2 border-emerald-300 bg-emerald-50 p-7 dark:border-emerald-700 dark:bg-emerald-950/40">
          <div className="flex items-start gap-4">
            <CheckCircle2 className="h-10 w-10 shrink-0 text-emerald-600 dark:text-emerald-400" />
            <div>
              <h2 className="text-2xl font-extrabold text-emerald-950 dark:text-emerald-200">
                ¡Listo! Acta N° {actaGenerada.numero_acta} (Libro {actaGenerada.libro}) generada
              </h2>
              <p className="mt-1 text-base text-emerald-900 dark:text-emerald-300">
                Todos los archivos ya quedaron guardados en tu carpeta de Google Drive y el Índice del Libro se actualizó solo.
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
            Documentos listos para imprimir ({actaGenerada.archivos_generados.length})
          </h3>
          <div className="grid grid-cols-1 gap-3">
            {actaGenerada.archivos_generados.map((arch) => (
              <div
                key={arch.ruta_relativa}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-5 py-4 dark:border-slate-700 dark:bg-slate-800/70"
              >
                <div>
                  <div className="text-lg font-bold text-slate-900 dark:text-white">{arch.etiqueta}</div>
                  <div className="text-sm text-slate-500 dark:text-slate-400">{arch.nombre_archivo}</div>
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => abrirEnWord(arch.ruta_relativa)}
                    className="btn-primario"
                  >
                    <ExternalLink className="h-5 w-5" />
                    Abrir en Word
                  </button>
                  <a href={api.urlDescarga(arch.ruta_relativa)} className="btn-secundario">
                    <Download className="h-5 w-5" />
                    Descargar
                  </a>
                </div>
              </div>
            ))}
          </div>

          <div className="flex justify-end gap-3 pt-3">
            <button
              type="button"
              onClick={() => {
                setActaGenerada(null)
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

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">
            {actaEditando
              ? `Editando Acta N° ${actaEditando.numero_acta} (Libro ${actaEditando.libro})`
              : 'Nueva Acta y Documentos'}
          </h2>
          <p className="mt-1 text-base text-slate-600 dark:text-slate-400">
            {actaEditando
              ? 'Corregí lo que necesites y apretá Guardar: se regeneran automáticamente todos los archivos Word con los datos corregidos.'
              : 'Completá los 3 pasos. Las fechas en letras, el CUIL, los géneros y el Libro se completan solos.'}
          </p>
        </div>
        {actaEditando && onCancelarEdicion && (
          <button type="button" onClick={onCancelarEdicion} className="btn-secundario">
            Cancelar edición
          </button>
        )}
      </div>

      {/* Selector de tipo */}
      <div className="tarjeta">
        <div className="mb-3 text-sm font-bold uppercase tracking-wider text-notaria-600 dark:text-sky-400">
          Paso 1 · Elegí el tipo de trámite y verificá la numeración
        </div>
        <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
          {(
            [
              ['formulario_08', 'Form. 08 / 04'],
              ['comodato', 'Comodato'],
              ['locacion_vivienda', 'Loc. Vivienda'],
              ['locacion_comercial', 'Loc. Comercial'],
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
            {/* Selector de inmueble frecuente */}
            {inmuebles.length > 0 && (
              <div className="rounded-xl border border-notaria-200 bg-notaria-50/70 p-4 dark:border-sky-800 dark:bg-sky-950/30">
                <label className="etiqueta-campo text-notaria-900 dark:text-sky-300">
                  <Sparkles className="mr-1 inline h-4 w-4" />
                  ¿Es un inmueble frecuente ya guardado? (Completa dirección, Adrema, muebles y propietario)
                </label>
                <select
                  value={inmuebleId}
                  onChange={(e) => seleccionarInmuebleGuardado(e.target.value)}
                  className="input-campo"
                >
                  <option value="">— Cargar inmueble manualmente —</option>
                  {inmuebles.map((inm) => (
                    <option key={inm.id} value={inm.id}>
                      {inm.alias} ({inm.direccion})
                    </option>
                  ))}
                </select>
              </div>
            )}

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

            {tipo === 'comodato' && generarContratoDocx && !noEsDeAutoria && (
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
                        min={0.1}
                        max={500}
                        step="0.5"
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
                      className="input-campo font-bold text-emerald-800"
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
                  {resumenAlquiler.tramos.length > 0 && (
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

            <div className="flex flex-wrap gap-5">
              {tipo === 'comodato' && (
                <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700">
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
                  <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700">
                    <input
                      type="checkbox"
                      checked={selladoYaPagado}
                      onChange={(e) => setSelladoYaPagado(e.target.checked)}
                      className="h-4 w-4 rounded"
                    />
                    Impuesto de sellos: se adjunta comprobante de pago
                  </label>
                  <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700">
                    <input
                      type="checkbox"
                      checked={enVentaClausula}
                      onChange={(e) => setEnVentaClausula(e.target.checked)}
                      className="h-4 w-4 rounded"
                    />
                    Incluir cláusula de propiedad en venta
                  </label>
                </>
              )}
            </div>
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
            <label className="flex cursor-pointer items-center gap-2 text-sm font-semibold text-slate-700">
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
              mostrarCampoGarante={comp.rol.toUpperCase() === 'GARANTE'}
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

      <div className="flex justify-end gap-3">
        {actaEditando && onCancelarEdicion && (
          <button type="button" onClick={onCancelarEdicion} className="btn-secundario px-6 py-4 text-base">
            Cancelar
          </button>
        )}
        <button type="submit" disabled={enviando} className="btn-exito px-8 py-4 text-lg">
          <FilePlus2 className="h-6 w-6" />
          {enviando
            ? 'Generando documentos Word...'
            : actaEditando
              ? 'Guardar cambios y regenerar todos los Word'
              : 'Generar todos los documentos en Word'}
        </button>
      </div>
    </form>
  )
}
