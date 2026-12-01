import math
import random
from typing import Any


def _round_sig(val: float, digits: int = 3) -> float:
    if val == 0:
        return 0.0
    return round(val, digits)


def _svg_control_loop(gr_label: str = "G_R(s)", gs_label: str = "G_S(s)") -> str:
    return (
        f'<svg viewBox="0 0 560 150" xmlns="http://www.w3.org/2000/svg" style="max-width:100%;height:auto;">'
        '<defs><marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
        '<path d="M 0 1 L 10 5 L 0 9 z" fill="#0f172a"/></marker></defs>'
        '<line x1="20" y1="50" x2="105" y2="50" stroke="#0f172a" stroke-width="2" marker-end="url(#arr)"/>'
        '<text x="30" y="42" font-size="13" font-family="sans-serif" fill="#0f172a">w(t)</text>'
        '<circle cx="125" cy="50" r="14" fill="#fff" stroke="#0f172a" stroke-width="2"/>'
        '<text x="103" y="44" font-size="12" fill="#0f172a">+</text>'
        '<text x="131" y="76" font-size="14" fill="#d93025" font-weight="bold">−</text>'
        '<line x1="139" y1="50" x2="205" y2="50" stroke="#0f172a" stroke-width="2" marker-end="url(#arr)"/>'
        '<text x="158" y="42" font-size="13" font-family="sans-serif" fill="#0f172a">e(t)</text>'
        '<rect x="210" y="30" width="95" height="40" rx="4" fill="#e7f3f5" stroke="#0073a5" stroke-width="2"/>'
        f'<text x="257" y="55" text-anchor="middle" font-size="13" font-weight="bold" fill="#0f172a">{gr_label}</text>'
        '<line x1="305" y1="50" x2="360" y2="50" stroke="#0f172a" stroke-width="2" marker-end="url(#arr)"/>'
        '<text x="320" y="42" font-size="13" font-family="sans-serif" fill="#0f172a">u(t)</text>'
        '<rect x="365" y="30" width="100" height="40" rx="4" fill="#e7f3f5" stroke="#0073a5" stroke-width="2"/>'
        f'<text x="415" y="55" text-anchor="middle" font-size="13" font-weight="bold" fill="#0f172a">{gs_label}</text>'
        '<line x1="465" y1="50" x2="540" y2="50" stroke="#0f172a" stroke-width="2" marker-end="url(#arr)"/>'
        '<text x="505" y="42" font-size="13" font-family="sans-serif" fill="#0f172a">y(t)</text>'
        '<circle cx="495" cy="50" r="3" fill="#0f172a"/>'
        '<polyline points="495,50 495,120 125,120 125,68" fill="none" stroke="#0f172a" stroke-width="2" marker-end="url(#arr)"/>'
        '<text x="310" y="136" text-anchor="middle" font-size="12" fill="#475569">Einheitsrückführung (H(s) = 1)</text>'
        '</svg>'
    )


def _svg_voltage_divider(r_v: int, r_s: int, u_0: float) -> str:
    return (
        '<svg viewBox="0 0 420 175" xmlns="http://www.w3.org/2000/svg" style="max-width:100%;height:auto;">'
        '<line x1="80" y1="25" x2="220" y2="25" stroke="#0f172a" stroke-width="2"/>'
        '<line x1="80" y1="150" x2="320" y2="150" stroke="#0f172a" stroke-width="2"/>'
        '<line x1="80" y1="25" x2="80" y2="150" stroke="#0f172a" stroke-width="2"/>'
        f'<text x="30" y="92" font-size="13" font-weight="bold" fill="#0073a5">U₀={u_0}V</text>'
        '<line x1="220" y1="25" x2="220" y2="42" stroke="#0f172a" stroke-width="2"/>'
        '<rect x="206" y="42" width="28" height="36" fill="#fff" stroke="#0f172a" stroke-width="2"/>'
        f'<text x="242" y="65" font-size="12" fill="#0f172a">R_v = {r_v} Ω</text>'
        '<line x1="220" y1="78" x2="220" y2="96" stroke="#0f172a" stroke-width="2"/>'
        '<rect x="206" y="96" width="28" height="36" fill="#e7f3f5" stroke="#0073a5" stroke-width="2"/>'
        f'<text x="242" y="118" font-size="12" fill="#0f172a">R_s = {r_s} Ω</text>'
        '<line x1="220" y1="132" x2="220" y2="150" stroke="#0f172a" stroke-width="2"/>'
        '<circle cx="220" cy="87" r="3" fill="#0f172a"/>'
        '<line x1="220" y1="87" x2="320" y2="87" stroke="#0f172a" stroke-width="2"/>'
        '<circle cx="320" cy="87" r="3.5" fill="#fff" stroke="#0f172a" stroke-width="2"/>'
        '<circle cx="320" cy="150" r="3.5" fill="#fff" stroke="#0f172a" stroke-width="2"/>'
        '<line x1="345" y1="92" x2="345" y2="145" stroke="#d93025" stroke-width="1.8"/>'
        '<text x="355" y="122" font-size="13" font-weight="bold" fill="#d93025">u_s</text>'
        '</svg>'
    )


