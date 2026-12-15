import React, { useCallback, useEffect, useState } from 'react'
import { api } from './api/client'
import { Layout, type Seccion } from './components/Layout'
import { Configuracion } from './pages/Configuracion'
import { Fotocopias } from './pages/Fotocopias'
import { HistorialActas } from './pages/HistorialActas'
import { Inicio } from './pages/Inicio'
import { Inmuebles } from './pages/Inmuebles'
import { NuevaActa } from './pages/NuevaActa'
import { Personas } from './pages/Personas'
import type {
  Acta,
  ConfiguracionSistema,
  CorrelativoSugerido,
  EstadoSincronizacion,
  FotocopiaRegistro,
  Inmueble,
  Persona,
  TipoActa,
} from './types'

export default function App() {
  const [seccion, setSeccion] = useState<Seccion>('inicio')
  const [tipoActaInicial, setTipoActaInicial] = useState<TipoActa>('formulario_08')

  const [config, setConfig] = useState<ConfiguracionSistema | null>(null)
  const [sync, setSync] = useState<EstadoSincronizacion | null>(null)
  const [correlativo, setCorrelativo] = useState<CorrelativoSugerido | null>(null)
  const [personas, setPersonas] = useState<Persona[]>([])
  const [inmuebles, setInmuebles] = useState<Inmueble[]>([])
  const [actas, setActas] = useState<Acta[]>([])
  const [fotocopias, setFotocopias] = useState<FotocopiaRegistro[]>([])
  const [actualizando, setActualizando] = useState(false)

  const cargarTodo = useCallback(async () => {
    setActualizando(true)
    try {
      const [cfg, st, corr, per, inm, act, fot] = await Promise.all([
        api.obtenerConfig(),
        api.estadoSync(),
        api.sugerirCorrelativo(),
        api.listarPersonas(),
        api.listarInmuebles(),
        api.listarActas(),
        api.listarFotocopias(),
      ])
      setConfig(cfg)
      setSync(st)
      setCorrelativo(corr)
      setPersonas(per)
      setInmuebles(inm)
      setActas(act)
      setFotocopias(fot)
    } catch (err) {
      console.error('Error al cargar datos:', err)
    } finally {
      setActualizando(false)
    }
  }, [])

  useEffect(() => {
    cargarTodo()
  }, [cargarTodo])

  const iniciarTramite = (tipo: TipoActa) => {
    setTipoActaInicial(tipo)
    setSeccion('nueva_acta')
  }

  const abrirCarpeta = async () => {
    try {
      await api.abrirCarpetaDrive()
    } catch (e) {
      alert(e instanceof Error ? e.message : 'No se pudo abrir la carpeta')
    }
  }

  return (
    <Layout
      seccion={seccion}
      onCambiarSeccion={(s) => {
        setSeccion(s)
        cargarTodo()
      }}
      sync={sync}
      actualizandoSync={actualizando}
      onRefrescarSync={cargarTodo}
      onAbrirCarpeta={abrirCarpeta}
    >
      {seccion === 'inicio' && (
        <Inicio
          correlativo={correlativo}
          ultimasActas={actas}
          onIniciarTramite={iniciarTramite}
          onIrASeccion={setSeccion}
        />
      )}

      {seccion === 'nueva_acta' && (
        <NuevaActa
          tipoInicial={tipoActaInicial}
          config={config}
          correlativo={correlativo}
          personas={personas}
          inmuebles={inmuebles}
          onActaCreada={() => cargarTodo()}
        />
      )}

      {seccion === 'fotocopias' && (
        <Fotocopias registros={fotocopias} onCreada={cargarTodo} />
      )}

      {seccion === 'historial' && (
        <HistorialActas actas={actas} config={config} onRefrescar={cargarTodo} />
      )}

      {seccion === 'personas' && (
        <Personas personas={personas} onRefrescar={cargarTodo} />
      )}

      {seccion === 'inmuebles' && (
        <Inmuebles inmuebles={inmuebles} personas={personas} onRefrescar={cargarTodo} />
      )}

      {seccion === 'configuracion' && (
        <Configuracion
          config={config}
          sync={sync}
          onGuardado={cargarTodo}
          onAbrirCarpeta={abrirCarpeta}
        />
      )}
    </Layout>
  )
}
