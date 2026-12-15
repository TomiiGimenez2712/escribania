import type { Sexo } from '../types'

const PESOS = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]

export function limpiarDni(dni: string): string {
  return (dni || '').replace(/\D/g, '')
}

export function formatearDni(dni: string): string {
  const digitos = limpiarDni(dni)
  if (!digitos) return ''
  return Number(digitos).toLocaleString('es-AR')
}

export function calcularCuilLocal(dni: string, sexo: Sexo): string | null {
  const digitos = limpiarDni(dni).padStart(8, '0')
  if (digitos.length !== 8 || Number(digitos) === 0) return null

  let prefijo = sexo === 'M' ? '20' : '27'
  const base = prefijo + digitos
  let suma = 0
  for (let i = 0; i < 10; i++) {
    suma += Number(base[i]) * PESOS[i]
  }
  const resto = suma % 11
  let verificador: number

  if (resto === 0) {
    verificador = 0
  } else if (resto === 1) {
    prefijo = '23'
    verificador = sexo === 'M' ? 9 : 4
  } else {
    verificador = 11 - resto
  }

  return `${prefijo}-${digitos}-${verificador}`
}
