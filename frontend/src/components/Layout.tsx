import React from 'react'
import {
  BookOpen,
  Building2,
  Cloud,
  Copy,
  FilePlus2,
  FolderOpen,
  Home,
  RefreshCw,
  Settings,
  Users,
  AlertTriangle,
} from 'lucide-react'
import type { EstadoSincronizacion } from '../types'

export type Seccion =
  | 'inicio'
  | 'nueva_acta'
  | 'fotocopias'
  | 'historial'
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
  { id: 'personas', titulo: 'Clientes', subtitulo: 'Agenda de personas', icono: Users },
  { id: 'inmuebles', titulo: 'Inmuebles', subtitulo: 'Propiedades frecuentes', icono: Building2 },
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
  const tieneConflictos = (sync?.conflictos_drive?.length ?? 0) > 0

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Barra lateral */}
      <aside className="flex w-72 shrink-0 flex-col border-r border-slate-200 bg-white">
        <div className="border-b border-slate-200 px-6 py-5">
          <div className="text-xs font-bold uppercase tracking-wider text-notaria-500">
            Registro Notarial N° 478
          </div>
          <h1 className="mt-1 text-xl font-extrabold text-notaria-800">Escribanía López</h1>
          <p className="text-sm text-slate-500">Santa Lucía, Corrientes</p>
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
                    ? 'bg-notaria-600 text-white shadow-sm'
                    : 'text-slate-700 hover:bg-slate-100'
                }`}
              >
                <Icono className={`h-5 w-5 shrink-0 ${activo ? 'text-white' : 'text-notaria-500'}`} />
                <div>
                  <div className="text-base font-bold leading-tight">{item.titulo}</div>
                  <div className={`text-xs ${activo ? 'text-notaria-100' : 'text-slate-500'}`}>
                    {item.subtitulo}
                  </div>
                </div>
              </button>
            )
          })}
        </nav>

        {/* Estado de Google Drive */}
        <div className="border-t border-slate-200 p-4">
          <div
            className={`rounded-xl border p-3.5 ${
              tieneConflictos
                ? 'border-amber-300 bg-amber-50'
                : 'border-emerald-200 bg-emerald-50/70'
            }`}
          >
            <div className="flex items-center gap-2">
              {tieneConflictos ? (
                <AlertTriangle className="h-4 w-4 text-amber-600" />
              ) : (
                <Cloud className="h-4 w-4 text-emerald-600" />
              )}
              <span
                className={`text-sm font-bold ${
                  tieneConflictos ? 'text-amber-800' : 'text-emerald-800'
                }`}
              >
                {tieneConflictos ? 'Revisar copias en Drive' : 'Google Drive listo'}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-600">
              {sync
                ? `${sync.cantidad_actas} actas · ${sync.cantidad_personas} clientes`
                : 'Conectando carpeta compartida...'}
            </p>
            <div className="mt-3 flex gap-2">
              <button
                type="button"
                onClick={onRefrescarSync}
                disabled={actualizandoSync}
                className="flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                title="Traer los últimos cambios sincronizados desde otra PC"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${actualizandoSync ? 'animate-spin' : ''}`} />
                Actualizar
              </button>
              <button
                type="button"
                onClick={onAbrirCarpeta}
                className="flex items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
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