def _svg_dms_bridge() -> str:
    return (
        '<svg viewBox="0 0 420 185" xmlns="http://www.w3.org/2000/svg" style="max-width:100%;height:auto;">'
        '<polygon points="210,20 310,92 210,164 110,92" fill="none" stroke="#0f172a" stroke-width="2"/>'
        '<rect x="142" y="42" width="32" height="18" transform="rotate(-36 158 51)" fill="#e7f3f5" stroke="#0073a5" stroke-width="2"/>'
        '<text x="112" y="42" font-size="12" font-weight="bold" fill="#0073a5">R₁ + ΔR (DMS)</text>'
        '<rect x="246" y="42" width="32" height="18" transform="rotate(36 262 51)" fill="#fff" stroke="#0f172a" stroke-width="2"/>'
        '<text x="275" y="42" font-size="12" fill="#0f172a">R₂</text>'
        '<rect x="142" y="122" width="32" height="18" transform="rotate(36 158 131)" fill="#fff" stroke="#0f172a" stroke-width="2"/>'
        '<text x="132" y="152" font-size="12" fill="#0f172a">R₄</text>'
        '<rect x="246" y="122" width="32" height="18" transform="rotate(-36 262 131)" fill="#fff" stroke="#0f172a" stroke-width="2"/>'
        '<text x="275" y="152" font-size="12" fill="#0f172a">R₃</text>'
        '<line x1="110" y1="92" x2="310" y2="92" stroke="#d93025" stroke-width="1.8" stroke-dasharray="4 3"/>'
        '<circle cx="210" cy="92" r="14" fill="#fff" stroke="#d93025" stroke-width="2"/>'
        '<text x="210" y="96" text-anchor="middle" font-size="11" font-weight="bold" fill="#d93025">U_d</text>'
        '<text x="210" y="14" text-anchor="middle" font-size="12" font-weight="bold" fill="#0f172a">+U₀</text>'
        '<text x="210" y="180" text-anchor="middle" font-size="12" font-weight="bold" fill="#0f172a">GND</text>'
        '</svg>'
    )


def _svg_pt1_step(k_p: float, t_1: float) -> str:
    return (
        '<svg viewBox="0 0 440 165" xmlns="http://www.w3.org/2000/svg" style="max-width:100%;height:auto;">'
        '<line x1="45" y1="135" x2="410" y2="135" stroke="#0f172a" stroke-width="1.8"/>'
        '<line x1="45" y1="135" x2="45" y2="15" stroke="#0f172a" stroke-width="1.8"/>'
        '<line x1="45" y1="35" x2="395" y2="35" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="5 4"/>'
        '<text x="12" y="39" font-size="11" fill="#475569">y(∞)</text>'
        '<path d="M 45 135 Q 110 55, 220 40 T 395 35" fill="none" stroke="#0073a5" stroke-width="2.5"/>'
        '<line x1="45" y1="135" x2="145" y2="35" stroke="#d93025" stroke-width="1.5" stroke-dasharray="4 3"/>'
        '<line x1="145" y1="35" x2="145" y2="135" stroke="#94a3b8" stroke-width="1.2" stroke-dasharray="3 3"/>'
        f'<text x="145" y="152" text-anchor="middle" font-size="12" font-weight="bold" fill="#d93025">T₁ = {t_1} s</text>'
        '<text x="260" y="75" font-size="11" fill="#0073a5">63,2 % bei t = T₁</text>'
        f'<text x="320" y="25" font-size="11" fill="#0f172a">K_P = {k_p}</text>'
        '<text x="415" y="139" font-size="12" fill="#0f172a">t</text>'
        '<text x="36" y="16" font-size="12" fill="#0f172a">y(t)</text>'
        '</svg>'
    )


def _mt_temp_conversion(idx: int) -> dict[str, Any]:
    kelvin = random.choice([124, 215, 293, 310, 373, 428, 77, 195])
    celsius = round(kelvin - 273.15, 2)
    return {
        "id": f"q{idx}",
        "type": "calculated",
        "title": "Temperatureinheiten umrechnen",
        "topic": "Einheiten & Grundlagen",
        "points": 1.0,
        "prompt_md": f"Rechnen Sie die absolute Temperatur $T = {kelvin}\\,\\text{{K}}$ in Grad Celsius ($^\\circ\\text{{C}}$) um.",
        "hint_1": "Verwenden Sie die Beziehung $T\\,[^\\circ\\text{C}] = T\\,[\\text{K}] - 273{,}15$.",
        "hint_2": f"Rechnen Sie ${kelvin} - 273{{,}}15$.",
        "solution_md": f"$$\\vartheta = {kelvin}\\,\\text{{K}} - 273{{,}}15 = {celsius}\\,^\\circ\\text{{C}}$$",
        "params": {"T_K": kelvin},
        "config": {
            "expected_value": celsius,
            "expected_unit": "°C",
            "units": [],
            "tolerance_rel": 0.01,
            "tolerance_abs": 0.2,
        },
    }


def _mt_adc_burden(idx: int) -> dict[str, Any]:
    i_max_ma = random.choice([20, 20, 24])
    r_b = random.choice([120, 150, 220, 250, 470])
    u_mv = i_max_ma * r_b
    return {
        "id": f"q{idx}",
        "type": "calculated",
        "title": "Bürdenwiderstand am AD-Wandler",
        "topic": "AD-Wandler & Signalerfassung",
        "points": 2.0,
        "prompt_md": (
            f"Ein Stromsignal mit $I_{{\\max}} = {i_max_ma}\\,\\text{{mA}}$ wird über einen Bürdenwiderstand "
            f"$R_B = {r_b}\\,\\Omega$ an einem AD-Wandler gemessen. Welche maximale Spannung $U_{{\\max}}$ fällt über $R_B$ ab?"
        ),
        "hint_1": "Nutzen Sie das Ohmsche Gesetz $U = R_B \\cdot I$.",
        "hint_2": "Achten Sie auf die Einheit: $\\text{mA} \\cdot \\Omega = \\text{mV}$.",
        "solution_md": f"$$U_{{\\max}} = R_B \\cdot I_{{\\max}} = {r_b}\\,\\Omega \\cdot {i_max_ma}\\,\\text{{mA}} = {u_mv}\\,\\text{{mV}} = {u_mv/1000:.3f}\\,\\text{{V}}$$",
        "params": {"I_max_mA": i_max_ma, "R_B": r_b},
        "config": {
            "expected_value": float(u_mv),
            "expected_unit": "mV",
            "units": [
                {"label": "V", "factor": 1000.0},
                {"label": "mV", "factor": 1.0},
            ],
            "tolerance_rel": 0.02,
        },
    }


