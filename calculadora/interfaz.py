import re
import html
import math
from typing import Any, Dict, List, Optional
from matplotlib.backends.backend_qt5 import NavigationToolbar2QT as NavigationToolbar


import sympy as sp

from PyQt5 import QtCore
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QTextEdit,
    QHeaderView,
    QStackedWidget,
)
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from logger import logger
from metodo_numerico import (
    bisection,
    generate_plot_data,
    is_finite_number,
    make_function,
    false_position,
    newton_raphson_symbolic,
    safe_eval,
    secante,
)


class MplCanvas(FigureCanvas):
    def __init__(self, parent=None, width=6, height=1.5, dpi=100):
        fig = Figure(figsize=(width, height), dpi=dpi)
        self.axes = fig.add_subplot(111)
        super().__init__(fig)
        fig.tight_layout()

class CustomToolbar(NavigationToolbar):
  
    toolitems = [
        item for item in NavigationToolbar.toolitems
        if item[0] in ("Home", "Back", "Forward", "Pan", "Zoom")
    ]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Método de Bisección")
        self.resize(1400, 800)
        self.current_expr = ""
        self.cursor_pos = 0
        self.f = None
        self.expr = None
        self.a = None
        self.b = None
        self.click_mode = False
        self.line_a = None
        self.line_b = None
        self.func_line = None      # la línea de la función en el canvas
        self.plot_xs = []          # todos los x que llevamos graficados
        self.plot_ys = []          # todos los y que llevamos graficados
        self.plot_start = -5.0     # inicio del intervalo actual
        self.plot_end = 5.0  
        self._build_ui()
        self._apply_dark_theme()
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setFocus()
        self.latex_canvas.mpl_connect("button_press_event", self._on_click_latex)
        self.canvas.axes.format_coord = lambda x, y: ""



    def _on_xlim_changed(self, ax):
        """
        Cuando el usuario hace pan/zoom y cambian los límites en X,
        se vuelve a generar la curva PARA EL RANGO VISIBLE y
        se restauran los ejes tipo Desmos para que no desaparezcan.
        """
        if self.f is None:
            return

        x_min_view, x_max_view = ax.get_xlim()
        if x_min_view >= x_max_view:
            return

        # --- Recalcular la curva para el nuevo rango visible ---
        try:
            xs, ys = generate_plot_data(
                self.f,
                start=x_min_view,
                end=x_max_view,
                samples=3500,
            )
        except:
            return

        self.plot_start = x_min_view
        self.plot_end = x_max_view
        self.plot_xs = list(xs)
        self.plot_ys = list(ys)

        # Actualizar curva
        if self.func_line is None:
            (self.func_line,) = ax.plot(self.plot_xs, self.plot_ys,
                                        color="#2563eb", linewidth=2.0, zorder=2)
        else:
            self.func_line.set_data(self.plot_xs, self.plot_ys)

        # --- Restaurar estilo tipo Desmos ---
        # Borrar ejes viejos
        for spine in ax.spines.values():
            spine.set_visible(False)

        # Fondo blanco
        ax.set_facecolor("white")

        # Grid gris claro
        ax.grid(True, which="both", color="#d4d4d4", linewidth=0.8)

        # Ejes en 0
        ax.axhline(0, color="black", linewidth=1.4, zorder=0)
        ax.axvline(0, color="black", linewidth=1.4, zorder=0)

        # Ticks visibles siempre
        ax.tick_params(color="#6b7280", labelcolor="black", labelsize=9)

        # No aspect equal, para no aplastar la curva
        ax.set_aspect("auto")

        self.canvas.draw_idle()


    def _build_ui(self):
        central = QWidget()
        main_layout = QHBoxLayout(central)

        left = QGroupBox("Controles")
        left_layout = QVBoxLayout()

        self.latex_canvas = MplCanvas(width=6, height=1.5)
        left_layout.addWidget(self.latex_canvas)



        grid = QGridLayout()

        self.label_a = QLabel("a:")
        grid.addWidget(self.label_a, 0, 0)
        self.a_input = QDoubleSpinBox()
        self.a_input.setRange(-1e6, 1e6)
        self.a_input.setValue(0)
        grid.addWidget(self.a_input, 0, 1)

        self.label_b = QLabel("b:")
        grid.addWidget(self.label_b, 0, 2)
        self.b_input = QDoubleSpinBox()
        self.b_input.setRange(-1e6, 1e6)
        self.b_input.setValue(1)
        grid.addWidget(self.b_input, 0, 3)

        grid.addWidget(QLabel("Tolerancia:"), 1, 0)
        self.tol_input = QDoubleSpinBox()
        self.tol_input.setDecimals(12)
        self.tol_input.setRange(1e-12, 1.0)
        self.tol_input.setValue(1e-6)
        grid.addWidget(self.tol_input, 1, 1)

        grid.addWidget(QLabel("Máx iter:"), 1, 2)
        self.maxit_input = QSpinBox()
        self.maxit_input.setRange(1, 100000)
        self.maxit_input.setValue(100)
        grid.addWidget(self.maxit_input, 1, 3)

        grid.addWidget(QLabel("Método:"), 2, 0)
        self.method_combo = QComboBox()
        self.method_combo.addItems(["Bisección", "Regla Falsa", "Newton-Raphson","Secante"])
        self.method_combo.currentTextChanged.connect(self._on_method_changed)
        grid.addWidget(self.method_combo, 2, 1, 1, 3)

       
        left_layout.addLayout(grid)

        # Teclado matemático
        self.keyboard = self.create_math_keyboard()
        left_layout.addLayout(self.keyboard)

        btn_plot = QPushButton("Graficar")
        btn_plot.clicked.connect(self.on_plot)
        left_layout.addWidget(btn_plot)

        self.btn_clicks = QPushButton("Seleccionar intervalo por clicks")
        self.btn_clicks.clicked.connect(self._enable_clicks)
        left_layout.addWidget(self.btn_clicks)

        btn_solve = QPushButton("Aplicar Método")
        btn_solve.clicked.connect(self.on_solve)
        left_layout.addWidget(btn_solve)

        btn_clear = QPushButton("Limpiar")
        btn_clear.clicked.connect(self.clear_expression)
        left_layout.addWidget(btn_clear)

        left.setLayout(left_layout)

        right_v = QVBoxLayout()
        self.canvas = MplCanvas(self, width=6, height=4, dpi=100)
        self.canvas.mpl_connect("button_press_event", self._on_click_plot)

        # --- datos de la función para extender tipo Desmos ---
        self.func_line = None
        self.plot_xs = []
        self.plot_ys = []
        self.plot_start = -5.0
        self.plot_end = 5.0

        # cuando cambie el límite en X (por pan/zoom), revisamos si hay que extender
        self.canvas.axes.callbacks.connect("xlim_changed", self._on_xlim_changed)



        self.toolbar = CustomToolbar(self.canvas, self)
        self.toolbar.setIconSize(QtCore.QSize(18, 18))  # opcional, íconos un poco más grandes

        right_v.addWidget(self.toolbar)
        right_v.addWidget(self.canvas)
        self._set_pan_mode(True)


        self.table = QTableWidget(0, 9)
        self.table.setHorizontalHeaderLabels([
            "Iter",
            "a",
            "b",
            "c",
            "f(a)",
            "f(b)",
            "f(c)",
            "Err abs",
            "Err rel",
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

        self.procedure_box = QTextEdit()
        self.procedure_box.setReadOnly(True)
        self.procedure_box.setMinimumHeight(200)

        self.table_container = QWidget()
        table_container_layout = QVBoxLayout()
        table_container_layout.setContentsMargins(0, 0, 0, 0)
        table_container_layout.addWidget(self.table)
        self.table_container.setLayout(table_container_layout)

        self.procedure_container = QWidget()
        procedure_container_layout = QVBoxLayout()
        procedure_container_layout.setContentsMargins(0, 0, 0, 0)
        procedure_container_layout.addWidget(self.procedure_box)
        self.procedure_container.setLayout(procedure_container_layout)

        self.results_stack = QStackedWidget()
        self.results_stack.addWidget(self.table_container)
        self.results_stack.addWidget(self.procedure_container)

        right_v.addWidget(self.results_stack)


        main_layout.addWidget(left, 1)
        main_layout.addLayout(right_v, 3)
        self.setCentralWidget(central)
        self.update_latex_preview()
        self._on_method_changed(self.method_combo.currentText())
    
    def _set_pan_mode(self, enabled: bool):
        """
        Activa o desactiva el modo 'Pan' de la toolbar sin que el usuario
        tenga que presionar el botón.
        """
        if not hasattr(self, "toolbar") or self.toolbar is None:
            return

        # En NavigationToolbar2QT:
        #   self._active puede ser 'PAN', 'ZOOM' o None
        active = getattr(self.toolbar, "_active", None)

        if enabled:
            if active != "PAN":
                self.toolbar.pan()   # toggle -> entra en modo PAN
        else:
            if active == "PAN":
                self.toolbar.pan()   # toggle -> sale de modo PAN


    def _apply_dark_theme(self):
        style = """
        QWidget { background-color: #2b2b2b; color: #e6e6e6; }

        QDoubleSpinBox, QSpinBox, QTableWidget {
            background-color: #3c3f41; 
            color: white;
            border-radius: 4px; 
            padding: 3px;
        }

        QPushButton {
            background-color: #3a6ea5; 
            color: white;
            padding: 6px; 
            border-radius: 6px;
        }

        QPushButton:hover { background-color: #2d5b8a; }

        QGroupBox {
            font-weight: bold; 
            border: 1px solid gray;
            border-radius: 8px; 
            margin-top: 6px;
        }

        QHeaderView::section {
            color: #101010;
        }

        /* ====== FIX TOOLBAR REAL ====== */
        QToolBar {
            background-color: #1e293b;     /* gris-azulado tipo desmos */
            border: 0px;
            padding: 4px;
        }

        QToolButton {
            background-color: transparent;
            color: #e5e7eb;
            border-radius: 6px;
            padding: 6px;
        }

        QToolButton:hover {
            background-color: #334155;     /* hover bonito */
        }

        QToolButton:pressed {
            background-color: #475569;
        }
        """

        self.setStyleSheet(style)


       

    def _format_number(self, value, precision: int = 6) -> str:
        if value is None:
            return "—"

        if isinstance(value, (int, float)):
            try:
                if math.isnan(value):
                    return "NaN"
                if math.isinf(value):
                    return "∞" if value > 0 else "-∞"
            except ValueError:
                pass

            abs_val = abs(value)
            if abs_val >= 1e6 or (abs_val != 0 and abs_val < 10 ** -precision):
                return f"{value:.{precision}e}"
            formatted = f"{value:.{precision}f}"
            return formatted.rstrip("0").rstrip(".") or "0"

        return html.escape(str(value))

    def _build_substitution_preview(self, expr_text: str, x_value: float) -> str:
        if not expr_text:
            return ""
        value = self._format_number(x_value)
        pattern = re.compile(r"(?<![A-Za-z0-9_])x(?![A-Za-z0-9_])")
        pattern_upper = re.compile(r"(?<![A-Za-z0-9_])X(?![A-Za-z0-9_])")
        replaced = pattern.sub(value, expr_text)
        return pattern_upper.sub(value, replaced)

    def _replace_x_with_token(self, expr_text: Optional[str], token: str) -> str:
        if not expr_text:
            return ""
        pattern = re.compile(r"(?<![A-Za-z0-9_])x(?![A-Za-z0-9_])")
        pattern_upper = re.compile(r"(?<![A-Za-z0-9_])X(?![A-Za-z0-9_])")
        replaced = pattern.sub(token, expr_text)
        return pattern_upper.sub(token, replaced)

    def _build_symbolic_newton_formula(
        self,
        expr_text: Optional[str],
        derivative_text: Optional[str],
        token: str = "xₙ",
    ) -> str:
        expr_part = self._replace_x_with_token(expr_text, token).strip() or "f(xₙ)"
        deriv_part = self._replace_x_with_token(derivative_text, token).strip() or "f'(xₙ)"
        return f"{token} - ({expr_part}) / ({deriv_part})"

    def _substitute_token_with_value(self, text: str, value: float, token: str = "xₙ") -> str:
        if not text:
            return ""
        replacement = self._format_number(value)
        substituted = text.replace(token, replacement)
        substituted = substituted.replace("x_n", replacement)
        return substituted

    def _build_procedure_html(
        self,
        method_name: str,
        table,
        root: float,
        froot: float,
        iterations: int,
        tol: float,
        max_iter: int,
        a_val: float,
        b_val: float,
        procedure_steps: Optional[List[Dict[str, Any]]] = None,
    ) -> str:
        expr_display = ""
        if self.expr is not None:
            try:
                expr_display = sp.simplify(self.expr)
            except Exception:
                expr_display = self.expr
        expr_text = self.current_expr.strip() if self.current_expr else ""
        if not expr_text:
            expr_text = str(expr_display or "f(x)")
        expr_text_for_steps = str(expr_display or expr_text)

        summary_items = [
            ("Método", method_name),
            ("Función", expr_text),
            ("Tolerancia", self._format_number(tol)),
            ("Iteraciones usadas", str(iterations)),
            ("Iteraciones máximas", str(max_iter)),
            ("Raíz aproximada", self._format_number(root)),
            ("f(raíz)", self._format_number(froot)),
        ]

        if method_name == "Newton-Raphson":
            summary_items.insert(2, ("x₀", self._format_number(a_val)))
            try:
                derivative = sp.diff(self.expr, sp.symbols("x")) if self.expr is not None else None
                derivative_text = str(sp.simplify(derivative)) if derivative is not None else "N/A"
            except Exception:
                derivative_text = "N/A"
        else:
            summary_items.insert(2, ("Intervalo inicial", f"[{self._format_number(a_val)}, {self._format_number(b_val)}]"))
            derivative_text = None

        style = """
        <style>
            body { font-family: 'Segoe UI', sans-serif; background-color: #111215; color: #f1f1f1; margin: 0; }
            .wrapper { padding: 12px; }
            .card { background: linear-gradient(145deg, #1f1f24, #18181c); border-radius: 16px; padding: 20px; box-shadow: 0 18px 40px rgba(0,0,0,0.45); margin-bottom: 18px; border: 1px solid #2c2c35; }
            .card h2 { margin: 0 0 14px 0; font-size: 20px; letter-spacing: 0.6px; color: #e8ecff; }
            .meta { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 10px 22px; font-size: 14px; }
            .meta span { display: block; font-size: 11px; text-transform: uppercase; letter-spacing: 1px; color: #9da0b3; }
            .timeline { display: flex; flex-direction: column; gap: 16px; }
            .step { background: linear-gradient(135deg, #242428, #1b1b1f); border-radius: 18px; padding: 22px 24px; border: 1px solid #34343c; box-shadow: 0 20px 38px rgba(0,0,0,0.5); }
            .step-header { display: flex; justify-content: space-between; align-items: center; font-weight: 600; font-size: 16px; letter-spacing: 0.5px; }
            .badge { background: #3a6ea5; padding: 4px 12px; border-radius: 999px; font-size: 12px; text-transform: uppercase; letter-spacing: 0.8px; color: #fff; }
            .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 18px; margin-top: 18px; }
            .grid-item { background: #0f0f11; border-radius: 14px; padding: 14px 18px; border: 1px solid #2a2a2e; }
            .grid-item span { display: block; font-size: 11px; text-transform: uppercase; color: #8d8f99; letter-spacing: 0.5px; }
            .grid-item strong { font-size: 24px; color: #fefefe; letter-spacing: 0.5px; }
            .details { margin: 16px 0 0 24px; padding-left: 18px; list-style: disc; color: #f7f7f7; font-size: 13px; }
            .details li { margin-bottom: 6px; }
            .formula { font-family: 'Fira Code', 'Consolas', monospace; font-size: 13px; color: #9ad9ff; }
            .note { margin-top: 10px; font-size: 12px; color: #c7c7c7; }
            .iter-table-wrapper {
                overflow-x: auto;
                background: linear-gradient(145deg, rgba(63,76,107,0.4), rgba(32,38,57,0.7));
                border-radius: 18px;
                padding: 18px;
                box-shadow: 0 12px 36px rgba(0, 0, 0, 0.45);
                border: 1px solid rgba(255,255,255,0.05);
            }
            table.iter-table {
                width: 100%;
                border-collapse: separate;
                border-spacing: 0;
                font-size: 13px;
                color: #f0f4ff;
            }
            table.iter-table thead th {
                background: linear-gradient(120deg, #4e7ac7, #365a99);
                text-transform: uppercase;
                letter-spacing: 0.6px;
                padding: 12px 14px;
                border: none;
                position: sticky;
                top: 0;
                z-index: 1;
            }
            table.iter-table td {
                background-color: rgba(12, 14, 20, 0.65);
                padding: 12px 14px;
                text-align: center;
                border-bottom: 1px solid rgba(255,255,255,0.05);
            }
            table.iter-table tbody tr:first-child td { border-top-left-radius: 12px; }
            table.iter-table tbody tr:first-child td:last-child { border-top-right-radius: 12px; }
            table.iter-table tbody tr:last-child td:first-child { border-bottom-left-radius: 12px; }
            table.iter-table tbody tr:last-child td:last-child { border-bottom-right-radius: 12px; }
            table.iter-table tbody tr:nth-child(even) td { background-color: rgba(22, 25, 36, 0.8); }
            table.iter-table tbody tr:hover td {
                background-color: rgba(80, 130, 255, 0.15);
                box-shadow: inset 0 0 8px rgba(80, 130, 255, 0.35);
            }
        </style>
        """

        html_parts: List[str] = ["<html>", "<head>", style, "</head>", "<body>", "<div class='wrapper'>"]
        html_parts.append("<div class='card'>")
        html_parts.append("<h2>Resumen del Procedimiento</h2>")
        html_parts.append("<div class='meta'>")
        for label, value in summary_items:
            value_html = html.escape(str(value))
            html_parts.append(f"<div><span>{html.escape(label)}</span><strong>{value_html}</strong></div>")
        if derivative_text is not None:
            html_parts.append(
                f"<div style='grid-column: 1 / -1;'><span>f'(x)</span><strong>{html.escape(str(derivative_text))}</strong></div>"
            )
        html_parts.append("</div></div>")

        if method_name == "Newton-Raphson":
            html_parts.append("<div class='card'><h2>Tabla de iteraciones</h2>")
            html_parts.append("<div class='iter-table-wrapper'>")
            html_parts.append("<table class='iter-table'>")
            html_parts.append(
                "<thead><tr><th>Iter</th><th>xₙ</th><th>f(xₙ)</th><th>f'(xₙ)</th><th>xₙ₊₁</th><th>Error</th></tr></thead><tbody>"
            )
            for iteration_idx, row in enumerate(table, start=1):
                x_n, fx, fpx, x_next, error_val = row
                html_parts.append(
                    "<tr>"
                    f"<td>{iteration_idx}</td>"
                    f"<td>{self._format_number(x_n)}</td>"
                    f"<td>{self._format_number(fx)}</td>"
                    f"<td>{self._format_number(fpx)}</td>"
                    f"<td>{self._format_number(x_next)}</td>"
                    f"<td>{self._format_number(error_val)}</td>"
                    "</tr>"
                )
            html_parts.append("</tbody></table></div></div>")

        html_parts.append("<div class='card'><h2>Iteraciones</h2><div class='timeline'>")

        if method_name == "Newton-Raphson":
            steps_data: List[Dict[str, float]] = []
            if procedure_steps:
                steps_data = procedure_steps
            else:
                for idx, row in enumerate(table, start=1):
                    x_n, fx, fpx, x_next, error = row
                    formula_str = (
                        f"x_{idx + 1} = {self._format_number(x_n)} - ("
                        f"{self._format_number(fx)}) / ({self._format_number(fpx)}) = {self._format_number(x_next)}"
                    )
                    error_str = (
                        f"Error = |x_{idx + 1} - x_{idx}| = |{self._format_number(x_next)} - "
                        f"{self._format_number(x_n)}| = {self._format_number(error)}"
                    )
                    derivative_for_steps = derivative_text or "f'(x)"
                    base_formula_str = self._build_symbolic_newton_formula(expr_text, derivative_for_steps)
                    steps_data.append({
                        "iteration": idx,
                        "x_n": x_n,
                        "fx": fx,
                        "fpx": fpx,
                        "x_next": x_next,
                        "error": error,
                        "expr": expr_text_for_steps,
                        "expr_text": expr_text,
                        "derivative": derivative_text,
                        "derivative_text": derivative_for_steps,
                        "expr_sub": self._build_substitution_preview(expr_text, x_n),
                        "derivative_sub": self._build_substitution_preview(derivative_for_steps, x_n),
                        "formula": formula_str,
                        "error_formula": error_str,
                        "base_formula": base_formula_str,
                    })

            for step in steps_data:
                x_n = step["x_n"]
                fx = step["fx"]
                fpx = step["fpx"]
                x_next = step["x_next"]
                error = step["error"]
                html_parts.append("<div class='step'>")
                html_parts.append(
                    f"<div class='step-header'><div>Iteración {int(step['iteration'])}</div><div class='badge'>Newton</div></div>"
                )
                html_parts.append("<div class='grid'>")
                expr_value_for_detail = (
                    step.get("expr_text")
                    or step.get("expr")
                    or expr_text_for_steps
                )
                deriv_value_for_detail = (
                    step.get("derivative_text")
                    or step.get("derivative")
                    or derivative_text
                    or "f'(x)"
                )
                base_formula_text = step.get("base_formula") or self._build_symbolic_newton_formula(
                    expr_value_for_detail,
                    deriv_value_for_detail,
                )
                formatted_x_n = self._format_number(x_n)
                formatted_x_next = self._format_number(x_next)
                substituted_formula_text = self._substitute_token_with_value(base_formula_text, x_n)
                grid_entries = [
                    ("Fórmula xₙ", base_formula_text),
                    ("xₙ", formatted_x_n),
                ]
                for label, value in grid_entries:
                    html_parts.append(
                        f"<div class='grid-item'><span>{html.escape(label)}</span><strong>{html.escape(str(value))}</strong></div>"
                    )
                html_parts.append("</div>")
                expr_text_raw = str(expr_value_for_detail)
                deriv_text_raw = str(deriv_value_for_detail)
                expr_text_display = html.escape(expr_text_raw)
                deriv_text_display = html.escape(deriv_text_raw)
                expr_sub_value = step.get("expr_sub")
                deriv_sub_value = step.get("derivative_sub")
                expr_sub_display = (
                    expr_sub_value
                    if expr_sub_value not in (None, "")
                    else self._build_substitution_preview(expr_text_raw, x_n)
                )
                deriv_sub_display = (
                    deriv_sub_value
                    if deriv_sub_value not in (None, "")
                    else self._build_substitution_preview(deriv_text_raw, x_n)
                )
                iter_idx = int(step["iteration"]) if step.get("iteration") else 0
                iter_next = iter_idx + 1 if iter_idx else iter_idx
                fx_value = self._format_number(fx)
                fpx_value = self._format_number(fpx)
                formula_text = (
                    f"x_{iter_next} = {formatted_x_n} - ({fx_value}) / ({fpx_value}) = {formatted_x_next}"
                    if iter_next
                    else f"xₙ₊₁ = {formatted_x_n} - ({fx_value}) / ({fpx_value}) = {formatted_x_next}"
                )
                error_text = (
                    f"Error = |x_{iter_next} - x_{iter_idx}| = |{formatted_x_next} - {formatted_x_n}| = {self._format_number(error)}"
                    if iter_idx and iter_next
                    else f"Error = |xₙ₊₁ - xₙ| = |{formatted_x_next} - {formatted_x_n}| = {self._format_number(error)}"
                )
                tol_text = (
                    f"Comparación: {self._format_number(error)} {'<' if error < tol else '≥'} tolerancia {self._format_number(tol)}"
                )
                details = [
                    f"Fórmula base: {html.escape(base_formula_text)}",
                    f"Definición: f(x) = {expr_text_display}",
                    f"Derivada: f'(x) = {deriv_text_display}",
                    f"Evaluación: f(xₙ) = {html.escape(str(expr_sub_display))} = {html.escape(fx_value)}",
                    f"Pendiente: f'(xₙ) = {html.escape(str(deriv_sub_display))} = {html.escape(fpx_value)}",
                    f"Fórmula con valores: {html.escape(substituted_formula_text)}",
                    html.escape(formula_text),
                    html.escape(error_text),
                    html.escape(tol_text),
                ]
                html_parts.append("<ul class='details'>")
                for detail in details:
                    html_parts.append(f"<li class='formula'>{detail}</li>")
                html_parts.append("</ul>")
                html_parts.append("</div>")
        else:
            for row in table:
                (
                    iter_idx,
                    a,
                    b,
                    c,
                    fa,
                    fb,
                    fc,
                    err_abs,
                    err_rel,
                ) = row
                sign_change = fa * fc < 0

                if method_name == "Secante":
                    direction = "Se actualiza el par (a, b) ← (b, c) en cada iteración."
                else:
                    direction = (
                        "Se actualiza 'b' → c (se conserva 'a')."
                        if sign_change
                        else "Se actualiza 'a' → c (se conserva 'b')."
                    )

                html_parts.append("<div class='step'>")
                badge_text = (
                    "Bisección" if method_name == "Bisección"
                    else ("Regla Falsa" if method_name == "Regla Falsa" else "Secante")
                )
                html_parts.append(
                    f"<div class='step-header'><div>Iteración {int(iter_idx)}</div>"
                    f"<div class='badge'>{badge_text}</div></div>"
                )
                html_parts.append("<div class='grid'>")
                grid_entries = [
                    ("a", self._format_number(a)),
                    ("b", self._format_number(b)),
                    ("c", self._format_number(c)),
                    ("f(a)", self._format_number(fa)),
                    ("f(b)", self._format_number(fb)),
                    ("f(c)", self._format_number(fc)),
                    ("Err. abs", self._format_number(err_abs)),
                    ("Err. rel", self._format_number(err_rel)),
                ]
                for label, value in grid_entries:
                    html_parts.append(
                        f"<div class='grid-item'><span>{label}</span><strong>{value}</strong></div>"
                    )
                html_parts.append("</div>")
                if method_name == "Secante":
                    sign_text = "Método de la secante: no se requiere cambio de signo; se usan las dos últimas aproximaciones."
                else:
                    sign_text = (
                        "Cambio de signo detectado → nuevo intervalo [a, c]"
                        if sign_change
                        else "Sin cambio de signo → nuevo intervalo [c, b]"
                    )

                product = fa * fc

                if method_name == "Bisección":
                    c_formula = f"c = (a + b)/2 = ({self._format_number(a)} + {self._format_number(b)}) / 2 = {self._format_number(c)}"
                    err_detail = (
                        f"Error absoluto = |b - a| / 2 = |{self._format_number(b)} - {self._format_number(a)}| / 2 = {self._format_number(err_abs)}"
                    )
                else:
                    # Esta fórmula sirve tanto para Regla Falsa como para Secante
                    c_formula = (
                        "c = b - f(b) * (b - a) / (f(b) - f(a)) = "
                        f"{self._format_number(b)} - {self._format_number(fb)} * ({self._format_number(b)} - {self._format_number(a)}) / "
                        f"({self._format_number(fb)} - {self._format_number(fa)}) = {self._format_number(c)}"
                    )
                    err_detail = (
                        f"Error absoluto = medida interna |c - c_prev| ≈ {self._format_number(err_abs)}"
                    )

                rel_detail = (
                    f"Error relativo = {self._format_number(err_rel)}"
                )
                product_symbol = "< 0" if product < 0 else ("> 0" if product > 0 else "= 0")
                details = [
                    c_formula,
                    f"f(a) = {self._format_number(fa)}",
                    f"f(b) = {self._format_number(fb)}",
                    f"f(c) = {self._format_number(fc)}",
                    f"Producto f(a)·f(c) = {self._format_number(product)} {product_symbol}",
                    err_detail,
                    rel_detail,
                ]
                html_parts.append(f"<div class='note'>{sign_text} {direction}</div>")
                html_parts.append("<ul class='details'>")
                for detail in details:
                    html_parts.append(f"<li class='formula'>{html.escape(detail)}</li>")
                html_parts.append("</ul>")
                html_parts.append("</div>")

        html_parts.append("</div></div>")
        html_parts.append("</div></body></html>")

        return "".join(html_parts)

    def _on_method_changed(self, text: str):
        is_newton = (text == "Newton-Raphson")

        if is_newton:
            self.results_stack.setCurrentWidget(self.procedure_container)
        else:
            self.results_stack.setCurrentWidget(self.table_container)
            self.procedure_box.clear()

        if is_newton:
            # Newton: solo punto inicial x0
            self.label_a.setText("x₀:")
            self.label_b.setVisible(False)
            self.b_input.setVisible(False)
            self.btn_clicks.setVisible(False)

            self.table.setColumnCount(5)
            self.table.setHorizontalHeaderLabels([
                "xₙ",
                "f(xₙ)",
                "f'(xₙ)",
                "xₙ₊₁",
                "Error"
            ])
        elif text == "Secante":
            # Vista: tabla (secante usa tabla, no el HTML de procedimiento)
            self.results_stack.setCurrentWidget(self.table_container)
            self.procedure_box.clear()

            # Secante: dos puntos iniciales x0 y x1
            self.label_a.setText("x₀:")
            self.label_b.setText("x₁:")
            self.label_b.setVisible(True)
            self.b_input.setVisible(True)

            # Tampoco usamos selección por clicks (no se requiere cambio de signo)
            self.btn_clicks.setVisible(False)

            # Tabla específica del método de la secante
            # (asumiendo que 'table' viene como:
            #  [iter, x_{n-1}, x_n, x_{n+1}, f(x_{n-1}), f(x_n), Ea, Er])
            self.table.setColumnCount(7)
            self.table.setHorizontalHeaderLabels([
                
                "xₙ₋₁",
                "xₙ",
                "xₙ₊₁",
                "f(xₙ₋₁)",
                "f(xₙ)",
                "Err abs (Ea)",
                "Err rel (Er)",
            ])


        else:
            # Métodos de intervalo: a y b visibles
            self.label_a.setText("a:")
            self.label_b.setVisible(True)
            self.b_input.setVisible(True)
            self.btn_clicks.setVisible(True)

            self.table.setColumnCount(9)
            self.table.setHorizontalHeaderLabels([
                "Iter",
                "a",
                "b",
                "c",
                "f(a)",
                "f(b)",
                "f(c)",
                "Err abs",
                "Err rel",
            ])


    def create_math_keyboard(self):
        layout = QGridLayout()
        keys = [
            ["7", "8", "9", "÷", "√", "^"],
            ["4", "5", "6", "*", "π", "e"],
            ["1", "2", "3", "-", "(", ")"],
            ["0", ".", "+", "tan", "sin", "cos"],
            ["log", "ln", "exp","cot", "frac", "x", "←"],
            ["→"],
        ]
        for r, row in enumerate(keys):
            for c, key in enumerate(row):
                btn = QPushButton(key)
                btn.clicked.connect(lambda _, k=key: self.insert_key(k))
                layout.addWidget(btn, r, c)
        return layout

    def insert_key(self, key):
        pos = self.cursor_pos
        func_with_paren = {"sin", "cos", "tan","cot", "log", "ln", "exp", "√"}

        if key == "←":
            self.cursor_pos = max(0, self.cursor_pos - 1)
        elif key == "→":
            self.cursor_pos = min(len(self.current_expr), self.cursor_pos + 1)
        elif key in func_with_paren:
            if key == "√":
                self.current_expr = self.current_expr[:pos] + "sqrt()" + self.current_expr[pos:]
                self.cursor_pos += 5
            else:
                self.current_expr = self.current_expr[:pos] + f"{key}()" + self.current_expr[pos:]
                self.cursor_pos += len(key) + 1
        elif key == "frac":
            self.current_expr = self.current_expr[:pos] + "\\frac{}{}" + self.current_expr[pos:]
            self.cursor_pos += 6
        elif key == "^":
            self.current_expr = self.current_expr[:pos] + "^{}" + self.current_expr[pos:]
            self.cursor_pos += 2
        elif key == "π":
            self.current_expr = self.current_expr[:pos] + "π" + self.current_expr[pos:]
            self.cursor_pos += 1
        else:
            self.current_expr = self.current_expr[:pos] + key + self.current_expr[pos:]
            self.cursor_pos += 1

        self.update_latex_preview()

    def _is_valid_latex(self, latex_expr):
        try:
            stack = []
            for char in latex_expr:
                if char == "{":
                    stack.append(char)
                elif char == "}":
                    if not stack:
                        return False
                    stack.pop()

            if stack:
                return False

            problematic_patterns = [
                r"\^{[^}]*$",
                r"\\sqrt\{[^}]*$",
                r"\frac{[^}]*$",
                r"\frac{[^}]*}{[^}]*$",
            ]

            for pattern in problematic_patterns:
                if re.search(pattern, latex_expr):
                    return False

            return True

        except Exception:
            return False

    def _find_matching_brace(self, text: str, open_index: int):
        if open_index < 0 or open_index >= len(text) or text[open_index] != "{":
            return None

        depth = 0
        for idx in range(open_index, len(text)):
            if text[idx] == "{":
                depth += 1
            elif text[idx] == "}":
                depth -= 1
                if depth == 0:
                    return idx
        return None

    def _snap_cursor_position(self, position: int) -> int:
        expr = self.current_expr
        if not expr:
            return 0

        raw_pos = position
        pos = max(0, min(len(expr), position))

        # Evitar quedar justo entre '}{'
        if 0 < raw_pos < len(expr) and expr[raw_pos - 1 : raw_pos + 1] == "}{":
            pos = raw_pos + 1
            pos = min(pos, len(expr))
        elif 0 < pos < len(expr) and expr[pos - 1 : pos + 1] == "}{":
            pos += 1
            pos = min(pos, len(expr))

        # Detectar comando LaTeX inmediatamente antes de la posición
        cmd_start = expr.rfind("\\", 0, pos)
        if cmd_start != -1:
            cmd_end = cmd_start + 1
            while cmd_end < len(expr) and expr[cmd_end].isalpha():
                cmd_end += 1
            cmd_name = expr[cmd_start:cmd_end]

            # No partir el nombre del comando
            if cmd_start < pos < cmd_end:
                pos = cmd_end

            if cmd_name == r"\frac":
                num_start = cmd_end
                if num_start < len(expr) and expr[num_start] == "{":
                    if raw_pos <= num_start:
                        pos = num_start + 1

                    num_end = self._find_matching_brace(expr, num_start)
                    if num_end is not None:
                        den_start = num_end + 1
                        if den_start < len(expr) and expr[den_start] == "{":
                            if raw_pos == den_start:
                                pos = den_start + 1
                            elif raw_pos < den_start and pos < den_start:
                                pos = min(pos, den_start)

        # Ajuste final por si seguimos entre '}{'
        if 0 < pos < len(expr) and expr[pos - 1 : pos + 1] == "}{":
            pos += 1
            pos = min(pos, len(expr))

        return pos
    def _sqrt_to_latex(self, s: str) -> str:
    
        out = []
        i = 0
        n = len(s)
        while i < n:
            if s.startswith("sqrt(", i) or s.startswith(r"\sqrt(", i):
                pref_len = 5 if s.startswith("sqrt(", i) else 6  # 'sqrt(' vs '\sqrt('
                out.append(r"\sqrt{")
                i += pref_len

                # buscar el ')' de cierre respetando anidados
                depth = 1
                start = i
                j = i
                while j < n and depth > 0:
                    if s[j] == "(":
                        depth += 1
                    elif s[j] == ")":
                        depth -= 1
                    j += 1

                contenido = s[start:j-1] if depth == 0 else s[start:]
                out.append(contenido)
                out.append("}")
                i = j
            else:
                out.append(s[i])
                i += 1
        return "".join(out)

    def latex_safe(self, text):
        logger.log_function_call("latex_safe", args=[text])

        try:
            if not text:
                return ""

            marker = "<<CURSOR>>"
            has_cursor = "|" in text
            working_text = text.replace("|", marker, 1) if has_cursor else text

            plain_text = working_text.replace(marker, "")
            if not plain_text:
                return "|" if has_cursor else ""

            processed = working_text.replace("π", r"\pi")
            processed = processed.replace("√", r"\sqrt")
            processed = processed.replace("*", r"\times")
            processed = processed.replace("÷", r"\div")
            processed = re.sub(r"(?<!\\)\bsqrt(?=\s*\()", r"\\sqrt", processed) # si viene 'sqrt(' sin barra, poné '\sqrt('
            processed = self._sqrt_to_latex(processed) # cambiá '\sqrt(expr)' por '\sqrt{expr}' con paréntesis anidados
            
            # Evita tokens como \pix insertando un espacio fino cuando \pi va seguido de variables
            processed = re.sub(r"(\\pi)(?=[A-Za-z0-9_])", r"\1\,", processed)

            processed = re.sub(
                r"(?<!\\)\b(sin|cos|tan|cot|log|ln|exp)\b",
                lambda match: f"\\{match.group(1)}",
                processed,
            )

            processed = re.sub(r"\{(\s*)\}", r"{\,}", processed)

            processed = processed.replace(" ", r"\,")

            processed = re.sub(r"\^{([^}]*)$", r"^{\1}", processed)
            processed = re.sub(r"\^{$", r"^{}", processed)
            processed = re.sub(r"\\sqrt\{([^}]*)$", r"\\sqrt{\1}", processed)
            processed = re.sub(r"\\sqrt{$", r"\\sqrt{}", processed)

            if has_cursor:
                processed = processed.replace(marker, "|")
                logger.debug(f"latex_safe: Cursor presente, resultado: {processed}")
            else:
                logger.debug(f"latex_safe: Resultado sin cursor: {processed}")

            return processed

        except Exception as exc:
            logger.log_exception("latex_safe", exc)
            return text if "|" in text else text + "|" if text else "|"

    def update_latex_preview(self):
        logger.log_function_call("update_latex_preview", args=[self.current_expr, self.cursor_pos])

        try:
            display_text = self.current_expr[:self.cursor_pos] + "|" + self.current_expr[self.cursor_pos:]

            if not self.current_expr and self.cursor_pos == 0:
                display_text = "|"

            safe_expr = self.latex_safe(display_text)

            logger.debug(f"update_latex_preview: display_text='{display_text}', safe_expr='{safe_expr}'")

            self.latex_canvas.axes.clear()

            try:
                if safe_expr.strip():
                    if self._is_valid_latex(safe_expr):
                        self.latex_canvas.axes.text(
                            0.5,
                            0.5,
                            f"${safe_expr}$",
                            fontsize=20,
                            ha="center",
                            va="center",
                        )
                    else:
                        logger.debug(
                            "update_latex_preview: LaTeX inválido, usando texto plano: '%s'",
                            display_text,
                        )
                        self.latex_canvas.axes.text(
                            0.5,
                            0.5,
                            display_text if display_text else "|",
                            fontsize=16,
                            ha="center",
                            va="center",
                            family="monospace",
                        )
                else:
                    self.latex_canvas.axes.text(
                        0.5,
                        0.5,
                        "|",
                        fontsize=20,
                        ha="center",
                        va="center",
                    )
            except Exception as exc:
                logger.log_exception("update_latex_preview", exc)
                self.latex_canvas.axes.text(
                    0.5,
                    0.5,
                    display_text if display_text else "|",
                    fontsize=16,
                    ha="center",
                    va="center",
                    family="monospace",
                )

            self.latex_canvas.axes.axis("off")
            self.latex_canvas.draw()

        except Exception as exc:
            logger.log_exception("update_latex_preview", exc)

    def on_plot(self):
        logger.log_function_call("on_plot", args=[self.current_expr])

        if not self.current_expr:
            logger.warning("on_plot: No hay expresión para graficar")
            QMessageBox.warning(self, "Atención", "Inserte primero la función")
            return

        # 1) Crear la función a partir del texto
        try:
            self.f, self.expr = make_function(self.current_expr)
            logger.debug(f"on_plot: Función creada exitosamente: {self.current_expr}")

            # Soporte para constantes: f(x) = c
            if not callable(self.f):
                const_value = float(self.f)
                self.f = lambda _x, c=const_value: c
                logger.debug(f"on_plot: Expresión constante detectada, f(x) = {const_value}")

        except Exception as exc:
            logger.error(f"on_plot: Error al crear función: {exc}")
            QMessageBox.critical(self, "Error", f"Error al interpretar la función:\n{str(exc)}")
            return

        # 2) Intervalo inicial tipo Desmos [-10, 10]
        self.plot_start, self.plot_end = -10.0, 10.0

        try:
            xs, ys = generate_plot_data(self.f, start=self.plot_start, end=self.plot_end, samples=4000)
        except Exception as exc:
            logger.error(f"on_plot: Error al generar datos de gráfica: {exc}")
            QMessageBox.critical(self, "Error", f"Error al generar la gráfica:\n{str(exc)}")
            return

        ax = self.canvas.axes
        ax.clear()

        # --- Estilo tipo Desmos ---
        ax.set_facecolor("white")
        ax.grid(True, which="both", color="#d4d4d4", linewidth=0.8)

        # Quitar marco
        for spine in ax.spines.values():
            spine.set_visible(False)

        # Ejes en 0
        ax.axhline(0, color="black", linewidth=1.4, zorder=0)
        ax.axvline(0, color="black", linewidth=1.4, zorder=0)

        ax.tick_params(color="#6b7280", labelcolor="black", labelsize=9)
        ax.set_xlabel("x", color="black")
        ax.set_ylabel("y", color="black")

        # Guardar datos para extender luego
        self.plot_xs = list(xs)
        self.plot_ys = list(ys)

        # Curva azul tipo Desmos
        (self.func_line,) = ax.plot(
            self.plot_xs,
            self.plot_ys,
            color="#2563eb",
            linewidth=2.0,
            zorder=1,
        )

        # Vista inicial tipo Desmos, pero usando todo el ancho del canvas
        ax.set_xlim(self.plot_start, self.plot_end)
        ax.set_ylim(-10.0, 10.0)   # cuadro vertical "normal"
        ax.set_aspect("auto")      # NO igual, para que no se aplaste horizontalmente

        self.canvas.figure.tight_layout()
        self.canvas.draw()

        # Pan automático
        self._set_pan_mode(True)

        logger.info(
            f"on_plot: Gráfica generada para f(x) = {self.current_expr} en [{self.plot_start}, {self.plot_end}]"
        )

        # Limpiar selección de intervalo
        self.a = None
        self.b = None
        self.line_a = None
        self.line_b = None
        self.table.setRowCount(0)
        self.click_mode = False




    def _enable_clicks(self):
        """Activa el modo para seleccionar [a, b] haciendo click en la gráfica."""
        logger.log_function_call("_enable_clicks")

        if self.f is None:
            logger.warning("_enable_clicks: No hay función graficada")
            QMessageBox.warning(self, "Atención", "Primero debe graficar la función")
            return
        


        # Si ya había un intervalo seleccionado, limpiamos las líneas viejas
        if self.a is not None and self.b is not None:
            logger.debug("_enable_clicks: Limpiando selecciones anteriores")
            # Redibujar solo la función, sin líneas de a y b
            self.on_plot()


        self.click_mode = True
        self.a = None
        self.b = None
        self.line_a = None
        self.line_b = None

        logger.info("_enable_clicks: Modo de selección por clicks habilitado")
        QMessageBox.information(
            self,
            "Instrucciones",
            "Haga dos clicks en la gráfica para definir a y b\n"
            "(solo se usa para Bisección y Regla Falsa).",
        )



    def _on_click_plot(self, event):
        logger.log_function_call("_on_click_plot", args=[event.xdata, self.click_mode, self.a, self.b])

        if not self.click_mode or event.inaxes is None:
            logger.debug(
                "_on_click_plot: Modo deshabilitado o click fuera del área (click_mode=%s)",
                self.click_mode,
            )
            return

        x = event.xdata
        if self.a is None:
            logger.info(f"_on_click_plot: Primer click en x={x:.4f} (seleccionando 'a')")
            self.a = x
            self.a_input.setValue(x)
            self.line_a = self.canvas.axes.axvline(x, color="green", linestyle="--", label=f"a = {x:.4f}")
            self.canvas.axes.legend()
            self.canvas.draw()
        elif self.b is None:
            logger.info(f"_on_click_plot: Segundo click en x={x:.4f} (seleccionando 'b')")
            self.b = x
            self.b_input.setValue(x)
            self.line_b = self.canvas.axes.axvline(x, color="orange", linestyle="--", label=f"b = {x:.4f}")
            self.canvas.axes.legend()
            self.canvas.draw()
            self.click_mode = False
            QMessageBox.information(
                self,
                "Listo",
                f"Intervalo seleccionado: [{self.a:.4f}, {self.b:.4f}]",
            )
    def on_solve(self):
        logger.log_function_call("on_solve", args=[self.current_expr, self.a_input.value(), self.b_input.value()])

        if not self.current_expr:
            logger.warning("on_solve: No hay expresión para resolver")
            QMessageBox.warning(self, "Atención", "Inserte primero la función")
            return

        a_val = self.a_input.value()
        b_val = self.b_input.value()
        tol = self.tol_input.value()
        maxit = self.maxit_input.value()
        method_name = self.method_combo.currentText()

        logger.debug(
            f"on_solve: Parámetros - método={method_name}, a={a_val}, b={b_val}, tol={tol}, maxit={maxit}"
        )

        procedure_steps: Optional[List[Dict[str, Any]]] = None

        try:
            # Crear función si aún no existe
            if self.f is None or self.expr is None:
                logger.debug("on_solve: Creando función y expresión simbólica")
                self.f, self.expr = make_function(self.current_expr)

            # ==========================
            #  CASO NEWTON-RAPHSON
            # ==========================
            if method_name == "Newton-Raphson":
                # Usaremos 'a' como x0
                x0 = a_val
                fx0 = safe_eval(self.f, x0)

                if not is_finite_number(fx0):
                    logger.error(f"on_solve (Newton): f(x0)={fx0} no es finito en x0={x0}")
                    QMessageBox.warning(
                        self,
                        "Error",
                        "La función no está bien definida en el punto inicial x0 (campo 'a').\n"
                        "Seleccione otro valor inicial.",
                    )
                    return

                logger.info(f"on_solve: Iniciando Newton-Raphson con x0={x0}")
                # b_val se pasa solo para mantener la firma, pero no se usa
                root, froot, iters, table, procedure_steps = newton_raphson_symbolic(
                    self.expr, self.f, x0, tol, maxit, self.current_expr
                )
             
            else:
                # Métodos que usan dos puntos iniciales
                fa = safe_eval(self.f, a_val)
                fb = safe_eval(self.f, b_val)

                logger.debug(f"on_solve: f(a)={fa}, f(b)={fb}")

                if not is_finite_number(fa) or not is_finite_number(fb):
                    logger.error(f"on_solve: f(a) o f(b) no son finitos: f(a)={fa}, f(b)={fb}")
                    QMessageBox.warning(
                        self,
                        "Error",
                        "La función no está definida en los puntos dados. Por favor, seleccione otros valores.",
                    )
                    return

                # --------- SOLO PARA BISECCIÓN / REGLA FALSA ---------
                if method_name in ("Bisección", "Regla Falsa"):
                    if a_val >= b_val:
                        logger.warning(f"on_solve: a ({a_val}) >= b ({b_val})")
                        QMessageBox.warning(self, "Error", "El valor de 'a' debe ser menor que 'b'")
                        return

                    if fa * fb >= 0:
                        logger.error(f"on_solve: f(a) y f(b) tienen el mismo signo: f(a)={fa}, f(b)={fb}")
                        QMessageBox.warning(
                            self,
                            "Error",
                            f"f(a) = {fa:.6g} y f(b) = {fb:.6g} deben tener signos opuestos.\n"
                            "Por favor, seleccione otro intervalo donde la función cambie de signo.",
                        )
                        return

                # --------- SOLO PARA SECANTE ---------
                if method_name == "Secante":
                    if a_val == b_val:
                        logger.error("on_solve: a y b iguales para secante")
                        QMessageBox.warning(
                            self,
                            "Error",
                            "En el método de la secante, los puntos iniciales 'x₀' y 'x₁' deben ser distintos.",
                        )
                        return

                    if fa == fb:
                        logger.error("on_solve: f(a) == f(b) en secante (denominador 0)")
                        QMessageBox.warning(
                            self,
                            "Error",
                            "En la secante se requiere que f(x₀) y f(x₁) sean distintos.\n"
                            "Elige dos puntos donde la función tome valores diferentes.",
                        )
                        return

                    # Si querés, puedes normalizar el orden (opcional):
                    # si a > b, simplemente los intercambiamos
                    if a_val > b_val:
                        a_val, b_val = b_val, a_val
                        fa, fb = fb, fa

                # Elegir el solver
                if method_name == "Bisección":
                    solver = bisection
                elif method_name == "Regla Falsa":
                    solver = false_position
                else:  # Secante
                    solver = secante

                logger.info(f"on_solve: Iniciando {method_name.lower()} con a={a_val}, b={b_val}")
                root, froot, iters, table = solver(self.f, a_val, b_val, tol, maxit)


        except Exception as exc:
            logger.log_exception("on_solve", exc)
            error_msg = str(exc)
            if "signos opuestos" in error_msg:
                QMessageBox.warning(
                    self,
                    "Error de intervalo",
                    "Los valores de f(a) y f(b) deben tener signos opuestos.\n"
                    "Esto significa que la función debe cambiar de signo en el intervalo.\n"
                    "Por favor, seleccione otro intervalo donde la función cruce el eje x.",
                )
            else:
                QMessageBox.critical(self, "Error", error_msg)
            return

        # --------------------------
        #  Rellenar la tabla
        # --------------------------
        if method_name == "Newton-Raphson":
            self.table.setRowCount(0)
            self.results_stack.setCurrentWidget(self.procedure_container)
        else:
            self.results_stack.setCurrentWidget(self.table_container)
            self.table.setRowCount(0)
            for i, row in enumerate(table):
                self.table.insertRow(i)
                for j, val in enumerate(row):
                    if isinstance(val, float):
                        if abs(val) >= 1_000_000 or (abs(val) < 0.001 and abs(val) > 0):
                            item_text = f"{val:.6e}"
                        else:
                            item_text = f"{val:.6g}"
                    else:
                        item_text = str(val)
                    self.table.setItem(i, j, QTableWidgetItem(item_text))

        # --------------------------
        #  Actualizar línea de raíz
        # --------------------------
        # Borrar líneas rojas anteriores de raíz
        for line in list(self.canvas.axes.lines):
            if line.get_color() == "red" and line.get_linestyle() == "--":
                line.remove()

        # Dibujar nueva línea de raíz
        self.canvas.axes.axvline(
            root,
            color="red",
            linestyle="--",
            linewidth=2,
            label=f"Raíz ≈ {root:.6f}",
        )

        # Evitar etiquetas duplicadas en la leyenda
        handles, labels = self.canvas.axes.get_legend_handles_labels()
        unique = dict(zip(labels, handles))
        self.canvas.axes.legend(unique.values(), unique.keys())

        # Redibujar el gráfico
        self.canvas.draw()

        root_text = (
            f"{root:.6e}"
            if abs(root) >= 1_000_000 or (abs(root) < 0.001 and abs(root) > 0)
            else f"{root:.6g}"
        )
        logger.info(
            f"on_solve: {method_name} completado. Raíz ≈ {root_text}, f(raíz) ≈ {froot:.3e}, Iteraciones: {iters}"
        )
        QMessageBox.information(
            self,
            "Resultado",
            f"Raíz ≈ {root_text}\nf(raíz) ≈ {froot:.3e}\nIteraciones: {iters}",
        )

        if method_name == "Newton-Raphson":
            procedure_html = self._build_procedure_html(
                method_name,
                table,
                root,
                froot,
                iters,
                tol,
                maxit,
                a_val,
                b_val,
                procedure_steps,
            )
            self.procedure_box.setHtml(procedure_html)
        else:
            self.procedure_box.clear()


    def clear_expression(self):
       
        logger.log_function_call("clear_expression")

        # --- Limpiar expresión y estado interno ---
        self.current_expr = ""
        self.cursor_pos = 0
        self.f = None
        self.expr = None
        self.a = None
        self.b = None
        self.click_mode = False
        self.line_a = None
        self.line_b = None

        # Opcional: resetear spínboxes a/b si quieres
        # self.a_input.setValue(0.0)
        # self.b_input.setValue(1.0)

        logger.debug("clear_expression: Expresión limpiada, cursor en posición 0")

        # --- Limpiar tabla ---
        self.table.setRowCount(0)

        # --- Limpiar gráfica principal ---
        self.canvas.axes.clear()
        # (si quieres dejar los ejes x,y visibles, puedes volver a dibujarlos)
        self.canvas.axes.axhline(0, color="gray", linewidth=0.8)
        self.canvas.axes.axvline(0, color="gray", linewidth=0.8)
        self.canvas.draw()

        # --- Actualizar preview LaTeX (queda solo la barra de cursor) ---
        self.update_latex_preview()


    def keyPressEvent(self, event):
        key = event.key()
        text = event.text()

        cursor_before = self.cursor_pos
        expr_before = self.current_expr

        if key == QtCore.Qt.Key_Backspace:
            if self.cursor_pos > 0:
                logger.debug(f"keyPressEvent: Backspace en posición {self.cursor_pos}")
                self.current_expr = (
                    self.current_expr[: self.cursor_pos - 1] + self.current_expr[self.cursor_pos :]
                )
                self.cursor_pos -= 1
        elif key == QtCore.Qt.Key_Delete:
            if self.cursor_pos < len(self.current_expr):
                logger.debug(f"keyPressEvent: Delete en posición {self.cursor_pos}")
                self.current_expr = (
                    self.current_expr[: self.cursor_pos] + self.current_expr[self.cursor_pos + 1 :]
                )
        elif key == QtCore.Qt.Key_Left:
            old_pos = self.cursor_pos
            self.cursor_pos = max(0, self.cursor_pos - 1)
            logger.debug(f"keyPressEvent: Left - cursor de {old_pos} a {self.cursor_pos}")
        elif key == QtCore.Qt.Key_Right:
            old_pos = self.cursor_pos
            if self.cursor_pos < len(self.current_expr) - 1:
                pair = self.current_expr[self.cursor_pos : self.cursor_pos + 2]
                if pair in ["()", "{}"]:
                    self.cursor_pos += 2
                    self.cursor_pos = min(len(self.current_expr), self.cursor_pos)
                    self.cursor_pos = self._snap_cursor_position(self.cursor_pos)
                    logger.debug(
                        f"keyPressEvent: Right - salto de paréntesis de {old_pos} a {self.cursor_pos}"
                    )
                    logger.log_key_press(
                        "Key_Right",
                        expr_before,
                        self.current_expr,
                        cursor_before,
                        self.cursor_pos,
                    )
                    self.update_latex_preview()
                    return

            if self.cursor_pos < len(self.current_expr) - 1:
                if self.current_expr[self.cursor_pos : self.cursor_pos + 2] == "}{":
                    self.cursor_pos += 2
                    self.cursor_pos = min(len(self.current_expr), self.cursor_pos)
                    self.cursor_pos = self._snap_cursor_position(self.cursor_pos)
                    logger.debug(
                        f"keyPressEvent: Right - salto de fracción de {old_pos} a {self.cursor_pos}"
                    )
                    logger.log_key_press(
                        "Key_Right",
                        expr_before,
                        self.current_expr,
                        cursor_before,
                        self.cursor_pos,
                    )
                    self.update_latex_preview()
                    return

            if self.cursor_pos < len(self.current_expr):
                self.cursor_pos += 1
            logger.debug(f"keyPressEvent: Right - cursor de {old_pos} a {self.cursor_pos}")
        elif key == QtCore.Qt.Key_Home:
            logger.debug(f"keyPressEvent: Home - cursor de {self.cursor_pos} a 0")
            self.cursor_pos = 0
        elif key == QtCore.Qt.Key_End:
            logger.debug(
                f"keyPressEvent: End - cursor de {self.cursor_pos} a {len(self.current_expr)}"
            )
            self.cursor_pos = len(self.current_expr)
        elif text and text.isprintable() and text not in ["\r", "\n", "\t"]:
            insert_pos = self.cursor_pos

            # Si estamos justo entre '}{', mover el cursor dentro del denominador
            if (
                insert_pos > 0
                and insert_pos < len(self.current_expr)
                and self.current_expr[insert_pos - 1 : insert_pos + 1] == '}{'
            ):
                insert_pos += 1
                logger.debug(
                    "keyPressEvent: Ajustando inserción en fracción (posición %d -> %d)",
                    self.cursor_pos,
                    insert_pos,
                )

            self.current_expr = (
                self.current_expr[:insert_pos] + text + self.current_expr[insert_pos:]
            )
            self.cursor_pos = insert_pos + 1

        self.cursor_pos = self._snap_cursor_position(self.cursor_pos)

        logger.log_key_press(
            text if text and text.isprintable() else f"Key_{key}",
            expr_before,
            self.current_expr,
            cursor_before,
            self.cursor_pos,
        )

        self.update_latex_preview()

    def _on_click_latex(self, event):
        logger.log_function_call("_on_click_latex", args=[event.x, event.y, self.cursor_pos])

        if event.inaxes is None or not self.latex_canvas.axes.texts:
            logger.debug("_on_click_latex: No hay texto en el canvas o click fuera del área")
            return

        text_artist = self.latex_canvas.axes.texts[0]

        try:
            bbox = text_artist.get_window_extent(self.latex_canvas.renderer)
            text_start_pixel = bbox.x0
            text_width_pixel = bbox.width

            relative_pos = (
                (event.x - text_start_pixel) / text_width_pixel if text_width_pixel > 0 else 0
            )

            new_pos = int(round(relative_pos * len(self.current_expr)))
            old_pos = self.cursor_pos
            self.cursor_pos = self._snap_cursor_position(new_pos)

            logger.debug(
                f"_on_click_latex: Cursor movido de {old_pos} a {self.cursor_pos} (rel_pos={relative_pos:.2f})"
            )
            self.update_latex_preview()
        except Exception as exc:
            logger.log_exception("_on_click_latex", exc)


def run_ui():
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    return app
