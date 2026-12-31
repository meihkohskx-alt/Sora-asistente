"""Localizador de archivos y símbolos del proyecto, sin llamadas al LLM."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import List, Optional

# Directorios que nunca aportan señal y sí mucho ruido.
IGNORED_DIRS = {
    "__pycache__", ".git", ".idea", ".vscode", "node_modules", "venv", ".venv",
    "env", "atlas_cache", "dist", "build", ".pytest_cache", ".mypy_cache",
    "site-packages", ".next", "downloads", "browser_profile",
}

# Extensiones donde tiene sentido buscar declaraciones y referencias.
CODE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".rs", ".rb", ".php",
    ".c", ".h", ".cpp", ".hpp", ".cs", ".sh", ".ps1", ".sql", ".html", ".css",

}

MAX_FILE_BYTES = 2_000_000
MAX_RESULTS_PER_SECTION = 40


@dataclass
class Hit:
    """Una coincidencia concreta en un archivo."""
    path: str          # ruta relativa a la raíz del proyecto
    line: int
    text: str
    kind: str = ""     # 'class', 'def', 'import', 'ref'...

    @property
    def location(self) -> str:
        return f"{self.path}:{self.line}"


@dataclass
class SearchResult:
    query: str
    project_root: str
    files: List[str] = field(default_factory=list)        # archivos cuyo nombre coincide
    declarations: List[Hit] = field(default_factory=list)  # dónde se define
    references: List[Hit] = field(default_factory=list)    # dónde se usa
    truncated: bool = False
    error: str = ""

    @property
    def total(self) -> int:
        return len(self.files) + len(self.declarations) + len(self.references)

    @property
    def is_empty(self) -> bool:
        return self.total == 0


class CodeSearch:
    """Busca archivos, declaraciones y referencias por el árbol del proyecto."""

    def __init__(self, project_root: str, ignored_dirs: Optional[set] = None):
        self.project_root = os.path.abspath(project_root)
        self.ignored = ignored_dirs if ignored_dirs is not None else IGNORED_DIRS

    # API pública.

    def search(self, query: str) -> SearchResult:
        query = (query or "").strip()
        result = SearchResult(query=query, project_root=self.project_root)

        if not query:
            result.error = "Indica qué buscar. Ejemplo: /search main.py"
            return result
        if not os.path.isdir(self.project_root):
            result.error = f"La raíz del proyecto no existe: {self.project_root}"
            return result

        looks_like_file = bool(re.search(r"\.\w{1,6}$", query)) or "/" in query or "\\" in query

        archivos = self._walk()

        result.files = self._match_filenames(archivos, query)

        # Para un nombre de archivo no hay declaración: se buscan quienes lo importan o
        # lo mencionan. Para un símbolo se buscan su def/class.
        if looks_like_file:
            base = os.path.basename(query)
            stem = os.path.splitext(base)[0]
            result.references = self._grep(archivos, self._filename_pattern(base, stem),
                                           exclude=set(result.files))
        else:
            result.declarations = self._grep(archivos, self._declaration_pattern(query), kind="decl")
            declaradas = {h.location for h in result.declarations}
            result.references = [
                h for h in self._grep(archivos, self._reference_pattern(query))
                if h.location not in declaradas
            ]

        result.truncated = any([
            len(result.files) >= MAX_RESULTS_PER_SECTION,
            len(result.declarations) >= MAX_RESULTS_PER_SECTION,
            len(result.references) >= MAX_RESULTS_PER_SECTION,
        ])
        return result

    # Interno.

    def _walk(self) -> List[str]:
        encontrados = []
        presupuesto = 32 * 1024**2
        for root, dirs, files in os.walk(self.project_root):
            dirs[:] = [d for d in dirs if d not in self.ignored and not d.startswith(".")]
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if (not ext or ext not in CODE_EXTENSIONS or f.startswith(".")
                        or re.search("cookie|token|credential|secret|password|clave", f, re.I)):
                    continue
                full = os.path.join(root, f)
                try:
                    if os.path.islink(full) or not os.path.isfile(full):
                        continue
                    size = os.path.getsize(full)
                    if size > MAX_FILE_BYTES:
                        continue
                except OSError:
                    continue
                presupuesto -= size
                if presupuesto < 0 or len(encontrados) >= 5000:
                    raise ValueError("Proyecto demasiado grande")
                encontrados.append(os.path.relpath(full, self.project_root).replace("\\", "/"))
        return encontrados

    def _match_filenames(self, archivos: List[str], query: str) -> List[str]:
        q = query.replace("\\", "/").lower()
        base_q = os.path.basename(q)

        exactos, parciales = [], []
        for rel in archivos:
            low = rel.lower()
            base = os.path.basename(low)
            if base == base_q or low == q or low.endswith("/" + q):
                exactos.append(rel)
            elif base_q in base:
                parciales.append(rel)

        # Los exactos primero; dentro de cada grupo, los menos anidados arriba.
        exactos.sort(key=lambda p: (p.count("/"), p))
        parciales.sort(key=lambda p: (p.count("/"), p))
        return (exactos + parciales)[:MAX_RESULTS_PER_SECTION]

    @staticmethod
    def _declaration_pattern(sym: str) -> re.Pattern:
        s = re.escape(sym)
        return re.compile(
            rf"^\s*(?:class|def|async\s+def|function|const|let|var|type|interface|struct|fn|public|private)\s+{s}\b"
            rf"|^\s*{s}\s*[:=]\s*(?:function|lambda|\()",
            re.IGNORECASE,
        )

    @staticmethod
    def _reference_pattern(sym: str) -> re.Pattern:
        return re.compile(rf"\b{re.escape(sym)}\b")

    @staticmethod
    def _filename_pattern(base: str, stem: str) -> re.Pattern:
        """Referencias reales a un archivo: el nombre completo con extensión, o el radical solo en
        un import o una ruta.

        El radical a secas casa con `--bg-main` o con el selector `main`.
        """
        b, s = re.escape(base), re.escape(stem)
        return re.compile(
            rf"{b}"                                    # main.py literal
            rf"|(?:^|\s)(?:from|import)\s+{s}\b"       # import main / from main
            rf"|\bimport\s+.*\b{s}\b"                  # from x import main
            rf"|(?:require|include|source)\s*\(?\s*['\"][^'\"]*{s}"  # require('./main')
            rf"|['\"][^'\"]*/{s}\.",                   # rutas tipo "src/main."
            re.MULTILINE,
        )

    def _grep(self, archivos: List[str], pattern: re.Pattern,
              kind: str = "ref", exclude: Optional[set] = None) -> List[Hit]:
        exclude = exclude or set()
        hits: List[Hit] = []
        for rel in archivos:
            if len(hits) >= MAX_RESULTS_PER_SECTION:
                break
            if rel in exclude:
                continue
            full = os.path.join(self.project_root, rel)
            try:
                with open(full, "r", encoding="utf-8", errors="ignore") as f:
                    for n, linea in enumerate(f, 1):
                        if pattern.search(linea[:4096]):
                            hits.append(Hit(path=rel, line=n, text="", kind=kind))
                            if len(hits) >= MAX_RESULTS_PER_SECTION:
                                break
            except OSError:
                continue
        return hits


_SECCION_ENLACES = re.compile(r"^##\s+Enlaces Relacionados\s*$", re.M | re.I)


_ENLACE = re.compile(r"\[\[([^\]|#]+)")


def _destino(enlace) -> str:
    """A qué nota apunta un wikilink, para compararlo: `[[wiki/Ana.md|Ana]]` -> `wiki/ana`."""
    texto = str(enlace or "")
    m = _ENLACE.search(texto)
    d = (m.group(1) if m else texto).strip().lower()
    return d[:-3] if d.endswith(".md") else d


def _anadir_enlaces(nota: str, enlaces) -> str:
    """Los enlaces que aún no estén, al final de su sección de Enlaces Relacionados."""
    if isinstance(enlaces, str):
        enlaces = [enlaces]
    candidatos = [str(e or "").strip() for e in (enlaces or [])]
    candidatos = [e for e in candidatos if e.startswith("[[") and _destino(e)]
    if not candidatos:
        return nota
    m = _SECCION_ENLACES.search(nota)
    if not m:
        nota = f"{nota.rstrip()}\n\n## Enlaces Relacionados\n"
        m = _SECCION_ENLACES.search(nota)
    siguiente = re.search(r"^##\s", nota[m.end():], re.M)
    fin = m.end() + siguiente.start() if siguiente else len(nota)
    seccion = nota[m.end():fin]
    ya = {_destino(x) for x in _ENLACE.findall(seccion)}
    nuevas = []
    for e in candidatos:
        if _destino(e) not in ya:
            ya.add(_destino(e))
            nuevas.append(f"- {e}")
    if not nuevas:
        return nota
    resto = nota[fin:]
    return (nota[:m.end()] + seccion.rstrip() + "\n" + "\n".join(nuevas) + "\n"
            + ("\n" + resto if resto else ""))


def _al_indice(indice: str, categoria, enlace) -> str:
    """El índice con `enlace` bajo `## categoria`, si no estaba ya en ninguna parte."""
    enlace = str(enlace or "").strip()
    categoria = " ".join(str(categoria or "").split()) or "Otras notas"
    if not enlace.startswith("[[") or not _destino(enlace):
        return indice
    if _destino(enlace) in {_destino(x) for x in _ENLACE.findall(indice)}:
        return indice
    if not indice.strip():
        indice = "# Índice de la Bóveda Sora\n"
    m = re.search(r"^##\s+" + re.escape(categoria) + r"\s*$", indice, re.M | re.I)
    if not m:
        return f"{indice.rstrip()}\n\n## {categoria}\n- {enlace}\n"
    siguiente = re.search(r"^##\s", indice[m.end():], re.M)
    fin = m.end() + siguiente.start() if siguiente else len(indice)
    resto = indice[fin:]
    return (indice[:m.end()] + indice[m.end():fin].rstrip() + f"\n- {enlace}\n"
            + ("\n" + resto if resto else ""))


# MasterPlanner de Atlas. El estado en Sora es de la tarea actual.
def extraer_plan(raw_plan):
    curr_plan_data = []
    for idx, p in enumerate(raw_plan, 1):
        if isinstance(p, dict):
            desc = p.get("descripcion") or p.get("description") or ""
            if isinstance(desc, str) and desc.strip():
                curr_plan_data.append({"paso": idx, "descripcion": desc.strip()[:180],
                                       "estado": "PENDIENTE"})
    return curr_plan_data


def get_master_plan_visual(plan_data: list) -> str:
    """Genera una representación visual del plan maestro con iconos de estado."""
    if not plan_data:
        return ""
    # Si no hay ningún paso ACTUAL, marcar el primer PENDIENTE como ACTUAL
    active_step = None
    for p in plan_data:
        if p["estado"] == "ACTUAL":
            active_step = p
            break

    if not active_step:
        for p in plan_data:
            if p["estado"] == "PENDIENTE":
                p["estado"] = "ACTUAL"
                active_step = p
                break

    lines = []
    for p in plan_data:
        icon = "⬜ PENDIENTE"
        if p["estado"] == "COMPLETADO":
            icon = "✅ COMPLETADO"
        elif p["estado"] == "ACTUAL":
            icon = "⏳ EN PROGRESO"
        lines.append(f"[{icon}] Paso {p.get('paso')}: {p.get('descripcion')}")
    return "\n".join(lines)


def le_toca(p, ts):
    """Adaptación de core/tareas.py. Se reserva la siguiente vuelta en SQLite."""
    if p.get("estado") != "activa" or p.get("proxima") is None:
        return None
    proxima = float(p["proxima"])
    return proxima if proxima <= ts else None