def _mt_voltage_divider_sensitivity(idx: int) -> dict[str, Any]:
    u_0 = random.choice([5.0, 10.0, 12.0])
    r_v = random.choice([1000, 2000, 4700])
    r_s = random.choice([1000, 1500, 2200, 3300])
    # u_s(R_s) = U_0 * R_s / (R_v + R_s)
    # du_s / dR_s = U_0 * R_v / (R_v + R_s)^2  [in V/Ohm], in mV/Ohm * 1000
    e_v_per_ohm = (u_0 * r_v) / ((r_v + r_s) ** 2)
    e_mv_per_ohm = round(e_v_per_ohm * 1000.0, 4)
    return {
        "id": f"q{idx}",
        "type": "calculated",
        "title": "Empfindlichkeit eines Spannungsteilers",
        "topic": "Sensorkennlinie & Empfindlichkeit",
        "points": 3.0,
        "prompt_md": (
            f"Ein resistiver Sensor $R_s = {r_s}\\,\\Omega$ liegt in einem unbelasteten Spannungsteiler mit "
            f"Vorwiderstand $R_v = {r_v}\\,\\Omega$ an $U_0 = {u_0}\\,\\text{{V}}$. "
            "Berechnen Sie die Empfindlichkeit $E = \\frac{\\partial u_s}{\\partial R_s}$ im Arbeitspunkt."
        ),
        "hint_1": "Stellen Sie zuerst $u_s(R_s) = U_0 \\cdot \\frac{R_s}{R_v + R_s}$ auf und leiten Sie nach $R_s$ ab.",
        "hint_2": "Quotientenregel: $E = U_0 \\cdot \\frac{R_v}{(R_v + R_s)^2}$.",
        "solution_md": (
            f"$$u_s(R_s) = U_0 \\frac{{R_s}}{{R_v + R_s}} \\Rightarrow E = \\frac{{\\partial u_s}}{{\\partial R_s}} "
            f"= U_0 \\frac{{R_v}}{{(R_v + R_s)^2}} = {u_0}\\,\\text{{V}} \\cdot \\frac{{{r_v}}}{{({r_v}+{r_s})^2}} "
            f"= {e_mv_per_ohm}\\,\\frac{{\\text{{mV}}}}{{\\Omega}}$$"
        ),
        "params": {"U_0": u_0, "R_v": r_v, "R_s": r_s},
        "diagram_svg": _svg_voltage_divider(r_v, r_s, u_0),
        "diagram_caption": "Abb.: Unbelasteter Spannungsteiler mit resistivem Sensor R_s",
        "config": {
            "expected_value": e_mv_per_ohm,
            "expected_unit": "mV/Ω",
            "units": [
                {"label": "V/Ω", "factor": 1000.0},
                {"label": "mV/Ω", "factor": 1.0},
            ],
            "tolerance_rel": 0.03,
        },
    }


def _mt_relative_error(idx: int) -> dict[str, Any]:
    x_true = random.choice([50.0, 80.0, 120.0, 200.0, 250.0])
    delta = random.choice([1.2, 1.5, 2.4, 3.0, 4.5])
    x_meas = round(x_true + random.choice([-1, 1]) * delta, 2)
    rel_pct = round((abs(x_meas - x_true) / x_true) * 100.0, 3)
    return {
        "id": f"q{idx}",
        "type": "calculated",
        "title": "Relativer Messfehler",
        "topic": "Fehlerrechnung",
        "points": 2.0,
        "prompt_md": (
            f"Bei einer Messung wird der Messwert $x_a = {x_meas}$ angezeigt, während der wahre Wert "
            f"$x_w = {x_true}$ beträgt. Berechnen Sie den Betrag des relativen Messfehlers $f_r$."
        ),
        "hint_1": "Formel: $f_r = \\frac{|x_a - x_w|}{x_w}$.",
        "hint_2": "Für die Angabe in $\\%$ multiplizieren Sie den Wert mit $100$.",
        "solution_md": f"$$f_r = \\frac{{|{x_meas} - {x_true}|}}{{{x_true}}} = {rel_pct/100:.5f} = {rel_pct}\\,\\%$$",
        "params": {"x_a": x_meas, "x_w": x_true},
        "config": {
            "expected_value": rel_pct,
            "expected_unit": "%",
            "units": [
                {"label": "[1]", "factor": 100.0},
                {"label": "%", "factor": 1.0},
            ],
            "tolerance_rel": 0.02,
        },
    }


