# CHANGELOG:
# - v1.0.0: Implementación inicial del analizador estadístico para zsh_history.
# - v1.0.0: Función de normalización de espacios en blanco y saltos de línea.
# - v1.0.0: Detección y conteo independiente de operadores lógicos y de flujo (|, &&, ||).
# - v1.0.0: Extracción y conteo de comando 'sudo' de forma aislada y en conjunto con su comando adyacente.
# - v1.0.0: Algoritmo de censura/agrupación mediante expresiones regulares para cadenas, argumentos de 'git commit' y 'ls'.
# - v1.0.0: Generación interactiva de Tabla de Frecuencias, Gráfico de Barras y Grafo de Opciones (Sunburst) utilizando Plotly.
# - v1.0.0: Tipado estricto aplicado en todas las funciones y estructuras de datos.
# - v1.1.0: Añadida columna de frecuencia relativa (porcentaje) en la tabla de comandos principales.

import re
from collections import Counter
from typing import Dict, List, Tuple
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def normalize_and_group(line: str) -> str:
    """Elimina espacios extra y agrupa comandos utilizando expresiones regulares."""
    line = line.strip()
    if not line:
        return ""

    # Censurar contenido entre comillas dobles o simples
    line = re.sub(r'".*?"', '"contenido"', line)
    line = re.sub(r"'.*?'", '"contenido"', line)

    # Agrupar comandos comunes (Ejemplo: ls <carpeta>)
    # Busca 'ls' seguido de un argumento que no empiece por '-'
    line = re.sub(r"^ls\s+[^-]\S*", 'ls "folder"', line)

    # Puedes añadir más reglas de agrupación aquí en el futuro
    return line


def extract_operators_and_commands(line: str) -> Tuple[List[str], List[str]]:
    """Separa la línea en comandos base y retorna los operadores encontrados."""
    operators: List[str] = []

    # Patrón para aislar &&, || y |
    op_pattern = r"(&&|\|\||\|)"

    # Extraer los operadores presentes en la línea
    found_ops = re.findall(op_pattern, line)
    operators.extend(found_ops)

    # Separar la línea usando los operadores como delimitadores
    raw_cmds = re.split(op_pattern, line)

    commands: List[str] = []
    for part in raw_cmds:
        part = part.strip()
        # Filtrar partes vacías y los mismos operadores que quedan en la lista por re.split
        if part and part not in ["&&", "||", "|"]:
            commands.append(part)

    return operators, commands


def process_history(
    file_path: str,
) -> Tuple[Counter[str], Counter[str], List[List[str]]]:
    """Lee el historial y cuenta frecuencias de comandos, operadores y jerarquías."""
    cmd_counter: Counter[str] = Counter()
    op_counter: Counter[str] = Counter()
    hierarchies: List[List[str]] = []

    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            norm_line = normalize_and_group(line)
            if not norm_line:
                continue

            ops, cmds = extract_operators_and_commands(norm_line)
            op_counter.update(ops)

            for cmd in cmds:
                # Lógica para manejo de sudo
                if cmd.startswith("sudo "):
                    cmd_counter.update(["sudo"])
                    cmd_counter.update([cmd])
                else:
                    cmd_counter.update([cmd])

                # Descomponer el comando en partes para el grafo de opciones
                parts: List[str] = cmd.split()
                if parts:
                    hierarchies.append(parts)

    return cmd_counter, op_counter, hierarchies


