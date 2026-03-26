"""
Visualization module for sawmill optimization results.

Produces:
1. Log cross-section maps showing board placement
2. Value recovery comparison (Quantum vs Classical)
3. Waste analysis charts
"""

import os
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
from matplotlib.collections import PatchCollection
from data_generator import Log


OUTPUT_DIR = os.path.join(os.path.dirname(__file__), 'output')
os.makedirs(OUTPUT_DIR, exist_ok=True)


def plot_log_cross_section(log: Log, result: dict, title: str, filename: str):
    """Draw a 2D cross-section of the log showing board placement and defects."""
    fig, ax = plt.subplots(1, 1, figsize=(8, 8))

    # draw log outline (smallest diameter = conservative)
    r = log.diameter_small / 2.0
    log_circle = Circle((0, 0), r, fill=False, edgecolor='saddlebrown',
                         linewidth=3, linestyle='-')
    ax.add_patch(log_circle)

    # outer diameter
    r_large = log.diameter_large / 2.0
    outer = Circle((0, 0), r_large, fill=False, edgecolor='saddlebrown',
                    linewidth=1, linestyle='--', alpha=0.4)
    ax.add_patch(outer)

    # draw defects
    for d in log.defects:
        color = 'red' if d.kind == 'rot' else ('orange' if d.kind == 'knot' else 'gray')
        alpha = 0.3 if d.hidden else 0.6
        defect_circle = Circle((d.x, d.y), d.radius, color=color, alpha=alpha)
        ax.add_patch(defect_circle)

    # draw selected boards
    grade_colors = {'premium': '#2ecc71', 'standard': '#3498db', 'economy': '#f39c12'}
    for b in result['selected_boards']:
        rect = Rectangle(
            (b.cx - b.width / 2.0, b.cy - b.height / 2.0),
            b.width, b.height,
            facecolor=grade_colors.get(b.grade, '#95a5a6'),
            edgecolor='black', linewidth=0.8, alpha=0.7
        )
        ax.add_patch(rect)

    ax.set_xlim(-r_large - 2, r_large + 2)
    ax.set_ylim(-r_large - 2, r_large + 2)
    ax.set_aspect('equal')
    ax.set_title(title, fontsize=14)
    ax.set_xlabel('inches')
    ax.set_ylabel('inches')
    ax.grid(True, alpha=0.3)

    # legend
    from matplotlib.patches import Patch
    legend_elements = [
        Patch(facecolor='#2ecc71', label='Premium'),
        Patch(facecolor='#3498db', label='Standard'),
        Patch(facecolor='#f39c12', label='Economy'),
        Patch(facecolor='red', alpha=0.5, label='Rot defect'),
        Patch(facecolor='orange', alpha=0.5, label='Knot defect'),
    ]
    ax.legend(handles=legend_elements, loc='upper right', fontsize=9)

    path = os.path.join(OUTPUT_DIR, filename)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_value_comparison(classical_results, quantum_results, filename='value_comparison.png'):
    """Bar/line chart comparing value recovery across all logs."""
    fig, axes = plt.subplots(2, 1, figsize=(14, 10))

    n = len(classical_results)
    x = np.arange(n)

    c_values = [r['total_value'] for r in classical_results]
    q_values = [r['total_value'] for r in quantum_results]

    # value comparison
    ax = axes[0]
    width = 0.35
    ax.bar(x - width/2, c_values, width, label='Classical Greedy', color='#e74c3c', alpha=0.8)
    ax.bar(x + width/2, q_values, width, label='QAOA Quantum', color='#2980b9', alpha=0.8)
    ax.set_xlabel('Log Index')
    ax.set_ylabel('Total Value ($)')
    ax.set_title('Value Recovery: Classical vs Quantum')
    ax.legend()
    ax.grid(True, alpha=0.3, axis='y')

    # cumulative advantage
    ax2 = axes[1]
    advantage = [(q - c) / max(c, 0.01) * 100 for c, q in zip(c_values, q_values)]
    colors = ['#2ecc71' if a >= 0 else '#e74c3c' for a in advantage]
    ax2.bar(x, advantage, color=colors, alpha=0.8)
    ax2.axhline(y=0, color='black', linewidth=0.5)
    ax2.set_xlabel('Log Index')
    ax2.set_ylabel('Quantum Advantage (%)')
    ax2.set_title('Per-Log Quantum vs Classical Advantage')
    ax2.grid(True, alpha=0.3, axis='y')

    path = os.path.join(OUTPUT_DIR, filename)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_waste_analysis(classical_results, quantum_results, filename='waste_analysis.png'):
    """Waste comparison chart."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))

    c_waste = [r['waste_fraction'] * 100 for r in classical_results]
    q_waste = [r['waste_fraction'] * 100 for r in quantum_results]

    # distribution
    ax = axes[0]
    ax.hist(c_waste, bins=15, alpha=0.6, color='#e74c3c', label='Classical', edgecolor='black')
    ax.hist(q_waste, bins=15, alpha=0.6, color='#2980b9', label='Quantum', edgecolor='black')
    ax.set_xlabel('Waste %')
    ax.set_ylabel('Frequency')
    ax.set_title('Waste Distribution')
    ax.legend()
    ax.grid(True, alpha=0.3)

    # scatter: waste vs defect discoveries
    ax2 = axes[1]
    c_defects = [r['defect_discoveries'] for r in classical_results]
    q_defects = [r['defect_discoveries'] for r in quantum_results]
    ax2.scatter(c_defects, c_waste, color='#e74c3c', alpha=0.6, label='Classical', s=50)
    ax2.scatter(q_defects, q_waste, color='#2980b9', alpha=0.6, label='Quantum', s=50)
    ax2.set_xlabel('Defect Discoveries')
    ax2.set_ylabel('Waste %')
    ax2.set_title('Waste vs Hidden Defects Encountered')
    ax2.legend()
    ax2.grid(True, alpha=0.3)

    path = os.path.join(OUTPUT_DIR, filename)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def plot_timing_comparison(classical_results, quantum_results, filename='timing.png'):
    """Solve time comparison."""
    fig, ax = plt.subplots(figsize=(10, 5))

    n = len(classical_results)
    x = np.arange(n)
    c_times = [r['solve_time'] for r in classical_results]
    q_times = [r['solve_time'] for r in quantum_results]

    ax.semilogy(x, c_times, 'o-', color='#e74c3c', label='Classical', markersize=4)
    ax.semilogy(x, q_times, 's-', color='#2980b9', label='Quantum (simulated)', markersize=4)
    ax.set_xlabel('Log Index')
    ax.set_ylabel('Solve Time (s, log scale)')
    ax.set_title('Computation Time Comparison')
    ax.legend()
    ax.grid(True, alpha=0.3)

    path = os.path.join(OUTPUT_DIR, filename)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def generate_all_plots(logs, classical_results, quantum_results):
    """Generate all visualization outputs."""
    paths = []

    # cross-section maps for first 3 logs
    for i in range(min(3, len(logs))):
        p1 = plot_log_cross_section(
            logs[i], classical_results[i],
            f'Log {i+1} — Classical Greedy', f'log_{i+1}_classical.png'
        )
        p2 = plot_log_cross_section(
            logs[i], quantum_results[i],
            f'Log {i+1} — QAOA Quantum', f'log_{i+1}_quantum.png'
        )
        paths.extend([p1, p2])

    # aggregate charts
    paths.append(plot_value_comparison(classical_results, quantum_results))
    paths.append(plot_waste_analysis(classical_results, quantum_results))
    paths.append(plot_timing_comparison(classical_results, quantum_results))

    return paths
