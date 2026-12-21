import React, { useState } from 'react'
import { QrCode, Search, Trash2, UserCheck, Sparkles } from 'lucide-react'
import { api } from '../api/client'
import { calcularCuilLocal, formatearDni, limpiarDni } from '../utils/cuil'
import type { ComparecienteActa, EstadoCivil, Persona, PersonaBase, Sexo } from '../types'

interface PersonaFormCardProps {
  titulo: string
  valor: ComparecienteActa
  personasAgenda: Persona[]
  puedeEliminar?: boolean
  mostrarCamposMenor?: boolean
  mostrarCampoGarante?: boolean
  onChange: (nuevo: ComparecienteActa) => void
  onEliminar?: () => void
}

export function personaVacia(): PersonaBase {
  return {
    apellido: '',
    nombre: '',
    dni: '',
    cuil: '',
    fecha_nacimiento: '',
    sexo: 'M',
    estado_civil: 'soltero',
    nupcias: 'primeras nupcias',
    conyuge_nombre: '',
    padres: '',
    nacionalidad: 'Argentina',
    domicilio: '',
    localidad: '',
    departamento: '',
    provincia: '',
    telefono: '',
    email: '',
    es_frecuente: false,
    notas: '',
  }
}

function normalizarNacionalidadFemenina(nacionalidadActual: string): string {
  const raw = (nacionalidadActual || '').trim()
  if (!raw) return 'argentina'
  const nac = raw.toLowerCase()
  const mapaF: Record<string, string> = {
    argentino: 'argentina',
    boliviano: 'boliviana',
    paraguayo: 'paraguaya',
    uruguayo: 'uruguaya',
    brasileño: 'brasileña',
    brasileno: 'brasileña',
    chileno: 'chilena',
    peruano: 'peruana',
    venezolano: 'venezolana',
    colombiano: 'colombiana',
    ecuatoriano: 'ecuatoriana',
    italiano: 'italiana',
    español: 'española',
    espanol: 'española',
    mexicano: 'mexicana',
  }
  const fem = mapaF[nac]
  if (!fem) return raw
  return raw[0] === raw[0].toUpperCase() ? fem[0].toUpperCase() + fem.slice(1) : fem
}