def _mt_dms_quarter_bridge(idx: int) -> dict[str, Any]:
    k_factor = random.choice([2.0, 2.05, 2.1])
    u_0 = random.choice([5.0, 10.0])
    u_err_uv = random.choice([15, 25, 40, 50])
    # Quarter bridge: U_d / U_0 = (1/4) * k * eps => eps = 4 * (U_d / U_0) / k
    eps_um_m = round((4.0 * (u_err_uv * 1e-6 / u_0) / k_factor) * 1e6, 3)
    return {
        "id": f"q{idx}",
        "type": "calculated",
        "title": "DMS-Viertelbrücke: Absolute Fehlergrenze",
        "topic": "Dehnungsmessstreifen (DMS)",
        "points": 3.0,
        "prompt_md": (
            f"Eine DMS-Viertelbrücke ($k = {k_factor}$, Brückenspeisespannung $U_0 = {u_0}\\,\\text{{V}}$) "
            f"wird an einem Messverstärker mit einer maximalen Spannungsabweichung von $\\Delta U_d = {u_err_uv}\\,\\mu\\text{{V}}$ "
            "betrieben. Wie groß ist die resultierende absolute Dehnungs-Fehlergrenze $\\Delta \\varepsilon$?"
        ),
        "hint_1": "Brückengleichung Viertelbrücke: $\\frac{U_d}{U_0} \\approx \\frac{1}{4} \\cdot k \\cdot \\varepsilon$.",
        "hint_2": "Stellen Sie nach $\\Delta\\varepsilon = \\frac{4 \\cdot \\Delta U_d}{k \\cdot U_0}$ um.",
        "solution_md": (
            f"$$\\Delta\\varepsilon = \\frac{{4 \\cdot {u_err_uv}\\,\\mu\\text{{V}}}}{{{k_factor} \\cdot {u_0}\\,\\text{{V}}}} "
            f"= {eps_um_m}\\,\\mu\\text{{m}}/\\text{{m}}$$"
        ),
        "params": {"k": k_factor, "U_0": u_0, "dU_uV": u_err_uv},
        "diagram_svg": _svg_dms_bridge(),
        "diagram_caption": "Abb.: Wheatstonesche Viertelbrücke mit aktivem DMS (R₁ + ΔR)",
        "config": {
            "expected_value": eps_um_m,
            "expected_unit": "µm/m",
            "units": [
                {"label": "m/m", "factor": 1e6},
                {"label": "mm/m", "factor": 1000.0},
                {"label": "µm/m", "factor": 1.0},
            ],
            "tolerance_rel": 0.03,
        },
    }


def _mt_current_loop(idx: int) -> dict[str, Any]:
    p_max = random.choice([10, 16, 25, 40])
    p_meas = round(p_max * random.choice([0.25, 0.35, 0.6, 0.75]), 2)
    i_ma = round(4.0 + 16.0 * (p_meas / p_max), 3)
    return {
        "id": f"q{idx}",
        "type": "calculated",
        "title": "4..20 mA Stromschnittstelle (Drucktransmitter)",
        "topic": "Industrielle Messumformer",
        "points": 2.0,
        "prompt_md": (
            f"Ein Drucktransmitter mit Messbereich $0 \\dots {p_max}\\,\\text{{bar}}$ gibt ein lineares Einheitssignal "
            f"$4 \\dots 20\\,\\text{{mA}}$ aus. Welcher Ausgangsstrom $I$ stellt sich bei $p = {p_meas}\\,\\text{{bar}}$ ein?"
        ),
        "hint_1": "Der Nullpunkt ($0\\,\\text{bar}$) entspricht $4\\,\\text{mA}$, der Messspanne entspricht $\\Delta I = 16\\,\\text{mA}$.",
        "hint_2": "$I = 4\\,\\text{mA} + 16\\,\\text{mA} \\cdot \\frac{p}{p_{\\max}}$.",
        "solution_md": f"$$I = 4\\,\\text{{mA}} + 16\\,\\text{{mA}} \\cdot \\frac{{{p_meas}}}{{{p_max}}} = {i_ma}\\,\\text{{mA}}$$",
        "params": {"p_max": p_max, "p": p_meas},
        "config": {
            "expected_value": i_ma,
            "expected_unit": "mA",
            "units": [
                {"label": "mA", "factor": 1.0},
                {"label": "A", "factor": 1000.0},
            ],
            "tolerance_rel": 0.015,
        },
    }


def _rt_pt1_gain_timeconst(idx: int) -> dict[str, Any]:
    k_p = random.choice([1.5, 2.0, 2.5, 4.0, 5.0])
    t_1 = random.choice([0.2, 0.5, 1.0, 2.0, 4.0])
    u_step = random.choice([2.0, 3.0, 5.0])
    y_inf = round(k_p * u_step, 3)
    return {
        "id": f"q{idx}",
        "type": "calculated",
        "title": "PT1-Glied: Stationärer Endwert & +1 im Nenner",
        "topic": "PT1-Glied & Zeitverhalten",
        "points": 2.0,
        "prompt_md": (
            f"Ein PT1-Übertragungsglied besitzt die Übertragungsfunktion "
            f"$$G(s) = \\frac{{{k_p}}}{{{t_1}\\,s + 1}}$$ "
            f"Am Eingang wird zum Zeitpunkt $t = 0$ ein Sprung der Höhe $u_0 = {u_step}$ angelegt. "
            "Berechnen Sie den stationären Endwert $y(\\infty)$."
        ),
        "hint_1": "Wenden Sie den Endwertsatz der Laplace-Transformation an: $y(\\infty) = \\lim_{s\\to 0} s \\cdot G(s) \\cdot \\frac{u_0}{s}$.",
        "hint_2": "Durch die $+1$ im Nenner gilt $G(0) = K_P$, also $y(\\infty) = K_P \\cdot u_0$.",
        "solution_md": f"$$y(\\infty) = G(0) \\cdot u_0 = {k_p} \\cdot {u_step} = {y_inf}$$",
        "params": {"K_P": k_p, "T_1": t_1, "u_0": u_step},
        "diagram_svg": _svg_pt1_step(k_p, t_1),
        "diagram_caption": "Abb.: Prinzipielle Sprungantwort eines PT1-Übertragungsglieds",
        "config": {
            "expected_value": y_inf,
            "expected_unit": "[1]",
            "units": [],
            "tolerance_rel": 0.02,
        },
    }