def visualize_data(
    cmd_counter: Counter[str], op_counter: Counter[str], hierarchies: List[List[str]]
) -> None:
    """Genera y muestra los gráficos interactivos usando Plotly."""
    MIN_MOST_COMMON = 50

    # Calcular el total global de comandos para sacar los porcentajes reales
    total_commands = sum(cmd_counter.values())

    # 1. Preparar datos para la Tabla de Frecuencias (Top 50 comandos completos)
    top_cmds = cmd_counter.most_common(MIN_MOST_COMMON)
    cmd_names: List[str] = [item[0] for item in top_cmds]
    cmd_counts: List[int] = [item[1] for item in top_cmds]

    # Frecuencias relativas para la tabla
    cmd_percentages: List[str] = [
        f"{(count / total_commands * 100):.2f}%" if total_commands > 0 else "0.00%"
        for count in cmd_counts
    ]

    # 2. Preparar datos para Operadores (Gráfico de Barras)
    op_names: List[str] = list(op_counter.keys())
    op_counts: List[int] = list(op_counter.values())

    # 3. Preparar datos para el Grafo de Opciones (Sunburst)
    prefix_counts: Dict[str, int] = {}
    MAX_DEPTH = 4  # Limitar la profundidad para que el grafo sea legible

    for parts in hierarchies:
        for i in range(1, min(len(parts) + 1, MAX_DEPTH + 1)):
            prefix = " ".join(parts[:i])
            prefix_counts[prefix] = prefix_counts.get(prefix, 0) + 1

    sb_labels: List[str] = []
    sb_parents: List[str] = []
    sb_values: List[int] = []
    # Lista para almacenar los porcentajes del Sunburst
    sb_percentages: List[str] = []

    # Filtrar un poco para no saturar el renderizado en historiales gigantes
    MIN_FREQ = 100

    for prefix, count in prefix_counts.items():
        if count >= MIN_FREQ:
            sb_labels.append(prefix)
            sb_values.append(count)

            # Calcular porcentaje del prefijo actual respecto al total general
            pct = (count / total_commands * 100) if total_commands > 0 else 0.0
            sb_percentages.append(f"{pct:.2f}%")

            words = prefix.split()
            if len(words) == 1:
                sb_parents.append("")  # Nodo raíz
            else:
                sb_parents.append(" ".join(words[:-1]))  # Padre directo

    # --- Construcción del Dashboard con Plotly ---

    # Figura 1: Tabla y Barras
    fig1 = make_subplots(
        rows=1,
        cols=2,
        specs=[[{"type": "table"}, {"type": "bar"}]],
        subplot_titles=(f"Top {MIN_MOST_COMMON} Comandos",
                        "Frecuencia de Operadores"),
    )

    # Añadir Tabla
    fig1.add_trace(
        go.Table(
            header=dict(
                values=["Comando", "Frecuencia Absoluta",
                        "Frecuencia Relativa"],
                fill_color="paleturquoise",
                align="left",
            ),
            cells=dict(
                values=[cmd_names, cmd_counts, cmd_percentages],
                fill_color="lavender",
                align="left",
            ),
        ),
        row=1,
        col=1,
    )

    # Añadir Barras de Operadores
    fig1.add_trace(
        go.Bar(
            x=op_names,
            y=op_counts,
            marker_color="indianred",
            text=op_counts,
            textposition="auto",
        ),
        row=1,
        col=2,
    )

    fig1.update_layout(
        title_text="Estadísticas Generales del Historial", height=600)
    fig1.write_html("estadisticas_generales.html")
    print("Dashboard general guardado como 'estadisticas_generales.html'")

    # Figura 2: Grafo de Comandos (Sunburst)
    fig2 = go.Figure(
        go.Sunburst(
            labels=sb_labels,
            parents=sb_parents,
            values=sb_values,
            branchvalues="total",
            # Añadimos text para pasar los datos formateados de los porcentajes
            text=sb_percentages,
            # Modificamos la plantilla flotante (hover)
            # para que muestre ambas métricas
            hovertemplate="<b>%{label}</b><br>Frecuencia Absoluta: %{value}<br>Frecuencia Relativa: %{text}<extra></extra>",
        )
    )

    fig2.update_layout(
        title_text=f"Grafo de Opciones de Comandos (Comandos con freq >= {
            MIN_FREQ})",
        height=1400,
        margin=dict(t=50, l=0, r=0, b=0),
    )

    fig2.write_html("grafo_comandos.html")
    print("Grafo Sunburst guardado como 'grafo_comandos.html'")


if __name__ == "__main__":
    HISTORIAL_PATH = "mi_historial.txt"

    try:
        comandos, operadores, jerarquias = process_history(HISTORIAL_PATH)
        print(f"Análisis completado. Comandos únicos procesados: {
              len(comandos)}")
        visualize_data(comandos, operadores, jerarquias)
    except FileNotFoundError:
        print(f"Error: No se encontró el archivo '{HISTORIAL_PATH}'.")
