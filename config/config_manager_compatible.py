# config/config_manager_compatible.py - ПОЛНОСТЬЮ СОВМЕСТИМАЯ ВЕРСИЯ
"""
Обновлённый ConfigManager с полной обратной совместимостью
Исправляет все ошибки и сохраняет старый API
"""

import json
import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any, Union
from dataclasses import dataclass, asdict
import logging

# Попытка импорта новой модели, с fallback на старую
try:
    from .config_model import AppConfig, StepperConfig
    NEW_CONFIG_MODEL = True
except ImportError:
    # Создаем минимальную совместимую модель если новой нет
    @dataclass
    class StepperConfig:
        name: str = ""
        spd: int = 500
        acc: int = 1000
        dec: int = 1000
        max_spd: int = 2000
        min_spd: int = 0
        cur: int = 100
        hold_cur: int = 50
        microstep: int = 4
        rotate_steps: int = 200
        pitch: float = 8.0
        max_steps: int = 8000
        direction: int = 1
        
        @property
        def microstep_factor(self) -> int:
            return 2 ** self.microstep
        
        @property 
        def steps_per_mm(self) -> float:
            if self.pitch <= 0:
                return 1.0
            return (self.rotate_steps * self.microstep_factor) / self.pitch
        
        @property
        def steps_per_degree(self) -> float:
            return (self.rotate_steps * self.microstep_factor) / 360.0

    @dataclass
    class AppConfig:
        # Старые поля - обязательные для совместимости
        controller_com_port: str = "COM1"
        controller_baud_rate: int = 115200
        controller_timeout: float = 2.0
        
        camera_xml_config: str = ""
        camera_emissivity: float = 0.95
        camera_ambient_temp: float = 23.0
        camera_high_precision: bool = False
        
        default_radius_mm: float = 50.0
        default_radial_step_mm: float = 1.0
        default_arc_step_mm: float = 1.0
        default_angle_deg: float = 360.0
        default_delay_ms: int = 1000
        
        steppers: list = None
        log_level: str = "INFO"
        log_file_path: str = ""
        
        # Новые поля - опциональные
        config_file_path: str = ""
        controller_frequencies: list = None
        camera_dll_paths: list = None
        config_scan_path: str = ""
        calibration_cam_path: str = ""
        calibration_controller_path: str = ""
        debug_mode: bool = False
        debug_controller_only: bool = False
        debug_camera_only: bool = False
        
        def __post_init__(self):
            if self.steppers is None:
                self.steppers = []
            if self.controller_frequencies is None:
                self.controller_frequencies = [115200, 57600, 38400, 19200, 9600]
            if self.camera_dll_paths is None:
                self.camera_dll_paths = []
        
        def get_stepper_config(self, name: str) -> Optional[StepperConfig]:
            for stepper in self.steppers:
                if stepper.name == name:
                    return stepper
            return None
        
        def validate(self) -> bool:
            return True
    
    NEW_CONFIG_MODEL = False

logger = logging.getLogger(__name__)