def _rt_closed_loop_dc_gain(idx: int) -> dict[str, Any]:
    k_r = random.choice([2.0, 3.0, 4.0, 5.0])
    k_s = random.choice([1.0, 2.0, 2.5])
    # Standard unity feedback P-controller: G_w(0) = (K_R*K_S) / (1 + K_R*K_S)
    k_o = k_r * k_s
    y_inf = round(k_o / (1.0 + k_o), 4)
    return {
        "id": f"q{idx}",
        "type": "calculated",
        "title": "Führungsübertragungsfunktion & bleibende Regeldifferenz",
        "topic": "Standardregelkreis & P-Regler",
        "points": 3.0,
        "prompt_md": (
            f"Ein Standardregelkreis (Einheitsrückführung) besteht aus einem P-Regler mit $K_R = {k_r}$ "
            f"und einer PT1-Strecke mit statischer Verstärkung $K_S = {k_s}$ ($G_S(s) = \\frac{{{k_s}}}{{2s + 1}}$). "
            "Welchen stationären Endwert $y(\\infty)$ erreicht die Regelgröße bei einem Einheitssprung $w(t) = \\sigma(t)$?"
        ),
        "hint_1": "Führungsübertragungsfunktion: $G_w(s) = \\frac{G_R(s) G_S(s)}{1 + G_R(s) G_S(s)}$.",
        "hint_2": "Für $s \\to 0$ gilt $y(\\infty) = \\frac{K_R \\cdot K_S}{1 + K_R \\cdot K_S}$.",
        "solution_md": (
            f"$$y(\\infty) = \\frac{{{k_r} \\cdot {k_s}}}{{1 + {k_r} \\cdot {k_s}}} "
            f"= \\frac{{{k_o}}}{{{1+k_o}}} = {y_inf}$$"
        ),
        "params": {"K_R": k_r, "K_S": k_s},
        "diagram_svg": _svg_control_loop(f"K_R = {k_r}", f"{k_s} / (2s+1)"),
        "diagram_caption": "Abb.: Blockschaltbild des Standardregelkreises mit Einheitsrückführung",
        "config": {
            "expected_value": y_inf,
            "expected_unit": "[1]",
            "units": [],
            "tolerance_rel": 0.02,
        },
    }


def _rt_cutoff_freq(idx: int) -> dict[str, Any]:
    t_1 = random.choice([0.01, 0.02, 0.05, 0.1, 0.5])
    omega_g = round(1.0 / t_1, 3)
    f_g = round(omega_g / (2.0 * math.pi), 3)
    return {
        "id": f"q{idx}",
        "type": "calculated",
        "title": "Eckfrequenz / Grenzfrequenz eines PT1-Glieds",
        "topic": "Frequenzgang & Bode-Diagramm",
        "points": 2.0,
        "prompt_md": (
            f"Ein PT1-Glied hat die Zeitkonstante $T_1 = {t_1}\\,\\text{{s}}$. "
            "Berechnen Sie die 3-dB-Grenzfrequenz $f_g$ in Hertz ($\\text{Hz}$)."
        ),
        "hint_1": "Die Knick-Kreisfrequenz liegt bei $\\omega_g = \\frac{1}{T_1}$.",
        "hint_2": "Rechnen Sie mit $f_g = \\frac{\\omega_g}{2\\pi} = \\frac{1}{2\\pi T_1}$ um.",
        "solution_md": f"$$\\omega_g = \\frac{{1}}{{{t_1}\\,\\text{{s}}}} = {omega_g}\\,\\text{{s}}^{{-1}} \\Rightarrow f_g = \\frac{{{omega_g}}}{{2\\pi}} = {f_g}\\,\\text{{Hz}}$$",
        "params": {"T_1": t_1},
        "config": {
            "expected_value": f_g,
            "expected_unit": "Hz",
            "units": [
                {"label": "Hz", "factor": 1.0},
                {"label": "kHz", "factor": 1000.0},
                {"label": "rad/s", "factor": 1.0 / (2.0 * math.pi)},
            ],
            "tolerance_rel": 0.03,
        },
    }


