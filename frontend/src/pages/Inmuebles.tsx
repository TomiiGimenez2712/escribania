import React, { useState } from 'react'
import { Building2, Edit3, Plus, Search, Star, Trash2 } from 'lucide-react'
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
    mensura_parcela: '',
    hectareas: null,
    superficie_texto: '',
    linderos: '',
    es_frecuente: true,
  }
}

export const Inmuebles: React.FC<InmueblesProps> = ({ inmuebles, personas, onRefrescar }) => {
  const [buscar, setBuscar] = useState('')
  const [mostrarForm, setMostrarForm] = useState(false)
  const [editId, setEditId] = useState<string | null>(null)
  const [form, setForm] = useState<InmuebleBase>(inmuebleVacio())
  const [guardando, setGuardando] = useState(false)

  const nombrePropietario = (id?: string | null) => {
    if (!id) return null
    const p = personas.find((x) => x.id === id)
    return p ? `${p.apellido}, ${p.nombre}` : null
  }

  const filtrados = inmuebles.filter((inm) => {
    if (!buscar.trim()) return true
    const q = buscar.toLowerCase()
    const prop = nombrePropietario(inm.propietario_id) || ''
    return `${inm.alias} ${inm.direccion} ${inm.localidad} ${inm.adrema || ''} ${inm.tipo_inmueble} ${inm.mensura_parcela || ''} ${prop}`
      .toLowerCase()
      .includes(q)
  })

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
      mensura_parcela: inm.mensura_parcela || '',
      hectareas: inm.hectareas ?? null,
      superficie_texto: inm.superficie_texto || '',
      linderos: inm.linderos || '',
      es_frecuente: Boolean(inm.es_frecuente),
    })
    setMostrarForm(true)
  }

  const guardar = async (e: React.FormEvent) => {
    e.preventDefault()
    setGuardando(true)
    try {
      await api.guardarInmueble(
        {
          ...form,
          propietario_id: form.propietario_id || null,
          adrema: form.adrema?.trim() || null,
          manzana_lote: form.manzana_lote?.trim() || null,
          descripcion_ambientes: form.descripcion_ambientes?.trim() || null,
          inventario_muebles: form.inventario_muebles?.trim() || null,
          mensura_parcela: form.mensura_parcela?.trim() || null,
          superficie_texto: form.superficie_texto?.trim() || null,
          linderos: form.linderos?.trim() || null,
        },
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

  const toggleFrecuente = async (inm: Inmueble) => {
    await api.guardarInmueble({ ...inm, es_frecuente: !inm.es_frecuente }, inm.id)
    onRefrescar()
  }

  const eliminar = async (inm: Inmueble) => {
    if (!confirm(`¿Eliminar "${inm.alias}" de la agenda de inmuebles?`)) return
    await api.eliminarInmueble(inm.id)
    onRefrescar()
  }

  const esRural = form.tipo_inmueble === 'campo rural'

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">Agenda de Inmuebles</h2>
          <p className="mt-1 text-base text-slate-600 dark:text-slate-400">
            Cada inmueble que cargás en un contrato (comodato, locación o arrendamiento) se guarda solo acá. Marcá con estrella los frecuentes para que aparezcan primeros.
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
            {editId ? 'Editar Inmueble' : 'Nuevo Inmueble'}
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
              <label className="etiqueta-campo">Tipo de inmueble</label>
              <select
                value={form.tipo_inmueble}
                onChange={(e) => setForm({ ...form, tipo_inmueble: e.target.value })}
                className="input-campo"
              >
                <option value="vivienda">Vivienda</option>
                <option value="departamento">Departamento</option>
                <option value="local comercial">Local comercial</option>
                <option value="campo rural">Campo rural</option>
              </select>
            </div>
            <div>
              <label className="etiqueta-campo">Localidad</label>
              <input
                type="text"
                value={form.localidad}
                onChange={(e) => setForm({ ...form, localidad: e.target.value })}
                placeholder="Ej: Santa Lucía"
                className="input-campo"
              />
            </div>
            <div>
              <label className="etiqueta-campo">
                {esRural ? 'Ubicación / Paraje del campo *' : 'Dirección completa *'}
              </label>
              <input
                type="text"
                required
                value={form.direccion}
                onChange={(e) => setForm({ ...form, direccion: e.target.value })}
                placeholder={esRural ? 'Ej: Paraje San José, Primera Sección...' : 'Ej: calle San Martín 880'}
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
            {esRural ? (
              <>
                <div>
                  <label className="etiqueta-campo">Superficie (Hectáreas)</label>
                  <input
                    type="number"
                    min={0.1}
                    step="0.01"
                    value={form.hectareas ?? ''}
                    onChange={(e) =>
                      setForm({ ...form, hectareas: e.target.value ? Number(e.target.value) : null })
                    }
                    placeholder="Ej: 2"
                    className="input-campo"
                  />
                </div>
                <div>
                  <label className="etiqueta-campo">Mensura / Parcela (opcional)</label>
                  <input
                    type="text"
                    value={form.mensura_parcela || ''}
                    onChange={(e) => setForm({ ...form, mensura_parcela: e.target.value })}
                    placeholder="Ej: Duplicado de Mensura N° 4.229-H, Parcela D"
                    className="input-campo"
                  />
                </div>
                <div className="md:col-span-2">
                  <label className="etiqueta-campo">Linderos (opcional)</label>
                  <input
                    type="text"
                    value={form.linderos || ''}
                    onChange={(e) => setForm({ ...form, linderos: e.target.value })}
                    placeholder="Al Norte con..., al Sur con..."
                    className="input-campo"
                  />
                </div>
              </>
            ) : (
              <>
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
              </>
            )}
          </div>

          <label className="flex cursor-pointer items-center gap-2.5 text-base font-semibold text-slate-800 dark:text-slate-200">
            <input
              type="checkbox"
              checked={Boolean(form.es_frecuente)}
              onChange={(e) => setForm({ ...form, es_frecuente: e.target.checked })}
              className="h-5 w-5 rounded"
            />
            Marcar como inmueble frecuente (aparece primero al elegir en un contrato)
          </label>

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

      <div className="relative">
        <Search className="pointer-events-none absolute left-4 top-3.5 h-5 w-5 text-slate-400" />
        <input
          type="text"
          value={buscar}
          onChange={(e) => setBuscar(e.target.value)}
          placeholder="Buscar inmueble por alias, dirección, Adrema o propietario..."
          className="input-campo pl-12"
        />
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {filtrados.length === 0 ? (
          <div className="tarjeta col-span-full py-10 text-center text-slate-500">
            <Building2 className="mx-auto mb-2 h-10 w-10 text-slate-300" />
            {inmuebles.length === 0
              ? 'Todavía no hay inmuebles cargados. Se guardan solos al generar un contrato.'
              : 'No se encontraron inmuebles con esa búsqueda.'}
          </div>
        ) : (
          filtrados.map((inm) => (
            <div key={inm.id} className="tarjeta flex flex-col justify-between gap-3">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-start gap-2.5">
                    <button
                      type="button"
                      onClick={() => toggleFrecuente(inm)}
                      className={`mt-1 shrink-0 ${
                        inm.es_frecuente
                          ? 'text-amber-500'
                          : 'text-slate-300 hover:text-amber-400 dark:text-slate-600'
                      }`}
                      title="Marcar o desmarcar como frecuente"
                    >
                      <Star className="h-5 w-5 fill-current" />
                    </button>
                    <h3 className="text-lg font-bold text-slate-900 dark:text-white">{inm.alias}</h3>
                  </div>
                  <span className="shrink-0 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold capitalize text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {inm.tipo_inmueble}
                  </span>
                </div>
                <p className="mt-1 text-sm font-medium text-slate-700 dark:text-slate-300">
                  {inm.direccion}
                  {inm.tipo_inmueble !== 'campo rural' && inm.localidad ? ` · ${inm.localidad}` : ''}
                  {inm.adrema ? ` · Adrema ${inm.adrema}` : ''}
                </p>
                {inm.tipo_inmueble === 'campo rural' && (inm.hectareas || inm.mensura_parcela) && (
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
                    {inm.hectareas ? `${inm.hectareas} ha` : ''}
                    {inm.hectareas && inm.mensura_parcela ? ' · ' : ''}
                    {inm.mensura_parcela || ''}
                  </p>
                )}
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
