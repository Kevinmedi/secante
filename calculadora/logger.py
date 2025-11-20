#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sistema de logging para la calculadora de bisección
"""

import logging
import os
from datetime import datetime
from pathlib import Path

class CalculadoraLogger:
    """Sistema de logging para la calculadora de bisección"""
    
    def __init__(self, log_dir="logs", log_level=logging.DEBUG):
        """Inicializa el sistema de logging"""
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        
        # Configurar el logger principal
        self.logger = logging.getLogger('CalculadoraBiseccion')
        self.logger.setLevel(log_level)
        
        # Limpiar handlers previos
        self.logger.handlers.clear()
        
        # Formato detallado para los logs
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # Handler para archivo con rotación por día
        fecha_actual = datetime.now().strftime("%Y%m%d")
        log_file = self.log_dir / f"calculadora_{fecha_actual}.log"
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(log_level)
        file_handler.setFormatter(formatter)
        
        # Handler para consola (solo INFO y superior)
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter('%(levelname)s - %(message)s')
        console_handler.setFormatter(console_formatter)
        
        # Agregar handlers al logger
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
        # Log inicial
        self.logger.info("=== Sistema de logging iniciado ===")
        self.logger.info(f"Archivo de log: {log_file}")
    
    def debug(self, message, **kwargs):
        """Log de depuración"""
        self.logger.debug(message, **kwargs)
    
    def info(self, message, **kwargs):
        """Log de información"""
        self.logger.info(message, **kwargs)
    
    def warning(self, message, **kwargs):
        """Log de advertencia"""
        self.logger.warning(message, **kwargs)
    
    def error(self, message, exc_info=True, **kwargs):
        """Log de error con información de excepción"""
        self.logger.error(message, exc_info=exc_info, **kwargs)
    
    def critical(self, message, exc_info=True, **kwargs):
        """Log crítico con información de excepción"""
        self.logger.critical(message, exc_info=exc_info, **kwargs)
    
    def log_function_call(self, func_name, args=None, kwargs=None):
        """Log de llamada a función"""
        args_str = f", args={args}" if args else ""
        kwargs_str = f", kwargs={kwargs}" if kwargs else ""
        self.debug(f"Llamando a {func_name}({args_str}{kwargs_str})")
    
    def log_exception(self, func_name, exception):
        """Log de excepción en función específica"""
        self.error(f"Excepción en {func_name}: {str(exception)}")
    
    def log_latex_conversion(self, original, converted):
        """Log de conversión LaTeX"""
        self.debug(f"Conversión LaTeX: '{original}' -> '{converted}'")
    
    def log_expression_state(self, expression, cursor_pos):
        """Log del estado actual de la expresión"""
        self.debug(f"Estado expresión: '{expression}' (cursor: {cursor_pos})")
        if cursor_pos >= 0 and cursor_pos <= len(expression):
            visual = f"{expression[:cursor_pos]}|{expression[cursor_pos:]}"
            self.debug(f"Visualización: '{visual}'")
    
    def log_key_press(self, key, expression_before, expression_after, cursor_before, cursor_after):
        """Log de presión de tecla"""
        self.debug(f"Tecla '{key}': '{expression_before}'({cursor_before}) -> '{expression_after}'({cursor_after})")
    
    def log_bisection_step(self, iteration, a, b, c, fa, fb, fc, error_abs, error_rel):
        """Log de paso del método de bisección"""
        self.debug(f"Iteración {iteration}: a={a}, b={b}, c={c}, f(a)={fa}, f(b)={fb}, f(c)={fc}, err_abs={error_abs}, err_rel={error_rel}")
    
    def log_false_position_step(self, iteration, a, b, c, fa, fb, fc, error_abs, error_rel):
        """Log de paso del método de la regla falsa"""
        self.debug(
            f"Iteración {iteration} (regla falsa): a={a}, b={b}, c={c}, f(a)={fa}, f(b)={fb}, f(c)={fc}, err_abs={error_abs}, err_rel={error_rel}"
        )
    def log_secante_step(self, iteration, x_prev, x_curr, x_next, f_prev, f_curr, error_abs, error_rel):
        self.debug(
        f"[SECANTE] Iter {iteration}: "
        f"x(n-1)={x_prev}, x(n)={x_curr}, x(n+1)={x_next}, "
        f"f(x(n-1))={f_prev}, f(x(n))={f_curr}, "
        f"Ea={error_abs}, Er={error_rel}"
    )
    def log_validation_error(self, error_type, details):
        """Log de error de validación"""
        self.warning(f"Error de validación - {error_type}: {details}")
    
    def log_plot_data(self, x_range, y_range, num_points):
        """Log de datos de graficación"""
        self.debug(f"Gráfica: x_range={x_range}, y_range={y_range}, num_points={num_points}")
    
    def get_log_files(self):
        """Obtener lista de archivos de log"""
        log_files = list(self.log_dir.glob("calculadora_*.log"))
        return sorted(log_files, reverse=True)
    
    def get_latest_log_content(self, lines=50):
        """Obtener contenido del log más reciente"""
        log_files = self.get_log_files()
        if not log_files:
            return "No hay archivos de log disponibles"
        
        latest_log = log_files[0]
        try:
            with open(latest_log, 'r', encoding='utf-8') as f:
                content = f.readlines()
                return ''.join(content[-lines:]) if len(content) > lines else ''.join(content)
        except Exception as e:
            return f"Error leyendo log: {e}"

# Crear instancia global del logger
logger = CalculadoraLogger()