def _bode_ddmarker(idx: int, subject_hint: str) -> dict[str, Any]:
    f_g = random.choice([10, 20, 50, 100, 200, 500])
    return {
        "id": f"q{idx}",
        "type": "ddmarker",
        "title": "Grenzfrequenz im Bode-Diagramm markieren",
        "topic": "Frequenzgang & Bode-Diagramm",
        "points": 2.0,
        "prompt_md": (
            f"Markieren Sie im dargestellten Bode-Diagramm eines Tiefpasses / PT1-Systems ($f_g = {f_g}\\,\\text{{Hz}}$ nicht ablesen, sondern anhand von $-3\\,\\text{{dB}}$ bzw. $-45^\\circ$ bestimmen!) "
            "die **Grenzfrequenz** im Amplituden- oder Phasengang, indem Sie den Marker **Grenzfrequenz** auf die Kurve ziehen oder direkt klicken."
        ),
        "hint_1": "Beim PT1-System fällt die Amplitude bei der Grenzfrequenz $f_g$ auf $-3\\,\\text{dB}$ ab.",
        "hint_2": "Die Phase beträgt bei der Grenzfrequenz genau $-45^\\circ$.",
        "solution_md": f"Die 3-dB-Grenzfrequenz liegt bei $f_g = {f_g}\\,\\text{{Hz}}$ (Amplitudengang $-3\\,\\text{{dB}}$, Phasengang $-45^\\circ$).",
        "params": {"f_g": f_g},
        "config": {
            "plot_type": "bode",
            "f_g": f_g,
            "f_min": 1.0,
            "f_max": 10000.0,
            "markers": [
                {
                    "id": "cutoff",
                    "label": "Grenzfrequenz",
                    "target_f": f_g,
                    "tol_decades": 0.22,
                }
            ],
        },
    }


def _multichoice_rt(idx: int) -> dict[str, Any]:
    return {
        "id": f"q{idx}",
        "type": "multichoice",
        "title": "Eigenschaften von Reglern und Übertragungsgliedern",
        "topic": "Reglertypen & Stabilität",
        "points": 2.0,
        "prompt_md": "Welche der folgenden Aussagen zu klassischen Reglern und Übertragungsgliedern treffen zu? *(Mehrere Antworten können richtig sein.)*",
        "hint_1": "Prüfen Sie jeweils das Stationärverhalten (I-Anteil) und die Stabilität.",
        "hint_2": "Ein I-Anteil eliminiert die bleibende Regeldifferenz bei sprungförmiger Führungsgröße.",
        "solution_md": (
            "Richtig sind **a, c, e, f**: Ein I-Anteil verhindert bleibende Regelabweichungen bei Sprüngen, ein reiner P-Regler reagiert unverzögert, "
            "und bei einem PT1-Glied zeigt die Tangente bei $t=0$ auf die Zeitkonstante $T_1$ (und bei $t=T_1$ sind ca. $63{,}2\\,\\%$ des Endwerts erreicht)."
        ),
        "params": {},
        "config": {
            "multi": True,
            "options": [
                {"id": "a", "text": "Ein PI-Regler beseitigt im stabilen Regelkreis eine bleibende Regeldifferenz bei Sprung der Führungsgröße."},
                {"id": "b", "text": "Ein reiner P-Regler hat immer eine bleibende Regeldifferenz von Null."},
                {"id": "c", "text": "Bei einem PT1-Glied beträgt die Sprungantwort nach $t = T_1$ etwa $63{,}2\\,\\%$ des Endwerts."},
                {"id": "d", "text": "Ein reales D-Glied verstärkt tiefe Frequenzen unendlich stark."},
                {"id": "e", "text": "Die $+1$ im normierten PT1-Nenner $(T_1 s + 1)$ sorgt dafür, dass $K_P$ direkt der statischen Verstärkung $G(0)$ entspricht."},
                {"id": "f", "text": "Alle Pole der Führungsübertragungsfunktion müssen für asymptotische Stabilität in der linken offenen $s$-Halbebene liegen."},
                {"id": "g", "text": "Ein reines Totzeitglied dreht die Phase unabhängig von der Frequenz immer um exakt $-90^\\circ$."},
                {"id": "h", "text": "Das Nyquist-Kriterium lässt sich nur auf Systeme ohne Rückführung anwenden."},
            ],
            "correct_ids": ["a", "c", "e", "f"],
        },
    }


def _multichoice_mt(idx: int) -> dict[str, Any]:
    return {
        "id": f"q{idx}",
        "type": "multichoice",
        "title": "Messabweichungen und Signalkonditionierung",
        "topic": "Fehlerrechnung & Messkette",
        "points": 2.0,
        "prompt_md": "Welche Aussagen zur Messtechnik treffen zu? *(Mehrere Antworten können richtig sein.)*",
        "hint_1": "Unterscheiden Sie zwischen systematischen und zufälligen Abweichungen sowie Strom- vs. Spannungssignalen.",
        "hint_2": "Die 4..20 mA Stromschleife ermöglicht Drahtbrucherkennung und ist unempfindlich gegenüber Leitungswiderständen.",
        "solution_md": "Richtig sind **a, b, d, f**.",
        "params": {},
        "config": {
            "multi": True,
            "options": [
                {"id": "a", "text": "Systematische Messabweichungen sind prinzipiell korrigierbar, wenn Ursache und Größe bekannt sind."},
                {"id": "b", "text": "Eine $4\\dots 20\\,\\text{mA}$-Stromschnittstelle ermöglicht die Erkennung eines Kabelbruchs ($I = 0\\,\\text{mA}$)."},
                {"id": "c", "text": "Ein idealer Spannungsmesser besitzt einen Innenwiderstand von $R_i = 0\\,\\Omega$."},
                {"id": "d", "text": "Die Standardabweichung quantifiziert die Streuung zufälliger Messabweichungen."},
                {"id": "e", "text": "Durch eine Viertelbrücke werden Temperatureinflüsse am aktiven DMS vollständig kompensiert."},
                {"id": "f", "text": "Das Nyquist-Shannon-Abtasttheorem fordert $f_{\\text{Abtast}} > 2 \\cdot f_{\\max}$ zur Vermeidung von Aliasing."},
                {"id": "g", "text": "Relative Fehler werden stets in der Einheit $\\text{V}/\\Omega$ angegeben."},
                {"id": "h", "text": "Quantisierungsrauschen tritt ausschließlich bei analogen Zeigerinstrumenten auf."},
            ],
            "correct_ids": ["a", "b", "d", "f"],
        },
    }


