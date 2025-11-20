import math
import re
from typing import Callable, List, Optional, Tuple
_SUB_X_PATTERN = re.compile(r"(?<![A-Za-z0-9_])x(?![A-Za-z0-9_])")
_SUB_X_UPPER_PATTERN = re.compile(r"(?<![A-Za-z0-9_])X(?![A-Za-z0-9_])")


def _format_decimal_for_steps(value: float, precision: int = 6) -> str:
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "∞" if value > 0 else "-∞"
    abs_val = abs(value)
    if abs_val >= 1e6 or (abs_val != 0 and abs_val < 10 ** -precision):
        return f"{value:.{precision}e}"
    formatted = f"{value:.{precision}f}"
    trimmed = formatted.rstrip("0").rstrip(".")
    return trimmed or "0"


def _build_substitution_expression(source: Optional[str], value_text: str) -> str:
    if not source:
        return ""
    replaced = _SUB_X_PATTERN.sub(value_text, source)
    replaced = _SUB_X_UPPER_PATTERN.sub(value_text, replaced)
    return replaced


import sympy as sp

from logger import logger


def _convert_single_arg_log_to_base_10(expr_text: str) -> str:
    """Reescribe log(x) como log(x, 10) cuando no se especifica base."""
    if "log" not in expr_text:
        return expr_text

    result: List[str] = []
    i = 0
    length = len(expr_text)

    while i < length:
        if expr_text.startswith("log", i):
            j = i + 3
            while j < length and expr_text[j].isspace():
                j += 1

            if j < length and expr_text[j] == "(":
                depth = 1
                k = j + 1
                comma_at_top = False

                while k < length and depth > 0:
                    ch = expr_text[k]
                    if ch == "(":
                        depth += 1
                    elif ch == ")":
                        depth -= 1
                        if depth == 0:
                            break
                    elif ch == "," and depth == 1:
                        comma_at_top = True
                    k += 1

                if depth == 0:
                    spacing = expr_text[i + 3 : j]
                    inner = expr_text[j + 1 : k]
                    closing_index = k

                    if comma_at_top:
                        result.append(expr_text[i : closing_index + 1])
                    else:
                        result.append(f"log{spacing}({inner}, 10)")

                    i = closing_index + 1
                    continue

        result.append(expr_text[i])
        i += 1

    return "".join(result)


def normalize_expression(expr_text: str) -> str:
    """Normaliza una expresión ingresada por el usuario para que SymPy pueda evaluarla."""
    logger.log_function_call("normalize_expression", args=[expr_text])

    # Limpieza básica de ecuaciones tipo "f(x) = ..."
    if "=" in expr_text:
        if expr_text.index("=") < len(expr_text) / 2:
            expr_text = expr_text.split("=")[1]
        else:
            expr_text = expr_text.split("=")[0]

    # Reemplazos LaTeX o unicode simples
    expr_text = expr_text.replace(r"\pi", "pi")
    expr_text = expr_text.replace("π", "pi")
    expr_text = expr_text.replace(r"\sqrt", "sqrt")
    expr_text = expr_text.replace("√", "sqrt")
    expr_text = expr_text.replace("÷", "/")

    # Fracciones tipo \frac{a}{b} -> ((a)/(b))
    expr_text = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"((\1)/(\2))", expr_text)

    # Fracciones con denominador sin llaves: \frac{a}b -> ((a)/(b))
    expr_text = re.sub(r"\\frac\{([^{}]+)\}([A-Za-z0-9_.]+)", r"((\1)/(\2))", expr_text)

    # Potencias x^{n} o x^n -> x**n
    expr_text = re.sub(r"\^?\{([^}]+)\}", r"**(\1)", expr_text)
    expr_text = expr_text.replace("^", "**")

    # Multiplicación implícita: número seguido de letra o paréntesis
    expr_text = re.sub(r"(\d)([a-zA-Z(])", r"\1*\2", expr_text)

    # Multiplicación implícita: paréntesis cerrado seguido de apertura o variable
    expr_text = re.sub(r"\)\s*\(", r")*(", expr_text)
    expr_text = re.sub(r"\)([a-zA-Z])", r")*\1", expr_text)

    # Multiplicación implícita alrededor de la constante pi
    expr_text = re.sub(r"(?<=[0-9A-Za-z_\)])pi\b", r"*pi", expr_text)
    expr_text = re.sub(r"\bpi(?=\s*[0-9A-Za-z_(])", r"pi*", expr_text)

    # Multiplicación implícita: variable seguida de paréntesis (excepto funciones)
    func_names = [
        "cos",
        "sin",
        "tan",
        "cot",
        "acos",
        "asin",
        "atan",
        "sqrt",
        "log",
        "ln",
        "exp",
    ]
    for i, func in enumerate(func_names):
        expr_text = expr_text.replace(func, f"__FUNC{i}__")

    expr_text = re.sub(r"([0-9A-Za-z_])(__FUNC\d+__)", r"\1*\2", expr_text)
    
    expr_text = re.sub(r"([a-zA-Z])(\()", r"\1*\2", expr_text)


    # Restaurar funciones protegidas
    for i, func in enumerate(func_names):
        expr_text = expr_text.replace(f"__FUNC{i}__", func)

    
    expr_text = re.sub(r'(?<=[0-9A-Za-z_\)])e\b', r'*e', expr_text)


    # Constante euleriana
    expr_text = re.sub(r"(?<![A-Za-z0-9_])e(?![A-Za-z0-9_])", "E", expr_text)

    # Balanceo de paréntesis
    open_p = expr_text.count("(")
    close_p = expr_text.count(")")
    if open_p > close_p:
        expr_text += ")" * (open_p - close_p)
    elif close_p > open_p:
        expr_text = "(" * (close_p - open_p) + expr_text

    expr_text = _convert_single_arg_log_to_base_10(expr_text)

    return expr_text


