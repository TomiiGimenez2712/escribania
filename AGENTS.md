---
description: Reglas obligatorias de trabajo para este repositorio: documentación, verificación, commits y push a GitHub.
---

# Reglas de Trabajo — Sistema de Gestión Notarial (Escribanía López)

Todo cambio realizado en este repositorio (`sistema-escribania/`) debe quedar **verificado, documentado, commiteado y subido** antes de dar la tarea por finalizada, sin esperar a que el usuario lo recuerde.

## 1. Documentar todo cambio

Al incorporar funcionalidades, corregir errores o ajustar plantillas/flujos, actualizar en el mismo trabajo los documentos afectados:

- `README.md`: funcionalidades principales, instalación o uso general.
- `docs/GUIA_USUARIO.md`: cambios visibles en la interfaz o en el trabajo diario de la escribana (en lenguaje simple).
- `docs/ARQUITECTURA.md`: cambios en endpoints, modelos, persistencia Drive/JSON, sincronización o app de escritorio (`escritorio.py`).
- `docs/PLANTILLAS_E_IMPRESION.md`: cambios en `backend/templates/build_templates.py`, inventario de plantillas `.docx`, márgenes o calibración de impresión.

## 2. Validar antes de commitear

1. **Plantillas Word**: si se modificó `backend/templates/build_templates.py`, regenerar todas las plantillas:
   ```powershell
   .\.venv\Scripts\python.exe backend\templates\build_templates.py
   ```
2. **Tests del backend**: agregar o actualizar tests en `backend/tests/test_core.py` para cambios de lógica o correcciones, y verificar que pasen todos:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```
3. **Frontend**: si se modificó `frontend/`, verificar compilación TypeScript y bundle de producción (también actualiza `frontend/dist` para `escritorio.py`):
   ```powershell
   cd frontend
   npm run build
   ```

## 3. Commitear y subir siempre

- **No dejar cambios terminados sin commitear** en el árbol de trabajo.
- Usar **Conventional Commits en español** y mensajes claros (ej. `feat(actas): ...`, `fix(plantillas): ...`, `docs: ...`, `chore: ...`).
- **Nunca versionar datos reales ni archivos locales de PC** (`SISTEMA_ESCRIBANIA_DATOS/`, `backend/local_settings.json`, `backend/escritorio.log`, `.venv/`, `frontend/dist/`, `frontend/node_modules/`).
- **Subir al repositorio remoto** al finalizar cada tarea (salvo que el usuario indique explícitamente no hacer push):
  - Remoto `origin`: `https://github.com/TomiiGimenez2712/escribania.git`
  - Rama principal: `main`