def _ordering_rt(idx: int) -> dict[str, Any]:
    correct = [
        "1. Messglied erfasst die Regelgröße y(t)",
        "2. Vergleichsstelle bildet Regeldifferenz e(t) = w(t) - y(t)",
        "3. Regler berechnet Stellgröße u(t) aus e(t)",
        "4. Stellglied wirkt auf den Massen-/Energiefluss ein",
        "5. Regelstrecke reagiert mit neuem Ausgang y(t)",
        "6. Rückführung schließt den Wirkungskreislauf",
    ]
    shuffled = list(correct)
    random.shuffle(shuffled)
    if shuffled == correct:
        shuffled[0], shuffled[-1] = shuffled[-1], shuffled[0]
    return {
        "id": f"q{idx}",
        "type": "ordering",
        "title": "Wirkungskette im geschlossenen Regelkreis ordnen",
        "topic": "Standardregelkreis & Struktur",
        "points": 2.0,
        "prompt_md": "Bringen Sie die Schritte der Wirkungskette in einem Standardregelkreis in die korrekte Reihenfolge (von oben nach unten).",
        "hint_1": "Beginnen Sie bei der Erfassung der Regelgröße und enden Sie bei der Rückführung.",
        "hint_2": "Reihenfolge: Messen → Vergleichen → Regeln → Stellen → Strecke → Rückführen.",
        "solution_md": "Korrekte Reihenfolge:\n" + "\n".join(f"- {c}" for c in correct),
        "params": {},
        "config": {
            "items": shuffled,
            "correct_order": correct,
        },
    }


def _ordering_mt(idx: int) -> dict[str, Any]:
    correct = [
        "Physikalische Messgröße (z. B. Druck, Dehnung)",
        "Sensor / Aufnehmer (Umwandlung in elektr. Größe)",
        "Messverstärker / Brückenschaltung (Signalkonditionierung)",
        "Anti-Aliasing-Tiefpassfilter",
        "Sample-and-Hold & AD-Wandler (Digitalisierung)",
        "Digitale Auswertung / Anzeige",
    ]
    shuffled = list(correct)
    random.shuffle(shuffled)
    if shuffled == correct:
        shuffled[0], shuffled[-1] = shuffled[-1], shuffled[0]
    return {
        "id": f"q{idx}",
        "type": "ordering",
        "title": "Signalkette eines digitalen Messsystems ordnen",
        "topic": "Aufbau einer Messkette",
        "points": 2.0,
        "prompt_md": "Ordnen Sie die Komponenten einer digitalen Messkette vom Messobjekt bis zur Anzeige in die richtige Reihenfolge.",
        "hint_1": "Der Anti-Aliasing-Filter sitzt immer vor dem AD-Wandler.",
        "hint_2": "Ganz am Anfang steht die physikalische Messgröße, am Ende die digitale Auswertung.",
        "solution_md": "Korrekte Reihenfolge:\n" + "\n".join(f"- {c}" for c in correct),
        "params": {},
        "config": {
            "items": shuffled,
            "correct_order": correct,
        },
    }


def _written_rt(idx: int) -> dict[str, Any]:
    k_s = random.choice([2.0, 3.0])
    t_1 = random.choice([0.5, 1.0, 2.0])
    t_2 = random.choice([4.0, 5.0])
    return {
        "id": f"q{idx}",
        "type": "written",
        "title": "Schriftliche Herleitung: Führungsübertragungsfunktion & Stabilität",
        "topic": "Übertragungsfunktion & Stabilität",
        "points": 4.0,
        "prompt_md": (
            f"Gegeben ist eine Regelstrecke $G_S(s) = \\frac{{{k_s}}}{{({t_1}s + 1)({t_2}s + 1)}}$ und ein PI-Regler "
            f"$G_R(s) = K_R \\left(1 + \\frac{{1}}{{T_N s}}\\right)$.\n\n"
            "a) Stellen Sie die offene Übertragungsfunktion $G_0(s)$ auf.\n"
            "b) Wählen Sie die Nachstellzeit $T_N$ nach dem Prinzip der **Pol-Nullstellen-Kompensation** (größte Zeitkonstante kompensieren) "
            "und bestimmen Sie das resultierende $G_0(s)$.\n"
            "c) Erklären Sie kurz, warum die $+1$ in $(Ts + 1)$ physikalisch und mathematisch für die Normierung wichtig ist."
        ),
        "hint_1": "Schreiben Sie $G_R(s) = K_R \\frac{T_N s + 1}{T_N s}$.",
        "hint_2": f"Die größte Zeitkonstante der Strecke ist $T_2 = {t_2}\\,\\text{{s}}$.",
        "solution_md": (
            f"a) $G_0(s) = K_R \\frac{{T_N s + 1}}{{T_N s}} \\cdot \\frac{{{k_s}}}{{({t_1}s + 1)({t_2}s + 1)}}$\n\n"
            f"b) Mit $T_N = {t_2}\\,\\text{{s}}$ kürzt sich $({t_2}s + 1)$ heraus: "
            f"$G_0(s) = \\frac{{{k_s} K_R}}{{{t_2} s ({t_1} s + 1)}}$\n\n"
            "c) Durch die $+1$ im Nenner ist $G(0) = K$ direkt die statische Übertragungsverstärkung und $T$ direkt die ablesbare Zeitkonstante."
        ),
        "params": {"K_S": k_s, "T_1": t_1, "T_2": t_2},
        "diagram_svg": _svg_control_loop("PI-Regler G_R(s)", "PT2-Strecke G_S(s)"),
        "diagram_caption": "Abb.: Regelkreis zur Pol-Nullstellen-Kompensation",
        "config": {
            "rubric": [
                "Korrekte Formel für G_0(s) (1.5 P)",
                "Richtige Wahl von T_N zur Pol-Nullstellen-Kompensation und Kürzung (1.5 P)",
                "Erklärung der Normierung (+1 im Nenner / statische Verstärkung) (1.0 P)",
            ],
            "allow_photo": True,
        },
    }