def make_function(expr_text: str) -> Tuple[Callable[[float], float], sp.Expr]:
    """Convierte una expresión de texto en una función evaluable."""
    logger.log_function_call("make_function", args=[expr_text])

    try:
        normalized_expr = normalize_expression(expr_text)
        x = sp.symbols("x")

        try:
            expr = sp.sympify(normalized_expr)
            if not expr.has(x):
                logger.debug("make_function: Expresión constante detectada; se permitirá para graficar")

            f = sp.lambdify(
                x,
                expr,
                modules=[{
                    "E": math.e,
                    "pi": math.pi,
                    "ln": math.log,
                    # cot(x) = 1 / tan(x)
                    "cot": lambda t: 1.0 / math.tan(t),
                }, "math"],
            )
            logger.debug(f"Función creada exitosamente: '{normalized_expr}' -> {expr}")
        except sp.SympifyError as exc:
            logger.error(f"Error Sympify en make_function: {exc}")
            raise ValueError(
                f"Error al interpretar la función: '{expr_text}'\nDetalles: La expresión matemática no es válida"
            ) from exc
        except Exception as exc:
            logger.error(f"Error en make_function: {exc}")
            raise ValueError(
                f"Error al interpretar la función: '{expr_text}'\nDetalles: {exc}"
            ) from exc

        return f, expr

    except Exception as exc:
        logger.log_exception("make_function", exc)
        raise


def safe_eval(f: Callable[[float], float], x: float) -> float:
    """Evalúa f(x) de forma segura, manejando errores."""
    logger.log_function_call("safe_eval", args=[x])
    try:
        y = f(x)
        if isinstance(y, complex):
            if abs(y.imag) < 1e-12:
                return float(y.real)
            return float("nan")
        return float(y)
    except (ValueError, ZeroDivisionError, OverflowError, TypeError) as exc:
        logger.warning(f"safe_eval: Error al evaluar f({x}): {exc}")
        return float("nan")
    except Exception as exc:
        logger.error(f"safe_eval: Error inesperado al evaluar f({x}): {exc}")
        return float("nan")


def is_finite_number(value: float) -> bool:
    """Verifica si un valor es finito."""
    return not (math.isnan(value) or math.isinf(value))


