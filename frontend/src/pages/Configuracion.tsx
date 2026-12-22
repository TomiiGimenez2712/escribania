import React, { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, Cloud, FolderOpen, Printer, Save } from 'lucide-react'
import { api } from '../api/client'
import type { ConfiguracionSistema, EstadoSincronizacion, ModoImpresionLibro } from '../types'

interface ConfiguracionProps {
  config: ConfiguracionSistema | null
  sync: EstadoSincronizacion | null
  onGuardado: () => void
  onAbrirCarpeta: () => void
}

export const Configuracion: React.FC<ConfiguracionProps> = ({
  config,
  sync,
  onGuardado,
  onAbrirCarpeta,
}) => {
  const [form, setForm] = useState<ConfiguracionSistema | null>(config)
  const [guardando, setGuardando] = useState(false)
  const [guardadoOk, setGuardadoOk] = useState(false)

  useEffect(() => {
    if (config) setForm(config)
  }, [config])

  if (!form) return <div className="tarjeta">Cargando configuración...</div>

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setGuardando(true)
    setGuardadoOk(false)
    try {
      await api.guardarConfig(form)
      setGuardadoOk(true)
      onGuardado()
    } catch (err) {
      alert(err instanceof Error ? err.message : 'Error al guardar configuración')
    } finally {
      setGuardando(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div>
        <h2 className="text-3xl font-extrabold text-slate-900 dark:text-white">Configuración General</h2>
        <p className="mt-1 text-base text-slate-600 dark:text-slate-400">
          Ajustá los datos de la escribanía, el modo de impresión del Libro A4 y la carpeta sincronizada con Google Drive.
        </p>
      </div>

      {guardadoOk && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-300 bg-emerald-50 px-5 py-3.5 font-bold text-emerald-900 dark:border-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-200">
          <CheckCircle2 className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />
          ¡Configuración guardada y sincronizada!
        </div>
      )}

      {/* Modo de impresión del Libro A4 */}
      <div className="tarjeta space-y-4">
        <div className="flex items-center gap-2">
          <Printer className="h-5 w-5 text-notaria-600 dark:text-sky-400" />
          <h3 className="text-xl font-bold text-slate-900 dark:text-white">Cómo imprimir la hoja del Libro de Requerimientos (A4)</h3>
        </div>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Elegí si querés que el sistema genere el Libro listo para imprimir en <strong>1 sola pasada</strong>, el formato tradicional de <strong>2 pasadas</strong> (sin tener que pintar nada de blanco a mano), o <strong>ambos</strong> mientras probás la alineación en tu impresora.
        </p>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
          {(
            [
              [
                'una_pasada',
                'Un solo archivo completo (Recomendado)',
                'Un único Word del Libro con cabecera, cuerpo y segunda página juntos, listo para imprimir de una sola pasada.',
              ],
              [
                'ambos',
                'Generar completo + 2 pasadas',
                'Crea el archivo completo de 1 pasada y además los 2 archivos separados para comparar alineación.',
              ],
              [
                'dos_pasadas',
                'Solo 2 pasadas (Sin pintar blanco)',
                'Crea Pasada 1 (solo cuerpo, cabecera oculta automáticamente) y Pasada 2 (cabecera y 2da página).',
              ],
            ] as [ModoImpresionLibro, string, string][]
          ).map(([val, tit, desc]) => (
            <button
              key={val}
              type="button"
              onClick={() => setForm({ ...form, modo_impresion_libro: val })}
              className={`rounded-xl border-2 p-4 text-left transition ${
                form.modo_impresion_libro === val
                  ? 'border-notaria-600 bg-notaria-50 dark:border-sky-500 dark:bg-sky-950/40'
                  : 'border-slate-200 bg-white hover:border-notaria-300 dark:border-slate-700 dark:bg-slate-800 dark:hover:border-sky-600'
              }`}
            >
              <div className="font-bold text-slate-900 dark:text-white">{tit}</div>
              <div className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-400">{desc}</div>
            </button>
          ))}
        </div>
      </div>

      {/* Carpeta de Google Drive */}
      <div className="tarjeta space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Cloud className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />
            <h3 className="text-xl font-bold text-slate-900 dark:text-white">Sincronización con Google Drive (múltiples PCs)</h3>
          </div>
          <button type="button" onClick={onAbrirCarpeta} className="btn-secundario text-sm">
            <FolderOpen className="h-4 w-4" />
            Abrir carpeta en Windows
          </button>
        </div>

        <div>
          <label className="etiqueta-campo">
            Carpeta local sincronizada con Google Drive en esta computadora
          </label>
          <input
            type="text"
            value={form.carpeta_datos_drive}
            onChange={(e) => setForm({ ...form, carpeta_datos_drive: e.target.value })}
            className="input-campo font-mono text-sm"
          />
          <p className="mt-1.5 text-xs text-slate-500">
            Esta ruta se guarda solo en esta PC. En la PC de la oficina, en la de casa y en la PC de ayuda, cada una apunta a su carpeta local de Google Drive; todos los clientes, actas y Word se sincronizan automáticamente sin corromper archivos.
          </p>
        </div>

        {sync && sync.conflictos_drive.length > 0 && (
          <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
            <div className="flex items-center gap-2 font-bold">
              <AlertTriangle className="h-4 w-4 text-amber-600" />
              Se detectaron copias duplicadas de Google Drive (dos PCs editaron el mismo archivo al mismo tiempo):
            </div>
            <ul className="mt-1 list-disc pl-6">
              {sync.conflictos_drive.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Datos de la Escribana y Libro actual */}
      <div className="tarjeta space-y-4">
        <h3 className="text-xl font-bold text-slate-900 dark:text-white">Datos de la Escribana y Numeración</h3>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <label className="etiqueta-campo">Nombre de la Escribana</label>
            <input
              type="text"
              value={form.escribana_nombre}
              onChange={(e) => setForm({ ...form, escribana_nombre: e.target.value })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Carácter / Registro</label>
            <input
              type="text"
              value={form.escribana_caracter}
              onChange={(e) => setForm({ ...form, escribana_caracter: e.target.value })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Sede (línea 2 - ya corregido Santa Lucía)</label>
            <input
              type="text"
              value={form.sede_calle_linea2}
              onChange={(e) => setForm({ ...form, sede_calle_linea2: e.target.value })}
              className="input-campo"
            />
          </div>

          <div>
            <label className="etiqueta-campo">Libro actual</label>
            <input
              type="text"
              value={form.libro_actual}
              onChange={(e) => setForm({ ...form, libro_actual: e.target.value })}
              className="input-campo uppercase"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Próximo N° de Acta base</label>
            <input
              type="number"
              value={form.proximo_numero_acta}
              onChange={(e) => setForm({ ...form, proximo_numero_acta: Number(e.target.value) })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Prefijo Foja de Actuación</label>
            <input
              type="text"
              value={form.prefijo_folio_actuacion}
              onChange={(e) => setForm({ ...form, prefijo_folio_actuacion: e.target.value })}
              className="input-campo"
            />
          </div>

          <div>
            <label className="etiqueta-campo">Promoción Policía vigente</label>
            <input
              type="text"
              value={form.promocion_policia_actual}
              onChange={(e) => setForm({ ...form, promocion_policia_actual: e.target.value })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Año ingreso Policía vigente</label>
            <input
              type="number"
              value={form.anio_policia_actual}
              onChange={(e) => setForm({ ...form, anio_policia_actual: Number(e.target.value) })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Teléfono / Celular</label>
            <input
              type="text"
              value={form.telefono}
              onChange={(e) => setForm({ ...form, telefono: e.target.value })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">DNI de la Escribana</label>
            <input
              type="text"
              value={form.escribana_dni}
              onChange={(e) => setForm({ ...form, escribana_dni: e.target.value })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">CUIT de la Escribana (Cobro IN.VI.CO.)</label>
            <input
              type="text"
              value={form.escribana_cuit}
              onChange={(e) => setForm({ ...form, escribana_cuit: e.target.value })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">CBU de la Escribana (Cobro IN.VI.CO.)</label>
            <input
              type="text"
              value={form.escribana_cbu}
              onChange={(e) => setForm({ ...form, escribana_cbu: e.target.value })}
              className="input-campo font-mono text-sm"
            />
          </div>
        </div>
      </div>

      {/* Configuración Global de Protocolo, IN.VI.CO. y Catastro (Fase 2) */}
      <div className="tarjeta space-y-4">
        <div>
          <h3 className="text-xl font-bold text-slate-900 dark:text-white">
            Protocolo, IN.VI.CO. y Catastro (Configuración Global)
          </h3>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Si cambia el Interventor del IN.VI.CO., el Decreto, la Directora de Catastro o los gestores autorizados, actualizalo aquí una sola vez y se refleja en todas las escrituras, certificados, minutas y notas.
          </p>
        </div>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div>
            <label className="etiqueta-campo">Año de Protocolo actual</label>
            <input
              type="number"
              value={form.anio_protocolo_actual}
              onChange={(e) => setForm({ ...form, anio_protocolo_actual: Number(e.target.value) })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Próximo N° de Escritura base</label>
            <input
              type="number"
              value={form.proximo_numero_escritura}
              onChange={(e) => setForm({ ...form, proximo_numero_escritura: Number(e.target.value) })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">N° Escritura con Decreto/CUIT IN.VI.CO.</label>
            <input
              type="text"
              value={form.invico_escritura_personeria_num}
              onChange={(e) => setForm({ ...form, invico_escritura_personeria_num: e.target.value })}
              className="input-campo"
            />
          </div>

          <div>
            <label className="etiqueta-campo">Interventor IN.VI.CO. (Nombre completo)</label>
            <input
              type="text"
              value={form.invico_interventor_nombre}
              onChange={(e) => setForm({ ...form, invico_interventor_nombre: e.target.value })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Tratamiento / DNI Interventor</label>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                value={form.invico_interventor_tratamiento}
                onChange={(e) => setForm({ ...form, invico_interventor_tratamiento: e.target.value })}
                placeholder="Doctor"
                className="input-campo"
              />
              <input
                type="text"
                value={form.invico_interventor_dni}
                onChange={(e) => setForm({ ...form, invico_interventor_dni: e.target.value })}
                placeholder="23.393.091"
                className="input-campo"
              />
            </div>
          </div>
          <div>
            <label className="etiqueta-campo">Decreto N° y Fecha (IN.VI.CO.)</label>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                value={form.invico_decreto_numero}
                onChange={(e) => setForm({ ...form, invico_decreto_numero: e.target.value })}
                placeholder="51"
                className="input-campo"
              />
              <input
                type="text"
                value={form.invico_decreto_fecha}
                onChange={(e) => setForm({ ...form, invico_decreto_fecha: e.target.value })}
                placeholder="18/12/2025"
                className="input-campo"
              />
            </div>
          </div>

          <div>
            <label className="etiqueta-campo">Fecha nac. Interventor</label>
            <input
              type="text"
              value={form.invico_interventor_fecha_nac}
              onChange={(e) => setForm({ ...form, invico_interventor_fecha_nac: e.target.value })}
              className="input-campo"
            />
          </div>
          <div className="md:col-span-2">
            <label className="etiqueta-campo">Estado civil Interventor</label>
            <input
              type="text"
              value={form.invico_interventor_estado_civil}
              onChange={(e) => setForm({ ...form, invico_interventor_estado_civil: e.target.value })}
              className="input-campo"
            />
          </div>

          <div>
            <label className="etiqueta-campo">Director/a de Catastro</label>
            <input
              type="text"
              value={form.catastro_director}
              onChange={(e) => setForm({ ...form, catastro_director: e.target.value })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">Zona Catastro por defecto</label>
            <input
              type="text"
              value={form.catastro_zona_defecto}
              onChange={(e) => setForm({ ...form, catastro_zona_defecto: e.target.value })}
              className="input-campo"
            />
          </div>
          <div>
            <label className="etiqueta-campo">CUIT IN.VI.CO.</label>
            <input
              type="text"
              value={form.invico_cuit}
              onChange={(e) => setForm({ ...form, invico_cuit: e.target.value })}
              className="input-campo"
            />
          </div>

          <div className="md:col-span-3">
            <label className="etiqueta-campo">Gestores autorizados en Catastro (texto oficial)</label>
            <textarea
              rows={2}
              value={form.catastro_gestora_texto}
              onChange={(e) => setForm({ ...form, catastro_gestora_texto: e.target.value })}
              className="input-campo text-sm"
            />
          </div>
        </div>
      </div>

      <div className="flex justify-end">
        <button type="submit" disabled={guardando} className="btn-exito">
          <Save className="h-5 w-5" />
          {guardando ? 'Guardando...' : 'Guardar Configuración'}
        </button>
      </div>
    </form>
  )
}
