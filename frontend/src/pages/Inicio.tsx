import React from 'react'
import {
  Car,
  Edit3,
  FileSignature,
  Home,
  GraduationCap,
  Copy,
  FileText,
  ExternalLink,
  BookOpen,
  ScrollText,
  Sprout,
} from 'lucide-react'
import type { Acta, CorrelativoSugerido, ExpedienteEscritura, TipoActa } from '../types'
import type { Seccion } from '../components/Layout'
import { api } from '../api/client'

interface InicioProps {
  correlativo: CorrelativoSugerido | null
  ultimasActas: Acta[]
  escrituras: ExpedienteEscritura[]
  onIniciarTramite: (tipo: TipoActa) => void
  onIrASeccion: (s: Seccion) => void
  onEditarActa: (acta: Acta) => void
}

const ACCESOS: {
  tipo?: TipoActa
  seccion?: Seccion
  titulo: string
  descripcion: string
  icono: React.ElementType
  color: string
}[] = [
  {
    tipo: 'formulario_08',
    titulo: 'Formulario 08 / 04',
    descripcion: 'Vendedor, comprador, cónyuge y constancia en trámite.',
    icono: Car,
    color: 'from-blue-600 to-blue-700',
  },
  {
    tipo: 'comodato',
    titulo: 'Contrato de Comodato',
    descripcion: 'Estándar o La Única + Certificación + Libro al instante.',
    icono: Home,
    color: 'from-emerald-600 to-emerald-700',
  },
  {
    tipo: 'locacion_vivienda',
    titulo: 'Contrato de Locación',
    descripcion: 'Vivienda DNU 70/2023 o Comercial, con/sin garante y sellado.',
    icono: FileSignature,
    color: 'from-indigo-600 to-indigo-700',
  },
  {
    tipo: 'arrendamiento_rural',
    titulo: 'Arrendamiento Rural',
    descripcion: 'Campo hortícola/ganadero (Ley 13.246), pesos, kg novillo o gasoil + 1% DGR.',
    icono: Sprout,
    color: 'from-lime-600 to-emerald-700',
  },
  {
    tipo: 'cartilla_ingreso',
    titulo: 'Cartilla Policía / Ingreso',
    descripcion: 'Aspirantes, declaración jurada y autorización para menores.',
    icono: GraduationCap,
    color: 'from-amber-600 to-amber-700',
  },
  {
    seccion: 'fotocopias',
    titulo: 'Certificar Fotocopias',
    descripcion: 'Formulario rápido en 20 segundos para hoja de fotocopias.',
    icono: Copy,
    color: 'from-teal-600 to-teal-700',
  },
  {
    seccion: 'escrituras',
    titulo: 'Escrituras / IN.VI.CO.',
    descripcion: 'Tablero protocolar: Catastro, RPI, Escritura 25 líneas, Concuerda, Minuta, Notas e Índice.',
    icono: ScrollText,
    color: 'from-violet-600 to-purple-700',
  },
  {
    tipo: 'autorizacion',
    titulo: 'Autorización / Otro',
    descripcion: 'Autorizaciones de manejo, viaje, boletos u otros documentos.',
    icono: FileText,
    color: 'from-slate-600 to-slate-700',
  },
]

