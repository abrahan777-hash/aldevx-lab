<div align="center">
  <img src="assets/aldevx_gameverse.png" alt="ALDEVX GAMEVERSE" width="128" />
  <h1>ALDEVX LAB</h1>
  <p><strong>Proyectos públicos, launchers gaming y software de escritorio desarrollado por ALDEVX.</strong></p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12+" />
    <img src="https://img.shields.io/badge/PySide6-Qt6-41CD52?style=for-the-badge&logo=qt&logoColor=white" alt="PySide6" />
    <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Windows" />
    <img src="https://img.shields.io/badge/License-MIT-00d4ff?style=for-the-badge" alt="MIT License" />
  </p>
</div>

---

## 🎮 Proyecto destacado: ALDEVX GAMEVERSE

> **PLAY EVERYTHING. ONE PLACE.**

**ALDEVX GAMEVERSE** es un launcher universal de videojuegos para Windows con interfaz oscura futurista, construido con **Python 3.12**, **PySide6 (Qt6)** y **SQLite**. Reúne toda tu biblioteca gaming en un solo lugar, con detección automática, carátulas en caché local, estadísticas reales y desinstalación segura por plataforma.

### ✨ Características principales

- **Interfaz premium**: tema oscuro negro azulado con acentos cian eléctrico, glassmorphism, bordes sutiles, iconografía vectorial SVG y tres temas seleccionables (*Cian Eléctrico*, *Azul Intenso*, *Obsidiana Cyber*).
- **Dashboard con métricas reales**: videojuegos totales, instalados, favoritos, emuladores activos, espacio ocupado por juegos y espacio libre real en tu PC.
- **Biblioteca visual**: banner *Hero* cinematográfico, tarjetas con portadas redondeadas, elevación y resplandor suave al pasar el cursor, búsqueda global, filtros por plataforma y ordenación (*Nombre*, *Mayor tamaño*, *Menor tamaño*, *Recientes*).
- **Escaneo inteligente en segundo plano**: progreso en tiempo real, cancelación cooperativa, filtrado de falsos positivos y deduplicación por prioridad de plataforma.
- **Carátulas y metadatos en caché local**: detecta arte oficial de Steam, permite actualizar metadatos en segundo plano, cambiar portadas manualmente y genera arte alternativo elegante cuando no hay imagen disponible.
- **Desinstalación profunda y verificada por plataforma**:
  - Usa el desinstalador oficial de cada plataforma (`steam://uninstall/`, `Remove-AppxPackage`, `adb uninstall`, `unins*.exe`).
  - Verifica si los archivos/manifiestos/paquetes fueron realmente eliminados y calcula el espacio liberado.
  - Nunca toca carpetas compartidas ni protegidas (`WindowsApps`, `SteamLibrary`, `BlueStacks_nxt`).
  - Conserva las partidas guardadas y configuraciones por defecto (solo se eliminan con autorización explícita).

### 🧩 Plataformas soportadas

| Plataforma | Detección | Lanzamiento | Desinstalación |
|---|---|---|---|
| **Steam** | Registro + `libraryfolders.vdf` + `appmanifest_*.acf` | `steam://rungameid/<id>` | Oficial (`steam://uninstall/<id>`) + verificación |
| **Epic Games** | Manifiestos `.item` | URI oficial / ejecutable | Epic Launcher / Windows |
| **Xbox / Microsoft Store** | `XboxGames` + `Appx` | `shell:AppsFolder\` / ejecutable | `Remove-AppxPackage` / Windows |
| **Ubisoft / EA / Battle.net / Rockstar / GOG** | Registro de Windows | URI oficial / ejecutable | Desinstalador oficial / revisión segura |
| **BlueStacks 10 (Android)** | `bluestacks.conf` + `Engine/` + `HD-Adb.exe` + `AppCache` | `HD-Player.exe --cmd launchApp` | `adb uninstall <paquete>` |
| **Emuladores y ROMs** | PCSX2, RPCS3, PPSSPP, RetroArch, Dolphin | Ejecutable + plantilla de argumentos | Retira entrada sin borrar ROM |
| **PC / Independientes** | Escaneo conservador en múltiples discos + alta manual | Ejecutable + argumentos | `unins*.exe` oficial si existe |

### 🚀 Instalación y ejecución

```powershell
git clone https://github.com/abrahan777-hash/aldevx-lab.git
cd aldevx-lab
pip install -r requirements.txt
python main.py
```

### 🧪 Pruebas automatizadas

```powershell
python -m pytest -v
```

### 📁 Estructura del proyecto

```text
aldevx-lab/
├── main.py                      # Punto de entrada, HiDPI, AppUserModelID y logs
├── config.json                  # Configuración por defecto (discos, detectores, tema)
├── requirements.txt             # Dependencias Python
├── assets/                      # Icono oficial ICO y PNG de ALDEVX GAMEVERSE
├── app/
│   ├── config_manager.py        # Gestión de config.json y discos disponibles
│   ├── db.py                    # SQLite con migraciones automáticas
│   ├── launcher.py              # Lanzador multiplataforma real y seguro
│   ├── scanner.py               # Escáner en segundo plano con cancelación
│   ├── bluestacks_detector.py   # Detector de BlueStacks 10 / instancias / AppCache
│   ├── android_app_manager.py   # Comunicación ADB para apps Android
│   ├── emulator_manager.py      # Registro extensible de emuladores
│   ├── artwork_manager.py       # Caché local y gestión de portadas
│   ├── metadata_manager.py      # Enriquecimiento de metadatos oficiales
│   ├── cleanup_manager.py       # Limpieza segura con bloqueo de rutas protegidas
│   ├── uninstall_manager.py     # Orquestador de desinstalación verificada
│   ├── uninstallers/            # Estrategias independientes por plataforma
│   ├── detectors/               # Steam, Epic, Xbox, Otros launchers, Emuladores, Carpetas
│   └── ui/                      # Sistema de temas, SVG, Hero, tarjetas y diálogos
└── tests/
    └── test_core.py             # Suite pytest (14 pruebas)
```

---

## 📦 Próximos proyectos en ALDEVX LAB

Este repositorio irá creciendo con nuevas herramientas, utilidades y proyectos públicos de **ALDEVX**.

---

## 📄 Licencia

Distribuido bajo la licencia **MIT**. Consulta el archivo [LICENSE](LICENSE) para más detalles.

<div align="center">
  <sub>Hecho con pasión por <strong>ALDEVX</strong> · <a href="https://github.com/abrahan777-hash">github.com/abrahan777-hash</a></sub>
</div>