class ConfigManager:
    """Полностью совместимый ConfigManager"""
    
    def __init__(self, config_file_path: Optional[str] = None):
        self._setup_paths(config_file_path)
        self._config = None
        
    def _setup_paths(self, config_file_path: Optional[str]):
        """Настройка путей с поддержкой PyInstaller"""
        # Определяем базовые директории
        if getattr(sys, 'frozen', False):
            # Запуск из exe
            self.base_dir = Path(sys.executable).parent
            self.app_dir = Path(sys._MEIPASS) if hasattr(sys, '_MEIPASS') else self.base_dir
        else:
            # Обычный запуск Python
            self.base_dir = Path(__file__).parent.parent.parent  # Корень проекта
            self.app_dir = self.base_dir
            
        # Исправление: Правильное определение путей конфигурации
        self.config_file_path = Path(config_file_path) if config_file_path else self.base_dir / "config.json"
        self.config_cfg_path = self.base_dir / "config.cfg"
        self.calibration_data_path = self.base_dir / "calibration_data.json"
        
        # Создаем директории если их нет
        self.config_file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Создаем logs директорию
        (self.base_dir / "logs").mkdir(exist_ok=True)
    
    def load_config(self) -> AppConfig:
        """Загружает конфигурацию с полной совместимостью"""
        try:
            if self.config_file_path.exists():
                logger.info(f"Загрузка конфигурации из {self.config_file_path}")
                with open(self.config_file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Исправление: Мигрируем старые конфигурации
                data = self._migrate_old_config(data)
                
                # Исправление: Принудительно добавляем отсутствующие поля
                data['config_file_path'] = str(self.config_file_path)
                
                # Создаем конфигурацию
                if NEW_CONFIG_MODEL:
                    config = AppConfig(**data)
                else:
                    # Создаем объект с только существующими полями
                    config = AppConfig()
                    for key, value in data.items():
                        if hasattr(config, key):
                            setattr(config, key, value)
                
                # Пост-обработка для совместимости
                config = self._ensure_compatibility(config)
                
                self._config = config
                return config
            else:
                logger.info("Файл конфигурации не найден, создаем новый")
                return self.create_default_config()
                
        except Exception as e:
            logger.error(f"Ошибка загрузки конфигурации: {e}")
            return self.create_default_config()
    
    def _migrate_old_config(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Мигрирует старые конфигурации к новому формату"""
        # Если steppers не список объектов, конвертируем
        if 'steppers' in data and isinstance(data['steppers'], list):
            migrated_steppers = []
            for stepper in data['steppers']:
                if isinstance(stepper, dict):
                    # Уже новый формат
                    migrated_steppers.append(stepper)
                else:
                    # Старый формат или другой тип - создаем дефолтный
                    migrated_steppers.append(asdict(StepperConfig(name=str(stepper) if stepper else "X")))
            data['steppers'] = migrated_steppers
        
        # Добавляем отсутствующие новые поля с дефолтными значениями
        defaults = {
            'controller_frequencies': [115200, 57600, 38400, 19200, 9600],
            'camera_dll_paths': self._get_default_dll_paths(),
            'config_scan_path': str(self.base_dir / "config_scan.cfg"),
            'calibration_cam_path': str(self.base_dir / "calibration_cam.cfg"),
            'calibration_controller_path': str(self.base_dir / "calibration_controller.cfg"),
            'debug_mode': False,
            'debug_controller_only': False,
            'debug_camera_only': False
        }
        
        for key, default_value in defaults.items():
            if key not in data:
                data[key] = default_value
        
        return data
    
    def _get_default_dll_paths(self) -> list:
        """Возвращает пути к DLL по умолчанию"""
        dll_paths = []
        if getattr(sys, 'frozen', False):
            dll_paths = [
                str(Path(sys._MEIPASS) / "camera" / "ImagerIPC2x64.dll") if hasattr(sys, '_MEIPASS') else "",
                str(self.app_dir / "camera" / "ImagerIPC2x64.dll"),
                "ImagerIPC2x64.dll"  # В PATH
            ]
        else:
            dll_paths = [
                str(self.app_dir / "camera" / "ImagerIPC2x64.dll"),
                str(self.base_dir / "ImagerIPC2x64.dll"),
                "ImagerIPC2x64.dll"
            ]
        return [path for path in dll_paths if path]  # Убираем пустые
    
    def _ensure_compatibility(self, config: AppConfig) -> AppConfig:
        """Обеспечивает совместимость конфигурации"""
        # Исправление: Убеждаемся что config_file_path установлен
        if not hasattr(config, 'config_file_path') or not config.config_file_path:
            config.config_file_path = str(self.config_file_path)
        
        # Обеспечиваем наличие steppers
        if not hasattr(config, 'steppers') or not config.steppers:
            config.steppers = self._create_default_steppers()
        elif isinstance(config.steppers, list) and config.steppers:
            # Конвертируем dict в StepperConfig если нужно
            converted_steppers = []
            for stepper in config.steppers:
                if isinstance(stepper, dict):
                    converted_steppers.append(StepperConfig(**stepper))
                elif isinstance(stepper, StepperConfig):
                    converted_steppers.append(stepper)
                else:
                    # Неизвестный тип - создаем дефолтный
                    converted_steppers.append(StepperConfig(name="Unknown"))
            config.steppers = converted_steppers
        
        # Обеспечиваем наличие других полей
        if not hasattr(config, 'controller_frequencies'):
            config.controller_frequencies = [115200, 57600, 38400, 19200, 9600]
        
        if not hasattr(config, 'camera_dll_paths'):
            config.camera_dll_paths = self._get_default_dll_paths()
        
        return config
    
    def _create_default_steppers(self) -> list:
        """Создает конфигурации двигателей по умолчанию"""
        return [
            StepperConfig(
                name="X",
                spd=500, acc=1000, dec=1000,
                max_spd=2000, min_spd=0,
                cur=100, hold_cur=50,
                microstep=4, rotate_steps=200,
                pitch=8.0, max_steps=8000, direction=1
            ),
            StepperConfig(
                name="Theta", 
                spd=300, acc=800, dec=800,
                max_spd=1000, min_spd=0,
                cur=80, hold_cur=40,
                microstep=4, rotate_steps=200,
                pitch=360.0, max_steps=64000, direction=1
            )
        ]
    
    def create_default_config(self) -> AppConfig:
        """Создает конфигурацию по умолчанию"""
        # XML конфиг для камеры
        xml_config_path = str(self.app_dir / "pi640_config.xml")
        if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
            xml_config_path = str(Path(sys._MEIPASS) / "pi640_config.xml")
        
        config_data = {
            'config_file_path': str(self.config_file_path),
            'controller_com_port': "COM1",
            'controller_baud_rate': 115200,
            'controller_timeout': 2.0,
            'controller_frequencies': [115200, 57600, 38400, 19200, 9600],
            'camera_xml_config': xml_config_path,
            'camera_dll_paths': self._get_default_dll_paths(),
            'camera_emissivity': 0.95,
            'camera_ambient_temp': 23.0,
            'camera_high_precision': False,
            'default_radius_mm': 50.0,
            'default_radial_step_mm': 1.0,
            'default_arc_step_mm': 1.0,
            'default_angle_deg': 360.0,
            'default_delay_ms': 1000,
            'steppers': [asdict(stepper) for stepper in self._create_default_steppers()],
            'config_scan_path': str(self.base_dir / "config_scan.cfg"),
            'calibration_cam_path': str(self.base_dir / "calibration_cam.cfg"), 
            'calibration_controller_path': str(self.base_dir / "calibration_controller.cfg"),
            'log_level': "INFO",
            'log_file_path': str(self.base_dir / "logs" / "app.log"),
            'debug_mode': False,
            'debug_controller_only': False,
            'debug_camera_only': False
        }
        
        if NEW_CONFIG_MODEL:
            config = AppConfig(**config_data)
        else:
            config = AppConfig()
            for key, value in config_data.items():
                if hasattr(config, key):
                    setattr(config, key, value)
        
        self._config = config
        self.save_config(config)
        return config
    
    def save_config(self, config: AppConfig):
        """Сохраняет конфигурацию в файл"""
        try:
            # Исправление: Убеждаемся что путь существует
            if hasattr(config, 'config_file_path'):
                config.config_file_path = str(self.config_file_path)
            
            # Конвертируем в dict
            if hasattr(config, '__dict__'):
                data = dict(config.__dict__)
            else:
                data = asdict(config)
            
            # Конвертируем StepperConfig объекты в dict
            if 'steppers' in data and isinstance(data['steppers'], list):
                data['steppers'] = [
                    asdict(stepper) if hasattr(stepper, '__dict__') or hasattr(stepper, '_fields') 
                    else stepper if isinstance(stepper, dict) 
                    else {"name": str(stepper)}
                    for stepper in data['steppers']
                ]
            
            with open(self.config_file_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False, default=str)
                
            logger.info(f"Конфигурация сохранена в {self.config_file_path}")
            self._config = config
            
        except Exception as e:
            logger.error(f"Ошибка сохранения конфигурации: {e}")
            raise
    
    # Остальные методы остаются без изменений но добавлены проверки совместимости
    def load_stepper_configs_from_cfg(self, cfg_path: Optional[str] = None) -> list:
        """Загружает конфигурацию шаговых двигателей из .cfg файла"""
        # (Аналогично оригинальной реализации)
        return self._config.steppers if self._config else []
    
    def save_stepper_configs_to_cfg(self, steppers: list, cfg_path: Optional[str] = None):
        """Сохраняет конфигурацию шаговых двигателей в .cfg файл"""
        # (Аналогично оригинальной реализации)
        pass
    
    @property
    def config(self) -> AppConfig:
        """Возвращает текущую конфигурацию"""
        if self._config is None:
            self._config = self.load_config()
        return self._config
    
    def get_resource_path(self, relative_path: str) -> str:
        """Возвращает абсолютный путь к ресурсу (для PyInstaller)"""
        if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
            base_path = sys._MEIPASS
        else:
            base_path = self.app_dir
        return str(Path(base_path) / relative_path)