def _written_generic(idx: int, subject: str, topics: list[str]) -> dict[str, Any]:
    topic = random.choice(topics) if topics else "Grundlagen & Transfer"
    return {
        "id": f"q{idx}",
        "type": "written",
        "title": f"Fachaufgabe ({subject}): {topic}",
        "topic": topic,
        "points": 4.0,
        "prompt_md": (
            f"Erläutern Sie anhand eines konkreten Anwendungsbeispiels aus dem Fach **{subject}** "
            f"den Zusammenhang rund um **{topic}**. Gehen Sie dabei auf Formeln, Randbedingungen und typische Fehlerquellen ein."
        ),
        "hint_1": "Strukturieren Sie Ihre Antwort in: 1) Definition/Formel, 2) Rechen- oder Praxisbeispiel, 3) Fehlerquellen.",
        "hint_2": "Achten Sie auf saubere Einheiten und eindeutige Begriffsdefinitionen.",
        "solution_md": f"Bewertet werden eine präzise fachliche Definition zu **{topic}**, korrekte Formeln/Einheiten sowie ein schlüssiges Praxisbeispiel.",
        "params": {},
        "config": {
            "rubric": [
                "Korrekte fachliche Definition & Formelangabe (2.0 P)",
                "Schlüssiges Beispiel / Transfer (1.0 P)",
                "Typische Fehlerquellen / Einheiten (1.0 P)",
            ],
            "allow_photo": True,
        },
    }


def generate_parametric_exam(
    notebook_name: str,
    source_names: list[str],
    num_questions: int,
    question_types: list[str],
    exam_format: str,
    weak_topics: list[str] | None = None,
) -> dict[str, Any]:
    name_low = notebook_name.lower()
    is_mt = "mess" in name_low
    is_rt = "regel" in name_low or not is_mt

    allowed = set(question_types or ["calculated", "multichoice", "ordering", "ddmarker", "written"])
    if exam_format == "written":
        # Written mode focuses on written + calculated unless user enabled others
        pass

    pool: list[Any] = []
    if is_mt:
        if "calculated" in allowed:
            pool.extend([
                _mt_temp_conversion,
                _mt_adc_burden,
                _mt_voltage_divider_sensitivity,
                _mt_relative_error,
                _mt_dms_quarter_bridge,
                _mt_current_loop,
            ])
        if "multichoice" in allowed:
            pool.append(_multichoice_mt)
        if "ordering" in allowed:
            pool.append(_ordering_mt)
        if "ddmarker" in allowed:
            pool.append(lambda i: _bode_ddmarker(i, notebook_name))
        if "written" in allowed:
            pool.append(lambda i: _written_generic(i, notebook_name, source_names or ["Messabweichung & Kalibrierung"]))
    elif is_rt:
        if "calculated" in allowed:
            pool.extend([
                _rt_pt1_gain_timeconst,
                _rt_closed_loop_dc_gain,
                _rt_cutoff_freq,
                _mt_voltage_divider_sensitivity,
            ])
        if "multichoice" in allowed:
            pool.append(_multichoice_rt)
        if "ordering" in allowed:
            pool.append(_ordering_rt)
        if "ddmarker" in allowed:
            pool.append(lambda i: _bode_ddmarker(i, notebook_name))
        if "written" in allowed:
            pool.append(_written_rt)
    else:
        if "calculated" in allowed:
            pool.extend([_rt_pt1_gain_timeconst, _mt_relative_error])
        if "multichoice" in allowed:
            pool.append(_multichoice_rt)
        if "ordering" in allowed:
            pool.append(_ordering_rt)
        if "ddmarker" in allowed:
            pool.append(lambda i: _bode_ddmarker(i, notebook_name))
        if "written" in allowed:
            pool.append(lambda i: _written_generic(i, notebook_name, source_names or ["Kernkonzepte"]))

    if not pool:
        pool = [_rt_pt1_gain_timeconst, _multichoice_rt, _ordering_rt, _written_rt]

    questions: list[dict[str, Any]] = []
    # Prioritize unique generators first, then sample with fresh random parameters
    shuffled_pool = list(pool)
    random.shuffle(shuffled_pool)
    for i in range(1, num_questions + 1):
        gen = shuffled_pool[(i - 1) % len(shuffled_pool)]
        q = gen(i)
        # If weak topics are provided, tag/boost relevance if matching
        if weak_topics and i == 1:
            q["title"] = f"[Schwächen-Fokus] {q['title']}"
        questions.append(q)

    return {
        "title": f"Probeklausur – {notebook_name}",
        "generator_source": "parametric_bank",
        "questions": questions,
    }