def bisection(
    f: Callable[[float], float],
    a: float,
    b: float,
    tol: float = 1e-6,
    max_iter: int = 100,
) -> Tuple[float, float, int, List[Tuple[int, float, float, float, float, float, float, float, float]]]:
    """Implementa el método de bisección."""
    logger.log_function_call("bisection", args=[a, b, tol, max_iter])

    if a >= b:
        logger.error(f"bisection: a ({a}) debe ser menor que b ({b})")
        raise ValueError("El valor de 'a' debe ser menor que el valor de 'b'")

    if tol <= 0:
        logger.error(f"bisection: tolerancia ({tol}) debe ser positiva")
        raise ValueError("La tolerancia debe ser un valor positivo")

    if max_iter <= 0:
        logger.error(f"bisection: max_iter ({max_iter}) debe ser positivo")
        raise ValueError("El número máximo de iteraciones debe ser positivo")

    fa = safe_eval(f, a)
    fb = safe_eval(f, b)

    if not is_finite_number(fa) or not is_finite_number(fb):
        logger.error(f"bisection: f(a)={fa} o f(b)={fb} no son finitos")
        raise ValueError(
            "f(a) o f(b) no son números finitos. Verifique que la función esté definida en el intervalo dado."
        )

    if fa * fb >= 0:
        logger.error(f"bisection: f(a)={fa} y f(b)={fb} tienen el mismo signo")
        raise ValueError("f(a) y f(b) deben tener signos opuestos (uno positivo y otro negativo).")

    logger.debug(f"bisection: Iniciando con a={a}, b={b}, f(a)={fa}, f(b)={fb}")

    table = []
    for iteration in range(1, max_iter + 1):
        c = (a + b) / 2.0
        fc = safe_eval(f, c)
        err_abs = abs(b - a) / 2.0
        err_rel = err_abs / max(abs(c), 1e-12)
        table.append((iteration, a, b, c, fa, fb, fc, err_abs, err_rel))

        logger.log_bisection_step(iteration, a, b, c, fa, fb, fc, err_abs, err_rel)

        if abs(fc) < tol or err_abs < tol:
            logger.info(f"bisection: Convergencia alcanzada en iteración {iteration}. Raíz: {c}")
            return c, fc, iteration, table

        if fa * fc < 0:
            b = c
            fb = fc
        else:
            a = c
            fa = fc

    logger.warning(f"bisection: Máximo de iteraciones alcanzado ({max_iter}). Raíz aproximada: {c}")
    return c, fc, max_iter, table


def false_position(
    f: Callable[[float], float],
    a: float,
    b: float,
    tol: float = 1e-6,
    max_iter: int = 100,
) -> Tuple[float, float, int, List[Tuple[int, float, float, float, float, float, float, float, float]]]:
    """Implementa el método de la regla falsa (falsa posición)."""
    logger.log_function_call("false_position", args=[a, b, tol, max_iter])

    if a >= b:
        logger.error(f"false_position: a ({a}) debe ser menor que b ({b})")
        raise ValueError("El valor de 'a' debe ser menor que el valor de 'b'")

    if tol <= 0:
        logger.error(f"false_position: tolerancia ({tol}) debe ser positiva")
        raise ValueError("La tolerancia debe ser un valor positivo")

    if max_iter <= 0:
        logger.error(f"false_position: max_iter ({max_iter}) debe ser positivo")
        raise ValueError("El número máximo de iteraciones debe ser positivo")

    fa = safe_eval(f, a)
    fb = safe_eval(f, b)

    if not is_finite_number(fa) or not is_finite_number(fb):
        logger.error(f"false_position: f(a)={fa} o f(b)={fb} no son finitos")
        raise ValueError(
            "f(a) o f(b) no son números finitos. Verifique que la función esté definida en el intervalo dado."
        )

    if fa * fb >= 0:
        logger.error(f"false_position: f(a)={fa} y f(b)={fb} tienen el mismo signo")
        raise ValueError("f(a) y f(b) deben tener signos opuestos (uno positivo y otro negativo).")

    logger.debug(f"false_position: Iniciando con a={a}, b={b}, f(a)={fa}, f(b)={fb}")

    table = []
    prev_c = None
    c = a
    for iteration in range(1, max_iter + 1):
        denominator = fb - fa
        if denominator == 0:
            logger.error("false_position: División por cero debido a f(a) y f(b) iguales")
            raise ValueError("No se puede continuar con la regla falsa porque f(a) y f(b) son iguales.")

        c = b - fb * (b - a) / denominator
        fc = safe_eval(f, c)

        if not is_finite_number(fc):
            logger.error(f"false_position: f(c) no es finito en c={c}")
            raise ValueError("La función no está definida durante la ejecución de la regla falsa.")

        if prev_c is None:
            err_abs = abs(fc)
        else:
            err_abs = abs(c - prev_c)
        err_rel = err_abs / max(abs(c), 1e-12)

        table.append((iteration, a, b, c, fa, fb, fc, err_abs, err_rel))
        logger.log_false_position_step(iteration, a, b, c, fa, fb, fc, err_abs, err_rel)

        if abs(fc) < tol or (prev_c is not None and err_abs < tol):
            logger.info(f"false_position: Convergencia alcanzada en iteración {iteration}. Raíz: {c}")
            return c, fc, iteration, table

        if fa * fc < 0:
            b = c
            fb = fc
        else:
            a = c
            fa = fc

        prev_c = c

    logger.warning(
        f"false_position: Máximo de iteraciones alcanzado ({max_iter}). Raíz aproximada: {c}"
    )
    return c, fc, max_iter, table