export const PersonaFormCard: React.FC<PersonaFormCardProps> = ({
  titulo,
  valor,
  personasAgenda,
  puedeEliminar = false,
  mostrarCamposMenor = false,
  mostrarCampoGarante = false,
  onChange,
  onEliminar,
}) => {
  const [busqueda, setBusqueda] = useState('')
  const [mostrarLista, setMostrarLista] = useState(false)
  const [codigoDni, setCodigoDni] = useState('')
  const [mostrarLector, setMostrarLector] = useState(false)
  const [msgDni, setMsgDni] = useState<string | null>(null)

  const p = valor.persona

  const actualizarPersona = (cambios: Partial<PersonaBase>) => {
    onChange({
      ...valor,
      persona: { ...p, ...cambios },
    })
  }

  const sugerencias = busqueda.trim()
    ? personasAgenda
        .filter((per) =>
          `${per.apellido} ${per.nombre} ${per.dni}`.toLowerCase().includes(busqueda.toLowerCase()),
        )
        .slice(0, 6)
    : personasAgenda.filter((per) => per.es_frecuente).slice(0, 6)

  const elegirDeAgenda = (per: Persona) => {
    onChange({
      ...valor,
      persona_id: per.id,
      persona: {
        apellido: per.apellido,
        nombre: per.nombre,
        dni: per.dni,
        cuil: per.cuil || '',
        fecha_nacimiento: per.fecha_nacimiento || '',
        sexo: per.sexo,
        estado_civil: per.estado_civil,
        nupcias: per.nupcias || 'primeras nupcias',
        conyuge_nombre: per.conyuge_nombre || '',
        padres: per.padres || '',
        nacionalidad: normalizarNacionalidadFemenina(per.nacionalidad || 'argentina'),
        domicilio: per.domicilio,
        localidad: per.localidad || '',
        departamento: per.departamento || '',
        provincia: per.provincia || '',
        telefono: per.telefono || '',
        email: per.email || '',
        es_frecuente: per.es_frecuente,
        notas: per.notas || '',
      },
    })
    setBusqueda('')
    setMostrarLista(false)
  }

  const aplicarCuilSincrono = (dniActual: string, sexoActual: Sexo, cambiosExtra: Partial<PersonaBase> = {}) => {
    const digitos = limpiarDni(dniActual)
    const cambios: Partial<PersonaBase> = { ...cambiosExtra, sexo: sexoActual }
    if (digitos.length >= 7 && digitos.length <= 8) {
      const cuilCalc = calcularCuilLocal(digitos, sexoActual)
      cambios.dni = formatearDni(digitos)
      if (cuilCalc) cambios.cuil = cuilCalc
    }
    actualizarPersona(cambios)
  }

  const procesarCodigoDni = async () => {
    if (!codigoDni.trim()) return
    setMsgDni(null)
    try {
      const res = await api.parsearDni(codigoDni)
      if (res.persona_existente) {
        elegirDeAgenda(res.persona_existente)
        setMsgDni('¡Persona encontrada en la agenda! Se completaron todos sus datos.')
      } else {
        const d = res.datos_leidos
        actualizarPersona({
          apellido: d.apellido || p.apellido,
          nombre: d.nombre || p.nombre,
          dni: d.dni || p.dni,
          cuil: d.cuil || p.cuil,
          sexo: (d.sexo as Sexo) || p.sexo,
          fecha_nacimiento: d.fecha_nacimiento || p.fecha_nacimiento,
          nacionalidad: d.nacionalidad || p.nacionalidad,
        })
        setMsgDni('Datos leídos del DNI. Solo falta completar el domicilio.')
      }
      setCodigoDni('')
      setMostrarLector(false)
    } catch (err) {
      setMsgDni(err instanceof Error ? err.message : 'No se pudo leer el código del DNI.')
    }
  }

  return (
    <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5 dark:border-slate-700 dark:bg-slate-800/60">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="rounded-lg bg-notaria-600 px-3 py-1 text-sm font-bold text-white dark:bg-sky-600">
            {titulo}
          </span>
          {valor.persona_id && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-300">
              <UserCheck className="h-3.5 w-3.5" /> En agenda
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setMostrarLector((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-notaria-200 bg-white px-3 py-1.5 text-sm font-semibold text-notaria-700 hover:bg-notaria-50 dark:border-slate-600 dark:bg-slate-800 dark:text-sky-300 dark:hover:bg-slate-700"
          >
            <QrCode className="h-4 w-4" />
            Leer código DNI
          </button>
          {puedeEliminar && onEliminar && (
            <button
              type="button"
              onClick={onEliminar}
              className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-white px-3 py-1.5 text-sm font-semibold text-rose-700 hover:bg-rose-50 dark:border-rose-800 dark:bg-slate-800 dark:text-rose-400 dark:hover:bg-rose-950/50"
            >
              <Trash2 className="h-4 w-4" />
              Quitar
            </button>
          )}
        </div>
      </div>

      {/* Buscador rápido en Agenda */}
      <div className="relative mb-4">
        <div className="relative">
          <Search className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-slate-400" />
          <input
            type="text"
            value={busqueda}
            onFocus={() => setMostrarLista(true)}
            onBlur={() => setTimeout(() => setMostrarLista(false), 180)}
            onChange={(e) => {
              setBusqueda(e.target.value)
              setMostrarLista(true)
            }}
            placeholder="Buscar cliente ya cargado por apellido o DNI (o elegir frecuente)..."
            className="input-campo pl-11"
          />
        </div>
        {mostrarLista && sugerencias.length > 0 && (
          <div className="absolute z-20 mt-1 w-full rounded-xl border border-slate-200 bg-white py-1 shadow-lg dark:border-slate-700 dark:bg-slate-800">
            {sugerencias.map((per) => (
              <button
                key={per.id}
                type="button"
                onMouseDown={() => elegirDeAgenda(per)}
                className="flex w-full items-center justify-between px-4 py-2.5 text-left hover:bg-notaria-50 dark:hover:bg-slate-700"
              >
                <div>
                  <span className="font-bold text-slate-800 dark:text-slate-100">
                    {per.apellido}, {per.nombre}
                  </span>
                  <span className="ml-2 text-sm text-slate-500 dark:text-slate-400">DNI {per.dni}</span>
                </div>
                {per.es_frecuente && (
                  <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-bold text-amber-800 dark:bg-amber-900/60 dark:text-amber-300">
                    Frecuente
                  </span>
                )}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Lector de código de barras PDF417 del DNI */}
      {mostrarLector && (
        <div className="mb-4 rounded-xl border border-notaria-200 bg-notaria-50 p-4 dark:border-sky-800 dark:bg-sky-950/40">
          <label className="etiqueta-campo text-notaria-800 dark:text-sky-300">
            Escanee o pegue el código de barras del dorso del DNI (PDF417)
          </label>
          <div className="flex gap-2">
            <input
              type="text"
              value={codigoDni}
              onChange={(e) => setCodigoDni(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault()
                  procesarCodigoDni()
                }
              }}
              placeholder="Ej: 00456789123@FERNANDEZ@RODRIGO@M@45456802@A@19/10/2003@..."
              className="input-campo flex-1"
              autoFocus
            />
            <button type="button" onClick={procesarCodigoDni} className="btn-primario">
              Cargar DNI
            </button>
          </div>
        </div>
      )}

      {msgDni && (
        <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800">
          {msgDni}
        </div>
      )}

      {/* Campos principales */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div>
          <label className="etiqueta-campo">Apellido *</label>
          <input
            type="text"
            required
            value={p.apellido}
            onChange={(e) => actualizarPersona({ apellido: e.target.value })}
            placeholder="Ej: FERNÁNDEZ"
            className="input-campo uppercase"
          />
        </div>
        <div>
          <label className="etiqueta-campo">Nombre/s *</label>
          <input
            type="text"
            required
            value={p.nombre}
            onChange={(e) => actualizarPersona({ nombre: e.target.value })}
            placeholder="Ej: RODRIGO EMANUEL"
            className="input-campo uppercase"
          />
        </div>
        <div>
          <label className="etiqueta-campo">Rol en el trámite</label>
          <input
            type="text"
            value={valor.rol}
            onChange={(e) => onChange({ ...valor, rol: e.target.value })}
            placeholder="Ej: VENDEDOR, COMODANTE..."
            className="input-campo uppercase"
          />
        </div>

        <div>
          <label className="etiqueta-campo">D.N.I. *</label>
          <input
            type="text"
            required
            value={p.dni}
            onChange={(e) => {
              const nuevoDni = e.target.value
              const digitos = limpiarDni(nuevoDni)
              const cuilAuto = digitos.length >= 7 && digitos.length <= 8 ? calcularCuilLocal(digitos, p.sexo) : p.cuil
              actualizarPersona({ dni: nuevoDni, cuil: cuilAuto || '' })
            }}
            onBlur={() => aplicarCuilSincrono(p.dni, p.sexo)}
            placeholder="Ej: 45.456.802"
            className="input-campo"
          />
        </div>
        <div>
          <label className="etiqueta-campo">Sexo (define género automático) *</label>
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              onClick={() => aplicarCuilSincrono(p.dni, 'M')}
              className={`rounded-xl border-2 px-3 py-3 text-sm font-bold transition ${
                p.sexo === 'M'
                  ? 'border-notaria-600 bg-notaria-600 text-white shadow-sm dark:border-sky-500 dark:bg-sky-600'
                  : 'border-slate-300 bg-white text-slate-700 hover:border-notaria-300 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200'
              }`}
            >
              Masculino
            </button>
            <button
              type="button"
              onClick={() => aplicarCuilSincrono(p.dni, 'F')}
              className={`rounded-xl border-2 px-3 py-3 text-sm font-bold transition ${
                p.sexo === 'F'
                  ? 'border-notaria-600 bg-notaria-600 text-white shadow-sm dark:border-sky-500 dark:bg-sky-600'
                  : 'border-slate-300 bg-white text-slate-700 hover:border-notaria-300 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200'
              }`}
            >
              Femenino
            </button>
          </div>
        </div>
        <div>
          <label className="etiqueta-campo flex items-center justify-between">
            <span>C.U.I.L.</span>
            <button
              type="button"
              onClick={() => aplicarCuilSincrono(p.dni, p.sexo)}
              className="inline-flex items-center gap-1 text-xs font-bold text-notaria-600 hover:underline"
            >
              <Sparkles className="h-3 w-3" /> Recalcular
            </button>
          </label>
          <input
            type="text"
            value={p.cuil || ''}
            onChange={(e) => actualizarPersona({ cuil: e.target.value })}
            placeholder="Se calcula solo con DNI + Sexo"
            className="input-campo"
          />
        </div>

        <div>
          <label className="etiqueta-campo">Fecha de nacimiento</label>
          <input
            type="date"
            value={p.fecha_nacimiento || ''}
            onChange={(e) => actualizarPersona({ fecha_nacimiento: e.target.value || null })}
            className="input-campo"
          />
        </div>
        <div>
          <label className="etiqueta-campo">Estado civil</label>
          <select
            value={p.estado_civil}
            onChange={(e) => actualizarPersona({ estado_civil: e.target.value as EstadoCivil })}
            className="input-campo"
          >
            <option value="soltero">{p.sexo === 'F' ? 'Soltera' : 'Soltero'}</option>
            <option value="casado">{p.sexo === 'F' ? 'Casada' : 'Casado'}</option>
            <option value="divorciado">{p.sexo === 'F' ? 'Divorciada' : 'Divorciado'}</option>
            <option value="viudo">{p.sexo === 'F' ? 'Viuda' : 'Viudo'}</option>
          </select>
        </div>
        <div>
          <label className="etiqueta-campo">
            {p.estado_civil === 'casado' || p.estado_civil === 'divorciado'
              ? 'Nombre del cónyuge / ex cónyuge'
              : 'Nombre de los padres (opcional)'}
          </label>
          {p.estado_civil === 'casado' || p.estado_civil === 'divorciado' ? (
            <input
              type="text"
              value={p.conyuge_nombre || ''}
              onChange={(e) => actualizarPersona({ conyuge_nombre: e.target.value })}
              placeholder="Ej: Laura Delgado"
              className="input-campo"
            />
          ) : (
            <input
              type="text"
              value={p.padres || ''}
              onChange={(e) => actualizarPersona({ padres: e.target.value })}
              placeholder="Ej: Rosa Molina y Juan Galarza"
              className="input-campo"
            />
          )}
        </div>

        <div className="md:col-span-2">
          <label className="etiqueta-campo">Domicilio (calle/barrio y altura, o domicilio completo) *</label>
          <input
            type="text"
            required
            value={p.domicilio}
            onChange={(e) => actualizarPersona({ domicilio: e.target.value })}
            placeholder="Ej: calle Lavalle 1050 (o Barrio 100 Viviendas, Manzana A, casa 8)"
            className="input-campo"
          />
        </div>
        <div>
          <label className="etiqueta-campo">De nacionalidad</label>
          <input
            type="text"
            list={`nacionalidades-${titulo}`}
            value={p.nacionalidad}
            onChange={(e) => actualizarPersona({ nacionalidad: e.target.value })}
            placeholder="Argentina / Boliviana / Paraguaya"
            className="input-campo"
          />
          <datalist id={`nacionalidades-${titulo}`}>
            <option value="Argentina" />
            <option value="Boliviana" />
            <option value="Paraguaya" />
            <option value="Uruguaya" />
            <option value="Brasileña" />
            <option value="Chilena" />
            <option value="Peruana" />
          </datalist>
        </div>

        <div>
          <label className="etiqueta-campo flex items-center justify-between gap-2">
            <span>Localidad (opcional)</span>
            <span className="flex items-center gap-2">
              <button
                type="button"
                onClick={() =>
                  actualizarPersona({
                    localidad: 'Santa Lucía',
                    departamento: 'Lavalle',
                    provincia: 'Corrientes',
                  })
                }
                className="text-xs font-bold text-notaria-600 hover:underline dark:text-sky-400"
              >
                Santa Lucía
              </button>
              {(p.localidad || p.departamento || p.provincia) && (
                <button
                  type="button"
                  onClick={() =>
                    actualizarPersona({
                      localidad: '',
                      departamento: '',
                      provincia: '',
                    })
                  }
                  className="text-xs font-semibold text-slate-500 hover:underline dark:text-slate-400"
                >
                  Limpiar
                </button>
              )}
            </span>
          </label>
          <input
            type="text"
            value={p.localidad}
            onChange={(e) => actualizarPersona({ localidad: e.target.value })}
            placeholder="Ej: Santa Lucía, Goya..."
            className="input-campo"
          />
        </div>
        <div>
          <label className="etiqueta-campo">Departamento (opcional)</label>
          <input
            type="text"
            value={p.departamento}
            onChange={(e) => actualizarPersona({ departamento: e.target.value })}
            placeholder="Ej: Lavalle, Goya..."
            className="input-campo"
          />
        </div>
        <div>
          <label className="etiqueta-campo">Provincia (opcional)</label>
          <input
            type="text"
            value={p.provincia}
            onChange={(e) => actualizarPersona({ provincia: e.target.value })}
            placeholder="Ej: Corrientes"
            className="input-campo"
          />
        </div>
      </div>

      {/* Campos opcionales para menor / garante */}
      {mostrarCamposMenor && valor.es_menor && (
        <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-4 dark:border-amber-800 dark:bg-amber-950/40">
          <label className="etiqueta-campo text-amber-900 dark:text-amber-300">
            Acreditación del vínculo (Acta de Nacimiento del menor)
          </label>
          <input
            type="text"
            value={valor.acta_nacimiento_texto || ''}
            onChange={(e) => onChange({ ...valor, acta_nacimiento_texto: e.target.value })}
            placeholder="Ej: Acta de Nacimiento N° 717, Tomo 142, Folio 59, año 2008, Registro Provincial de las Personas Delegación Goya"
            className="input-campo"
          />
        </div>
      )}

      {mostrarCampoGarante && (
        <div className="mt-4">
          <label className="etiqueta-campo">Recibo de sueldo / constancia del garante (opcional)</label>
          <input
            type="text"
            value={valor.recibo_sueldo_garante || ''}
            onChange={(e) => onChange({ ...valor, recibo_sueldo_garante: e.target.value })}
            placeholder="Ej: Recibo de sueldo otorgado por la Municipalidad de Santa Lucía"
            className="input-campo"
          />
        </div>
      )}
    </div>
  )
}
