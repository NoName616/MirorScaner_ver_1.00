# config/config_manager.py - ИСПРАВЛЕННАЯ ВЕРСИЯ
import json
import os
import sys
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
import logging

from .config_model import AppConfig, StepperConfig

logger = logging.getLogger(__name__)

class ConfigManager:
    """Менеджер конфигурации с исправленными путями и атрибутами"""
    
    def __init__(self, config_file_path: Optional[str] = None):
        # Исправление: Правильное определение путей для PyInstaller
        if getattr(sys, 'frozen', False):
            # Запуск из exe
            self.base_dir = Path(sys.executable).parent
            self.app_dir = Path(sys._MEIPASS) if hasattr(sys, '_MEIPASS') else self.base_dir
        else:
            # Обычный запуск Python
            self.base_dir = Path(__file__).parent.parent.parent  # Корень проекта
            self.app_dir = self.base_dir
            
        # Исправление: Добавляем отсутствующие атрибуты
        self.config_file_path = Path(config_file_path) if config_file_path else self.base_dir / "config.json"
        self.config_cfg_path = self.base_dir / "config.cfg"
        self.calibration_data_path = self.base_dir / "calibration_data.json"
        
        # Создаем директории если их нет
        self.config_file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Исправление: Инициализируем конфигурацию с правильными атрибутами
        self._config = None
        
    def load_config(self) -> AppConfig:
        """Загружает конфигурацию из файла"""
        try:
            if self.config_file_path.exists():
                logger.info(f"Загрузка конфигурации из {self.config_file_path}")
                with open(self.config_file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Исправление: Добавляем отсутствующие поля если их нет
                if 'config_file_path' not in data:
                    data['config_file_path'] = str(self.config_file_path)
                
                # Создаем AppConfig с исправленными полями
                config = AppConfig(**data)
                config.config_file_path = str(self.config_file_path)  # Принудительно устанавливаем
                
                self._config = config
                return config
            else:
                logger.info("Файл конфигурации не найден, создаем новый")
                return self.create_default_config()
                
        except Exception as e:
            logger.error(f"Ошибка загрузки конфигурации: {e}")
            return self.create_default_config()
    
    def create_default_config(self) -> AppConfig:
        """Создает конфигурацию по умолчанию"""
        # Определяем пути к DLL камеры
        dll_paths = []
        if getattr(sys, 'frozen', False):
            dll_paths = [
                str(Path(sys._MEIPASS) / "camera" / "ImagerIPC2x64.dll"),
                str(self.app_dir / "camera" / "ImagerIPC2x64.dll"),
                "ImagerIPC2x64.dll"  # В PATH
            ]
        else:
            dll_paths = [
                str(self.app_dir / "camera" / "ImagerIPC2x64.dll"),
                str(self.base_dir / "ImagerIPC2x64.dll"),
                "ImagerIPC2x64.dll"
            ]
        
        # XML конфиг для камеры
        xml_config_path = str(self.app_dir / "pi640_config.xml")
        if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
            xml_config_path = str(Path(sys._MEIPASS) / "pi640_config.xml")
        
        config = AppConfig(
            # Исправление: Добавляем все необходимые атрибуты
            config_file_path=str(self.config_file_path),
            
            # COM порт контроллера
            controller_com_port="COM1",
            controller_baud_rate=115200,
            controller_timeout=2.0,
            controller_frequencies=[115200, 57600, 38400, 19200, 9600],  # Новое: разные частоты
            
            # Камера
            camera_dll_paths=dll_paths,
            camera_xml_config=xml_config_path,
            camera_emissivity=0.95,
            camera_ambient_temp=23.0,
            camera_high_precision=False,
            
            # Сканирование по умолчанию
            default_radius_mm=50.0,
            default_radial_step_mm=1.0,
            default_arc_step_mm=1.0,
            default_angle_deg=360.0,
            default_delay_ms=1000,
            
            # Шаговые двигатели
            steppers=[
                StepperConfig(
                    name="X",
                    spd=500,
                    acc=1000,
                    dec=1000,
                    max_spd=2000,
                    min_spd=0,
                    cur=100,
                    hold_cur=50,
                    microstep=4,  # 1/16
                    rotate_steps=200,
                    pitch=8.0,  # Винт T8
                    max_steps=8000,  # 40мм * 200 шаг/об * 16 микрошаг / 8мм
                    direction=1
                ),
                StepperConfig(
                    name="Theta",
                    spd=300,
                    acc=800,
                    dec=800,
                    max_spd=1000,
                    min_spd=0,
                    cur=80,
                    hold_cur=40,
                    microstep=4,  # 1/16
                    rotate_steps=200,
                    pitch=360.0,  # Градусы
                    max_steps=64000,  # 200 * 16 * 20 оборотов
                    direction=1
                )
            ],
            
            # Новое: Пути к конфигурационным файлам
            config_scan_path=str(self.base_dir / "config_scan.cfg"),
            calibration_cam_path=str(self.base_dir / "calibration_cam.cfg"), 
            calibration_controller_path=str(self.base_dir / "calibration_controller.cfg"),
            
            # Логирование
            log_level="INFO",
            log_file_path=str(self.base_dir / "logs" / "app.log"),
            
            # Режим отладки
            debug_mode=False,
            debug_controller_only=False,
            debug_camera_only=False
        )
        
        self._config = config
        self.save_config(config)
        return config
    
    def save_config(self, config: AppConfig):
        """Сохраняет конфигурацию в файл"""
        try:
            # Исправление: Убеждаемся что путь существует
            config.config_file_path = str(self.config_file_path)
            
            with open(self.config_file_path, 'w', encoding='utf-8') as f:
                json.dump(asdict(config), f, indent=2, ensure_ascii=False)
                
            logger.info(f"Конфигурация сохранена в {self.config_file_path}")
            self._config = config
            
        except Exception as e:
            logger.error(f"Ошибка сохранения конфигурации: {e}")
            raise
    
    def load_stepper_configs_from_cfg(self, cfg_path: Optional[str] = None) -> list[StepperConfig]:
        """Загружает конфигурацию шаговых двигателей из .cfg файла"""
        if cfg_path is None:
            cfg_path = self.config_cfg_path
        else:
            cfg_path = Path(cfg_path)
            
        if not cfg_path.exists():
            logger.warning(f"Файл {cfg_path} не найден, создаем по умолчанию")
            self.save_stepper_configs_to_cfg([])
            return self._config.steppers if self._config else []
        
        try:
            steppers = []
            with open(cfg_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                
            current_stepper = None
            for line in lines:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                    
                if line.startswith('[') and line.endswith(']'):
                    # Новая секция
                    if current_stepper:
                        steppers.append(current_stepper)
                    
                    name = line[1:-1]  # Убираем скобки
                    current_stepper = StepperConfig(name=name)
                    continue
                
                if current_stepper and '=' in line:
                    key, value = line.split('=', 1)
                    key = key.strip()
                    value = value.strip().rstrip(';')
                    
                    # Парсим значение
                    try:
                        if key in ['spd', 'acc', 'dec', 'max_spd', 'min_spd', 'cur', 'hold_cur', 'microstep', 'rotate_steps', 'max_steps', 'direction']:
                            setattr(current_stepper, key, int(value))
                        elif key in ['pitch']:
                            setattr(current_stepper, key, float(value))
                    except ValueError:
                        logger.warning(f"Не удалось парсить {key}={value}")
            
            if current_stepper:
                steppers.append(current_stepper)
                
            logger.info(f"Загружено {len(steppers)} конфигураций двигателей")
            return steppers
            
        except Exception as e:
            logger.error(f"Ошибка загрузки конфигурации двигателей: {e}")
            return self._config.steppers if self._config else []
    
    def save_stepper_configs_to_cfg(self, steppers: list[StepperConfig], cfg_path: Optional[str] = None):
        """Сохраняет конфигурацию шаговых двигателей в .cfg файл"""
        if cfg_path is None:
            cfg_path = self.config_cfg_path
        else:
            cfg_path = Path(cfg_path)
            
        try:
            with open(cfg_path, 'w', encoding='utf-8') as f:
                f.write("# Конфигурация шаговых двигателей MirrorScan\n")
                f.write("# Совместимость с C# версией\n\n")
                
                for stepper in steppers:
                    f.write(f"[{stepper.name}]\n")
                    f.write(f"spd = {stepper.spd};\n")
                    f.write(f"acc = {stepper.acc};\n") 
                    f.write(f"dec = {stepper.dec};\n")
                    f.write(f"max_spd = {stepper.max_spd};\n")
                    f.write(f"min_spd = {stepper.min_spd};\n")
                    f.write(f"cur = {stepper.cur};\n")
                    f.write(f"hold_cur = {stepper.hold_cur};\n")
                    f.write(f"microstep = {stepper.microstep};\n")
                    f.write(f"rotate_steps = {stepper.rotate_steps};\n")
                    f.write(f"pitch = {stepper.pitch};\n")
                    f.write(f"max_steps = {stepper.max_steps};\n")
                    f.write(f"direction = {stepper.direction};\n")
                    f.write("\n")
                    
            logger.info(f"Конфигурация двигателей сохранена в {cfg_path}")
            
        except Exception as e:
            logger.error(f"Ошибка сохранения конфигурации двигателей: {e}")
            raise
    
    def save_scan_config(self, scan_params: Dict[str, Any]):
        """Сохраняет параметры сканирования"""
        scan_config_path = Path(self._config.config_scan_path) if self._config else self.base_dir / "config_scan.cfg"
        
        try:
            with open(scan_config_path, 'w', encoding='utf-8') as f:
                f.write("# Параметры сканирования MirrorScan\n\n")
                for key, value in scan_params.items():
                    f.write(f"{key} = {value};\n")
                    
            logger.info(f"Параметры сканирования сохранены в {scan_config_path}")
            
        except Exception as e:
            logger.error(f"Ошибка сохранения параметров сканирования: {e}")
    
    def load_scan_config(self) -> Dict[str, Any]:
        """Загружает параметры сканирования"""
        scan_config_path = Path(self._config.config_scan_path) if self._config else self.base_dir / "config_scan.cfg"
        
        if not scan_config_path.exists():
            return {}
            
        try:
            params = {}
            with open(scan_config_path, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip().rstrip(';')
                        
                        # Попытка конвертации типов
                        try:
                            if '.' in value:
                                params[key] = float(value)
                            else:
                                params[key] = int(value)
                        except ValueError:
                            params[key] = value  # Строка
                            
            return params
            
        except Exception as e:
            logger.error(f"Ошибка загрузки параметров сканирования: {e}")
            return {}
    
    @property
    def config(self) -> AppConfig:
        """Возвращает текущую конфигурацию"""
        if self._config is None:
            self._config = self.load_config()
        return self._config
    
    def get_resource_path(self, relative_path: str) -> str:
        """Возвращает абсолютный путь к ресурсу (для PyInstaller)"""
        if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
            # PyInstaller onefile
            base_path = sys._MEIPASS
        else:
            # Обычный запуск
            base_path = self.app_dir
            
        return str(Path(base_path) / relative_path)