import React, { useState } from 'react'
import { Edit3, Plus, Search, Star, Trash2, Users } from 'lucide-react'
import { api } from '../api/client'
import { PersonaFormCard, personaVacia } from '../components/PersonaFormCard'
import type { ComparecienteActa, Persona } from '../types'

interface PersonasProps {
  personas: Persona[]
  onRefrescar: () => void
}

export const Personas: React.FC<PersonasProps> = ({ personas, onRefrescar }) => {
  const [buscar, setBuscar] = useState('')
  const [editandoId, setEditandoId] = useState<string | null>(null)
  const [mostrarForm, setMostrarForm] = useState(false)
  const [formComp, setFormComp] = useState<ComparecienteActa>({
    persona: personaVacia(),
    rol: 'CLIENTE',
    articulo_306: 'b',
    es_menor: false,
  })
  const [guardando, setGuardando] = useState(false)

  const filtradas = personas.filter((p) => {
    if (!buscar.trim()) return true
    const q = buscar.toLowerCase()
    return `${p.apellido} ${p.nombre} ${p.dni} ${p.domicilio}`.toLowerCase().includes(q)
  })

  const abrirNuevo = () => {
    setEditandoId(null)
    setFormComp({
      persona: { ...personaVacia(), es_frecuente: true },
      rol: 'CLIENTE',
      articulo_306: 'b',
      es_menor: false,
    })
    setMostrarForm(true)
  }

  const abrirEditar = (p: Persona) => {
    setEditandoId(p.id)
    setFormComp({
      persona_id: p.id,
      persona: { ...p },
      rol: 'CLIENTE',
      articulo_306: 'b',
      es_menor: false,
    })
    setMostrarForm(true)
  }

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault()
    setGuardando(true)
    try {
      await api.guardarPersona(
        {
          ...formComp.persona,
          fecha_nacimiento: formComp.persona.fecha_nacimiento || null,
        },
        editandoId || undefined,
      )
      setMostrarForm(false)
      onRefrescar()
    } catch (err) {
      alert(err instanceof Error ? err.message : 'No se pudo guardar la persona')
    } finally {
      setGuardando(false)
    }
  }

  const toggleFrecuente = async (p: Persona) => {
    await api.guardarPersona({ ...p, es_frecuente: !p.es_frecuente }, p.id)
    onRefrescar()
  }

  const eliminar = async (p: Persona) => {
    if (!confirm(`¿Eliminar a ${p.apellido}, ${p.nombre} de la agenda?`)) return
    await api.eliminarPersona(p.id)
    onRefrescar()
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">Agenda de Clientes y Propietarios</h2>
          <p className="mt-1 text-base text-slate-600 dark:text-slate-400">
            Cada persona que cargás en un acta se guarda sola acá. Marcá con estrella los propietarios habituales (ej. Raúl Piazza, Cyntia Zalazar, Natalia Repiso).
          </p>
        </div>
        <button type="button" onClick={abrirNuevo} className="btn-primario">
          <Plus className="h-5 w-5" />
          Agregar Cliente
        </button>
      </div>

      {mostrarForm && (
        <form onSubmit={guardar} className="tarjeta space-y-4">
          <PersonaFormCard
            titulo={editandoId ? 'Editar Cliente' : 'Nuevo Cliente'}
            valor={formComp}
            personasAgenda={[]}
            onChange={setFormComp}
          />
          <label className="flex cursor-pointer items-center gap-2.5 text-base font-semibold text-slate-800 dark:text-slate-200">
            <input
              type="checkbox"
              checked={formComp.persona.es_frecuente}
              onChange={(e) =>
                setFormComp({
                  ...formComp,
                  persona: { ...formComp.persona, es_frecuente: e.target.checked },
                })
              }
              className="h-5 w-5 rounded"
            />
            Marcar como cliente frecuente (aparece primero al buscar)
          </label>
          <div className="flex justify-end gap-3">
            <button type="button" onClick={() => setMostrarForm(false)} className="btn-secundario">
              Cancelar
            </button>
            <button type="submit" disabled={guardando} className="btn-exito">
              {guardando ? 'Guardando...' : 'Guardar en Agenda'}
            </button>
          </div>
        </form>
      )}

      <div className="tarjeta">
        <div className="relative mb-4">
          <Search className="pointer-events-none absolute left-4 top-3.5 h-5 w-5 text-slate-400" />
          <input
            type="text"
            value={buscar}
            onChange={(e) => setBuscar(e.target.value)}
            placeholder="Buscar cliente por apellido, nombre o DNI..."
            className="input-campo pl-12"
          />
        </div>

        {filtradas.length === 0 ? (
          <div className="py-10 text-center text-slate-500">
            <Users className="mx-auto mb-2 h-10 w-10 text-slate-300" />
            Todavía no hay clientes cargados.
          </div>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {filtradas.map((p) => (
              <div key={p.id} className="flex flex-wrap items-center justify-between gap-3 py-3.5">
                <div className="flex items-start gap-3">
                  <button
                    type="button"
                    onClick={() => toggleFrecuente(p)}
                    className={`mt-1 ${p.es_frecuente ? 'text-amber-500' : 'text-slate-300 hover:text-amber-400 dark:text-slate-600'}`}
                    title="Marcar o desmarcar como frecuente"
                  >
                    <Star className="h-5 w-5 fill-current" />
                  </button>
                  <div>
                    <div className="text-base font-bold text-slate-900 dark:text-white">
                      {p.apellido}, {p.nombre}
                    </div>
                    <div className="text-sm text-slate-600 dark:text-slate-400">
                      DNI {p.dni} {p.cuil ? `· CUIL ${p.cuil}` : ''} · {p.domicilio}
                      {p.localidad ? ` (${p.localidad})` : ''}
                    </div>
                  </div>
                </div>
                <div className="flex gap-2">
                  <button type="button" onClick={() => abrirEditar(p)} className="btn-secundario text-sm">
                    <Edit3 className="h-4 w-4" />
                    Editar
                  </button>
                  <button
                    type="button"
                    onClick={() => eliminar(p)}
                    className="rounded-xl border border-rose-200 px-3 py-2 text-rose-600 hover:bg-rose-50"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
