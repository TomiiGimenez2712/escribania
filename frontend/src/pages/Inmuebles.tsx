import React, { useState } from 'react'
import { Building2, Edit3, Plus, Trash2 } from 'lucide-react'
import { api } from '../api/client'
import type { Inmueble, InmuebleBase, Persona } from '../types'

interface InmueblesProps {
  inmuebles: Inmueble[]
  personas: Persona[]
  onRefrescar: () => void
}

function inmuebleVacio(): InmuebleBase {
  return {
    alias: '',
    propietario_id: '',
    direccion: '',
    localidad: 'Santa Lucía',
    departamento: 'Lavalle',
    provincia: 'Corrientes',
    tipo_inmueble: 'vivienda',
    adrema: '',
    manzana_lote: '',
    descripcion_ambientes: '',
    inventario_muebles: '',
    capacidad_maxima: null,
  }
}

export const Inmuebles: React.FC<InmueblesProps> = ({ inmuebles, personas, onRefrescar }) => {
  const [mostrarForm, setMostrarForm] = useState(false)
  const [editId, setEditId] = useState<string | null>(null)
  const [form, setForm] = useState<InmuebleBase>(inmuebleVacio())
  const [guardando, setGuardando] = useState(false)

  const abrirNuevo = () => {
    setEditId(null)
    setForm(inmuebleVacio())
    setMostrarForm(true)
  }

  const abrirEditar = (inm: Inmueble) => {
    setEditId(inm.id)
    setForm({
      alias: inm.alias,
      propietario_id: inm.propietario_id || '',
      direccion: inm.direccion,
      localidad: inm.localidad,
      departamento: inm.departamento,
      provincia: inm.provincia,
      tipo_inmueble: inm.tipo_inmueble,
      adrema: inm.adrema || '',
      manzana_lote: inm.manzana_lote || '',
      descripcion_ambientes: inm.descripcion_ambientes || '',
      inventario_muebles: inm.inventario_muebles || '',
      capacidad_maxima: inm.capacidad_maxima || null,
    })
    setMostrarForm(true)
  }

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault()
    setGuardando(true)
    try {
      await api.guardarInmueble(
        { ...form, propietario_id: form.propietario_id || null },
        editId || undefined,
      )
      setMostrarForm(false)
      onRefrescar()
    } catch (err) {
      alert(err instanceof Error ? err.message : 'No se pudo guardar el inmueble')
    } finally {
      setGuardando(false)
    }
  }

  const eliminar = async (inm: Inmueble) => {
    if (!confirm(`¿Eliminar "${inm.alias}" de la lista de inmuebles frecuentes?`)) return
    await api.eliminarInmueble(inm.id)
    onRefrescar()
  }

  const nombrePropietario = (id?: string | null) => {
    if (!id) return null
    const p = personas.find((x) => x.id === id)
    return p ? `${p.apellido}, ${p.nombre}` : null
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">Inmuebles Frecuentes</h2>
          <p className="mt-1 text-base text-slate-600 dark:text-slate-400">
            Cargá una vez las propiedades que se alquilan o dan en comodato seguido (La Única, locales de Cyntia, Raúl Piazza, etc.). Al elegirlas en un contrato, se completan solas con su propietario.
          </p>
        </div>
        <button type="button" onClick={abrirNuevo} className="btn-primario">
          <Plus className="h-5 w-5" />
          Agregar Inmueble
        </button>
      </div>

      {mostrarForm && (
        <form onSubmit={guardar} className="tarjeta space-y-4">
          <h3 className="text-lg font-bold text-slate-900 dark:text-white">
            {editId ? 'Editar Inmueble' : 'Nuevo Inmueble Frecuente'}
          </h3>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div>
              <label className="etiqueta-campo">Nombre corto / Alias *</label>
              <input
                type="text"
                required
                value={form.alias}
                onChange={(e) => setForm({ ...form, alias: e.target.value })}
                placeholder="Ej: Local San Martín 880 - Cyntia (Peluquería)"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Propietario habitual (opcional)</label>
              <select
                value={form.propietario_id || ''}
                onChange={(e) => setForm({ ...form, propietario_id: e.target.value })}
                className="input-campo"
              >
                <option value="">— Sin propietario asignado —</option>
                {personas.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.apellido}, {p.nombre} (DNI {p.dni})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="etiqueta-campo">Dirección completa *</label>
              <input
                type="text"
                required
                value={form.direccion}
                onChange={(e) => setForm({ ...form, direccion: e.target.value })}
                placeholder="Ej: calle San Martín 880"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Adrema (opcional)</label>
              <input
                type="text"
                value={form.adrema || ''}
                onChange={(e) => setForm({ ...form, adrema: e.target.value })}
                placeholder="Ej: L1-2309-1"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Ambientes / descripción</label>
              <textarea
                rows={2}
                value={form.descripcion_ambientes || ''}
                onChange={(e) => setForm({ ...form, descripcion_ambientes: e.target.value })}
                placeholder="Ej: local comercial de 4,10m x 3,30m con baño instalado"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">Muebles / artefactos incluidos</label>
              <textarea
                rows={2}
                value={form.inventario_muebles || ''}
                onChange={(e) => setForm({ ...form, inventario_muebles: e.target.value })}
                placeholder="Ej: aire acondicionado 2500 frigorías, termotanque..."
                className="input-campo"
              />
            </div>
          </div>

          <div className="flex justify-end gap-3">
            <button type="button" onClick={() => setMostrarForm(false)} className="btn-secundario">
              Cancelar
            </button>
            <button type="submit" disabled={guardando} className="btn-exito">
              {guardando ? 'Guardando...' : 'Guardar Inmueble'}
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {inmuebles.length === 0 ? (
          <div className="tarjeta col-span-full py-10 text-center text-slate-500">
            <Building2 className="mx-auto mb-2 h-10 w-10 text-slate-300" />
            Todavía no cargaste inmuebles frecuentes.
          </div>
        ) : (
          inmuebles.map((inm) => (
            <div key={inm.id} className="tarjeta flex flex-col justify-between gap-3">
              <div>
                <h3 className="text-lg font-bold text-slate-900 dark:text-white">{inm.alias}</h3>
                <p className="text-sm font-medium text-slate-700 dark:text-slate-300">
                  {inm.direccion} · {inm.localidad} {inm.adrema ? `· Adrema ${inm.adrema}` : ''}
                </p>
                {nombrePropietario(inm.propietario_id) && (
                  <p className="mt-1 text-xs font-bold text-notaria-600 dark:text-sky-400">
                    Propietario: {nombrePropietario(inm.propietario_id)}
                  </p>
                )}
                {inm.descripcion_ambientes && (
                  <p className="mt-2 text-xs text-slate-600 dark:text-slate-400">{inm.descripcion_ambientes}</p>
                )}
              </div>
              <div className="flex justify-end gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                <button type="button" onClick={() => abrirEditar(inm)} className="btn-secundario text-sm">
                  <Edit3 className="h-4 w-4" />
                  Editar
                </button>
                <button
                  type="button"
                  onClick={() => eliminar(inm)}
                  className="rounded-xl border border-rose-200 px-3 py-2 text-rose-600 hover:bg-rose-50"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
