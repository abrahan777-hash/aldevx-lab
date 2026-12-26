"""Detector especializado para BlueStacks 10 / BlueStacks App Player (nxt)."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.logging_config import get_logger

logger = get_logger("bluestacks_detector")

# Paquetes del sistema / launcher que no son videojuegos
IGNORED_ANDROID_PACKAGES = {
    "com.android.chrome",
    "com.android.vending",
    "com.android.settings",
    "com.android.contacts",
    "com.android.camera2",
    "com.android.gallery3d",
    "com.android.calculator2",
    "com.android.calendar",
    "com.android.documentsui",
    "com.android.browser",
    "com.google.android.gms",
    "com.google.android.gsf",
    "com.google.android.play.games",
    "com.bluestacks.appmart",
    "com.bluestacks.home",
    "com.bluestacks.settings",
    "com.bluestacks.filemanager",
    "com.bluestacks.piggy",
    "com.bluestacks.gamecenter",
    "com.bluestacks.nowgg",
    "com.uncube.launcher3",
}


@dataclass
class BlueStacksInstance:
    """Representa una instancia de BlueStacks Multi-Instance Manager."""

    instance_id: str
    display_name: str
    adb_port: int = 5555
    abi_list: str = ""
    engine_dir: Path | None = None
    app_cache_dir: Path | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "instance_id": self.instance_id,
            "display_name": self.display_name,
            "adb_port": self.adb_port,
            "abi_list": self.abi_list,
            "engine_dir": str(self.engine_dir) if self.engine_dir else None,
            "app_cache_dir": str(self.app_cache_dir) if self.app_cache_dir else None,
        }


@dataclass
class BlueStacksInstallation:
    """Información detectada de la instalación de BlueStacks 10 en Windows."""

    install_dir: Path | None = None
    data_dir: Path | None = None
    player_exe: Path | None = None
    adb_exe: Path | None = None
    multi_instance_exe: Path | None = None
    aapt_exe: Path | None = None
    bluestacks_x_exe: Path | None = None
    adb_enabled: bool = False
    instances: list[BlueStacksInstance] = field(default_factory=list)

    @property
    def is_installed(self) -> bool:
        return bool(self.player_exe and self.player_exe.exists())

    def to_dict(self) -> dict[str, Any]:
        return {
            "is_installed": self.is_installed,
            "install_dir": str(self.install_dir) if self.install_dir else None,
            "data_dir": str(self.data_dir) if self.data_dir else None,
            "player_exe": str(self.player_exe) if self.player_exe else None,
            "adb_exe": str(self.adb_exe) if self.adb_exe else None,
            "multi_instance_exe": str(self.multi_instance_exe) if self.multi_instance_exe else None,
            "bluestacks_x_exe": str(self.bluestacks_x_exe) if self.bluestacks_x_exe else None,
            "adb_enabled": self.adb_enabled,
            "instances": [i.to_dict() for i in self.instances],
        }


def _read_registry_paths() -> tuple[list[Path], list[Path]]:
    install_candidates: list[Path] = []
    data_candidates: list[Path] = []
    if os.name != "nt":
        return install_candidates, data_candidates
    try:
        import winreg

        for subkey in (r"SOFTWARE\BlueStacks_nxt", r"SOFTWARE\WOW6432Node\BlueStacks_nxt"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey) as key:
                    for val_name in ("InstallDir", "ClientInstallDir"):
                        try:
                            val, _ = winreg.QueryValueEx(key, val_name)
                            if val:
                                install_candidates.append(Path(str(val)))
                        except OSError:
                            pass
                    for val_name in ("DataDir", "UserDefinedDir"):
                        try:
                            val, _ = winreg.QueryValueEx(key, val_name)
                            if val:
                                data_candidates.append(Path(str(val)))
                        except OSError:
                            pass
            except OSError:
                continue
    except Exception as exc:
        logger.debug("No se pudo consultar el registro de BlueStacks: %s", exc)
    return install_candidates, data_candidates


def parse_bluestacks_conf(conf_text: str) -> tuple[bool, list[BlueStacksInstance]]:
    """Parsea el contenido de bluestacks.conf para extraer instancias y puertos ADB."""
    adb_enabled = False
    instances_raw: dict[str, dict[str, str]] = {}

    for line in conf_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        key = key.strip()
        val = raw_val.strip().strip('"')

        if key == "bst.enable_adb_access":
            adb_enabled = val in {"1", "true", "True"}
            continue

        m = re.match(r"^bst\.instance\.([^.]+)\.(.+)$", key)
        if not m:
            continue
        inst_id, field_name = m.group(1), m.group(2)
        if field_name in {"display_name", "adb_port", "status.adb_port", "abi_list"}:
            instances_raw.setdefault(inst_id, {})[field_name] = val

    instances: list[BlueStacksInstance] = []
    for inst_id, info in sorted(instances_raw.items()):
        port_str = info.get("status.adb_port") or info.get("adb_port") or "5555"
        try:
            port = int(port_str)
        except ValueError:
            port = 5555
        instances.append(
            BlueStacksInstance(
                instance_id=inst_id,
                display_name=info.get("display_name") or inst_id,
                adb_port=port,
                abi_list=info.get("abi_list", ""),
            )
        )
    return adb_enabled, instances


def detect_installation(config: dict[str, Any] | None = None) -> BlueStacksInstallation:
    """Detecta automáticamente BlueStacks 10 / App Player, ejecutables e instancias."""
    bs_cfg = (config or {}).get("bluestacks", {}) if config else {}
    reg_installs, reg_datas = _read_registry_paths()

    install_candidates: list[Path] = []
    if bs_cfg.get("install_dir"):
        install_candidates.append(Path(bs_cfg["install_dir"]))
    install_candidates.extend(reg_installs)
    install_candidates.extend(
        [
            Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "BlueStacks_nxt",
            Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "BlueStacks_nxt",
            Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "BlueStacks_bgp64",
        ]
    )

    data_candidates: list[Path] = []
    if bs_cfg.get("data_dir"):
        data_candidates.append(Path(bs_cfg["data_dir"]))
    data_candidates.extend(reg_datas)
    data_candidates.extend(
        [
            Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "BlueStacks_nxt",
            Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "BlueStacks_bgp64",
        ]
    )

    inst = BlueStacksInstallation()
    for cand in install_candidates:
        if (cand / "HD-Player.exe").exists():
            inst.install_dir = cand
            inst.player_exe = cand / "HD-Player.exe"
            adb = cand / "HD-Adb.exe"
            mim = cand / "HD-MultiInstanceManager.exe"
            aapt = cand / "HD-Aapt.exe"
            inst.adb_exe = adb if adb.exists() else None
            inst.multi_instance_exe = mim if mim.exists() else None
            inst.aapt_exe = aapt if aapt.exists() else None
            break

    for bx_cand in (
        Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "BlueStacks X" / "BlueStacks X.exe",
        Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "BlueStacks X" / "BlueStacks X.exe",
        Path.home() / "AppData" / "Local" / "Programs" / "BlueStacks X" / "BlueStacks X.exe",
    ):
        if bx_cand.exists():
            inst.bluestacks_x_exe = bx_cand
            break

    for d_cand in data_candidates:
        if d_cand.exists():
            inst.data_dir = d_cand
            break

    # Leer bluestacks.conf si es accesible
    instances_by_id: dict[str, BlueStacksInstance] = {}
    if inst.data_dir:
        conf_path = inst.data_dir / "bluestacks.conf"
        try:
            if conf_path.exists():
                text = conf_path.read_text(encoding="utf-8", errors="ignore")
                adb_enabled, parsed = parse_bluestacks_conf(text)
                inst.adb_enabled = adb_enabled
                for bsi in parsed:
                    instances_by_id[bsi.instance_id] = bsi
        except OSError as exc:
            logger.debug("No se pudo leer bluestacks.conf (%s).", exc)

        # Descubrimiento adicional desde Engine/<Instance> (ignora Manager y UserData)
        engine_dir = inst.data_dir / "Engine"
        try:
            if engine_dir.exists():
                for child in engine_dir.iterdir():
                    if not child.is_dir():
                        continue
                    if child.name.lower() in {"manager", "userdata", "logs", "temp"}:
                        continue
                    bsi = instances_by_id.get(child.name)
                    if not bsi:
                        bsi = BlueStacksInstance(
                            instance_id=child.name,
                            display_name=child.name,
                            adb_port=5555,
                        )
                        instances_by_id[child.name] = bsi
                    bsi.engine_dir = child
                    cache = child / "AppCache"
                    if cache.exists():
                        bsi.app_cache_dir = cache
        except OSError as exc:
            logger.debug("No se pudo explorar %s: %s", engine_dir, exc)

    inst.instances = list(instances_by_id.values())
    logger.info(
        "BlueStacks detectado=%s | instancias=%d | adb_exe=%s",
        inst.is_installed,
        len(inst.instances),
        inst.adb_exe,
    )
    return inst


def read_app_cache_entries(instance: BlueStacksInstance) -> list[dict[str, Any]]:
    """Extrae metadatos e iconos de aplicaciones Android desde Engine/<Inst>/AppCache."""
    if not instance.app_cache_dir:
        return []
    entries: list[dict[str, Any]] = []
    seen_pkgs: set[str] = set()

    try:
        cache_dir = instance.app_cache_dir
        if not cache_dir.exists():
            return []

        for json_file in cache_dir.glob("*.json"):
            try:
                data = json.loads(json_file.read_text(encoding="utf-8", errors="ignore"))
                pkg = str(data.get("package") or data.get("packageName") or "").strip()
                name = str(data.get("name") or data.get("appName") or pkg).strip()
                if not pkg or pkg in IGNORED_ANDROID_PACKAGES or pkg in seen_pkgs:
                    continue
                seen_pkgs.add(pkg)

                icon_path = None
                for ext in (".png", ".ico", ".jpg"):
                    cand = cache_dir / f"{pkg}{ext}"
                    if cand.exists():
                        icon_path = str(cand)
                        break

                entries.append(
                    {
                        "name": name,
                        "package_name": pkg,
                        "instance_id": instance.instance_id,
                        "instance_name": instance.display_name,
                        "icon_path": icon_path,
                        "source": "bluestacks_cache",
                    }
                )
            except (OSError, ValueError, TypeError):
                continue

        # Si hay iconos PNG con nombre de paquete sin JSON correspondiente
        for img_file in cache_dir.glob("*.png"):
            pkg = img_file.stem
            if "." not in pkg or pkg in seen_pkgs or pkg in IGNORED_ANDROID_PACKAGES:
                continue
            seen_pkgs.add(pkg)
            pretty = pkg.split(".")[-1].replace("_", " ").replace("-", " ").title()
            entries.append(
                {
                    "name": pretty,
                    "package_name": pkg,
                    "instance_id": instance.instance_id,
                    "instance_name": instance.display_name,
                    "icon_path": str(img_file),
                    "source": "bluestacks_cache",
                }
            )
    except OSError as exc:
        logger.debug("No se pudo leer AppCache de %s: %s", instance.instance_id, exc)
    return entries
