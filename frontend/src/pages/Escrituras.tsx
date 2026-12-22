import React, { useMemo, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Building,
  CheckCircle2,
  Edit3,
  ExternalLink,
  FilePlus2,
  FolderOpen,
  Plus,
  RefreshCw,
  Ruler,
  Save,
  ScrollText,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react'
import { api } from '../api/client'
import { PersonaFormCard, personaVacia } from '../components/PersonaFormCard'
import type {
  ComparecienteActa,
  ConfiguracionSistema,
  CorrelativoProtocoloSugerido,
  DatosCertificadosProtocolo,
  DatosConcuerda,
  DatosDonacionCesion,
  DatosInmuebleProtocolar,
  DatosInvico,
  DatosPoder,
  EstadoExpediente,
  ExpedienteEscritura,
  ExpedienteEscrituraCreate,
  Inmueble,
  Persona,
  TipoEscritura,
} from '../types'

interface EscriturasProps {
  expedientes: ExpedienteEscritura[]
  config: ConfiguracionSistema | null
  correlativoProtocolo: CorrelativoProtocoloSugerido | null
  personas: Persona[]
  inmuebles: Inmueble[]
  onRefrescar: () => void
}

const TIPOS_ESCRITURA: { id: TipoEscritura; titulo: string; grupo: 'INVICO' | 'PARTICULAR'; desc: string }[] = [
  {
    id: 'invico_cv_simple',
    titulo: 'IN.VI.CO. — Compraventa Simple',
    grupo: 'INVICO',
    desc: 'Catastro + RPI + Escritura + Concuerda + Minuta CV + Notas Firma/Título/Cobro',
  },
  {
    id: 'invico_cv_hipoteca',
    titulo: 'IN.VI.CO. — Compraventa con Hipoteca',
    grupo: 'INVICO',
    desc: 'Paquete doble: 2 Concuerdas + 2 Minutas (Dominio CV e Hipoteca 1er Grado)',
  },
  {
    id: 'invico_cancelacion_hipoteca',
    titulo: 'IN.VI.CO. — Cancelación de Hipoteca',
    grupo: 'INVICO',
    desc: 'Levantamiento de garantía + Concuerda + Minuta Cancelación + Notas',
  },
  {
    id: 'donacion_simple',
    titulo: 'Donación Simple / c/ Usufructo',
    grupo: 'PARTICULAR',
    desc: 'Con asentimiento conyugal opcional + Catastro + RPI + Minuta Donación',
  },
  {
    id: 'cesion_derechos',
    titulo: 'Cesión de Derechos Posesorios / Hered.',
    grupo: 'PARTICULAR',
    desc: 'Gratuita u onerosa (Art. 1901 CCCN) + Concuerda',
  },
  {
    id: 'poder_general',
    titulo: 'Poder General Judicial / Admin.',
    grupo: 'PARTICULAR',
    desc: 'Facultades procesales completas + Concuerda',
  },
  {
    id: 'poder_especial',
    titulo: 'Poder Especial Judicial / Admin.',
    grupo: 'PARTICULAR',
    desc: 'Para juicio o expediente determinado + Concuerda',
  },
]

const ESTADOS_META: {
  id: EstadoExpediente
  etiqueta: string
  corto: string
  claseBadge: string
  claseCard: string
}[] = [
  {
    id: 'pendiente_docs',
    etiqueta: 'Falta Adrema / Resolución',
    corto: 'Pendiente docs',
    claseBadge: 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300',
    claseCard: 'border-amber-200 dark:border-amber-800/70',
  },
  {
    id: 'certificados_pedidos',
    etiqueta: 'Certificados Pedidos',
    corto: 'Certif. pedidos',
    claseBadge: 'bg-sky-100 text-sky-800 dark:bg-sky-950/70 dark:text-sky-300',
    claseCard: 'border-sky-200 dark:border-sky-800/70',
  },
  {
    id: 'lista_para_firma',
    etiqueta: 'Lista para Firma',
    corto: 'Para firma',
    claseBadge: 'bg-indigo-100 text-indigo-800 dark:bg-indigo-950/70 dark:text-indigo-300',
    claseCard: 'border-indigo-200 dark:border-indigo-800/70',
  },
  {
    id: 'firmada_en_rpi',
    etiqueta: 'Firmada / En RPI',
    corto: 'En RPI',
    claseBadge: 'bg-purple-100 text-purple-800 dark:bg-purple-950/70 dark:text-purple-300',
    claseCard: 'border-purple-200 dark:border-purple-800/70',
  },
  {
    id: 'inscripta_terminada',
    etiqueta: 'Inscripta / Terminada',
    corto: 'Terminada',
    claseBadge: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300',
    claseCard: 'border-emerald-200 dark:border-emerald-800/70',
  },
  {
    id: 'devuelta_invico',
    etiqueta: 'Devuelta a IN.VI.CO.',
    corto: 'Devuelta',
    claseBadge: 'bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300',
    claseCard: 'border-rose-200 dark:border-rose-800/70',
  },
]

const DOCS_POR_TIPO: Record<TipoEscritura, { id: string; etiqueta: string }[]> = {
  invico_cv_simple: [
    { id: 'certificado_catastro', etiqueta: 'Pedido Catastro' },
    { id: 'certificado_rpi', etiqueta: 'Pedido RPI' },
    { id: 'escritura_matriz', etiqueta: 'Escritura Matriz' },
    { id: 'concuerda', etiqueta: 'Concuerda / Testimonio' },
    { id: 'minuta_rpi', etiqueta: 'Minuta Dominio CV (RPI)' },
    { id: 'nota_invico_firma', etiqueta: 'Nota IN.VI.CO. Firma (duplicada)' },
    { id: 'nota_invico_entrega_titulo', etiqueta: 'Nota IN.VI.CO. Entrega Título' },
    { id: 'nota_invico_cobro', etiqueta: 'Notas Cobro Honorarios (CBU)' },
    { id: 'nota_invico_devolucion', etiqueta: 'Nota IN.VI.CO. Devolución' },
  ],
  invico_cv_hipoteca: [
    { id: 'certificado_catastro', etiqueta: 'Pedido Catastro' },
    { id: 'certificado_rpi', etiqueta: 'Pedido RPI (Dominio + Inhibiciones)' },
    { id: 'escritura_matriz', etiqueta: 'Escritura Matriz (CV + Hipoteca)' },
    { id: 'concuerda', etiqueta: 'Concuerda Compraventa' },
    { id: 'concuerda_hipoteca', etiqueta: 'Concuerda Hipoteca' },
    { id: 'minuta_rpi', etiqueta: 'Minuta Dominio CV (RPI)' },
    { id: 'minuta_hipoteca', etiqueta: 'Minuta Hipoteca 1er Grado (RPI)' },
    { id: 'nota_invico_firma', etiqueta: 'Nota IN.VI.CO. Firma (duplicada)' },
    { id: 'nota_invico_entrega_titulo', etiqueta: 'Nota IN.VI.CO. Entrega Título' },
    { id: 'nota_invico_cobro', etiqueta: 'Notas Cobro Honorarios (CBU)' },
    { id: 'nota_invico_devolucion', etiqueta: 'Nota IN.VI.CO. Devolución' },
  ],
  invico_cancelacion_hipoteca: [
    { id: 'escritura_matriz', etiqueta: 'Escritura Matriz (Cancelación)' },
    { id: 'concuerda', etiqueta: 'Concuerda / Testimonio' },
    { id: 'minuta_rpi', etiqueta: 'Minuta Cancelación (RPI)' },
    { id: 'nota_invico_firma', etiqueta: 'Nota IN.VI.CO. Firma (duplicada)' },
    { id: 'nota_invico_entrega_titulo', etiqueta: 'Nota IN.VI.CO. Entrega Título' },
    { id: 'nota_invico_cobro', etiqueta: 'Notas Cobro Honorarios (CBU)' },
    { id: 'nota_invico_devolucion', etiqueta: 'Nota IN.VI.CO. Devolución' },
  ],
  donacion_simple: [
    { id: 'certificado_catastro', etiqueta: 'Pedido Catastro' },
    { id: 'certificado_rpi', etiqueta: 'Pedido RPI' },
    { id: 'escritura_matriz', etiqueta: 'Escritura Matriz (Donación)' },
    { id: 'concuerda', etiqueta: 'Concuerda / Testimonio' },
    { id: 'minuta_rpi', etiqueta: 'Minuta Donación (RPI)' },
  ],
  cesion_derechos: [
    { id: 'escritura_matriz', etiqueta: 'Escritura Matriz (Cesión)' },
    { id: 'concuerda', etiqueta: 'Concuerda / Testimonio' },
  ],
  poder_general: [
    { id: 'escritura_matriz', etiqueta: 'Escritura Matriz (Poder General)' },
    { id: 'concuerda', etiqueta: 'Concuerda / Testimonio' },
  ],
  poder_especial: [
    { id: 'escritura_matriz', etiqueta: 'Escritura Matriz (Poder Especial)' },
    { id: 'concuerda', etiqueta: 'Concuerda / Testimonio' },
  ],
}

const esTipoInvico = (t: TipoEscritura) =>
  t === 'invico_cv_simple' || t === 'invico_cv_hipoteca' || t === 'invico_cancelacion_hipoteca'

const esTipoPoder = (t: TipoEscritura) => t === 'poder_general' || t === 'poder_especial'

const hoyIso = () => new Date().toISOString().slice(0, 10)

const comparecienteVacio = (rol: string): ComparecienteActa => ({
  persona_id: null,
  persona: personaVacia(),
  rol,
  articulo_306: 'b',
  es_menor: false,
})

const inmuebleVacio = (): DatosInmuebleProtocolar => ({
  inmueble_id: null,
  localidad: 'Santa Lucía',
  departamento: 'Lavalle',
  provincia: 'Corrientes',
  barrio: '',
  manzana: '',
  casa_numero: '',
  lote_parcela: '',
  plano_mensura: '',
  agrimensor: '',
  fecha_inscripcion_catastro: '',
  frente_m: null,
  fondo_m: null,
  contrafrente_m: null,
  contrafondo_m: null,
  calle_frente: '',
  medidas_texto: '',
  superficie_m2: null,
  superficie_texto: '',
  lindero_norte: '',
  lindero_sur: '',
  lindero_este: '',
  lindero_oeste: '',
  linderos_texto: '',
  matricula_rpi: '',
  departamento_rpi: 'Lavalle',
  anio_inscripcion_rpi: '',
  en_mayor_extension: true,
  adrema: '',
  nomenclatura_catastral: '',
  valuacion_fiscal: null,
  antecedente_dominio: '',
  descripcion_ubicacion_custom: '',
})

const invicoVacio = (): DatosInvico => ({
  numero_expediente: '',
  cantidad_fojas_expediente: null,
  numero_resolucion: '',
  fecha_resolucion: '',
  numero_minuta: '',
  fecha_minuta: '',
  precio_total: null,
  mes_valores_precio: '',
  plazo_anios: 29,
  cantidad_cuotas: 350,
  valor_cuota_actual: null,
  interes_anual: 12,
  interes_punitorio: 25,
  escritura_antecedente_numero: null,
  escritura_antecedente_fecha: '',
  escritura_antecedente_escribano: '',
  fecha_inscripcion_hipoteca: '',
  motivo_devolucion: '',
})

const certificadosVacio = (zona = '4'): DatosCertificadosProtocolo => ({
  fecha_pedido_catastro: hoyIso(),
  zona_catastro: zona,
  fecha_pedido_rpi: hoyIso(),
  numero_certificado_rpi: '',
  numero_certificado_rpi_2: '',
  fecha_certificado_rpi: '',
  escritura_agregado_certificados: null,
  dias_vigencia_rpi: 30,
})

const concuerdaVacia = (): DatosConcuerda => ({
  folios_protocolo: '',
  numero_testimonio: 'Primer',
  fojas_testimonio: '',
  cantidad_fojas_testimonio: 3,
  fojas_testimonio_hipoteca: '',
  cantidad_fojas_testimonio_hipoteca: 3,
  fecha_expedicion: hoyIso(),
  destinatario_custom: '',
})

const poderVacio = (): DatosPoder => ({
  apoderado_tratamiento: 'la Doctora',
  apoderado_nombre: '',
  apoderado_dni: '',
  apoderado_cuit: '',
  apoderado_domicilio: '',
  apoderado_matricula: '',
  caratula_expediente: '',
  numero_expediente_judicial: '',
  juzgado: '',
  facultades_extra: '',
})

const donacionCesionVacia = (): DatosDonacionCesion => ({
  es_gratuita: true,
  monto_precio: null,
  con_asentimiento_conyugal: false,
  conyuge_asentimiento: null,
  con_reserva_usufructo: false,
  es_cesion_hereditaria: false,
  anios_posesion: 30,
  clausula_extra: '',
})

function docsDefectoParaTipo(t: TipoEscritura): string[] {
  return DOCS_POR_TIPO[t].map((d) => d.id).filter((id) => id !== 'nota_invico_devolucion')
}

export const Escrituras: React.FC<EscriturasProps> = ({
  expedientes,
  config,
  correlativoProtocolo,
  personas,
  inmuebles,
  onRefrescar,
}) => {
  const anioActual = config?.anio_protocolo_actual ?? new Date().getFullYear()

  // Estado de vista: tablero vs formulario
  const [modo, setModo] = useState<'tablero' | 'formulario'>('tablero')
  const [editandoId, setEditandoId] = useState<string | null>(null)
  const [resultado, setResultado] = useState<ExpedienteEscritura | null>(null)

  // Filtros del tablero
  const [filtroEstado, setFiltroEstado] = useState<string>('todos')
  const [filtroTipo, setFiltroTipo] = useState<string>('todos')
  const [filtroAnio, setFiltroAnio] = useState<number>(anioActual)
  const [busqueda, setBusqueda] = useState('')
  const [generandoIndice, setGenerandoIndice] = useState(false)

  // Campos del formulario
  const [tipo, setTipo] = useState<TipoEscritura>('invico_cv_simple')
  const [estado, setEstado] = useState<EstadoExpediente>('certificados_pedidos')
  const [anioProto, setAnioProto] = useState<number>(anioActual)
  const [numEscritura, setNumEscritura] = useState<string>('')
  const [fechaEscritura, setFechaEscritura] = useState<string>(hoyIso())
  const [otorgantes, setOtorgantes] = useState<ComparecienteActa[]>([])
  const [beneficiarios, setBeneficiarios] = useState<ComparecienteActa[]>([comparecienteVacio('COMPRADOR')])
  const [datosInmueble, setDatosInmueble] = useState<DatosInmuebleProtocolar>(inmuebleVacio())
  const [datosInvico, setDatosInvico] = useState<DatosInvico>(invicoVacio())
  const [datosCert, setDatosCert] = useState<DatosCertificadosProtocolo>(
    certificadosVacio(config?.catastro_zona_defecto || '4'),
  )
  const [datosConc, setDatosConc] = useState<DatosConcuerda>(concuerdaVacia())
  const [datosPoder, setDatosPoder] = useState<DatosPoder>(poderVacio())
  const [datosDonCes, setDatosDonCes] = useState<DatosDonacionCesion>(donacionCesionVacia())
  const [notasInternas, setNotasInternas] = useState('')
  const [docsSeleccionados, setDocsSeleccionados] = useState<string[]>(docsDefectoParaTipo('invico_cv_simple'))
  const [guardando, setGuardando] = useState(false)
  const [errorForm, setErrorForm] = useState<string | null>(null)
  const [calculandoMedidas, setCalculandoMedidas] = useState(false)

  const aniosDisponibles = useMemo(() => {
    const setA = new Set<number>([anioActual])
    expedientes.forEach((e) => setA.add(e.anio_protocolo))
    return Array.from(setA).sort((a, b) => b - a)
  }, [expedientes, anioActual])

  const conteoEstados = useMemo(() => {
    const mapa: Record<string, number> = {}
    ESTADOS_META.forEach((e) => {
      mapa[e.id] = 0
    })
    expedientes
      .filter((e) => e.anio_protocolo === filtroAnio)
      .forEach((e) => {
        mapa[e.estado] = (mapa[e.estado] || 0) + 1
      })
    return mapa
  }, [expedientes, filtroAnio])

  const expedientesFiltrados = useMemo(() => {
    const q = busqueda.trim().toLowerCase()
    return expedientes.filter((e) => {
      if (e.anio_protocolo !== filtroAnio) return false
      if (filtroEstado !== 'todos' && e.estado !== filtroEstado) return false
      if (filtroTipo !== 'todos' && e.tipo !== filtroTipo) return false
      if (q) {
        const blob = `${e.numero_escritura ?? ''} ${e.resumen_otorgante} ${e.resumen_a_favor_de} ${e.resumen_objeto} ${e.datos_invico?.numero_expediente ?? ''} ${e.datos_inmueble?.adrema ?? ''} ${e.datos_inmueble?.localidad ?? ''} ${e.notas_internas ?? ''}`.toLowerCase()
        if (!blob.includes(q)) return false
      }
      return true
    })
  }, [expedientes, filtroAnio, filtroEstado, filtroTipo, busqueda])

  const iniciarNuevo = (tipoInicial: TipoEscritura = 'invico_cv_simple') => {
    setEditandoId(null)
    setResultado(null)
    setErrorForm(null)
    setTipo(tipoInicial)
    setEstado(esTipoInvico(tipoInicial) ? 'certificados_pedidos' : 'lista_para_firma')
    setAnioProto(anioActual)
    setNumEscritura(correlativoProtocolo ? String(correlativoProtocolo.proximo_numero_escritura) : '')
    setFechaEscritura(hoyIso())
    setOtorgantes(esTipoInvico(tipoInicial) ? [] : [comparecienteVacio(esTipoPoder(tipoInicial) ? 'PODERDANTE' : 'DONANTE')])
    setBeneficiarios(esTipoPoder(tipoInicial) ? [] : [comparecienteVacio('COMPRADOR')])
    setDatosInmueble(inmuebleVacio())
    setDatosInvico(invicoVacio())
    setDatosCert(certificadosVacio(config?.catastro_zona_defecto || '4'))
    setDatosConc(concuerdaVacia())
    setDatosPoder(poderVacio())
    setDatosDonCes(donacionCesionVacia())
    setNotasInternas('')
    setDocsSeleccionados(docsDefectoParaTipo(tipoInicial))
    setModo('formulario')
  }

  const cambiarTipoEnFormulario = (nuevoTipo: TipoEscritura) => {
    setTipo(nuevoTipo)
    if (!editandoId) {
      setDocsSeleccionados(docsDefectoParaTipo(nuevoTipo))
      if (esTipoInvico(nuevoTipo)) {
        setOtorgantes([])
        if (beneficiarios.length === 0) setBeneficiarios([comparecienteVacio('COMPRADOR')])
      } else if (esTipoPoder(nuevoTipo)) {
        if (otorgantes.length === 0) setOtorgantes([comparecienteVacio('PODERDANTE')])
        setBeneficiarios([])
      } else {
        if (otorgantes.length === 0) setOtorgantes([comparecienteVacio(nuevoTipo === 'donacion_simple' ? 'DONANTE' : 'CEDENTE')])
        if (beneficiarios.length === 0) setBeneficiarios([comparecienteVacio(nuevoTipo === 'donacion_simple' ? 'DONATARIO' : 'CESIONARIO')])
      }
    }
  }

  const abrirEdicion = (exp: ExpedienteEscritura, soloTipoArchivo: string | null = null) => {
    setEditandoId(exp.id)
    setResultado(null)
    setErrorForm(null)
    setTipo(exp.tipo)
    setEstado(exp.estado)
    setAnioProto(exp.anio_protocolo)
    setNumEscritura(exp.numero_escritura ? String(exp.numero_escritura) : '')
    setFechaEscritura(exp.fecha_escritura || hoyIso())
    setOtorgantes(exp.otorgantes.length > 0 ? exp.otorgantes : [])
    setBeneficiarios(exp.beneficiarios.length > 0 ? exp.beneficiarios : [])
    setDatosInmueble(exp.datos_inmueble ? { ...inmuebleVacio(), ...exp.datos_inmueble } : inmuebleVacio())
    setDatosInvico(exp.datos_invico ? { ...invicoVacio(), ...exp.datos_invico } : invicoVacio())
    setDatosCert(
      exp.datos_certificados
        ? { ...certificadosVacio(config?.catastro_zona_defecto || '4'), ...exp.datos_certificados }
        : certificadosVacio(config?.catastro_zona_defecto || '4'),
    )
    setDatosConc(exp.datos_concuerda ? { ...concuerdaVacia(), ...exp.datos_concuerda } : concuerdaVacia())
    setDatosPoder(exp.datos_poder ? { ...poderVacio(), ...exp.datos_poder } : poderVacio())
    setDatosDonCes(exp.datos_donacion_cesion ? { ...donacionCesionVacia(), ...exp.datos_donacion_cesion } : donacionCesionVacia())
    setNotasInternas(exp.notas_internas || '')
    if (soloTipoArchivo) {
      setDocsSeleccionados([soloTipoArchivo])
    } else if (exp.archivos_generados.length > 0) {
      setDocsSeleccionados(exp.archivos_generados.map((a) => a.tipo_archivo))
    } else {
      setDocsSeleccionados(docsDefectoParaTipo(exp.tipo))
    }
    setModo('formulario')
  }

  const aplicarInmuebleDeAgenda = (inmId: string) => {
    const inm = inmuebles.find((i) => i.id === inmId)
    if (!inm) return
    setDatosInmueble((prev) => ({
      ...prev,
      inmueble_id: inm.id,
      localidad: inm.localidad || prev.localidad,
      departamento: inm.departamento || prev.departamento,
      provincia: inm.provincia || prev.provincia,
      adrema: inm.adrema || prev.adrema,
      plano_mensura: inm.mensura_parcela || prev.plano_mensura,
      superficie_texto: inm.superficie_texto || prev.superficie_texto,
      linderos_texto: inm.linderos || prev.linderos_texto,
      descripcion_ubicacion_custom: inm.direccion || prev.descripcion_ubicacion_custom,
    }))
  }

  const calcularMedidasLetras = async () => {
    setCalculandoMedidas(true)
    try {
      const res = await api.medidasALetras({
        frente_m: datosInmueble.frente_m,
        fondo_m: datosInmueble.fondo_m,
        contrafrente_m: datosInmueble.contrafrente_m,
        contrafondo_m: datosInmueble.contrafondo_m,
        calle_frente: datosInmueble.calle_frente,
        superficie_m2: datosInmueble.superficie_m2,
      })
      setDatosInmueble((prev) => ({
        ...prev,
        medidas_texto: res.medidas_texto || prev.medidas_texto,
        superficie_texto: res.superficie_texto || prev.superficie_texto,
        superficie_m2: prev.superficie_m2 ?? res.superficie_estimada_m2,
      }))
    } catch (e) {
      alert(e instanceof Error ? e.message : 'No se pudieron calcular las medidas')
    } finally {
      setCalculandoMedidas(false)
    }
  }

  const toggleDocSeleccionado = (id: string) => {
    setDocsSeleccionados((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    )
  }

  const abrirEnWord = async (rutaRelativa: string) => {
    try {
      await api.abrirEnWord(rutaRelativa)
    } catch (e) {
      alert(e instanceof Error ? e.message : 'No se pudo abrir en Word')
    }
  }

  const ubicarArchivo = async (rutaRelativa: string) => {
    try {
      await api.ubicarArchivo(rutaRelativa)
    } catch (e) {
      alert(e instanceof Error ? e.message : 'No se pudo ubicar el archivo')
    }
  }

  const abrirIndiceProtocolo = async () => {
    setGenerandoIndice(true)
    try {
      const res = await api.generarIndiceProtocolo(filtroAnio)
      await api.abrirEnWord(res.archivo.ruta_relativa)
    } catch (e) {
      alert(e instanceof Error ? e.message : 'No se pudo generar/abrir el Índice de Protocolo')
    } finally {
      setGenerandoIndice(false)
    }
  }

  const ubicarIndiceProtocolo = async () => {
    try {
      await api.ubicarIndiceProtocolo(filtroAnio)
    } catch (e) {
      alert(e instanceof Error ? e.message : 'No se pudo ubicar el Índice de Protocolo')
    }
  }

  const cambiarEstadoRapido = async (exp: ExpedienteEscritura, nuevoEstado: EstadoExpediente) => {
    try {
      await api.cambiarEstadoEscritura(exp.id, nuevoEstado)
      onRefrescar()
    } catch (e) {
      alert(e instanceof Error ? e.message : 'No se pudo cambiar el estado')
    }
  }

  const eliminarExpediente = async (exp: ExpedienteEscritura) => {
    if (!confirm(`¿Eliminar el expediente "${exp.resumen_otorgante} → ${exp.resumen_a_favor_de}"?`)) return
    try {
      await api.eliminarEscritura(exp.id)
      onRefrescar()
    } catch (e) {
      alert(e instanceof Error ? e.message : 'No se pudo eliminar')
    }
  }

  const guardarExpediente = async (e: React.FormEvent) => {
    e.preventDefault()
    setErrorForm(null)
    setGuardando(true)

    try {
      const limpiarPersona = (c: ComparecienteActa): ComparecienteActa => ({
        ...c,
        persona: {
          ...c.persona,
          fecha_nacimiento: c.persona.fecha_nacimiento || null,
          cuil: c.persona.cuil || null,
          conyuge_nombre: c.persona.conyuge_nombre || null,
          padres: c.persona.padres || null,
        },
      })

      const payload: ExpedienteEscrituraCreate = {
        tipo,
        estado,
        anio_protocolo: anioProto,
        numero_escritura: numEscritura.trim() ? Number(numEscritura) : null,
        fecha_escritura: fechaEscritura || null,
        otorgantes: esTipoInvico(tipo) ? [] : otorgantes.map(limpiarPersona),
        beneficiarios: esTipoPoder(tipo) ? [] : beneficiarios.map(limpiarPersona),
        datos_inmueble: esTipoPoder(tipo) ? null : datosInmueble,
        datos_invico: esTipoInvico(tipo) ? datosInvico : null,
        datos_certificados:
          esTipoPoder(tipo) || tipo === 'cesion_derechos'
            ? null
            : {
                ...datosCert,
                fecha_pedido_catastro: datosCert.fecha_pedido_catastro || null,
                fecha_pedido_rpi: datosCert.fecha_pedido_rpi || null,
                fecha_certificado_rpi: datosCert.fecha_certificado_rpi || null,
              },
        datos_concuerda: {
          ...datosConc,
          fecha_expedicion: datosConc.fecha_expedicion || null,
        },
        datos_poder: esTipoPoder(tipo) ? datosPoder : null,
        datos_donacion_cesion:
          tipo === 'donacion_simple' || tipo === 'cesion_derechos' ? datosDonCes : null,
        notas_internas: notasInternas.trim() || null,
        tipos_a_generar: docsSeleccionados,
      }

      let guardado: ExpedienteEscritura
      if (editandoId) {
        guardado = await api.actualizarEscritura(editandoId, {
          ...payload,
          tipos_a_regenerar: docsSeleccionados,
        })
      } else {
        guardado = await api.crearEscritura(payload)
      }
      setResultado(guardado)
      onRefrescar()
    } catch (err) {
      setErrorForm(err instanceof Error ? err.message : 'Error al guardar el expediente')
    } finally {
      setGuardando(false)
    }
  }

  // Cálculo en vivo de días transcurridos desde certificado RPI
  const diasCertRpi = useMemo(() => {
    if (!datosCert.fecha_certificado_rpi) return null
    const d0 = new Date(datosCert.fecha_certificado_rpi + 'T00:00:00')
    const hoy = new Date()
    return Math.floor((hoy.getTime() - d0.getTime()) / (1000 * 60 * 60 * 24))
  }, [datosCert.fecha_certificado_rpi])

  // =========================================================================
  // VISTA 1: RESULTADO TRAS GENERAR / EDITAR
  // =========================================================================
  if (resultado) {
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border-2 border-emerald-300 bg-emerald-50 p-6 dark:border-emerald-700 dark:bg-emerald-950/40">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <CheckCircle2 className="h-8 w-8 text-emerald-600 dark:text-emerald-400" />
              <div>
                <h2 className="text-2xl font-extrabold text-emerald-950 dark:text-emerald-200">
                  ¡Expediente guardado y documentos listos!
                </h2>
                <p className="text-sm font-medium text-emerald-800 dark:text-emerald-300">
                  {resultado.numero_escritura
                    ? `Escritura N° ${resultado.numero_escritura} (${resultado.anio_protocolo})`
                    : `Expediente Protocolo ${resultado.anio_protocolo} (sin N° aún)`}{' '}
                  · {resultado.resumen_otorgante} → {resultado.resumen_a_favor_de} · {resultado.resumen_objeto}
                </p>
              </div>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => {
                  setResultado(null)
                  setModo('tablero')
                }}
                className="btn-secundario"
              >
                Volver al Tablero
              </button>
              <button
                type="button"
                onClick={() => abrirEdicion(resultado)}
                className="btn-primario"
              >
                <Edit3 className="h-4 w-4" />
                Seguir editando
              </button>
            </div>
          </div>
        </div>

        {resultado.advertencias.length > 0 && (
          <div className="rounded-2xl border border-amber-300 bg-amber-50 p-5 dark:border-amber-700 dark:bg-amber-950/40">
            <div className="flex items-center gap-2 font-bold text-amber-900 dark:text-amber-300">
              <AlertTriangle className="h-5 w-5" />
              Checklist de control antes de firmar / inscribir:
            </div>
            <ul className="mt-2 list-disc space-y-1 pl-6 text-sm text-amber-900 dark:text-amber-200">
              {resultado.advertencias.map((adv, idx) => (
                <li key={idx}>{adv}</li>
              ))}
            </ul>
          </div>
        )}

        <div className="tarjeta space-y-4">
          <h3 className="text-xl font-bold text-slate-900 dark:text-white">
            Documentos Word generados ({resultado.archivos_generados.length})
          </h3>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {resultado.archivos_generados.map((arch) => (
              <div
                key={arch.ruta_relativa}
                className="flex flex-col justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-800/60"
              >
                <div>
                  <div className="text-base font-bold text-slate-900 dark:text-white">{arch.etiqueta}</div>
                  <div className="mt-0.5 truncate font-mono text-xs text-slate-500 dark:text-slate-400">
                    {arch.nombre_archivo}
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => abrirEnWord(arch.ruta_relativa)}
                    className="btn-primario px-3 py-1.5 text-xs"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    Abrir en Word
                  </button>
                  <button
                    type="button"
                    onClick={() => ubicarArchivo(arch.ruta_relativa)}
                    className="btn-secundario px-3 py-1.5 text-xs"
                  >
                    <FolderOpen className="h-3.5 w-3.5" />
                    Ir al archivo
                  </button>
                  <button
                    type="button"
                    onClick={() => abrirEdicion(resultado, arch.tipo_archivo)}
                    className="btn-secundario px-3 py-1.5 text-xs"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    Editar solo este
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    )
  }

  // =========================================================================
  // VISTA 2: TABLERO DE SEGUIMIENTO DE EXPEDIENTES PROTOCOLARES E IN.VI.CO.
  // =========================================================================
  if (modo === 'tablero') {
    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">
              Escrituras, Protocolo e IN.VI.CO.
            </h2>
            <p className="mt-1 text-base text-slate-600 dark:text-slate-400">
              Cargás cada expediente una sola vez y generás en un clic Catastro, RPI, Escritura (25 líneas), Concuerda, Minuta, Notas e Índice de Protocolo.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => iniciarNuevo('invico_cv_simple')} className="btn-exito">
              <FilePlus2 className="h-5 w-5" />
              Nuevo Expediente / Escritura
            </button>
            <button
              type="button"
              onClick={abrirIndiceProtocolo}
              disabled={generandoIndice}
              className="btn-primario"
            >
              <BookOpen className="h-5 w-5" />
              {generandoIndice ? 'Generando...' : `Abrir Índice Protocolo ${filtroAnio}`}
            </button>
            <button
              type="button"
              onClick={ubicarIndiceProtocolo}
              className="btn-secundario"
              title="Abrir carpeta del Índice de Protocolo en Windows"
            >
              <FolderOpen className="h-4 w-4" />
              Ir al Índice
            </button>
          </div>
        </div>

        {/* Tarjetas contadoras por estado (Tablero Kanban simplificado) */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {ESTADOS_META.map((est) => {
            const activo = filtroEstado === est.id
            return (
              <button
                key={est.id}
                type="button"
                onClick={() => setFiltroEstado(activo ? 'todos' : est.id)}
                className={`rounded-2xl border-2 bg-white p-3.5 text-left transition dark:bg-slate-900 ${
                  activo
                    ? 'border-notaria-600 ring-2 ring-notaria-200 dark:border-sky-500 dark:ring-sky-900'
                    : `${est.claseCard} hover:shadow-sm`
                }`}
              >
                <div className="text-2xl font-extrabold text-slate-900 dark:text-white">
                  {conteoEstados[est.id] ?? 0}
                </div>
                <div className="mt-1 text-xs font-bold leading-snug text-slate-600 dark:text-slate-300">
                  {est.etiqueta}
                </div>
              </button>
            )
          })}
        </div>

        {/* Barra de filtros */}
        <div className="tarjeta flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={busqueda}
              onChange={(e) => setBusqueda(e.target.value)}
              placeholder="Buscar por apellido, N° escritura, expediente IN.VI.CO., Adrema o localidad..."
              className="input-campo pl-10"
            />
          </div>
          <select
            value={filtroAnio}
            onChange={(e) => setFiltroAnio(Number(e.target.value))}
            className="input-campo w-auto"
          >
            {aniosDisponibles.map((a) => (
              <option key={a} value={a}>
                Protocolo {a}
              </option>
            ))}
          </select>
          <select
            value={filtroTipo}
            onChange={(e) => setFiltroTipo(e.target.value)}
            className="input-campo w-auto"
          >
            <option value="todos">Todos los tipos</option>
            {TIPOS_ESCRITURA.map((t) => (
              <option key={t.id} value={t.id}>
                {t.titulo}
              </option>
            ))}
          </select>
          {filtroEstado !== 'todos' && (
            <button
              type="button"
              onClick={() => setFiltroEstado('todos')}
              className="btn-secundario text-xs"
            >
              Ver todos los estados
            </button>
          )}
        </div>

        {/* Lista de expedientes */}
        {expedientesFiltrados.length === 0 ? (
          <div className="tarjeta text-center py-12">
            <ScrollText className="mx-auto h-12 w-12 text-slate-300 dark:text-slate-600" />
            <h3 className="mt-3 text-lg font-bold text-slate-800 dark:text-slate-200">
              No hay expedientes para mostrar en Protocolo {filtroAnio}
            </h3>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              Tocá <strong>“Nuevo Expediente / Escritura”</strong> para cargar un caso de IN.VI.CO., Donación, Cesión o Poder.
            </p>
            <div className="mt-5 flex flex-wrap justify-center gap-2">
              <button type="button" onClick={() => iniciarNuevo('invico_cv_simple')} className="btn-primario">
                + IN.VI.CO. Compraventa Simple
              </button>
              <button type="button" onClick={() => iniciarNuevo('invico_cv_hipoteca')} className="btn-secundario">
                + IN.VI.CO. CV con Hipoteca
              </button>
              <button type="button" onClick={() => iniciarNuevo('invico_cancelacion_hipoteca')} className="btn-secundario">
                + Cancelación Hipoteca
              </button>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            {expedientesFiltrados.map((exp) => {
              const estMeta = ESTADOS_META.find((m) => m.id === exp.estado) ?? ESTADOS_META[0]
              return (
                <div key={exp.id} className="tarjeta space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-lg bg-notaria-100 px-2.5 py-0.5 text-sm font-extrabold text-notaria-800 dark:bg-sky-900/60 dark:text-sky-300">
                          {exp.numero_escritura ? `Esc. N° ${exp.numero_escritura}` : 'Sin N° aún'}
                        </span>
                        <span className={`rounded-lg px-2.5 py-0.5 text-xs font-bold ${estMeta.claseBadge}`}>
                          {estMeta.etiqueta}
                        </span>
                        {exp.fecha_escritura && (
                          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                            {exp.fecha_escritura}
                          </span>
                        )}
                        {exp.folios_resumen && (
                          <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">
                            · Folios {exp.folios_resumen}
                          </span>
                        )}
                      </div>
                      <h3 className="text-lg font-extrabold text-slate-900 dark:text-white">
                        {exp.resumen_otorgante} → {exp.resumen_a_favor_de}
                      </h3>
                      <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-slate-600 dark:text-slate-300">
                        <span className="font-semibold">{exp.resumen_objeto}</span>
                        {exp.datos_invico?.numero_expediente && (
                          <span>Expte. {exp.datos_invico.numero_expediente}</span>
                        )}
                        {exp.datos_inmueble?.adrema && <span>Adrema {exp.datos_inmueble.adrema}</span>}
                        {exp.datos_inmueble?.localidad && <span>{exp.datos_inmueble.localidad}</span>}
                      </div>
                      {exp.notas_internas && (
                        <p className="text-xs italic text-slate-500 dark:text-slate-400">
                          Nota: {exp.notas_internas}
                        </p>
                      )}
                    </div>

                    {/* Cambio rápido de estado y acciones */}
                    <div className="flex flex-wrap items-center gap-2">
                      <select
                        value={exp.estado}
                        onChange={(e) => cambiarEstadoRapido(exp, e.target.value as EstadoExpediente)}
                        className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-bold text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                        title="Cambiar estado del expediente"
                      >
                        {ESTADOS_META.map((m) => (
                          <option key={m.id} value={m.id}>
                            {m.etiqueta}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        onClick={() => abrirEdicion(exp)}
                        className="btn-secundario px-3 py-1.5 text-xs"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                        Editar expediente
                      </button>
                      <button
                        type="button"
                        onClick={() => eliminarExpediente(exp)}
                        className="inline-flex items-center rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-bold text-rose-700 hover:bg-rose-100 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300"
                        title="Eliminar expediente"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>

                  {/* Alertas en vivo */}
                  {exp.advertencias.length > 0 && (
                    <div className="rounded-xl border border-amber-200 bg-amber-50/80 px-3.5 py-2 text-xs text-amber-900 dark:border-amber-800/70 dark:bg-amber-950/30 dark:text-amber-200">
                      <div className="flex items-center gap-1.5 font-bold">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
                        {exp.advertencias.join(' · ')}
                      </div>
                    </div>
                  )}

                  {/* Archivos generados */}
                  {exp.archivos_generados.length > 0 && (
                    <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                      {exp.archivos_generados.map((arch) => (
                        <div
                          key={arch.ruta_relativa}
                          className="inline-flex items-center overflow-hidden rounded-lg border border-slate-200 bg-slate-50 dark:border-slate-700 dark:bg-slate-800"
                        >
                          <button
                            type="button"
                            onClick={() => abrirEnWord(arch.ruta_relativa)}
                            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-bold text-notaria-700 hover:bg-notaria-50 dark:text-sky-300 dark:hover:bg-slate-700"
                            title={`Abrir ${arch.nombre_archivo} en Word`}
                          >
                            <ExternalLink className="h-3.5 w-3.5" />
                            {arch.etiqueta}
                          </button>
                          <button
                            type="button"
                            onClick={() => ubicarArchivo(arch.ruta_relativa)}
                            className="border-l border-slate-200 px-2 py-1.5 text-slate-500 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-400 dark:hover:bg-slate-700"
                            title="Ir al archivo en Windows"
                          >
                            <FolderOpen className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => abrirEdicion(exp, arch.tipo_archivo)}
                            className="border-l border-slate-200 px-2 py-1.5 text-slate-500 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-400 dark:hover:bg-slate-700"
                            title="Editar y regenerar solo este Word"
                          >
                            <RefreshCw className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>
    )
  }

  // =========================================================================
  // VISTA 3: FORMULARIO ÚNICO DE EXPEDIENTE PROTOCOLAR / IN.VI.CO.
  // =========================================================================
  const docsDisponibles = DOCS_POR_TIPO[tipo]

  return (
    <form onSubmit={guardarExpediente} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <button
            type="button"
            onClick={() => setModo('tablero')}
            className="mb-2 inline-flex items-center gap-1.5 text-sm font-bold text-notaria-600 hover:underline dark:text-sky-400"
          >
            <ArrowLeft className="h-4 w-4" />
            Volver al Tablero de Escrituras
          </button>
          <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">
            {editandoId ? 'Editar Expediente Protocolar' : 'Nuevo Expediente / Escritura'}
          </h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Completá los datos una sola vez. Podés generar todo el paquete junto o elegir solo los Word que necesites en esta etapa.
          </p>
        </div>
      </div>

      {errorForm && (
        <div className="rounded-xl border border-rose-300 bg-rose-50 px-5 py-4 font-bold text-rose-900 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-200">
          {errorForm}
        </div>
      )}

      {/* Selector de Tipo de Escritura */}
      <div className="tarjeta space-y-3">
        <h3 className="text-lg font-bold text-slate-900 dark:text-white">1. Tipo de Escritura</h3>
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {TIPOS_ESCRITURA.map((t) => {
            const activo = tipo === t.id
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => cambiarTipoEnFormulario(t.id)}
                className={`rounded-xl border-2 p-3.5 text-left transition ${
                  activo
                    ? 'border-notaria-600 bg-notaria-50 dark:border-sky-500 dark:bg-sky-950/40'
                    : 'border-slate-200 bg-white hover:border-notaria-300 dark:border-slate-700 dark:bg-slate-800'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-extrabold text-slate-900 dark:text-white">{t.titulo}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                      t.grupo === 'INVICO'
                        ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300'
                        : 'bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-300'
                    }`}
                  >
                    {t.grupo}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">{t.desc}</p>
              </button>
            )
          })}
        </div>
      </div>

      {/* Datos generales de Protocolo y Estado */}
      <div className="tarjeta space-y-4">
        <h3 className="text-lg font-bold text-slate-900 dark:text-white">2. Protocolo y Estado del Trámite</h3>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
          <div>
            <label className="etiqueta-campo">Estado actual</label>
            <select
              value={estado}
              onChange={(e) => setEstado(e.target.value as EstadoExpediente)}
              className="input-campo"
            >
              {ESTADOS_META.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.etiqueta}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="etiqueta-campo">Año de Protocolo</label>
            <input
              type="number"
              value={anioProto}
              onChange={(e) => setAnioProto(Number(e.target.value))}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Escritura N° (opcional si recién arranca)</label>
            <input
              type="number"
              min={1}
              value={numEscritura}
              onChange={(e) => setNumEscritura(e.target.value)}
              placeholder="Ej: 13"
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Fecha de Escritura</label>
            <input
              type="date"
              value={fechaEscritura}
              onChange={(e) => setFechaEscritura(e.target.value)}
              className="input-campo"
            />
          </div>
        </div>
        <div>
          <label className="etiqueta-campo">Notas internas / recordatorios</label>
          <input
            type="text"
            value={notasInternas}
            onChange={(e) => setNotasInternas(e.target.value)}
            placeholder="Ej: Falta traer recibo de luz / Confirmar firma en Corrientes Capital..."
            className="input-campo"
          />
        </div>
      </div>

      {/* Personas Intervinientes */}
      <div className="space-y-4">
        {!esTipoInvico(tipo) && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                3. {esTipoPoder(tipo) ? 'Poderdante / Otorgante' : tipo === 'donacion_simple' ? 'Donante/s' : 'Cedente/s'}
              </h3>
              <button
                type="button"
                onClick={() =>
                  setOtorgantes((prev) => [
                    ...prev,
                    comparecienteVacio(esTipoPoder(tipo) ? 'PODERDANTE' : tipo === 'donacion_simple' ? 'DONANTE' : 'CEDENTE'),
                  ])
                }
                className="btn-secundario text-xs"
              >
                <Plus className="h-4 w-4" />
                Agregar otorgante
              </button>
            </div>
            {otorgantes.map((comp, idx) => (
              <PersonaFormCard
                key={`ot_${idx}`}
                titulo={`Otorgante ${idx + 1}`}
                valor={comp}
                personasAgenda={personas}
                puedeEliminar={otorgantes.length > 1}
                onChange={(nuevo) =>
                  setOtorgantes((prev) => prev.map((x, i) => (i === idx ? nuevo : x)))
                }
                onEliminar={() => setOtorgantes((prev) => prev.filter((_, i) => i !== idx))}
              />
            ))}
          </div>
        )}

        {esTipoInvico(tipo) && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-3 text-sm text-emerald-900 dark:border-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-200">
            <strong>Otorgante IN.VI.CO. automático:</strong> se completa con los datos globales del Interventor ({config?.invico_interventor_tratamiento} {config?.invico_interventor_nombre}, Decreto N° {config?.invico_decreto_numero}). Podés actualizarlo cuando cambie desde <strong>Configuración</strong>.
          </div>
        )}

        {!esTipoPoder(tipo) && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                {esTipoInvico(tipo)
                  ? '3. Comprador/a / Adjudicatario/a (o Titular en Cancelación)'
                  : tipo === 'donacion_simple'
                    ? 'Donatario/s'
                    : 'Cesionario/s'}
              </h3>
              <button
                type="button"
                onClick={() =>
                  setBeneficiarios((prev) => [
                    ...prev,
                    comparecienteVacio(
                      esTipoInvico(tipo) ? 'COMPRADOR' : tipo === 'donacion_simple' ? 'DONATARIO' : 'CESIONARIO',
                    ),
                  ])
                }
                className="btn-secundario text-xs"
              >
                <Plus className="h-4 w-4" />
                Agregar persona
              </button>
            </div>
            {beneficiarios.map((comp, idx) => (
              <PersonaFormCard
                key={`ben_${idx}`}
                titulo={
                  esTipoInvico(tipo)
                    ? `Adjudicatario/a ${idx + 1}`
                    : `${tipo === 'donacion_simple' ? 'Donatario/a' : 'Cesionario/a'} ${idx + 1}`
                }
                valor={comp}
                personasAgenda={personas}
                puedeEliminar={beneficiarios.length > 1}
                onChange={(nuevo) =>
                  setBeneficiarios((prev) => prev.map((x, i) => (i === idx ? nuevo : x)))
                }
                onEliminar={() => setBeneficiarios((prev) => prev.filter((_, i) => i !== idx))}
              />
            ))}
          </div>
        )}

        {/* Bloque específico de Poderes */}
        {esTipoPoder(tipo) && (
          <div className="tarjeta space-y-4">
            <h3 className="text-lg font-bold text-slate-900 dark:text-white">
              4. Datos del Apoderado/a y Causa Judicial
            </h3>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <div>
                <label className="etiqueta-campo">Tratamiento</label>
                <select
                  value={datosPoder.apoderado_tratamiento}
                  onChange={(e) => setDatosPoder({ ...datosPoder, apoderado_tratamiento: e.target.value })}
                  className="input-campo"
                >
                  <option value="la Doctora">la Doctora</option>
                  <option value="el Doctor">el Doctor</option>
                  <option value="la señora">la señora</option>
                  <option value="el señor">el señor</option>
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="etiqueta-campo">Nombre y Apellido del Apoderado/a *</label>
                <input
                  type="text"
                  required
                  value={datosPoder.apoderado_nombre}
                  onChange={(e) => setDatosPoder({ ...datosPoder, apoderado_nombre: e.target.value })}
                  placeholder="Ej: Selena Solange Ruiz"
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">DNI</label>
                <input
                  type="text"
                  value={datosPoder.apoderado_dni || ''}
                  onChange={(e) => setDatosPoder({ ...datosPoder, apoderado_dni: e.target.value })}
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">CUIT</label>
                <input
                  type="text"
                  value={datosPoder.apoderado_cuit || ''}
                  onChange={(e) => setDatosPoder({ ...datosPoder, apoderado_cuit: e.target.value })}
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">Domicilio</label>
                <input
                  type="text"
                  value={datosPoder.apoderado_domicilio || ''}
                  onChange={(e) => setDatosPoder({ ...datosPoder, apoderado_domicilio: e.target.value })}
                  className="input-campo"
                />
              </div>
              <div className="md:col-span-3">
                <label className="etiqueta-campo">Matrícula / Foro Profesional</label>
                <input
                  type="text"
                  value={datosPoder.apoderado_matricula || ''}
                  onChange={(e) => setDatosPoder({ ...datosPoder, apoderado_matricula: e.target.value })}
                  placeholder="Ej: Abogada del foro de la Segunda Circunscripción Judicial, Matrícula Profesional N° 12075"
                  className="input-campo"
                />
              </div>
              <div className="md:col-span-2">
                <label className="etiqueta-campo">Carátula del Expediente / Juicio {tipo === 'poder_especial' ? '*' : '(opcional)'}</label>
                <input
                  type="text"
                  value={datosPoder.caratula_expediente || ''}
                  onChange={(e) => setDatosPoder({ ...datosPoder, caratula_expediente: e.target.value })}
                  placeholder="Ej: ZONI, NÉSTOR ALCIDES C/ OSDE S/ AMPARO LEY 16986"
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">N° Expediente Judicial</label>
                <input
                  type="text"
                  value={datosPoder.numero_expediente_judicial || ''}
                  onChange={(e) => setDatosPoder({ ...datosPoder, numero_expediente_judicial: e.target.value })}
                  placeholder="Ej: FCT 582/2026"
                  className="input-campo"
                />
              </div>
              <div className="md:col-span-3">
                <label className="etiqueta-campo">Juzgado / Tribunal</label>
                <input
                  type="text"
                  value={datosPoder.juzgado || ''}
                  onChange={(e) => setDatosPoder({ ...datosPoder, juzgado: e.target.value })}
                  placeholder="Ej: Juzgado Federal de la Provincia de Corrientes"
                  className="input-campo"
                />
              </div>
              <div className="md:col-span-3">
                <label className="etiqueta-campo">Facultades especiales adicionales (opcional)</label>
                <textarea
                  rows={2}
                  value={datosPoder.facultades_extra || ''}
                  onChange={(e) => setDatosPoder({ ...datosPoder, facultades_extra: e.target.value })}
                  className="input-campo"
                />
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Datos específicos de Donación o Cesión */}
      {(tipo === 'donacion_simple' || tipo === 'cesion_derechos') && (
        <div className="tarjeta space-y-4">
          <h3 className="text-lg font-bold text-slate-900 dark:text-white">
            Condiciones de {tipo === 'donacion_simple' ? 'la Donación' : 'la Cesión'}
          </h3>
          {tipo === 'donacion_simple' ? (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-6">
                <label className="flex items-center gap-2 text-sm font-bold text-slate-700 dark:text-slate-200">
                  <input
                    type="checkbox"
                    checked={datosDonCes.con_reserva_usufructo}
                    onChange={(e) => setDatosDonCes({ ...datosDonCes, con_reserva_usufructo: e.target.checked })}
                    className="h-4 w-4 rounded"
                  />
                  Con reserva de usufructo vitalicio
                </label>
                <label className="flex items-center gap-2 text-sm font-bold text-slate-700 dark:text-slate-200">
                  <input
                    type="checkbox"
                    checked={datosDonCes.con_asentimiento_conyugal}
                    onChange={(e) => {
                      const chk = e.target.checked
                      setDatosDonCes({
                        ...datosDonCes,
                        con_asentimiento_conyugal: chk,
                        conyuge_asentimiento: chk ? datosDonCes.conyuge_asentimiento || personaVacia() : null,
                      })
                    }}
                    className="h-4 w-4 rounded"
                  />
                  Con Asentimiento Conyugal (Art. 470 CCCN)
                </label>
              </div>
              {datosDonCes.con_asentimiento_conyugal && datosDonCes.conyuge_asentimiento && (
                <PersonaFormCard
                  titulo="Cónyuge que presta Asentimiento (Art. 470 CCCN)"
                  valor={{
                    persona_id: null,
                    persona: datosDonCes.conyuge_asentimiento,
                    rol: 'CONYUGE',
                    articulo_306: 'b',
                    es_menor: false,
                  }}
                  personasAgenda={personas}
                  onChange={(nuevo) =>
                    setDatosDonCes({ ...datosDonCes, conyuge_asentimiento: nuevo.persona })
                  }
                />
              )}
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
              <label className="flex items-center gap-2 text-sm font-bold text-slate-700 dark:text-slate-200">
                <input
                  type="checkbox"
                  checked={datosDonCes.es_gratuita}
                  onChange={(e) => setDatosDonCes({ ...datosDonCes, es_gratuita: e.target.checked })}
                  className="h-4 w-4 rounded"
                />
                Cesión Gratuita
              </label>
              <label className="flex items-center gap-2 text-sm font-bold text-slate-700 dark:text-slate-200">
                <input
                  type="checkbox"
                  checked={datosDonCes.es_cesion_hereditaria}
                  onChange={(e) => setDatosDonCes({ ...datosDonCes, es_cesion_hereditaria: e.target.checked })}
                  className="h-4 w-4 rounded"
                />
                Incluye Derechos Hereditarios
              </label>
              <div>
                <label className="etiqueta-campo">Años de posesión declarados</label>
                <input
                  type="number"
                  min={1}
                  value={datosDonCes.anios_posesion}
                  onChange={(e) => setDatosDonCes({ ...datosDonCes, anios_posesion: Number(e.target.value) })}
                  className="input-campo"
                />
              </div>
              {!datosDonCes.es_gratuita && (
                <div>
                  <label className="etiqueta-campo">Precio de la Cesión ($)</label>
                  <input
                    type="number"
                    step="0.01"
                    value={datosDonCes.monto_precio ?? ''}
                    onChange={(e) =>
                      setDatosDonCes({ ...datosDonCes, monto_precio: e.target.value ? Number(e.target.value) : null })
                    }
                    className="input-campo"
                  />
                </div>
              )}
            </div>
          )}
          <div>
            <label className="etiqueta-campo">Cláusula adicional opcional</label>
            <textarea
              rows={2}
              value={datosDonCes.clausula_extra || ''}
              onChange={(e) => setDatosDonCes({ ...datosDonCes, clausula_extra: e.target.value })}
              className="input-campo"
            />
          </div>
        </div>
      )}

      {/* Datos del Inmueble (todos excepto Poderes) */}
      {!esTipoPoder(tipo) && (
        <div className="tarjeta space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Building className="h-5 w-5 text-notaria-600 dark:text-sky-400" />
              <h3 className="text-lg font-bold text-slate-900 dark:text-white">
                4. Inmueble, Medidas en Letras y Registraciones
              </h3>
            </div>
            {inmuebles.length > 0 && (
              <select
                defaultValue=""
                onChange={(e) => aplicarInmuebleDeAgenda(e.target.value)}
                className="input-campo w-auto text-xs"
              >
                <option value="">Traer datos desde Agenda de Inmuebles...</option>
                {inmuebles.map((i) => (
                  <option key={i.id} value={i.id}>
                    {i.alias} {i.adrema ? `(${i.adrema})` : ''}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div>
              <label className="etiqueta-campo">Localidad</label>
              <input
                type="text"
                value={datosInmueble.localidad}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, localidad: e.target.value })}
                placeholder="Ej: 9 de Julio / Santa Lucía / Lavalle"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Departamento</label>
              <input
                type="text"
                value={datosInmueble.departamento}
                onChange={(e) =>
                  setDatosInmueble({
                    ...datosInmueble,
                    departamento: e.target.value,
                    departamento_rpi: e.target.value,
                  })
                }
                placeholder="Ej: San Roque / Lavalle"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Barrio</label>
              <input
                type="text"
                value={datosInmueble.barrio || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, barrio: e.target.value })}
                placeholder="Ej: Barrio 30 Viviendas EPAM"
                className="input-campo"
              />
            </div>

            <div>
              <label className="etiqueta-campo">Manzana</label>
              <input
                type="text"
                value={datosInmueble.manzana || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, manzana: e.target.value })}
                placeholder="Ej: 41 o C"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Casa / Unidad N°</label>
              <input
                type="text"
                value={datosInmueble.casa_numero || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, casa_numero: e.target.value })}
                placeholder="Ej: 26"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Lote / Parcela según Mensura</label>
              <input
                type="text"
                value={datosInmueble.lote_parcela || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, lote_parcela: e.target.value })}
                placeholder="Ej: LOTE número veintiséis (26) o PARCELA 23"
                className="input-campo"
              />
            </div>

            <div>
              <label className="etiqueta-campo">Plano / Duplicado de Mensura N°</label>
              <input
                type="text"
                value={datosInmueble.plano_mensura || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, plano_mensura: e.target.value })}
                placeholder="Ej: 1429-C o 2250-H"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Agrimensor Nacional</label>
              <input
                type="text"
                value={datosInmueble.agrimensor || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, agrimensor: e.target.value })}
                placeholder="Ej: Mezzi Giuseppe"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Adrema / Partida Inmobiliaria</label>
              <input
                type="text"
                value={datosInmueble.adrema || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, adrema: e.target.value })}
                placeholder="Ej: V2-000604-1"
                className="input-campo uppercase"
              />
            </div>
          </div>

          {/* Asistente de Medidas y Superficie a Letras */}
          <div className="rounded-xl border border-notaria-200 bg-notaria-50/50 p-4 space-y-3 dark:border-slate-700 dark:bg-slate-800/50">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-bold text-notaria-800 dark:text-sky-300">
                <Ruler className="h-4 w-4" />
                Asistente de Medidas y Superficie en Letras
              </div>
              <button
                type="button"
                onClick={calcularMedidasLetras}
                disabled={calculandoMedidas}
                className="btn-primario px-3 py-1.5 text-xs"
              >
                <Sparkles className="h-3.5 w-3.5" />
                {calculandoMedidas ? 'Convirtiendo...' : 'Pasar medidas y superficie a letras'}
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
              <div>
                <label className="etiqueta-campo text-xs">Frente (m)</label>
                <input
                  type="number"
                  step="0.01"
                  value={datosInmueble.frente_m ?? ''}
                  onChange={(e) =>
                    setDatosInmueble({ ...datosInmueble, frente_m: e.target.value ? Number(e.target.value) : null })
                  }
                  placeholder="9.65"
                  className="input-campo text-sm"
                />
              </div>
              <div>
                <label className="etiqueta-campo text-xs">Contrafrente (m)</label>
                <input
                  type="number"
                  step="0.01"
                  value={datosInmueble.contrafrente_m ?? ''}
                  onChange={(e) =>
                    setDatosInmueble({
                      ...datosInmueble,
                      contrafrente_m: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                  placeholder="igual"
                  className="input-campo text-sm"
                />
              </div>
              <div>
                <label className="etiqueta-campo text-xs">Fondo (m)</label>
                <input
                  type="number"
                  step="0.01"
                  value={datosInmueble.fondo_m ?? ''}
                  onChange={(e) =>
                    setDatosInmueble({ ...datosInmueble, fondo_m: e.target.value ? Number(e.target.value) : null })
                  }
                  placeholder="30.40"
                  className="input-campo text-sm"
                />
              </div>
              <div>
                <label className="etiqueta-campo text-xs">Contrafondo (m)</label>
                <input
                  type="number"
                  step="0.01"
                  value={datosInmueble.contrafondo_m ?? ''}
                  onChange={(e) =>
                    setDatosInmueble({
                      ...datosInmueble,
                      contrafondo_m: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                  placeholder="igual"
                  className="input-campo text-sm"
                />
              </div>
              <div>
                <label className="etiqueta-campo text-xs">Superficie (m²)</label>
                <input
                  type="number"
                  step="0.01"
                  value={datosInmueble.superficie_m2 ?? ''}
                  onChange={(e) =>
                    setDatosInmueble({
                      ...datosInmueble,
                      superficie_m2: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                  placeholder="297.31"
                  className="input-campo text-sm"
                />
              </div>
              <div>
                <label className="etiqueta-campo text-xs">Calle frente</label>
                <input
                  type="text"
                  value={datosInmueble.calle_frente || ''}
                  onChange={(e) => setDatosInmueble({ ...datosInmueble, calle_frente: e.target.value })}
                  placeholder="calle San Martín"
                  className="input-campo text-sm"
                />
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              <div>
                <label className="etiqueta-campo text-xs">Medidas lineales (texto final editable)</label>
                <textarea
                  rows={2}
                  value={datosInmueble.medidas_texto || ''}
                  onChange={(e) => setDatosInmueble({ ...datosInmueble, medidas_texto: e.target.value })}
                  className="input-campo text-sm"
                />
              </div>
              <div>
                <label className="etiqueta-campo text-xs">Superficie total (texto final editable)</label>
                <textarea
                  rows={2}
                  value={datosInmueble.superficie_texto || ''}
                  onChange={(e) => setDatosInmueble({ ...datosInmueble, superficie_texto: e.target.value })}
                  className="input-campo text-sm"
                />
              </div>
            </div>
          </div>

          {/* Linderos */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
            <div>
              <label className="etiqueta-campo text-xs">Lindero Norte</label>
              <input
                type="text"
                value={datosInmueble.lindero_norte || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, lindero_norte: e.target.value })}
                placeholder="Lote 27"
                className="input-campo text-sm"
              />
            </div>
            <div>
              <label className="etiqueta-campo text-xs">Lindero Sur</label>
              <input
                type="text"
                value={datosInmueble.lindero_sur || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, lindero_sur: e.target.value })}
                placeholder="Calle San Martín"
                className="input-campo text-sm"
              />
            </div>
            <div>
              <label className="etiqueta-campo text-xs">Lindero Este</label>
              <input
                type="text"
                value={datosInmueble.lindero_este || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, lindero_este: e.target.value })}
                placeholder="Lote 25"
                className="input-campo text-sm"
              />
            </div>
            <div>
              <label className="etiqueta-campo text-xs">Lindero Oeste</label>
              <input
                type="text"
                value={datosInmueble.lindero_oeste || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, lindero_oeste: e.target.value })}
                placeholder="Calle Sargento Cabral"
                className="input-campo text-sm"
              />
            </div>
            <div className="md:col-span-4">
              <label className="etiqueta-campo text-xs">O texto completo de linderos (si usa Noreste/Sureste/etc.)</label>
              <input
                type="text"
                value={datosInmueble.linderos_texto || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, linderos_texto: e.target.value })}
                placeholder="Ej: Noreste: Lote 10, Sureste: calle Proyectada, Suroeste: calle Proyectada, Noroeste: Lote 12"
                className="input-campo text-sm"
              />
            </div>
          </div>

          {/* Registraciones y Antecedente de Dominio */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
            <div className="md:col-span-2">
              <label className="etiqueta-campo">Matrícula / Folio Real RPI</label>
              <input
                type="text"
                value={datosInmueble.matricula_rpi || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, matricula_rpi: e.target.value })}
                placeholder="Ej: Folio Real Matrícula N° 1958"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Año / Fecha Inscripción RPI</label>
              <input
                type="text"
                value={datosInmueble.anio_inscripcion_rpi || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, anio_inscripcion_rpi: e.target.value })}
                placeholder="Ej: año 1995"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Valuación Fiscal ($)</label>
              <input
                type="number"
                step="0.01"
                value={datosInmueble.valuacion_fiscal ?? ''}
                onChange={(e) =>
                  setDatosInmueble({
                    ...datosInmueble,
                    valuacion_fiscal: e.target.value ? Number(e.target.value) : null,
                  })
                }
                placeholder="38.71"
                className="input-campo"
              />
            </div>
            <div className="md:col-span-4">
              <label className="etiqueta-campo">Antecedente de Dominio (obligatorio en Escritura y Minuta RPI)</label>
              <textarea
                rows={2}
                value={datosInmueble.antecedente_dominio || ''}
                onChange={(e) => setDatosInmueble({ ...datosInmueble, antecedente_dominio: e.target.value })}
                placeholder="Ej: correspondió el inmueble en mayor extensión al IN.VI.CO. por donación efectuada por la Municipalidad de 9 de Julio..."
                className="input-campo"
              />
            </div>
          </div>
        </div>
      )}

      {/* Datos específicos de IN.VI.CO. */}
      {esTipoInvico(tipo) && (
        <div className="tarjeta space-y-4">
          <h3 className="text-lg font-bold text-slate-900 dark:text-white">
            5. Datos del Expediente IN.VI.CO.
          </h3>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div>
              <label className="etiqueta-campo">Expediente Administrativo N°</label>
              <input
                type="text"
                value={datosInvico.numero_expediente}
                onChange={(e) => setDatosInvico({ ...datosInvico, numero_expediente: e.target.value })}
                placeholder="Ej: 900-005004/2012"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Fojas útiles del expediente</label>
              <input
                type="number"
                value={datosInvico.cantidad_fojas_expediente ?? ''}
                onChange={(e) =>
                  setDatosInvico({
                    ...datosInvico,
                    cantidad_fojas_expediente: e.target.value ? Number(e.target.value) : null,
                  })
                }
                placeholder="Ej: 31"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Precio / Monto Hipoteca ($)</label>
              <input
                type="number"
                step="0.01"
                value={datosInvico.precio_total ?? ''}
                onChange={(e) =>
                  setDatosInvico({ ...datosInvico, precio_total: e.target.value ? Number(e.target.value) : null })
                }
                placeholder="Ej: 47101.45"
                className="input-campo"
              />
            </div>

            {tipo !== 'invico_cancelacion_hipoteca' && (
              <>
                <div>
                  <label className="etiqueta-campo">Resolución N°</label>
                  <input
                    type="text"
                    value={datosInvico.numero_resolucion || ''}
                    onChange={(e) => setDatosInvico({ ...datosInvico, numero_resolucion: e.target.value })}
                    placeholder="Ej: 0841"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Fecha de Resolución</label>
                  <input
                    type="text"
                    value={datosInvico.fecha_resolucion || ''}
                    onChange={(e) => setDatosInvico({ ...datosInvico, fecha_resolucion: e.target.value })}
                    placeholder="Ej: 24 de octubre de 2001"
                    className="input-campo"
                  />
                </div>
              </>
            )}

            <div>
              <label className="etiqueta-campo">Minuta Recupero N°</label>
              <input
                type="text"
                value={datosInvico.numero_minuta || ''}
                onChange={(e) => setDatosInvico({ ...datosInvico, numero_minuta: e.target.value })}
                placeholder="Ej: 37878"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Fecha de Minuta</label>
              <input
                type="text"
                value={datosInvico.fecha_minuta || ''}
                onChange={(e) => setDatosInvico({ ...datosInvico, fecha_minuta: e.target.value })}
                placeholder="Ej: 15 de mayo de 2025"
                className="input-campo"
              />
            </div>

            {tipo === 'invico_cv_hipoteca' && (
              <>
                <div>
                  <label className="etiqueta-campo">Valores del mes de</label>
                  <input
                    type="text"
                    value={datosInvico.mes_valores_precio || ''}
                    onChange={(e) => setDatosInvico({ ...datosInvico, mes_valores_precio: e.target.value })}
                    placeholder="Ej: mayo de 2026"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Plazo (años)</label>
                  <input
                    type="number"
                    value={datosInvico.plazo_anios}
                    onChange={(e) => setDatosInvico({ ...datosInvico, plazo_anios: Number(e.target.value) })}
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Cantidad de cuotas</label>
                  <input
                    type="number"
                    value={datosInvico.cantidad_cuotas}
                    onChange={(e) => setDatosInvico({ ...datosInvico, cantidad_cuotas: Number(e.target.value) })}
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Valor cuota actual ($)</label>
                  <input
                    type="number"
                    step="0.01"
                    value={datosInvico.valor_cuota_actual ?? ''}
                    onChange={(e) =>
                      setDatosInvico({
                        ...datosInvico,
                        valor_cuota_actual: e.target.value ? Number(e.target.value) : null,
                      })
                    }
                    placeholder="Ej: 43131.32"
                    className="input-campo"
                  />
                </div>
              </>
            )}

            {tipo === 'invico_cancelacion_hipoteca' && (
              <>
                <div>
                  <label className="etiqueta-campo">N° Escritura Antecedente (compra)</label>
                  <input
                    type="number"
                    value={datosInvico.escritura_antecedente_numero ?? ''}
                    onChange={(e) =>
                      setDatosInvico({
                        ...datosInvico,
                        escritura_antecedente_numero: e.target.value ? Number(e.target.value) : null,
                      })
                    }
                    placeholder="Ej: 53"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Fecha Escritura Antecedente</label>
                  <input
                    type="text"
                    value={datosInvico.escritura_antecedente_fecha || ''}
                    onChange={(e) => setDatosInvico({ ...datosInvico, escritura_antecedente_fecha: e.target.value })}
                    placeholder="Ej: 02/10/2002"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Fecha Inscripción Hipoteca Original</label>
                  <input
                    type="text"
                    value={datosInvico.fecha_inscripcion_hipoteca || ''}
                    onChange={(e) => setDatosInvico({ ...datosInvico, fecha_inscripcion_hipoteca: e.target.value })}
                    placeholder="Ej: 16/10/2002"
                    className="input-campo"
                  />
                </div>
                <div className="md:col-span-3">
                  <label className="etiqueta-campo">Escribano/a que autorizó la escritura original</label>
                  <input
                    type="text"
                    value={datosInvico.escritura_antecedente_escribano || ''}
                    onChange={(e) =>
                      setDatosInvico({ ...datosInvico, escritura_antecedente_escribano: e.target.value })
                    }
                    placeholder="Ej: la escribana María de los Ángeles Davis de Dutto, de la ciudad de Santa Lucía"
                    className="input-campo"
                  />
                </div>
              </>
            )}

            <div className="md:col-span-3">
              <label className="etiqueta-campo">Motivo de devolución a IN.VI.CO. (solo si devuelve el expediente)</label>
              <input
                type="text"
                value={datosInvico.motivo_devolucion || ''}
                onChange={(e) => setDatosInvico({ ...datosInvico, motivo_devolucion: e.target.value })}
                placeholder="Ej: no posee adjudicación de Adrema según Plano de Mensura N° 707, lo que imposibilita realizar la escritura"
                className="input-campo"
              />
            </div>
          </div>
        </div>
      )}

      {/* Certificados Catastro / RPI y Concuerda */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {!esTipoPoder(tipo) && tipo !== 'cesion_derechos' && (
          <div className="tarjeta space-y-4">
            <h3 className="text-lg font-bold text-slate-900 dark:text-white">
              Certificados (Catastro y RPI)
            </h3>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="etiqueta-campo">Zona Catastro</label>
                <input
                  type="text"
                  value={datosCert.zona_catastro}
                  onChange={(e) => setDatosCert({ ...datosCert, zona_catastro: e.target.value })}
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">Fecha pedido Catastro/RPI</label>
                <input
                  type="date"
                  value={datosCert.fecha_pedido_catastro || ''}
                  onChange={(e) =>
                    setDatosCert({
                      ...datosCert,
                      fecha_pedido_catastro: e.target.value,
                      fecha_pedido_rpi: e.target.value,
                    })
                  }
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">N° Certificado RPI recibido</label>
                <input
                  type="text"
                  value={datosCert.numero_certificado_rpi || ''}
                  onChange={(e) => setDatosCert({ ...datosCert, numero_certificado_rpi: e.target.value })}
                  placeholder="Ej: 21141"
                  className="input-campo"
                />
              </div>
              <div>
                <label className="etiqueta-campo">Fecha Certificado RPI</label>
                <input
                  type="date"
                  value={datosCert.fecha_certificado_rpi || ''}
                  onChange={(e) => setDatosCert({ ...datosCert, fecha_certificado_rpi: e.target.value })}
                  className="input-campo"
                />
              </div>
              {tipo === 'invico_cv_hipoteca' && (
                <div>
                  <label className="etiqueta-campo">2do N° Cert. RPI (inhib. compradores)</label>
                  <input
                    type="text"
                    value={datosCert.numero_certificado_rpi_2 || ''}
                    onChange={(e) => setDatosCert({ ...datosCert, numero_certificado_rpi_2: e.target.value })}
                    placeholder="Ej: 34251"
                    className="input-campo"
                  />
                </div>
              )}
              <div>
                <label className="etiqueta-campo">Original agregado a Esc. N° (opcional)</label>
                <input
                  type="number"
                  value={datosCert.escritura_agregado_certificados ?? ''}
                  onChange={(e) =>
                    setDatosCert({
                      ...datosCert,
                      escritura_agregado_certificados: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                  placeholder="Solo si se comparte"
                  className="input-campo"
                />
              </div>
            </div>
            {diasCertRpi !== null && (
              <div
                className={`rounded-xl px-3.5 py-2 text-xs font-bold ${
                  diasCertRpi > datosCert.dias_vigencia_rpi
                    ? 'bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300'
                    : diasCertRpi >= datosCert.dias_vigencia_rpi - 7
                      ? 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300'
                      : 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300'
                }`}
              >
                Certificado RPI emitido hace {diasCertRpi} días (vigencia configurada: {datosCert.dias_vigencia_rpi} días).
              </div>
            )}
          </div>
        )}

        {/* Concuerda / Testimonio */}
        <div className="tarjeta space-y-4">
          <h3 className="text-lg font-bold text-slate-900 dark:text-white">
            Concuerda / Testimonio
          </h3>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="etiqueta-campo">Folios de Protocolo</label>
              <input
                type="text"
                value={datosConc.folios_protocolo}
                onChange={(e) => setDatosConc({ ...datosConc, folios_protocolo: e.target.value })}
                placeholder="Ej: 26 y 27"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">N° de Testimonio</label>
              <input
                type="text"
                value={datosConc.numero_testimonio}
                onChange={(e) => setDatosConc({ ...datosConc, numero_testimonio: e.target.value })}
                placeholder="Primer"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Fojas de Testimonio</label>
              <input
                type="text"
                value={datosConc.fojas_testimonio}
                onChange={(e) => setDatosConc({ ...datosConc, fojas_testimonio: e.target.value })}
                placeholder='Ej: “T”00063936/37 (Fotocopiados)'
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Cantidad de fojas</label>
              <input
                type="number"
                min={1}
                value={datosConc.cantidad_fojas_testimonio}
                onChange={(e) =>
                  setDatosConc({ ...datosConc, cantidad_fojas_testimonio: Number(e.target.value) })
                }
                className="input-campo"
              />
            </div>
            {tipo === 'invico_cv_hipoteca' && (
              <>
                <div>
                  <label className="etiqueta-campo">Fojas 2do Testimonio (Hipoteca)</label>
                  <input
                    type="text"
                    value={datosConc.fojas_testimonio_hipoteca || ''}
                    onChange={(e) => setDatosConc({ ...datosConc, fojas_testimonio_hipoteca: e.target.value })}
                    placeholder="Si difiere del de CV"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Cant. fojas Hipoteca</label>
                  <input
                    type="number"
                    min={1}
                    value={datosConc.cantidad_fojas_testimonio_hipoteca ?? 3}
                    onChange={(e) =>
                      setDatosConc({ ...datosConc, cantidad_fojas_testimonio_hipoteca: Number(e.target.value) })
                    }
                    className="input-campo"
                  />
                </div>
              </>
            )}
            <div>
              <label className="etiqueta-campo">Fecha de expedición</label>
              <input
                type="date"
                value={datosConc.fecha_expedicion || ''}
                onChange={(e) => setDatosConc({ ...datosConc, fecha_expedicion: e.target.value })}
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Destinatario personalizado (opcional)</label>
              <input
                type="text"
                value={datosConc.destinatario_custom || ''}
                onChange={(e) => setDatosConc({ ...datosConc, destinatario_custom: e.target.value })}
                placeholder="Ej: Autorizado: Santiago Araujo"
                className="input-campo"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Selección de documentos Word a generar / regenerar */}
      <div className="tarjeta space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-lg font-bold text-slate-900 dark:text-white">
              {editandoId
                ? 'Qué archivos Word regenerar ahora (los desmarcados conservan tus ediciones manuales)'
                : 'Paquete de archivos Word a generar en este paso'}
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Podés empezar marcando solo Catastro + RPI, y luego cuando llegan los certificados marcás Escritura, Concuerda, Minuta y Notas.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setDocsSeleccionados(docsDefectoParaTipo(tipo))}
              className="btn-secundario px-2.5 py-1 text-xs"
            >
              Marcar paquete estándar
            </button>
            <button
              type="button"
              onClick={() => setDocsSeleccionados([])}
              className="btn-secundario px-2.5 py-1 text-xs"
            >
              Desmarcar todos (solo guardar datos)
            </button>
          </div>
        </div>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {docsDisponibles.map((doc) => {
            const marcado = docsSeleccionados.includes(doc.id)
            return (
              <label
                key={doc.id}
                className={`flex cursor-pointer items-center gap-2.5 rounded-xl border px-3.5 py-2.5 text-sm font-bold transition ${
                  marcado
                    ? 'border-notaria-500 bg-notaria-50 text-notaria-900 dark:border-sky-500 dark:bg-sky-950/40 dark:text-sky-200'
                    : 'border-slate-200 bg-white text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-400'
                }`}
              >
                <input
                  type="checkbox"
                  checked={marcado}
                  onChange={() => toggleDocSeleccionado(doc.id)}
                  className="h-4 w-4 rounded"
                />
                {doc.etiqueta}
              </label>
            )
          })}
        </div>
      </div>

      <div className="flex flex-wrap justify-end gap-3">
        <button type="button" onClick={() => setModo('tablero')} className="btn-secundario">
          Cancelar
        </button>
        <button type="submit" disabled={guardando} className="btn-exito">
          <Save className="h-5 w-5" />
          {guardando
            ? 'Generando documentos...'
            : editandoId
              ? `Guardar y regenerar (${docsSeleccionados.length} Word)`
              : `Guardar expediente y generar (${docsSeleccionados.length} Word)`}
        </button>
      </div>
    </form>
  )
}
