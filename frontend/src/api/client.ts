import type {
  Acta,
  ActaCreate,
  ActaUpdate,
  ArchivoGenerado,
  ConfiguracionSistema,
  CorrelativoProtocoloSugerido,
  CorrelativoSugerido,
  EstadoExpediente,
  EstadoSincronizacion,
  ExpedienteEscritura,
  ExpedienteEscrituraCreate,
  ExpedienteEscrituraUpdate,
  FotocopiaRegistro,
  FotocopiaRequest,
  Inmueble,
  InmuebleBase,
  Persona,
  PersonaBase,
  Sexo,
} from '../types'

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  if (!res.ok) {
    let detalle = `Error ${res.status}`
    try {
      const body = await res.json()
      detalle = body.detail || JSON.stringify(body)
    } catch {
      detalle = await res.text()
    }
    throw new Error(detalle)
  }
  return res.json() as Promise<T>
}

export const api = {
  // Configuración y Drive
  obtenerConfig: () => req<ConfiguracionSistema>('/api/configuracion'),
  guardarConfig: (cfg: ConfiguracionSistema) =>
    req<ConfiguracionSistema>('/api/configuracion', {
      method: 'PUT',
      body: JSON.stringify(cfg),
    }),
  estadoSync: () => req<EstadoSincronizacion>('/api/configuracion/sincronizacion'),
  abrirCarpetaDrive: () =>
    req<{ ok: boolean; ruta: string }>('/api/configuracion/abrir-carpeta', { method: 'POST' }),

  // Personas
  listarPersonas: (buscar?: string) =>
    req<Persona[]>(`/api/personas${buscar ? `?buscar=${encodeURIComponent(buscar)}` : ''}`),
  guardarPersona: (data: PersonaBase, id?: string) =>
    req<Persona>(id ? `/api/personas/${id}` : '/api/personas', {
      method: id ? 'PUT' : 'POST',
      body: JSON.stringify(data),
    }),
  eliminarPersona: (id: string) =>
    req<{ ok: boolean }>(`/api/personas/${id}`, { method: 'DELETE' }),
  parsearDni: (codigo: string) =>
    req<{ datos_leidos: Partial<PersonaBase>; persona_existente: Persona | null }>(
      '/api/personas/parsear-dni',
      { method: 'POST', body: JSON.stringify({ codigo }) },
    ),
  calcularCuil: (dni: string, sexo: Sexo) =>
    req<{ dni: string; cuil: string; valido: boolean }>(
      `/api/personas/util/calcular-cuil?dni=${encodeURIComponent(dni)}&sexo=${sexo}`,
    ),

  // Inmuebles
  listarInmuebles: (buscar?: string) =>
    req<Inmueble[]>(`/api/inmuebles${buscar ? `?buscar=${encodeURIComponent(buscar)}` : ''}`),
  guardarInmueble: (data: InmuebleBase, id?: string) =>
    req<Inmueble>(id ? `/api/inmuebles/${id}` : '/api/inmuebles', {
      method: id ? 'PUT' : 'POST',
      body: JSON.stringify(data),
    }),
  eliminarInmueble: (id: string) =>
    req<{ ok: boolean }>(`/api/inmuebles/${id}`, { method: 'DELETE' }),

  // Actas
  sugerirCorrelativo: (libro?: string) =>
    req<CorrelativoSugerido>(
      `/api/actas/sugerir-correlativo${libro ? `?libro=${encodeURIComponent(libro)}` : ''}`,
    ),
  listarActas: (params?: { libro?: string; buscar?: string; tipo?: string }) => {
    const sp = new URLSearchParams()
    if (params?.libro) sp.set('libro', params.libro)
    if (params?.buscar) sp.set('buscar', params.buscar)
    if (params?.tipo) sp.set('tipo', params.tipo)
    const q = sp.toString()
    return req<Acta[]>(`/api/actas${q ? `?${q}` : ''}`)
  },
  crearActa: (data: ActaCreate) =>
    req<Acta>('/api/actas', { method: 'POST', body: JSON.stringify(data) }),
  actualizarActa: (id: string, data: ActaUpdate) =>
    req<Acta>(`/api/actas/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  eliminarActa: (id: string) =>
    req<{ ok: boolean }>(`/api/actas/${id}`, { method: 'DELETE' }),
  generarIndice: (libro?: string) =>
    req<{ ok: boolean; cantidad_actas: number; archivo: ArchivoGenerado }>(
      `/api/actas/generar-indice${libro ? `?libro=${encodeURIComponent(libro)}` : ''}`,
      { method: 'POST' },
    ),
  ubicarIndice: (libro?: string) =>
    req<{ ok: boolean; archivo: string; ruta: string }>(
      `/api/actas/indice/ubicar${libro ? `?libro=${encodeURIComponent(libro)}` : ''}`,
      { method: 'POST' },
    ),

  // Fotocopias
  listarFotocopias: () => req<FotocopiaRegistro[]>('/api/fotocopias'),
  crearFotocopia: (data: FotocopiaRequest) =>
    req<FotocopiaRegistro>('/api/fotocopias', { method: 'POST', body: JSON.stringify(data) }),

  // Escrituras / Protocolo e IN.VI.CO. (Fase 2)
  sugerirCorrelativoProtocolo: (anio?: number) =>
    req<CorrelativoProtocoloSugerido>(
      `/api/escrituras/sugerir-correlativo${anio ? `?anio=${anio}` : ''}`,
    ),
  listarEscrituras: (params?: { anio?: number; tipo?: string; estado?: string; buscar?: string }) => {
    const sp = new URLSearchParams()
    if (params?.anio) sp.set('anio', String(params.anio))
    if (params?.tipo) sp.set('tipo', params.tipo)
    if (params?.estado) sp.set('estado', params.estado)
    if (params?.buscar) sp.set('buscar', params.buscar)
    const q = sp.toString()
    return req<ExpedienteEscritura[]>(`/api/escrituras${q ? `?${q}` : ''}`)
  },
  crearEscritura: (data: ExpedienteEscrituraCreate) =>
    req<ExpedienteEscritura>('/api/escrituras', { method: 'POST', body: JSON.stringify(data) }),
  actualizarEscritura: (id: string, data: ExpedienteEscrituraUpdate) =>
    req<ExpedienteEscritura>(`/api/escrituras/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  cambiarEstadoEscritura: (id: string, estado: EstadoExpediente, notas_internas?: string | null) =>
    req<ExpedienteEscritura>(`/api/escrituras/${id}/estado`, {
      method: 'PATCH',
      body: JSON.stringify({ estado, notas_internas }),
    }),
  eliminarEscritura: (id: string) =>
    req<{ ok: boolean }>(`/api/escrituras/${id}`, { method: 'DELETE' }),
  generarIndiceProtocolo: (anio?: number) =>
    req<{ ok: boolean; anio: number; cantidad_escrituras: number; archivo: ArchivoGenerado }>(
      `/api/escrituras/generar-indice${anio ? `?anio=${anio}` : ''}`,
      { method: 'POST' },
    ),
  ubicarIndiceProtocolo: (anio?: number) =>
    req<{ ok: boolean; archivo: string; ruta: string }>(
      `/api/escrituras/indice/ubicar${anio ? `?anio=${anio}` : ''}`,
      { method: 'POST' },
    ),
  medidasALetras: (payload: {
    frente_m?: number | null
    fondo_m?: number | null
    contrafrente_m?: number | null
    contrafondo_m?: number | null
    calle_frente?: string | null
    superficie_m2?: number | null
  }) =>
    req<{ medidas_texto: string; superficie_texto: string; superficie_estimada_m2: number | null }>(
      '/api/escrituras/util/medidas-letras',
      { method: 'POST', body: JSON.stringify(payload) },
    ),

  // Archivos (.docx)
  abrirEnWord: (rutaRelativa: string) =>
    req<{ ok: boolean; archivo: string }>(
      `/api/actas/archivos/abrir?ruta=${encodeURIComponent(rutaRelativa)}`,
      { method: 'POST' },
    ),
  ubicarArchivo: (rutaRelativa: string) =>
    req<{ ok: boolean; archivo: string; ruta: string }>(
      `/api/actas/archivos/ubicar?ruta=${encodeURIComponent(rutaRelativa)}`,
      { method: 'POST' },
    ),
  urlDescarga: (rutaRelativa: string) =>
    `/api/actas/archivos/descargar?ruta=${encodeURIComponent(rutaRelativa)}`,
}