def newton_raphson_symbolic(expr, f, x0, tol=1e-6, max_iter=100, expr_text_raw: Optional[str] = None):
    x = sp.symbols("x")

    # Derivada simbólica exacta
    df_expr = sp.diff(expr, x)
    fprime = sp.lambdify(x, df_expr, "math")

    table = []
    procedure = []
    expr_simplified = sp.simplify(expr)
    df_expr_simplified = sp.simplify(df_expr)
    expr_text_display = (expr_text_raw or "").strip()
    derivative_text_display = str(df_expr_simplified)
    x_symbol = sp.symbols("x")

    x_n = x0

    for i in range(max_iter):

        fx = f(x_n)
        fpx = fprime(x_n)

        if fpx == 0:
            raise ValueError("La derivada se volvió cero, Newton no puede continuar.")

        # siguiente valor
        x_next = x_n - fx / fpx
        error = abs(x_next - x_n)

        # tabla para la GUI (solo valores numéricos)
        table.append([
            x_n,
            fx,
            fpx,
            x_next,
            error,
        ])

        value_text = _format_decimal_for_steps(x_n)
        expr_source_for_substitution = expr_text_display or str(expr_simplified)
        expr_sub_text = _build_substitution_expression(expr_source_for_substitution, value_text)
        derivative_sub_text = _build_substitution_expression(derivative_text_display, value_text)
        formatted_x_n = _format_decimal_for_steps(x_n)
        formatted_x_next = _format_decimal_for_steps(x_next)
        formatted_fx = _format_decimal_for_steps(fx)
        formatted_fpx = _format_decimal_for_steps(fpx)
        formatted_error = _format_decimal_for_steps(error)
        formula_text = (
            f"x_{i+1} = {formatted_x_n} - ({formatted_fx}) / ({formatted_fpx}) = {formatted_x_next}"
        )
        error_formula = (
            f"Error = |x_{i+1} - x_{i}| = |{formatted_x_next} - {formatted_x_n}| = {formatted_error}"
        )

        procedure.append({
            "iteration": i + 1,
            "x_n": x_n,
            "fx": fx,
            "fpx": fpx,
            "x_next": x_next,
            "error": error,
            "expr": expr_simplified,
            "expr_text": expr_source_for_substitution,
            "derivative": df_expr_simplified,
            "derivative_text": derivative_text_display,
            "expr_sub": expr_sub_text,
            "derivative_sub": derivative_sub_text,
            "formula": formula_text,
            "error_formula": error_formula,
        })

        if error < tol:
            return x_next, fx, i+1, table, procedure

        x_n = x_next

    return x_n, f(x_n), max_iter, table, procedure