export const Inicio: React.FC<InicioProps> = ({
  correlativo,
  ultimasActas,
  escrituras,
  onIniciarTramite,
  onIrASeccion,
  onEditarActa,
}) => {
  const escriturasEnCurso = escrituras.filter(
    (e) => e.estado !== 'inscripta_terminada' && e.estado !== 'devuelta_invico',
  )
  const abrirWord = async (ruta: string) => {
    try {
      await api.abrirEnWord(ruta)
    } catch (e) {
      alert(e instanceof Error ? e.message : 'No se pudo abrir en Word')
    }
  }

  return (
    <div className="space-y-7">
      {/* Encabezado */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">¿Qué trámite querés hacer hoy?</h2>
          <p className="mt-1 text-base text-slate-600 dark:text-slate-400">
            Elegí una opción: cargás los datos una sola vez y el sistema arma todos los Word listos para imprimir.
          </p>
        </div>

        {correlativo && (
          <div className="rounded-2xl border border-notaria-200 bg-white px-5 py-3 shadow-sm dark:border-slate-700 dark:bg-slate-900">
            <div className="text-xs font-bold uppercase tracking-wider text-notaria-500 dark:text-sky-400">
              Libro {correlativo.libro} · Próxima Acta sugerida
            </div>
            <div className="mt-0.5 flex items-baseline gap-3">
              <span className="text-2xl font-extrabold text-notaria-700 dark:text-white">
                Acta N° {correlativo.proximo_numero_acta}
              </span>
              <span className="text-sm font-medium text-slate-500 dark:text-slate-400">
                Foja {correlativo.folio_actuacion_sugerido}
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Botones grandes de acceso rápido */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {ACCESOS.map((acc) => {
          const Icono = acc.icono
          return (
            <button
              key={acc.titulo}
              type="button"
              onClick={() => (acc.tipo ? onIniciarTramite(acc.tipo) : onIrASeccion(acc.seccion!))}
              className="group flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-6 text-left shadow-sm transition hover:-translate-y-0.5 hover:border-notaria-300 hover:shadow-md dark:border-slate-800 dark:bg-slate-900 dark:hover:border-sky-600"
            >
              <div>
                <div
                  className={`inline-flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br ${acc.color} text-white shadow-sm`}
                >
                  <Icono className="h-6 w-6" />
                </div>
                <h3 className="mt-4 text-xl font-bold text-slate-900 group-hover:text-notaria-700 dark:text-white dark:group-hover:text-sky-400">
                  {acc.titulo}
                </h3>
                <p className="mt-1.5 text-sm leading-relaxed text-slate-600 dark:text-slate-400">{acc.descripcion}</p>
              </div>
              <div className="mt-4 text-sm font-bold text-notaria-600 group-hover:underline dark:text-sky-400">
                Comenzar trámite →
              </div>
            </button>
          )
        })}
      </div>

      {/* Resumen rápido de Protocolo / IN.VI.CO. si hay expedientes en curso */}
      {escriturasEnCurso.length > 0 && (
        <div className="rounded-2xl border border-violet-200 bg-violet-50/70 p-4 dark:border-violet-800 dark:bg-violet-950/30">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <ScrollText className="h-5 w-5 text-violet-700 dark:text-violet-300" />
              <div className="text-sm font-bold text-violet-950 dark:text-violet-200">
                Tenés {escriturasEnCurso.length} expediente{escriturasEnCurso.length === 1 ? '' : 's'} de Protocolo / IN.VI.CO. en curso
              </div>
            </div>
            <button
              type="button"
              onClick={() => onIrASeccion('escrituras')}
              className="text-sm font-bold text-violet-700 hover:underline dark:text-violet-300"
            >
              Abrir Tablero de Escrituras →
            </button>
          </div>
        </div>
      )}

      {/* Últimas actas generadas */}
      <div className="tarjeta">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-notaria-600 dark:text-sky-400" />
            <h3 className="text-xl font-bold text-slate-900 dark:text-white">Últimas actas generadas</h3>
          </div>
          <button
            type="button"
            onClick={() => onIrASeccion('historial')}
            className="text-sm font-bold text-notaria-600 hover:underline dark:text-sky-400"
          >
            Ver todas y generar Índice →
          </button>
        </div>

        {ultimasActas.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 px-6 py-8 text-center text-slate-500 dark:border-slate-700 dark:bg-slate-800/50 dark:text-slate-400">
            Todavía no hay actas cargadas en el sistema. Elegí un botón de arriba para crear la primera.
          </div>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {ultimasActas.slice(0, 6).map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3.5"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-lg bg-notaria-100 px-2.5 py-0.5 text-sm font-extrabold text-notaria-800 dark:bg-sky-900/60 dark:text-sky-300">
                      Acta {a.numero_acta}
                    </span>
                    <span className="text-sm font-semibold text-slate-500 dark:text-slate-400">{a.fecha}</span>
                    <span className="text-base font-bold text-slate-900 dark:text-white">
                      {a.resumen_otorgantes}
                    </span>
                  </div>
                  <div className="mt-0.5 text-sm text-slate-600 dark:text-slate-400">
                    {a.resumen_documento} · Foja {a.folio_actuacion}
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => onEditarActa(a)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-notaria-200 bg-white px-3 py-1.5 text-xs font-bold text-notaria-700 hover:bg-notaria-50 dark:border-slate-700 dark:bg-slate-800 dark:text-sky-300 dark:hover:bg-slate-700"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    Editar
                  </button>
                  {a.archivos_generados.slice(0, 3).map((arch) => (
                    <button
                      key={arch.ruta_relativa}
                      type="button"
                      onClick={() => abrirWord(arch.ruta_relativa)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-notaria-700 hover:bg-notaria-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
                    >
                      <ExternalLink className="h-3.5 w-3.5" />
                      {arch.etiqueta.replace('Libro de Requerimientos ', 'Libro ')}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
