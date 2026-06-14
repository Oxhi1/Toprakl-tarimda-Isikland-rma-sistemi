"""
Analiz & Gorselleştirme Dashboard
===================================
SQLite veritabanindan isik verisini okur:
    [Zaman serisi grafigi]  [Min/Max/Ort/Varyans paneli]
Tek sayfada tum istatistikler. Ayrica tahmin edilen degerler de eklenir.
"""

import sqlite3
import os
import statistics
from datetime import datetime
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import FancyBboxPatch
import matplotlib.gridspec as gridspec

DB_PATH = os.path.join(os.path.dirname(__file__), "telemetry.db")
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "dashboard.png")


def fetch_telemetry():
    """Isik verilerini veritabanindan cek"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        SELECT received_at, isik
        FROM telemetry
        ORDER BY received_at ASC
    """)
    rows = cur.fetchall()
    conn.close()

    timestamps, isik = [], []
    for r in rows:
        try:
            ts = datetime.strptime(r[0], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            ts = datetime.fromisoformat(r[0].replace("Z", "+00:00").split("+")[0])
        timestamps.append(ts)
        isik.append(r[1])
    return timestamps, isik


def fetch_predictions():
    """LED karar tablosundan tahmin degerlerini cek"""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        SELECT created_at, predicted_isik, led_on
        FROM led_decisions
        ORDER BY created_at ASC
    """)
    rows = cur.fetchall()
    conn.close()

    timestamps, predicted, led_states = [], [], []
    for r in rows:
        try:
            ts = datetime.strptime(r[0], "%Y-%m-%d %H:%M:%S")
        except ValueError:
            ts = datetime.fromisoformat(r[0].replace("Z", "+00:00").split("+")[0])
        timestamps.append(ts)
        predicted.append(r[1])
        led_states.append(bool(r[2]))
    return timestamps, predicted, led_states


def compute_stats(values: list) -> dict:
    if not values:
        return {"min": 0, "max": 0, "ort": 0, "var": 0}
    return {
        "min": min(values),
        "max": max(values),
        "ort": statistics.mean(values),
        "var": statistics.variance(values) if len(values) > 1 else 0,
    }


def draw_stats_panel(ax, stats: dict, unit: str, color: str):
    ax.axis("off")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    box = FancyBboxPatch(
        (0.05, 0.05), 0.9, 0.9,
        boxstyle="round,pad=0.02,rounding_size=0.05",
        linewidth=2, edgecolor=color, facecolor="white",
    )
    ax.add_patch(box)

    labels = [
        ("Min:", f"{stats['min']:.1f} {unit}"),
        ("Max:", f"{stats['max']:.1f} {unit}"),
        ("Ort:", f"{stats['ort']:.1f} {unit}"),
        ("Var:", f"{stats['var']:.1f}"),
    ]
    for (label, value), y in zip(labels, [0.78, 0.58, 0.38, 0.18]):
        ax.text(0.15, y, label, fontsize=13, fontweight="bold",
                verticalalignment="center", color="#333")
        ax.text(0.45, y, value, fontsize=13,
                verticalalignment="center", color=color)


def build_dashboard():
    timestamps, isik = fetch_telemetry()
    pred_ts, predicted, led_states = fetch_predictions()

    if not timestamps:
        print("[Dashboard] Veritabaninda veri yok. Once subscriber calistirin.")
        return

    print(f"[Dashboard] {len(timestamps)} olcum, "
          f"{len(predicted)} tahmin bulundu. Dashboard uretiliyor...")

    # 2 satir x 2 sutun: (gercek isik + stat) / (tahmin + stat)
    fig = plt.figure(figsize=(16, 10), facecolor="#f5f5f5")
    gs = gridspec.GridSpec(2, 2, width_ratios=[3, 1], hspace=0.45, wspace=0.15,
                           left=0.06, right=0.96, top=0.93, bottom=0.07)

    fig.suptitle(
        "Toprakli Tarimda Otonom Isiklandirma — Sensor Analiz Dashboard",
        fontsize=17, fontweight="bold", y=0.97,
    )

    # --- Satir 1: Gercek isik olcumu ---
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.plot(timestamps, isik, color="#f4a261", linewidth=2.2,
             marker="o", markersize=3, markerfacecolor="#f4a261")
    ax1.fill_between(timestamps, isik, alpha=0.15, color="#f4a261")
    ax1.set_title("Isik Olcumu (BH1750) - Zaman Serisi",
                  fontsize=13, fontweight="bold", loc="left", pad=10)
    ax1.set_ylabel("Isik (lux)", fontsize=11)
    ax1.grid(True, linestyle="--", alpha=0.4)
    ax1.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
    plt.setp(ax1.xaxis.get_majorticklabels(), rotation=30, ha="right")
    for spine in ax1.spines.values():
        spine.set_linewidth(1.5)
        spine.set_color("#888")
    ax1.set_facecolor("#fafafa")

    ax1_stats = fig.add_subplot(gs[0, 1])
    draw_stats_panel(ax1_stats, compute_stats(isik), "lux", "#f4a261")

    # --- Satir 2: Tahmin edilen isik ---
    if predicted:
        ax2 = fig.add_subplot(gs[1, 0])
        ax2.plot(pred_ts, predicted, color="#457b9d", linewidth=2.0,
                 marker="s", markersize=4)
        ax2.fill_between(pred_ts, predicted, alpha=0.12, color="#457b9d")

        # LED acik/kapali bolgelerini goster
        for t, on in zip(pred_ts, led_states):
            ax2.axvline(x=t, color="#2a9d8f" if on else "#e76f51",
                        alpha=0.15, linewidth=4)

        ax2.set_title("Tahmin Edilen Isik (LinearRegression) - LED Kararlari",
                      fontsize=13, fontweight="bold", loc="left", pad=10)
        ax2.set_ylabel("Tahmin (lux)", fontsize=11)
        ax2.grid(True, linestyle="--", alpha=0.4)
        ax2.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S"))
        plt.setp(ax2.xaxis.get_majorticklabels(), rotation=30, ha="right")
        for spine in ax2.spines.values():
            spine.set_linewidth(1.5)
            spine.set_color("#888")
        ax2.set_facecolor("#fafafa")

        # Aciklama
        from matplotlib.lines import Line2D
        legend_elements = [
            Line2D([0], [0], color="#2a9d8f", linewidth=6,
                   alpha=0.5, label="LED ACIK"),
            Line2D([0], [0], color="#e76f51", linewidth=6,
                   alpha=0.5, label="LED KAPALI"),
        ]
        ax2.legend(handles=legend_elements, loc="upper right", fontsize=10)

        ax2_stats = fig.add_subplot(gs[1, 1])
        draw_stats_panel(ax2_stats, compute_stats(predicted), "lux", "#457b9d")
    else:
        ax2 = fig.add_subplot(gs[1, :])
        ax2.axis("off")
        ax2.text(0.5, 0.5,
                 "Tahmin verisi yok — 100 olcum birikmesini bekleyin",
                 ha="center", va="center", fontsize=14, color="#888")

    plt.savefig(OUTPUT_PATH, dpi=120, bbox_inches="tight", facecolor="#f5f5f5")
    plt.close()
    print(f"[Dashboard] Kaydedildi: {OUTPUT_PATH}")

    print("\n" + "=" * 60)
    print("OZET ISTATISTIKLER")
    print("=" * 60)
    s = compute_stats(isik)
    print(f"\nIsik (lux):")
    print(f"  Min: {s['min']:.1f}  Max: {s['max']:.1f}  "
          f"Ort: {s['ort']:.1f}  Var: {s['var']:.1f}")
    if predicted:
        sp = compute_stats(predicted)
        led_on_count = sum(led_states)
        print(f"\nTahmin (lux):")
        print(f"  Min: {sp['min']:.1f}  Max: {sp['max']:.1f}  "
              f"Ort: {sp['ort']:.1f}  Var: {sp['var']:.1f}")
        print(f"\nLED Kararlari: {led_on_count} ACIK / "
              f"{len(led_states) - led_on_count} KAPALI")


if __name__ == "__main__":
    build_dashboard()