def secante(
    f: Callable[[float], float],
    a: float,
    b: float,
    tol: float = 1e-6,
    max_iter: int = 100,
) -> Tuple[float, float, int, List[Tuple[int, float, float, float, float, float, float, float]]]:
    """
    Implementa el método de la secante.

    Tabla que se devuelve (por fila):
      (iter, x_{n-1}, x_n, x_{n+1}, f(x_{n-1}), f(x_n), Ea, Er)

    Ea = |x_{n+1} - x_n|
    Er = Ea / |x_{n+1}|
    """
    logger.log_function_call("secante", args=[a, b, tol, max_iter])

    if tol <= 0:
        logger.error(f"secante: tolerancia ({tol}) debe ser positiva")
        raise ValueError("La tolerancia debe ser un valor positivo")

    if max_iter <= 0:
        logger.error(f"secante: max_iter ({max_iter}) debe ser positivo")
        raise ValueError("El número máximo de iteraciones debe ser positivo")

    if a == b:
        logger.error(f"secante: a ({a}) y b ({b}) son iguales")
        raise ValueError("En el método de la secante, 'x₀' y 'x₁' deben ser distintos.")

    x0, x1 = a, b
    fx0 = safe_eval(f, x0)
    fx1 = safe_eval(f, x1)

    if not is_finite_number(fx0) or not is_finite_number(fx1):
        logger.error(f"secante: f(x0)={fx0} o f(x1)={fx1} no son finitos")
        raise ValueError(
            "f(x₀) o f(x₁) no son números finitos. Verifique que la función esté definida en esos puntos."
        )

    if fx0 == fx1:
        logger.error("secante: f(x0) == f(x1) (denominador 0)")
        raise ValueError(
            "En la secante se requiere que f(x₀) y f(x₁) sean distintos.\n"
            "Elige dos puntos donde la función tome valores diferentes."
        )

    logger.debug(f"secante: Iniciando con x0={x0}, x1={x1}, f(x0)={fx0}, f(x1)={fx1}")

    table: List[Tuple[int, float, float, float, float, float, float, float]] = []

    for iteration in range(1, max_iter + 1):
        denom = (fx1 - fx0)
        if denom == 0:
            logger.error("secante: denominador 0 (f(x1) - f(x0) == 0)")
            raise ValueError("No se puede continuar con la secante porque f(x₀) y f(x₁) son iguales.")

        x2 = x1 - fx1 * (x1 - x0) / denom
        fx2 = safe_eval(f, x2)

        if not is_finite_number(fx2):
            logger.error(f"secante: f(x2) no es finito en x2={x2}")
            raise ValueError("La función no está bien definida durante la ejecución de la secante.")

        # Error absoluto y relativo clásicos del método
        Ea = abs(x2 - x1)
        Er = Ea / max(abs(x2), 1e-12)

        table.append((
          
            x0,   # x_{n-1}
            x1,   # x_n
            x2,   # x_{n+1}
            fx0,  # f(x_{n-1})
            fx1,  # f(x_n)
            Ea,
            Er,
        ))

        logger.log_secante_step(iteration, x0, x1, x2, fx0, fx1, Ea, Er)

        # Criterio de parada: error o valor de la función pequeños
        if abs(fx2) < tol or Ea < tol:
            logger.info(f"secante: Convergencia alcanzada en iteración {iteration}. Raíz: {x2}")
            return x2, fx2, iteration, table

        # Avanzar la ventana (x_{n-1}, x_n) -> (x_n, x_{n+1})
        x0, fx0 = x1, fx1
        x1, fx1 = x2, fx2

    logger.warning(f"secante: Máximo de iteraciones alcanzado ({max_iter}). Raíz aproximada: {x2}")
    return x2, fx2, max_iter, table





def generate_plot_data(
    f: Callable[[float], float],
    start: float = -10.0,
    end: float = 10.0,
    samples: int = 2000,
    max_abs_value: float = 1e6,
) -> Tuple[List[float], List[float]]:
    """Genera puntos para graficar la función en un intervalo uniforme."""
    logger.log_function_call("generate_plot_data", args=[start, end, samples])

    if samples < 2:
        raise ValueError("El número de muestras debe ser al menos 2")

    xs: List[float] = []
    ys: List[float] = []

    step = (end - start) / (samples - 1)
    for index in range(samples):
        x = start + index * step
        y = safe_eval(f, x)
        xs.append(x)
        if is_finite_number(y) and abs(y) < max_abs_value:
            ys.append(y)
        else:
            ys.append(float("nan"))

    logger.debug(
        f"generate_plot_data: Generados {samples} puntos entre {start:.2f} y {end:.2f}"
    )
    return xs, ys
