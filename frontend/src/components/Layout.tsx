import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  BookOpen,
  Building2,
  Cloud,
  Copy,
  FilePlus2,
  FolderOpen,
  Home,
  Moon,
  RefreshCw,
  ScrollText,
  Settings,
  Sun,
  Users,
} from 'lucide-react'
import type { EstadoSincronizacion } from '../types'

export type Seccion =
  | 'inicio'
  | 'nueva_acta'
  | 'fotocopias'
  | 'historial'
  | 'escrituras'
  | 'personas'
  | 'inmuebles'
  | 'configuracion'

interface LayoutProps {
  seccion: Seccion
  onCambiarSeccion: (s: Seccion) => void
  sync: EstadoSincronizacion | null
  actualizandoSync: boolean
  onRefrescarSync: () => void
  onAbrirCarpeta: () => void
  children: React.ReactNode
}

const ITEMS_MENU: { id: Seccion; titulo: string; subtitulo: string; icono: React.ElementType }[] = [
  { id: 'inicio', titulo: 'Inicio', subtitulo: 'Accesos rápidos', icono: Home },
  { id: 'nueva_acta', titulo: 'Nueva Acta', subtitulo: '08, Contratos, Cartillas', icono: FilePlus2 },
  { id: 'fotocopias', titulo: 'Fotocopias', subtitulo: 'Certificación rápida', icono: Copy },
  { id: 'historial', titulo: 'Historial e Índice', subtitulo: 'Actas del Libro', icono: BookOpen },
  { id: 'escrituras', titulo: 'Escrituras / INVICO', subtitulo: 'Protocolo y Expedientes', icono: ScrollText },
  { id: 'personas', titulo: 'Clientes', subtitulo: 'Agenda de personas', icono: Users },
  { id: 'inmuebles', titulo: 'Inmuebles', subtitulo: 'Agenda de inmuebles', icono: Building2 },
  { id: 'configuracion', titulo: 'Configuración', subtitulo: 'Libro, Drive e Impresión', icono: Settings },
]

export const Layout: React.FC<LayoutProps> = ({
  seccion,
  onCambiarSeccion,
  sync,
  actualizandoSync,
  onRefrescarSync,
  onAbrirCarpeta,
  children,
}) => {
  const [modoOscuro, setModoOscuro] = useState<boolean>(() => {
    return localStorage.getItem('tema_escribania') === 'oscuro'
  })

  useEffect(() => {
    const html = document.documentElement
    if (modoOscuro) {
      html.classList.add('dark')
      localStorage.setItem('tema_escribania', 'oscuro')
    } else {
      html.classList.remove('dark')
      localStorage.setItem('tema_escribania', 'claro')
    }
  }, [modoOscuro])

  const tieneConflictos = (sync?.conflictos_drive?.length ?? 0) > 0

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Barra lateral */}
      <aside className="flex w-72 shrink-0 flex-col border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center gap-3 border-b border-slate-200 px-5 py-4 dark:border-slate-800">
          <img
            src="/logo_escribania.png"
            alt="Logo Escribanía López"
            className="h-12 w-12 shrink-0 rounded-xl shadow-sm"
          />
          <div>
            <div className="text-[11px] font-bold uppercase tracking-wider text-notaria-500 dark:text-sky-400">
              Registro Notarial N° 478
            </div>
            <h1 className="text-lg font-extrabold leading-tight text-notaria-800 dark:text-white">
              Escribanía López
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">Santa Lucía, Corrientes</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1.5 p-4">
          {ITEMS_MENU.map((item) => {
            const Icono = item.icono
            const activo = seccion === item.id
            return (
              <button
                key={item.id}
                onClick={() => onCambiarSeccion(item.id)}
                className={`flex w-full items-center gap-3.5 rounded-xl px-4 py-3 text-left transition ${
                  activo
                    ? 'bg-notaria-600 text-white shadow-sm dark:bg-sky-600'
                    : 'text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800'
                }`}
              >
                <Icono
                  className={`h-5 w-5 shrink-0 ${
                    activo ? 'text-white' : 'text-notaria-500 dark:text-sky-400'
                  }`}
                />
                <div>
                  <div className="text-base font-bold leading-tight">{item.titulo}</div>
                  <div
                    className={`text-xs ${
                      activo ? 'text-notaria-100 dark:text-sky-100' : 'text-slate-500 dark:text-slate-400'
                    }`}
                  >
                    {item.subtitulo}
                  </div>
                </div>
              </button>
            )
          })}
        </nav>

        {/* Botón Modo Oscuro / Modo Claro */}
        <div className="px-4 pb-2">
          <button
            type="button"
            onClick={() => setModoOscuro((v) => !v)}
            className="flex w-full items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-bold text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            <span className="flex items-center gap-2.5">
              {modoOscuro ? (
                <Sun className="h-4 w-4 text-amber-400" />
              ) : (
                <Moon className="h-4 w-4 text-notaria-600" />
              )}
              {modoOscuro ? 'Cambiar a Modo Claro' : 'Cambiar a Modo Oscuro'}
            </span>
          </button>
        </div>

        {/* Estado de Google Drive */}
        <div className="border-t border-slate-200 p-4 dark:border-slate-800">
          <div
            className={`rounded-xl border p-3.5 ${
              tieneConflictos
                ? 'border-amber-300 bg-amber-50 dark:border-amber-700 dark:bg-amber-950/40'
                : 'border-emerald-200 bg-emerald-50/70 dark:border-emerald-800 dark:bg-emerald-950/40'
            }`}
          >
            <div className="flex items-center gap-2">
              {tieneConflictos ? (
                <AlertTriangle className="h-4 w-4 text-amber-600 dark:text-amber-400" />
              ) : (
                <Cloud className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              )}
              <span
                className={`text-sm font-bold ${
                  tieneConflictos
                    ? 'text-amber-800 dark:text-amber-300'
                    : 'text-emerald-800 dark:text-emerald-300'
                }`}
              >
                {tieneConflictos ? 'Revisar copias en Drive' : 'Google Drive listo'}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-600 dark:text-slate-400">
              {sync
                ? `${sync.cantidad_actas} actas · ${sync.cantidad_escrituras ?? 0} escrituras · ${sync.cantidad_personas} clientes`
                : 'Conectando carpeta compartida...'}
            </p>
            <div className="mt-3 flex gap-2">
              <button
                type="button"
                onClick={onRefrescarSync}
                disabled={actualizandoSync}
                className="flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
                title="Traer los últimos cambios sincronizados desde otra PC"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${actualizandoSync ? 'animate-spin' : ''}`} />
                Actualizar
              </button>
              <button
                type="button"
                onClick={onAbrirCarpeta}
                className="flex items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
                title="Abrir carpeta de documentos en Windows"
              >
                <FolderOpen className="h-3.5 w-3.5" />
                Carpeta
              </button>
            </div>
          </div>
        </div>
      </aside>

      {/* Contenido principal */}
      <main className="flex-1 overflow-y-auto px-8 py-7">
        <div className="mx-auto max-w-5xl">{children}</div>
      </main>
    </div>
  )
}
