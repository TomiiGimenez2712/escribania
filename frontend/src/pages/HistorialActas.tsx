import React, { useState } from 'react'
import { BookOpen, Download, Edit3, ExternalLink, FileSpreadsheet, Search, Trash2 } from 'lucide-react'
import { api } from '../api/client'
import type { Acta, ConfiguracionSistema } from '../types'

interface HistorialActasProps {
  actas: Acta[]
  config: ConfiguracionSistema | null
  onRefrescar: () => void
  onEditarActa: (acta: Acta) => void
}

export const HistorialActas: React.FC<HistorialActasProps> = ({
  actas,
  config,
  onRefrescar,
  onEditarActa,
}) => {
  const [buscar, setBuscar] = useState('')
  const [generandoIndice, setGenerandoIndice] = useState(false)

  const filtradas = actas.filter((a) => {
    if (!buscar.trim()) return true
    const q = buscar.toLowerCase()
    return (
      String(a.numero_acta).includes(q) ||
      a.resumen_otorgantes.toLowerCase().includes(q) ||
      a.resumen_documento.toLowerCase().includes(q) ||
      a.folio_actuacion.toLowerCase().includes(q)
    )
  })

  const abrirEnWord = async (ruta: string) => {
    try {
      await api.abrirEnWord(ruta)
    } catch (e) {
      alert(e instanceof Error ? e.message : 'Error al abrir Word')
    }
  }

  const generarYAbrirIndice = async () => {
    setGenerandoIndice(true)
    try {
      const res = await api.generarIndice(config?.libro_actual || 'VIII')
      await api.abrirEnWord(res.archivo.ruta_relativa)
    } catch (e) {
      alert(e instanceof Error ? e.message : 'No se pudo generar el índice')
    } finally {
      setGenerandoIndice(false)
    }
  }

  const eliminar = async (a: Acta) => {
    if (!confirm(`¿Seguro que querés eliminar el registro del Acta N° ${a.numero_acta}? (Los Word ya creados en Drive no se borran)`)) {
      return
    }
    await api.eliminarActa(a.id)
    onRefrescar()
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">Historial de Actas e Índice</h2>
          <p className="mt-1 text-base text-slate-600 dark:text-slate-400">
            Buscá cualquier acta por apellido, número o foja, abrí sus Word o imprimí el Índice del Libro actualizado.
          </p>
        </div>

        <button
          type="button"
          onClick={generarYAbrirIndice}
          disabled={generandoIndice}
          className="btn-exito"
        >
          <FileSpreadsheet className="h-5 w-5" />
          {generandoIndice
            ? 'Generando Índice...'
            : `Abrir Índice del Libro ${config?.libro_actual || 'VIII'} en Word`}
        </button>
      </div>

      {/* Buscador */}
      <div className="tarjeta">
        <div className="relative">
          <Search className="pointer-events-none absolute left-4 top-3.5 h-5 w-5 text-slate-400" />
          <input
            type="text"
            value={buscar}
            onChange={(e) => setBuscar(e.target.value)}
            placeholder="Buscar por número de acta, apellido, patente, dirección o folio de actuación..."
            className="input-campo pl-12"
          />
        </div>
      </div>

      {/* Lista de actas */}
      <div className="space-y-4">
        {filtradas.length === 0 ? (
          <div className="tarjeta text-center text-slate-500">
            <BookOpen className="mx-auto mb-2 h-10 w-10 text-slate-300" />
            No se encontraron actas con ese criterio.
          </div>
        ) : (
          filtradas.map((a) => (
            <div key={a.id} className="tarjeta space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-lg bg-notaria-600 px-3 py-1 text-sm font-extrabold text-white dark:bg-sky-600">
                      Acta N° {a.numero_acta} · Libro {a.libro}
                    </span>
                    <span className="rounded-lg bg-slate-100 px-2.5 py-1 text-sm font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                      {a.fecha}
                    </span>
                    <span className="rounded-lg bg-slate-100 px-2.5 py-1 text-sm font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                      Foja {a.folio_actuacion}
                    </span>
                  </div>
                  <h3 className="mt-2 text-lg font-bold text-slate-900 dark:text-white">{a.resumen_otorgantes}</h3>
                  <p className="text-sm text-slate-600 dark:text-slate-400">{a.resumen_documento}</p>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => onEditarActa(a)}
                    className="btn-secundario text-sm"
                  >
                    <Edit3 className="h-4 w-4" />
                    Editar y regenerar Word
                  </button>
                  <button
                    type="button"
                    onClick={() => eliminar(a)}
                    className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                    title="Eliminar registro del historial"
                  >
                    <Trash2 className="h-5 w-5" />
                  </button>
                </div>
              </div>

              <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                {a.archivos_generados.map((arch) => (
                  <div key={arch.ruta_relativa} className="inline-flex overflow-hidden rounded-xl border border-slate-200 bg-slate-50 dark:border-slate-700 dark:bg-slate-800">
                    <button
                      type="button"
                      onClick={() => abrirEnWord(arch.ruta_relativa)}
                      className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-bold text-notaria-700 hover:bg-notaria-50 dark:text-sky-300 dark:hover:bg-slate-700"
                    >
                      <ExternalLink className="h-4 w-4" />
                      {arch.etiqueta}
                    </button>
                    <a
                      href={api.urlDescarga(arch.ruta_relativa)}
                      className="inline-flex items-center border-l border-slate-200 px-2.5 text-slate-500 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-700"
                      title="Descargar archivo .docx"
                    >
                      <Download className="h-4 w-4" />
                    </a>
                  </div>
                ))}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
