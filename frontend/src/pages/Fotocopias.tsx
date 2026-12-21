import React, { useState } from 'react'
import { CheckCircle2, Copy, Download, ExternalLink, FolderOpen } from 'lucide-react'
import { api } from '../api/client'
import type { FotocopiaRegistro } from '../types'

interface FotocopiasProps {
  registros: FotocopiaRegistro[]
  onCreada: () => void
}

function hoyISO(): string {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export const Fotocopias: React.FC<FotocopiasProps> = ({ registros, onCreada }) => {
  const [cantidad, setCantidad] = useState(1)
  const [fecha, setFecha] = useState(hoyISO())
  const [titular, setTitular] = useState('')
  const [descripcion, setDescripcion] = useState('')
  const [generando, setGenerando] = useState(false)
  const [ultima, setUltima] = useState<FotocopiaRegistro | null>(null)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setGenerando(true)
    try {
      const res = await api.crearFotocopia({
        cantidad_fojas: Number(cantidad),
        fecha,
        descripcion,
        titular_referencia: titular || null,
      })
      setUltima(res)
      setDescripcion('')
      setTitular('')
      onCreada()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error al generar fotocopia')
    } finally {
      setGenerando(false)
    }
  }

  const abrir = async (ruta: string) => {
    try {
      await api.abrirEnWord(ruta)
    } catch (err) {
      alert(err instanceof Error ? err.message : 'No se pudo abrir en Word')
    }
  }

  const ubicar = async (ruta: string) => {
    try {
      await api.ubicarArchivo(ruta)
    } catch (err) {
      alert(err instanceof Error ? err.message : 'No se pudo abrir la ubicación del archivo')
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">Certificación de Fotocopias</h2>
        <p className="mt-1 text-base text-slate-600 dark:text-slate-400">
          Genera el Word calibrado para la hoja de fotocopias (22,5 × 17,5 cm). La cantidad se pasa a letras automáticamente.
        </p>
      </div>

      {ultima && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border-2 border-emerald-300 bg-emerald-50 p-5 dark:border-emerald-700 dark:bg-emerald-950/40">
          <div className="flex items-center gap-3">
            <CheckCircle2 className="h-7 w-7 text-emerald-600 dark:text-emerald-400" />
            <div>
              <div className="text-lg font-bold text-emerald-950 dark:text-emerald-200">¡Fotocopia lista para imprimir!</div>
              <div className="text-sm text-emerald-800 dark:text-emerald-300">{ultima.archivo_generado.nombre_archivo}</div>
            </div>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => abrir(ultima.archivo_generado.ruta_relativa)}
              className="btn-primario"
            >
              <ExternalLink className="h-5 w-5" />
              Abrir en Word
            </button>
            <button
              type="button"
              onClick={() => ubicar(ultima.archivo_generado.ruta_relativa)}
              className="btn-secundario"
              title="Ir a la carpeta donde está este archivo"
            >
              <FolderOpen className="h-5 w-5" />
              Ir al archivo
            </button>
            <a href={api.urlDescarga(ultima.archivo_generado.ruta_relativa)} className="btn-secundario">
              <Download className="h-5 w-5" />
              Descargar
            </a>
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit} className="tarjeta space-y-5">
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <label className="etiqueta-campo">Cantidad de fojas *</label>
            <input
              type="number"
              min={1}
              max={500}
              required
              value={cantidad}
              onChange={(e) => setCantidad(Number(e.target.value))}
              className="input-campo font-bold"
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
            <label className="etiqueta-campo">Nombre corto para el archivo (opcional)</label>
            <input
              type="text"
              value={titular}
              onChange={(e) => setTitular(e.target.value)}
              placeholder="Ej: Garcia Estefania"
              className="input-campo"
            />
          </div>
        </div>

        <div>
          <label className="etiqueta-campo">
            {cantidad === 1 ? 'A la fotocopia: *' : 'A las fotocopias: *'}
          </label>
          <textarea
            rows={3}
            required
            value={descripcion}
            onChange={(e) => setDescripcion(e.target.value)}
            placeholder="Ej: del Título de Profesora de Educación Secundaria en Lengua y Literatura, perteneciente a García Velazque, Estefanía Itatí, D.N.I. N° 38.877.115"
            className="input-campo"
          />
          <p className="mt-1 text-xs text-slate-500">
            El sistema agrega automáticamente “{cantidad === 1 ? 'A la fotocopia:' : 'A las fotocopias:'}” al principio y “Conste.” al final.
          </p>
        </div>

        {error && <div className="rounded-xl bg-rose-50 p-3 text-sm font-semibold text-rose-800">{error}</div>}

        <div className="flex justify-end">
          <button type="submit" disabled={generando} className="btn-exito">
            <Copy className="h-5 w-5" />
            {generando ? 'Generando...' : 'Generar Certificación de Fotocopia'}
          </button>
        </div>
      </form>

      {/* Historial reciente */}
      <div className="tarjeta">
        <h3 className="mb-4 text-lg font-bold text-slate-900 dark:text-white">Últimas certificaciones de fotocopias</h3>
        {registros.length === 0 ? (
          <p className="text-sm text-slate-500 dark:text-slate-400">Aún no se generaron fotocopias desde el sistema.</p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {registros.slice(0, 10).map((r) => (
              <div key={r.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <div className="text-sm font-bold text-slate-900 dark:text-white">
                    {r.fecha} · {r.cantidad_fojas} {r.cantidad_fojas === 1 ? 'foja' : 'fojas'}
                  </div>
                  <div className="text-sm text-slate-600 dark:text-slate-400">{r.descripcion}</div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => abrir(r.archivo_generado.ruta_relativa)}
                    className="btn-secundario text-sm"
                  >
                    <ExternalLink className="h-4 w-4" />
                    Abrir en Word
                  </button>
                  <button
                    type="button"
                    onClick={() => ubicar(r.archivo_generado.ruta_relativa)}
                    className="btn-secundario text-sm"
                    title="Ir a la carpeta donde está este archivo"
                  >
                    <FolderOpen className="h-4 w-4" />
                    Ir al archivo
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
