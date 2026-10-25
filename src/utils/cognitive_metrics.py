"""
Calculs cognitifs partagés par la consolidation nocturne, l'API web et le dashboard Streamlit
(v0.5.4, B1/B3/B7/B9) : une seule définition des tunnels d'hyperfocus, de l'état du DriftGuard,
des KPIs journaliers et du diagnostic circadien, pour que les trois interfaces affichent les
mêmes chiffres.

v0.6.2 : hiérarchie multi-échelle, matrice Consommation vs Cristallisation et cycles d'obsession.
v0.8.1 : rythmes sociaux (cartes horaires, phases, corrélation avec la production).
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional

from pydantic import BaseModel, Field

from src.config import normalize_cognitive_mode

UNCLASSIFIED_TOPIC = "Non_Classe"
MICRO_INTERRUPTION_TOLERANCE_SEC = 120
HYPERFOCUS_TUNNEL_MIN_SEC = 1800
DRIFT_ALERT_ACTIVE_WINDOW_SEC = 3600


def _as_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).replace(tzinfo=None)


# ==============================================================================
# TUNNELS D'HYPERFOCUS (B7)
# ==============================================================================

class FocusTunnel(BaseModel):
    """Bloc de concentration continu sur un même semantic_topic."""
    topic: str
    start_time: str
    end_time: str
    duration_sec: int
    executable: str = Field(description="Exécutable dominant du tunnel")
    top_window_title: str = Field(description="Fenêtre la plus longue du tunnel")
    activity_count: int


def compute_focus_tunnels(
    activities: Iterable[Dict[str, Any]],
    tolerance_sec: int = MICRO_INTERRUPTION_TOLERANCE_SEC,
) -> List[FocusTunnel]:
    """
    Fusionne les activités consécutives d'un même topic en tunnels (v0.5.5, A5) :
    - les interruptions sur d'autres topics sont absorbées tant que leur durée CUMULÉE (trous
      compris) reste sous tolerance_sec et que l'activité revient ensuite au topic du tunnel
      (Slack 1 min puis Mail 1 min ne cassent plus un tunnel… mais 3 min d'interruptions, si) ;
    - un trou de plus de tolerance_sec entre deux activités (pause, veille, nuit) rompt toujours
      le tunnel : deux sessions espacées de 10 h ne forment plus un seul tunnel.
    """
    sorted_acts = sorted(activities, key=lambda a: _as_datetime(a["timestamp_start"]))
    tunnels: List[FocusTunnel] = []

    def close(t: Dict[str, Any]) -> None:
        exe = max(t["exe_secs"].items(), key=lambda kv: kv[1])[0] if t["exe_secs"] else ""
        tunnels.append(FocusTunnel(
            topic=t["topic"],
            start_time=t["start"].strftime("%Y-%m-%d %H:%M:%S"),
            end_time=t["end"].strftime("%Y-%m-%d %H:%M:%S"),
            duration_sec=t["duration"],
            executable=exe,
            top_window_title=t["top_title"][1],
            activity_count=t["count"],
        ))

    def start(act: Dict[str, Any], topic: str) -> Dict[str, Any]:
        dur = int(act.get("duration_sec") or 0)
        return {
            "topic": topic,
            "start": _as_datetime(act["timestamp_start"]),
            "end": _as_datetime(act["timestamp_end"]),
            "duration": dur,
            "exe_secs": {act.get("executable") or "": dur},
            "top_title": (dur, act.get("window_title") or ""),
            "count": 1,
        }

    def topic_of(act: Dict[str, Any]) -> str:
        return act.get("semantic_topic") or UNCLASSIFIED_TOPIC

    def gap_sec(prev: Dict[str, Any], nxt: Dict[str, Any]) -> float:
        return max(0.0, (_as_datetime(nxt["timestamp_start"]) - _as_datetime(prev["timestamp_end"])).total_seconds())

    i = 0
    n = len(sorted_acts)
    while i < n:
        current = start(sorted_acts[i], topic_of(sorted_acts[i]))
        last_member = i
        pending_sec = 0.0
        pending_dur = 0
        j = i + 1
        while j < n:
            act = sorted_acts[j]
            gap = gap_sec(sorted_acts[j - 1], act)
            if gap > tolerance_sec:
                break
            dur = int(act.get("duration_sec") or 0)
            if topic_of(act) == current["topic"]:
                # Retour au topic : les interruptions en attente sont absorbées dans le tunnel
                current["duration"] += dur + pending_dur
                current["end"] = _as_datetime(act["timestamp_end"])
                exe = act.get("executable") or ""
                current["exe_secs"][exe] = current["exe_secs"].get(exe, 0) + dur
                if dur > current["top_title"][0]:
                    current["top_title"] = (dur, act.get("window_title") or "")
                current["count"] += 1
                last_member = j
                pending_sec, pending_dur = 0.0, 0
            else:
                pending_sec += gap + dur
                pending_dur += dur
                if pending_sec > tolerance_sec:
                    break
            j += 1
        close(current)
        # Les interruptions non absorbées ouvrent le tunnel suivant
        i = last_member + 1
    return tunnels


# ==============================================================================
# KPIs JOURNALIERS (B1)
# ==============================================================================

class DailyKpis(BaseModel):
    """Contrat unique des KPIs du jour renvoyés par /api/telemetry/timeline."""
    date: str
    is_consolidated: bool = Field(description="Vrai si une ligne daily_metrics existe pour cette date")
    is_estimated: bool = Field(default=False, description="Vrai si les valeurs sont des estimations (cold start Takeout)")
    total_active_sec: int
    total_deep_work_sec: int = Field(description="Production active (mode production avec saisie)")
    hyperfocus_tunnel_count: int
    max_hyperfocus_sec: int
    max_hyperfocus_topic: Optional[str] = None
    total_chat_turns: int
    context_switches_per_hour: float


def build_daily_kpis(
    date_str: str,
    events: List[Dict[str, Any]],
    tunnels: List[FocusTunnel],
    chat_turns: int,
    daily_metric_row: Optional[Dict[str, Any]] = None,
) -> DailyKpis:
    """Construit les KPIs du jour, que la journée soit consolidée (daily_metrics) ou non."""
    long_tunnels = [t for t in tunnels if t.duration_sec >= HYPERFOCUS_TUNNEL_MIN_SEC]
    best = max(tunnels, key=lambda t: t.duration_sec, default=None)
    if daily_metric_row:
        return DailyKpis(
            date=date_str,
            is_consolidated=True,
            is_estimated=bool(daily_metric_row.get("is_estimated")),
            total_active_sec=int(daily_metric_row.get("total_screen_sec") or 0),
            total_deep_work_sec=int(daily_metric_row.get("active_production_sec") or 0),
            hyperfocus_tunnel_count=len(long_tunnels),
            max_hyperfocus_sec=int(daily_metric_row.get("max_hyperfocus_sec") or 0),
            max_hyperfocus_topic=daily_metric_row.get("max_hyperfocus_topic"),
            total_chat_turns=chat_turns,
            context_switches_per_hour=float(daily_metric_row.get("context_switches_per_hour") or 0.0),
        )
    total = sum(int(e.get("duration_sec") or 0) for e in events)
    deep = sum(
        int(e.get("duration_sec") or 0) for e in events
        if normalize_cognitive_mode(e.get("cognitive_mode")) == "production" and e.get("active_input")
    )
    hours = max(0.1, total / 3600.0)
    return DailyKpis(
        date=date_str,
        is_consolidated=False,
        total_active_sec=total,
        total_deep_work_sec=deep,
        hyperfocus_tunnel_count=len(long_tunnels),
        max_hyperfocus_sec=best.duration_sec if best else 0,
        max_hyperfocus_topic=best.topic if best else None,
        total_chat_turns=chat_turns,
        context_switches_per_hour=round(max(0, len(tunnels) - 1) / hours, 2),
    )


# ==============================================================================
# ÉTAT DU DRIFTGUARD (B3)
# ==============================================================================

class DriftStatus(BaseModel):
    """État stable du DriftGuard : `active` vaut vrai si une alerte date de moins d'une heure."""
    active: bool = False
    drift_type: Optional[str] = None
    diagnostic: Optional[str] = None
    severity: Optional[str] = None
    detected_at: Optional[str] = None
    cooldown_until: Optional[str] = None


def compute_drift_status(raw_state: Optional[Dict[str, Any]], now: Optional[datetime] = None) -> DriftStatus:
    """Interprète drift_state.json (écrit par le démon) en un objet stable pour les interfaces."""
    if not raw_state or not raw_state.get("active_alert"):
        return DriftStatus()
    now = now or datetime.now()
    active = False
    detected = raw_state.get("detected_at")
    if detected:
        try:
            active = (now - _as_datetime(detected)) < timedelta(seconds=DRIFT_ALERT_ACTIVE_WINDOW_SEC)
        except ValueError:
            active = False
    return DriftStatus(
        active=active,
        drift_type=raw_state.get("drift_type"),
        diagnostic=raw_state.get("diagnostic"),
        severity=raw_state.get("severity"),
        detected_at=detected,
        cooldown_until=raw_state.get("cooldown_until"),
    )


# ==============================================================================
# DIAGNOSTIC CIRCADIEN (B9)
# ==============================================================================

CIRCADIAN_PROFILES = {
    "Nuit Profonde (00h - 06h)": ("Profil nocturne", "L'activité se concentre entre minuit et 6 h."),
    "Matinée (06h - 12h)": ("Profil matinal", "L'activité se concentre entre 6 h et midi."),
    "Après-Midi (12h - 18h)": ("Profil diurne", "L'activité se concentre entre midi et 18 h."),
    "Soirée & Crépuscule (18h - 00h)": ("Profil crépusculaire", "L'activité se concentre entre 18 h et minuit."),
}
CIRCADIAN_DOMINANCE_THRESHOLD = 0.40


def diagnose_circadian(quadrants: Dict[str, int]) -> Dict[str, Any]:
    """
    Déduit le profil des données au lieu d'un libellé figé : un quadrant est dit dominant s'il
    réunit au moins 40 % des horodatages ; sinon le profil est « réparti ».
    """
    total = sum(quadrants.values())
    if total == 0:
        return {"label": "Données insuffisantes", "description": "Aucun horodatage à analyser.", "dominant_share": 0.0}
    dominant, count = max(quadrants.items(), key=lambda kv: kv[1])
    share = count / total
    if share >= CIRCADIAN_DOMINANCE_THRESHOLD and dominant in CIRCADIAN_PROFILES:
        label, description = CIRCADIAN_PROFILES[dominant]
    else:
        label, description = "Profil réparti", "Aucune plage horaire ne réunit 40 % de l'activité."
    return {"label": label, "description": f"{description} ({share:.0%} des horodatages).", "dominant_share": round(share, 3)}


# ==============================================================================
# VISUALISATION MULTI-ÉCHELLE (v0.6.2)
# ==============================================================================

NO_SUB_TOPIC = "Sans_sous_domaine"
NO_ENTITY = "—"
MAX_ENTITIES_PER_ROW = 3


def _entities(raw: Any) -> List[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(e) for e in raw if e]
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return []
    return [str(e) for e in value if e] if isinstance(value, list) else []


def canonical_entities(raw: Any, alias_map: Optional[Dict[str, str]] = None) -> List[str]:
    """Entités d'une ligne, ramenées à leur nom canonique (fusions d'alias v0.6.1), sans doublon."""
    from src.config import entity_key

    out: List[str] = []
    for name in _entities(raw)[:MAX_ENTITIES_PER_ROW]:
        canon = (alias_map or {}).get(entity_key(name), name)
        if canon not in out:
            out.append(canon)
    return out


class HierarchyNode(BaseModel):
    """Nœud d'un sunburst/treemap Plotly : `id` unique sur tout le chemin, `parent` vide à la racine."""
    id: str
    label: str
    parent: str
    value: float
    level: int = Field(description="1 = pilier, 2 = sous-domaine, 3 = entité, 4 = mode cognitif")


def build_topic_hierarchy(rows: Iterable[Dict[str, Any]], alias_map: Optional[Dict[str, str]] = None) -> List[HierarchyNode]:
    """
    Hiérarchie Pilier → Sous-domaine → Entité → Mode (minutes). La durée d'une activité citant
    plusieurs entités est répartie entre elles, pour que chaque niveau somme exactement son parent.
    """
    nodes: Dict[str, HierarchyNode] = {}

    def add(node_id: str, label: str, parent: str, value: float, level: int) -> None:
        if node_id in nodes:
            nodes[node_id].value += value
        else:
            nodes[node_id] = HierarchyNode(id=node_id, label=label, parent=parent, value=value, level=level)

    for row in rows:
        minutes = float(row.get("total_sec") or 0) / 60.0
        if minutes <= 0:
            continue
        macro = row.get("semantic_topic") or UNCLASSIFIED_TOPIC
        sub = row.get("sub_topic") or NO_SUB_TOPIC
        mode = normalize_cognitive_mode(row.get("cognitive_mode"))
        ents = canonical_entities(row.get("entities_json"), alias_map) or [NO_ENTITY]
        share = minutes / len(ents)
        macro_id = f"t:{macro}"
        sub_id = f"{macro_id}|s:{sub}"
        add(macro_id, macro, "", minutes, 1)
        add(sub_id, sub, macro_id, minutes, 2)
        for ent in ents:
            ent_id = f"{sub_id}|e:{ent}"
            add(ent_id, ent, sub_id, share, 3)
            add(f"{ent_id}|m:{mode}", mode, ent_id, share, 4)
    for node in nodes.values():
        node.value = round(node.value, 2)
    return sorted(nodes.values(), key=lambda n: (n.level, -n.value, n.id))


# --- Matrice Consommation vs Cristallisation ---------------------------------

# Pondérations en minutes-équivalent, documentées dans le changelog v0.6.2
FOOTPRINT_INPUT_MIN = 2.0       # une recherche Google ou une vidéo YouTube
CHAT_TURN_INPUT_MIN = 2.0       # une réponse d'IA lue
COMMIT_OUTPUT_MIN = 15.0        # un commit (sources Git v0.6.1)
NOTE_CREATED_MAX_MIN = 120.0    # une fiche créée : son temps investi, plafonné
NOTE_ENRICHED_MIN = 15.0        # une fiche existante enrichie
CHARS_PER_OUTPUT_MIN = 200.0    # caractères écrits par l'utilisateur (prompts, mémos)

QUADRANTS = {
    "forge": "Forge : beaucoup de temps, majoritairement cristallisé",
    "boulimie": "Boulimie : beaucoup de consommation, peu de cristallisation",
    "atelier": "Atelier discret : peu de temps, mais productif",
    "veille": "Veille légère : peu de temps, surtout de la consommation",
}


class CrystallizationRow(BaseModel):
    macro_topic: str
    sub_topic: str
    exploration_min: float = 0.0
    media_min: float = 0.0
    footprints: int = 0
    chat_turns: int = 0
    production_min: float = 0.0
    commits: int = 0
    notes_created: int = 0
    notes_enriched: int = 0
    notes_min: float = 0.0
    chars_written: int = 0
    consumption_min: float = 0.0
    crystallization_min: float = 0.0
    ratio: float = Field(default=0.0, description="Part cristallisée : sortie / (entrée + sortie)")
    quadrant: str = "veille"


def build_crystallization_matrix(
    activity_rows: Iterable[Dict[str, Any]],
    footprint_rows: Iterable[Dict[str, Any]] = (),
    chat_rows: Iterable[Dict[str, Any]] = (),
    commit_rows: Iterable[Dict[str, Any]] = (),
    note_rows: Iterable[Dict[str, Any]] = (),
) -> List[CrystallizationRow]:
    """
    Par (pilier, sous-domaine) : entrées = exploration + média + empreintes + réponses d'IA lues ;
    sorties = production active + commits + fiches créées/enrichies + caractères écrits.
    Quadrant : volume au-dessus ou en dessous de la médiane, part cristallisée au-dessus ou en dessous de 50 %.
    """
    table: Dict[tuple, CrystallizationRow] = {}

    def row_for(macro: Optional[str], sub: Optional[str]) -> CrystallizationRow:
        key = (macro or UNCLASSIFIED_TOPIC, sub or NO_SUB_TOPIC)
        if key not in table:
            table[key] = CrystallizationRow(macro_topic=key[0], sub_topic=key[1])
        return table[key]

    for r in activity_rows:
        target = row_for(r.get("semantic_topic"), r.get("sub_topic"))
        minutes = float(r.get("total_sec") or 0) / 60.0
        mode = normalize_cognitive_mode(r.get("cognitive_mode"))
        if mode == "exploration":
            target.exploration_min += minutes
        elif mode == "media":
            target.media_min += minutes
        elif mode == "production" and r.get("active_input"):
            target.production_min += minutes
    for r in footprint_rows:
        row_for(r.get("semantic_topic"), r.get("sub_topic")).footprints += int(r.get("n") or 0)
    for r in chat_rows:
        target = row_for(r.get("semantic_topic"), r.get("sub_topic"))
        target.chat_turns += int(r.get("turns") or 0)
        target.chars_written += int(r.get("chars") or 0)
    for r in commit_rows:
        row_for(r.get("semantic_topic"), r.get("sub_topic")).commits += int(r.get("n") or 0)
    for r in note_rows:
        target = row_for(r.get("semantic_topic"), r.get("sub_topic"))
        if r.get("created_in_period"):
            target.notes_created += 1
            target.notes_min += min(NOTE_CREATED_MAX_MIN, float(r.get("minutes") or 0))
        else:
            target.notes_enriched += 1
            target.notes_min += NOTE_ENRICHED_MIN

    rows = list(table.values())
    for r in rows:
        r.consumption_min = round(
            r.exploration_min + r.media_min + r.footprints * FOOTPRINT_INPUT_MIN + r.chat_turns * CHAT_TURN_INPUT_MIN, 1
        )
        r.crystallization_min = round(
            r.production_min + r.commits * COMMIT_OUTPUT_MIN + r.notes_min + r.chars_written / CHARS_PER_OUTPUT_MIN, 1
        )
        total = r.consumption_min + r.crystallization_min
        r.ratio = round(r.crystallization_min / total, 3) if total else 0.0
        r.exploration_min, r.media_min, r.production_min, r.notes_min = (
            round(r.exploration_min, 1), round(r.media_min, 1), round(r.production_min, 1), round(r.notes_min, 1)
        )
    rows = [r for r in rows if r.consumption_min + r.crystallization_min > 0]
    volumes = sorted(r.consumption_min + r.crystallization_min for r in rows)
    median = volumes[len(volumes) // 2] if volumes else 0.0
    for r in rows:
        high = (r.consumption_min + r.crystallization_min) >= median
        r.quadrant = ("forge" if r.ratio >= 0.5 else "boulimie") if high else ("atelier" if r.ratio >= 0.5 else "veille")
    return sorted(rows, key=lambda r: -(r.consumption_min + r.crystallization_min))


# --- Cycles d'obsession -------------------------------------------------------

CYCLE_MIN_DAILY_MIN = 10.0   # un jour compte comme actif à partir de 10 min d'intensité
CYCLE_MAX_GAP_DAYS = 7       # au-delà de 7 jours sans activité, le cycle est terminé
CYCLE_MIN_DAYS = 3           # un cycle doit couvrir au moins 3 jours actifs
CYCLE_LAUNCH_DAYS = 5        # intensité de démarrage : moyenne des 5 premiers jours
CURVE_BINS = 20



def intensity_rows_by_level(
    rows: Iterable[Dict[str, Any]], level: str = "sub_topic", alias_map: Optional[Dict[str, str]] = None
) -> List[Dict[str, Any]]:
    """Ramène les intensités quotidiennes au niveau suivi : sous-domaine, ou entité (minutes réparties)."""
    out: List[Dict[str, Any]] = []
    for r in rows:
        macro = r.get("semantic_topic") or UNCLASSIFIED_TOPIC
        minutes = float(r.get("minutes") or 0)
        if macro == "A_Trier" or minutes <= 0:
            continue
        if level == "entity":
            ents = canonical_entities(r.get("entities_json"), alias_map)
            out += [{"key": e, "macro_topic": macro, "day": r["day"], "minutes": minutes / len(ents)} for e in ents]
        elif r.get("sub_topic"):
            out.append({"key": r["sub_topic"], "macro_topic": macro, "day": r["day"], "minutes": minutes})
    return out

class ObsessionCycle(BaseModel):
    key: str
    macro_topic: str
    start: str
    end: str
    duration_days: int
    active_days: int
    total_min: float
    peak_min: float
    launch_intensity_min: float
    ongoing: bool = False
    position: Optional[float] = Field(default=None, description="Avancement du cycle en cours sur la durée-type (1.0 = durée médiane)")
    phase: Optional[str] = None
    expected_end: Optional[str] = None


class ObsessionReport(BaseModel):
    level: str
    typical_duration_days: Optional[float] = None
    typical_curve: List[float] = Field(default_factory=list, description="Intensité médiane normalisée (pic = 1) en 20 pas")
    completed_cycles: int = 0
    current: List[ObsessionCycle] = Field(default_factory=list)
    history: List[ObsessionCycle] = Field(default_factory=list)
    series: Dict[str, Dict[str, float]] = Field(default_factory=dict, description="Intensité quotidienne des cycles en cours")


def _phase(position: float) -> str:
    if position < 0.25:
        return "lancement"
    if position < 0.5:
        return "croissance"
    if position < 0.75:
        return "plateau"
    if position <= 1.0:
        return "déclin attendu"
    return "au-delà de la durée-type"


def detect_obsession_cycles(
    daily_rows: Iterable[Dict[str, Any]],
    today: Optional[datetime] = None,
    level: str = "sub_topic",
    max_current: int = 8,
) -> ObsessionReport:
    """
    Cycles d'obsession à partir d'une intensité quotidienne (minutes) par clé (sous-domaine ou
    entité) : un cycle est une suite de jours actifs (>= 10 min) sans trou de plus de 7 jours.
    La courbe-type personnelle est la médiane des cycles terminés, chacun ramené à 20 pas et à
    son pic ; la durée-type est leur durée médiane. Les cycles en cours sont situés sur cette courbe.
    """
    import pandas as pd

    today_d = (today or datetime.now()).date()
    df = pd.DataFrame(list(daily_rows))
    report = ObsessionReport(level=level)
    if df.empty:
        return report
    df["day"] = pd.to_datetime(df["day"]).dt.date
    df["minutes"] = df["minutes"].astype(float)
    grouped = df.groupby(["key", "macro_topic", "day"], as_index=False)["minutes"].sum()

    cycles: List[ObsessionCycle] = []
    profiles: List[List[float]] = []
    current_series: Dict[str, pd.Series] = {}
    for (key, macro), part in grouped.groupby(["key", "macro_topic"]):
        active = part[part["minutes"] >= CYCLE_MIN_DAILY_MIN].sort_values("day")
        if active.empty:
            continue
        runs: List[pd.DataFrame] = []
        start_idx = 0
        days = list(active["day"])
        for i in range(1, len(days) + 1):
            if i == len(days) or (days[i] - days[i - 1]).days > CYCLE_MAX_GAP_DAYS:
                runs.append(active.iloc[start_idx:i])
                start_idx = i
        for run in runs:
            if len(run) < CYCLE_MIN_DAYS:
                continue
            first, last = run["day"].iloc[0], run["day"].iloc[-1]
            full = run.set_index("day")["minutes"].reindex(pd.date_range(first, last).date, fill_value=0.0)
            cycle = ObsessionCycle(
                key=str(key), macro_topic=str(macro), start=first.isoformat(), end=last.isoformat(),
                duration_days=(last - first).days + 1, active_days=len(run),
                total_min=round(float(full.sum()), 1), peak_min=round(float(full.max()), 1),
                launch_intensity_min=round(float(run["minutes"].iloc[:CYCLE_LAUNCH_DAYS].mean()), 1),
                ongoing=(today_d - last).days <= CYCLE_MAX_GAP_DAYS,
            )
            cycles.append(cycle)
            if cycle.ongoing:
                current_series[f"{macro} / {key}"] = full
            elif full.max() > 0:
                values = (full / full.max()).tolist()
                n = len(values)
                profiles.append([values[min(n - 1, int(b * n / CURVE_BINS))] for b in range(CURVE_BINS)])

    done = [c for c in cycles if not c.ongoing]
    report.completed_cycles = len(done)
    if done:
        durations = sorted(c.duration_days for c in done)
        report.typical_duration_days = float(pd.Series(durations).median())
        report.typical_curve = [round(float(v), 3) for v in pd.DataFrame(profiles).median(axis=0).tolist()]
    for c in cycles:
        if c.ongoing and report.typical_duration_days:
            elapsed = (today_d - date.fromisoformat(c.start)).days + 1
            c.position = round(elapsed / report.typical_duration_days, 2)
            c.phase = _phase(c.position)
            c.expected_end = (date.fromisoformat(c.start) + timedelta(days=round(report.typical_duration_days) - 1)).isoformat()
    ongoing = sorted((c for c in cycles if c.ongoing), key=lambda c: -c.total_min)[:max_current]
    report.current = ongoing
    report.history = sorted(done, key=lambda c: c.start, reverse=True)[:50]
    keep = {f"{c.macro_topic} / {c.key}" for c in ongoing}
    report.series = {
        name: {d.isoformat(): round(float(v), 1) for d, v in s.items()} for name, s in current_series.items() if name in keep
    }
    return report


# ==============================================================================
# RYTHMES SOCIAUX (v0.8.1)
# ==============================================================================

WEEKDAYS_FR = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
SOCIAL_BURST_FACTOR = 2.0         # « burst social » : au moins 2 fois le volume habituel
SOCIAL_HERMIT_FACTOR = 0.25       # « ermite » : au plus le quart du volume habituel
SOCIAL_PHASE_MIN_DAYS = 3         # une phase dure au moins 3 jours
CORRELATION_MIN_DAYS = 7
CORRELATION_THRESHOLD = 0.3


def build_weekly_heatmaps(hourly_social: Iterable[Dict[str, Any]], hourly_production: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Matrices 7 × 24 : messages (envoyés + reçus) et minutes de production, par jour de semaine et heure."""
    social = [[0 for _ in range(24)] for _ in range(7)]
    production = [[0.0 for _ in range(24)] for _ in range(7)]
    for r in hourly_social:
        wd = date.fromisoformat(str(r["day"])[:10]).weekday()
        social[wd][int(r["hour"])] += int(r.get("sent") or 0) + int(r.get("received") or 0)
    for r in hourly_production:
        wd = date.fromisoformat(str(r["day"])[:10]).weekday()
        production[wd][int(r["hour"])] += float(r.get("minutes") or 0)
    return {"days": WEEKDAYS_FR, "hours": list(range(24)), "social": social,
            "production": [[round(v, 1) for v in row] for row in production]}


def daily_social_series(
    hourly_social: Iterable[Dict[str, Any]],
    production_by_day: Dict[str, float],
    measured_days: Optional[Iterable[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Série quotidienne continue (jours sans message compris) : envoyés, reçus, production. `measured` vaut vrai
    les jours où le démon a mesuré de l'activité (v0.9.5, M1) ; à défaut de liste, les jours à production > 0.
    """
    measured = set(measured_days) if measured_days is not None else None
    per_day: Dict[str, Dict[str, int]] = {}
    for r in hourly_social:
        d = per_day.setdefault(str(r["day"])[:10], {"sent": 0, "received": 0})
        d["sent"] += int(r.get("sent") or 0)
        d["received"] += int(r.get("received") or 0)
    if not per_day:
        return []
    start, end = date.fromisoformat(min(per_day)), date.fromisoformat(max(per_day))
    series = []
    day = start
    while day <= end:
        key = day.isoformat()
        values = per_day.get(key, {"sent": 0, "received": 0})
        production = round(production_by_day.get(key, 0.0), 1)
        series.append({"day": key, **values, "production_min": production,
                       "measured": key in measured if measured is not None else production > 0})
        day += timedelta(days=1)
    return series


def detect_social_phases(series: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Phases « burst social » et « ermite » : volume du jour (envoyés + reçus) comparé au volume médian
    de la période (au moins 2 fois, au plus le quart), sur au moins 3 jours consécutifs. Chaque jour
    de la série reçoit aussi son étiquette (`phase`).
    """
    if not series:
        return []
    volumes = [s["sent"] + s["received"] for s in series]
    baseline = sorted(volumes)[len(volumes) // 2]
    labels = []
    for value in volumes:
        if baseline > 0 and value >= SOCIAL_BURST_FACTOR * baseline:
            labels.append("burst")
        elif value <= SOCIAL_HERMIT_FACTOR * baseline:
            labels.append("ermite")
        else:
            labels.append("normal")
    phases: List[Dict[str, Any]] = []
    i = 0
    while i < len(labels):
        j = i
        while j + 1 < len(labels) and labels[j + 1] == labels[i]:
            j += 1
        if labels[i] != "normal" and j - i + 1 >= SOCIAL_PHASE_MIN_DAYS:
            phases.append({"phase": labels[i], "start": series[i]["day"], "end": series[j]["day"], "days": j - i + 1,
                           "avg_messages": round(sum(volumes[i:j + 1]) / (j - i + 1), 1)})
            for k in range(i, j + 1):
                series[k]["phase"] = labels[i]
        i = j + 1
    for s in series:
        s.setdefault("phase", "normal")
    return phases


def _pearson(xs: List[float], ys: List[float]) -> Optional[float]:
    n = len(xs)
    if n < 2:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sx = sum((x - mx) ** 2 for x in xs) ** 0.5
    sy = sum((y - my) ** 2 for y in ys) ** 0.5
    if sx == 0 or sy == 0:
        return None
    return round(sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (sx * sy), 3)


def social_production_correlation(series: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Pics sociaux face à la production du jour (et du lendemain), sur les jours MESURÉS par le démon,
    production nulle comprise : une journée très sociale sans aucune production est le signal même de la
    procrastination (v0.9.5, M1). Indice : corrélation de Pearson ; « procrastination » si elle est
    franchement négative, « validation » si elle est franchement positive, « indépendant » sinon.
    """
    def is_measured(s: Dict[str, Any]) -> bool:
        return bool(s["measured"]) if "measured" in s else s.get("production_min", 0) > 0

    measured = [s for s in series if is_measured(s)]
    result: Dict[str, Any] = {"days": len(measured), "same_day_r": None, "next_day_r": None, "verdict": "données insuffisantes",
                              "peak_days_production_min": None, "other_days_production_min": None}
    if len(measured) < CORRELATION_MIN_DAYS:
        return result
    social = [float(s["sent"] + s["received"]) for s in measured]
    prod = [float(s["production_min"]) for s in measured]
    result["same_day_r"] = _pearson(social, prod)
    by_day = {s["day"]: s for s in series}
    pairs = []
    for s in series:
        nxt = by_day.get((date.fromisoformat(s["day"]) + timedelta(days=1)).isoformat())
        if nxt and is_measured(nxt):
            pairs.append((float(s["sent"] + s["received"]), float(nxt["production_min"])))
    if len(pairs) >= CORRELATION_MIN_DAYS:
        result["next_day_r"] = _pearson([p[0] for p in pairs], [p[1] for p in pairs])
    threshold = sorted(social)[int(len(social) * 0.8)]
    peaks = [p for s, p in zip(social, prod) if s >= threshold and s > 0]
    others = [p for s, p in zip(social, prod) if not (s >= threshold and s > 0)]
    if peaks:
        result["peak_days_production_min"] = round(sum(peaks) / len(peaks), 1)
    if others:
        result["other_days_production_min"] = round(sum(others) / len(others), 1)
    r = result["same_day_r"]
    if r is None:
        result["verdict"] = "indépendant"
    elif r <= -CORRELATION_THRESHOLD:
        result["verdict"] = "procrastination"
    elif r >= CORRELATION_THRESHOLD:
        result["verdict"] = "validation"
    else:
        result["verdict"] = "indépendant"
    return result
