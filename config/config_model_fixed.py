# config/config_model.py - ИСПРАВЛЕННАЯ ВЕРСИЯ
from dataclasses import dataclass, field
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)

@dataclass
class StepperConfig:
    """Конфигурация шагового двигателя"""
    name: str = ""
    spd: int = 500  # Скорость
    acc: int = 1000  # Ускорение
    dec: int = 1000  # Замедление
    max_spd: int = 2000  # Максимальная скорость
    min_spd: int = 0  # Минимальная скорость
    cur: int = 100  # Ток удержания
    hold_cur: int = 50  # Ток покоя
    microstep: int = 4  # Микрошаг (степень 2: 4 = 1/16)
    rotate_steps: int = 200  # Шагов на оборот (1.8° мотор)
    pitch: float = 8.0  # Шаг винта (мм) или градусы для Theta
    max_steps: int = 8000  # Максимальное количество шагов
    direction: int = 1  # Направление (1 или -1)
    
    @property
    def microstep_factor(self) -> int:
        """Возвращает фактор микрошага"""
        return 2 ** self.microstep
    
    @property 
    def steps_per_mm(self) -> float:
        """Шагов на миллиметр (для линейных осей)"""
        if self.pitch <= 0:
            return 1.0
        return (self.rotate_steps * self.microstep_factor) / self.pitch
    
    @property
    def steps_per_degree(self) -> float:
        """Шагов на градус (для угловых осей)"""
        return (self.rotate_steps * self.microstep_factor) / 360.0

@dataclass
class AppConfig:
    """Основная конфигурация приложения - ИСПРАВЛЕННАЯ"""
    
    # Исправление: Добавляем отсутствующие атрибуты
    config_file_path: str = ""
    
    # COM порт контроллера
    controller_com_port: str = "COM1"
    controller_baud_rate: int = 115200
    controller_timeout: float = 2.0
    controller_frequencies: List[int] = field(default_factory=lambda: [115200, 57600, 38400, 19200, 9600])
    
    # Камера Optris
    camera_dll_paths: List[str] = field(default_factory=list)
    camera_xml_config: str = ""
    camera_emissivity: float = 0.95
    camera_ambient_temp: float = 23.0
    camera_high_precision: bool = False
    
    # Параметры сканирования по умолчанию
    default_radius_mm: float = 50.0
    default_radial_step_mm: float = 1.0
    default_arc_step_mm: float = 1.0
    default_angle_deg: float = 360.0
    default_delay_ms: int = 1000
    
    # Шаговые двигатели
    steppers: List[StepperConfig] = field(default_factory=list)
    
    # Пути к конфигурационным файлам - НОВОЕ
    config_scan_path: str = ""
    calibration_cam_path: str = ""
    calibration_controller_path: str = ""
    
    # Логирование
    log_level: str = "INFO"
    log_file_path: str = ""
    
    # Режим отладки - НОВОЕ
    debug_mode: bool = False
    debug_controller_only: bool = False
    debug_camera_only: bool = False
    
    def get_stepper_config(self, name: str) -> Optional[StepperConfig]:
        """Возвращает конфигурацию двигателя по имени"""
        for stepper in self.steppers:
            if stepper.name == name:
                return stepper
        return None
    
    def get_controller_frequency(self, index: int = 0) -> int:
        """Возвращает частоту контроллера по индексу"""
        if 0 <= index < len(self.controller_frequencies):
            return self.controller_frequencies[index]
        return self.controller_baud_rate
    
    def validate(self) -> bool:
        """Проверяет валидность конфигурации"""
        try:
            # Проверяем обязательные поля
            if not self.controller_com_port:
                logger.error("Не задан COM порт контроллера")
                return False
                
            if self.controller_baud_rate <= 0:
                logger.error("Неверная скорость COM порта")
                return False
                
            if not self.camera_dll_paths:
                logger.warning("Не заданы пути к DLL камеры")
                
            # Проверяем конфигурации двигателей
            required_steppers = ["X", "Theta"]
            for required in required_steppers:
                if not self.get_stepper_config(required):
                    logger.error(f"Отсутствует конфигурация двигателя {required}")
                    return False
                    
            return True
            
        except Exception as e:
            logger.error(f"Ошибка валидации конфигурации: {e}")
            return False