"""
============================================================
  SCRIPT EXPORTER PRO - Servidor v3.2
  + Objetos agrupados (Part x1000)
  + Resumen automático con IA (Groq)
============================================================
"""

from http.server import HTTPServer, BaseHTTPRequestHandler
import json, os, re, urllib.request, urllib.error
from datetime import datetime

PORT       = 3000
OUTPUT_DIR = "exported_scripts"
SEP        = "=" * 72
SEP2       = "-" * 72

TREE_ICONS = {
    "Script":"📜","LocalScript":"💻","ModuleScript":"📦",
    "RemoteEvent":"📡","RemoteFunction":"🔄","BindableEvent":"🔔",
    "BindableFunction":"⚙","Part":"🧱","MeshPart":"🔷","UnionOperation":"🔶",
    "Model":"📁","Folder":"📂","Configuration":"⚙","Tool":"🔧",
    "StringValue":"🔤","IntValue":"🔢","BoolValue":"☑","NumberValue":"🔢",
    "ObjectValue":"🔗","Sound":"🔊","SurfaceGui":"🖼","BillboardGui":"💬",
    "ScreenGui":"🖥","Frame":"▭","TextLabel":"T","TextButton":"🔲",
    "ImageLabel":"🖼","Animation":"🎬","Humanoid":"👤","Animator":"🎭",
    "HumanoidRootPart":"🦴","Attachment":"📌","WeldConstraint":"🔗",
    "Motor6D":"⚙","Decal":"🎨","Texture":"🎨","SelectionBox":"📦",
}

def safe_name(n): return re.sub(r'[\\/:*?"<>|]', "_", str(n))
def ts(): return datetime.now().strftime("%Y%m%d_%H%M%S")
def now_str(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def header_block(data, extra=""):
    count = data.get("count", {})
    lines = [
        SEP, "  ROBLOX SCRIPT EXPORT PRO v3.2", SEP,
        f"  Juego        : {data.get('game_name','N/A')}",
        f"  GameId       : {data.get('game_id','N/A')}",
        f"  PlaceId      : {data.get('place_id','N/A')}",
        f"  Exportado    : {now_str()}",
        f"  Scripts      : {data.get('total','?')}",
        f"  Objetos      : {data.get('total_objs','?')}",
        f"  Script       : {count.get('Script',0)}",
        f"  LocalScript  : {count.get('LocalScript',0)}",
        f"  ModuleScript : {count.get('ModuleScript',0)}",
    ]
    if extra: lines.append(f"  Filtro       : {extra}")
    lines += [SEP, ""]
    return "\n".join(lines)

def script_block(s, index=None):
    enabled  = s.get("enabled", True)
    disabled = " ⚠ DISABLED" if not enabled else ""
    idx_str  = f"#{index}  " if index else ""
    meta     = s.get("metadata", {})
    lines = [
        SEP, f"  {idx_str}[{s['tipo']}]{disabled}",
        f"  Nombre     : {s['name']}",
        f"  Path       : {s['path']}",
        f"  Servicio   : {s.get('service','N/A')}",
        f"  Líneas     : {s.get('lineCount','?')}",
        f"  Chars      : {s.get('charCount','?')}",
    ]
    if meta.get("archivable") is not None:
        lines.append(f"  Archivable : {meta.get('archivable')}")
    lines += [SEP2, "", s.get("source","-- (vacío)"), "", ""]
    return "\n".join(lines)

def index_block(scripts):
    lines = ["  ÍNDICE DE SCRIPTS", SEP]
    for i, s in enumerate(scripts, 1):
        disabled = " [DISABLED]" if not s.get("enabled", True) else ""
        lines.append(f"  {i:>4}. [{s['tipo']:<12}] {s['path']}{disabled}")
    lines += ["", ""]
    return "\n".join(lines)


# ── Renderizador de árbol con agrupación ─────────────────

def render_tree_node(node, prefix="", is_last=True, lines=None):
    if lines is None: lines = []
    connector = "└── " if is_last else "├── "
    icon = TREE_ICONS.get(node.get("className",""), "◆")
    name = node.get("name","?")
    cls  = node.get("className","?")
    extra = ""
    if node.get("source") is not None:
        lc = node.get("lineCount","?")
        en = "" if node.get("enabled",True) else " [DISABLED]"
        extra = f"  ({lc} lines){en}"
    lines.append(f"{prefix}{connector}{icon} {name}  [{cls}]{extra}")
    child_prefix = prefix + ("    " if is_last else "│   ")

    # Primero hijos con scripts (expandidos)
    children = node.get("children", [])
    # Luego grupos de objetos sin scripts
    grouped  = node.get("grouped", [])

    total_items = len(children) + len(grouped)
    for i, child in enumerate(children):
        is_child_last = (i == len(children) - 1) and len(grouped) == 0
        render_tree_node(child, child_prefix, is_child_last, lines)

    for i, grp in enumerate(grouped):
        is_grp_last = i == len(grouped) - 1
        grp_connector = "└── " if is_grp_last else "├── "
        grp_icon = TREE_ICONS.get(grp.get("className",""), "◆")
        grp_cls  = grp.get("className","?")
        grp_cnt  = grp.get("count", 1)
        lines.append(f"{child_prefix}{grp_connector}{grp_icon} [{grp_cls}]  ×{grp_cnt}")

    return lines


# ── Exportadores ─────────────────────────────────────────

def export_hierarchy(data, base_dir):
    tree     = data.get("tree", {})
    filename = os.path.join(base_dir, "HIERARCHY.txt")
    lines    = [
        SEP, "  ROBLOX GAME HIERARCHY v3.2", SEP,
        f"  Juego    : {data.get('game_name')}",
        f"  Exportado: {now_str()}",
        f"  Objetos  : {data.get('total_objs','?')}",
        f"  Scripts  : {data.get('total','?')}",
        SEP, "",
        "  LEYENDA:",
        "  📜 Script (Server)  💻 LocalScript (Client)  📦 ModuleScript",
        "  📡 RemoteEvent  🔄 RemoteFunction  🔔 BindableEvent",
        "  🧱 Part  🔷 MeshPart  📁 Model  📂 Folder",
        "  ×N = N objetos de ese tipo agrupados",
        "", SEP, "",
    ]
    for svc_name, svc_node in tree.items():
        lines.append(f"◈ {svc_name}  [{svc_node.get('className','?')}]")
        children = svc_node.get("children", [])
        grouped  = svc_node.get("grouped", [])
        for i, child in enumerate(children):
            is_last = (i == len(children)-1) and len(grouped)==0
            render_tree_node(child, "", is_last, lines)
        for i, grp in enumerate(grouped):
            is_last = i == len(grouped)-1
            conn = "└── " if is_last else "├── "
            icon = TREE_ICONS.get(grp.get("className",""), "◆")
            lines.append(f"{conn}{icon} [{grp.get('className','?')}]  ×{grp.get('count',1)}")
        lines.append("")
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return filename


def export_txt_all(data, base_dir):
    scripts  = data.get("scripts", [])
    filename = os.path.join(base_dir, "ALL_SCRIPTS.txt")
    parts    = [header_block(data, "Todos los servicios"), index_block(scripts)]
    for i, s in enumerate(scripts, 1):
        parts.append(script_block(s, i))
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    return filename


def export_txt_by_service(data, base_dir):
    by_service = data.get("by_service", {})
    svc_dir    = os.path.join(base_dir, "por_servicio")
    os.makedirs(svc_dir, exist_ok=True)
    created = []
    for svc_name, scripts in by_service.items():
        if not scripts: continue
        filename  = os.path.join(svc_dir, f"{safe_name(svc_name)}.txt")
        fake_data = dict(data); fake_data["total"] = len(scripts)
        parts = [header_block(fake_data, f"Servicio: {svc_name}"), index_block(scripts)]
        for i, s in enumerate(scripts, 1):
            parts.append(script_block(s, i))
        with open(filename, "w", encoding="utf-8") as f:
            f.write("\n".join(parts))
        created.append(filename)
    return created


def export_txt_single(data, base_dir):
    scripts    = data.get("scripts", [])
    single_dir = os.path.join(base_dir, "scripts_individuales")
    created    = []
    ext_map    = {"Script":"server.lua","LocalScript":"client.lua","ModuleScript":"module.lua"}
    for s in scripts:
        path_parts = s.get("path", s["name"]).split(".")
        sub_path   = os.path.join(single_dir, *[safe_name(p) for p in path_parts[:-1]])
        os.makedirs(sub_path, exist_ok=True)
        ext      = ext_map.get(s["tipo"], "lua")
        fname    = f"{safe_name(s['name'])}.{ext}"
        filepath = os.path.join(sub_path, fname)
        hdr = "\n".join([f"-- Path    : {s['path']}",f"-- Tipo    : {s['tipo']}",
                         f"-- Servicio: {s.get('service','N/A')}",f"-- Líneas  : {s.get('lineCount','?')}",SEP2,""])
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(hdr + s.get("source",""))
        created.append(filepath)
    return created


def export_json(data, base_dir):
    filename = os.path.join(base_dir, "scripts_export.json")
    export_data = {
        "meta": {
            "version":data.get("version","3.2"),"game_name":data.get("game_name"),
            "game_id":data.get("game_id"),"place_id":data.get("place_id"),
            "exported_at":now_str(),"total":data.get("total"),
            "total_objs":data.get("total_objs"),"count":data.get("count"),
        },
        "scripts":data.get("scripts",[]),
        "tree":data.get("tree",{}),
    }
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(export_data, f, indent=2, ensure_ascii=False)
    return filename


def export_ai_context(data, base_dir):
    scripts  = data.get("scripts", [])
    filename = os.path.join(base_dir, "AI_CONTEXT.txt")
    lines    = [
        "# ============================================================",
        "# ROBLOX GAME CODEBASE — AI CONTEXT EXPORT v3.2",
        "# ============================================================",
        f"# Game     : {data.get('game_name')}",
        f"# GameId   : {data.get('game_id')}",
        f"# Date     : {now_str()}",
        f"# Scripts  : {len(scripts)}",
        f"# Objects  : {data.get('total_objs','?')}",
        "#",
        "# HOW TO USE: Paste this file into any AI chat and ask:",
        "#   - 'Review the code architecture'",
        "#   - 'Find bugs or improvements'",
        "#   - 'Explain what this game does'",
        "#   - 'Generate new features'",
        "# ============================================================",
        "", SEP, "",
    ]
    by_service = {}
    for s in scripts:
        svc = s.get("service","Unknown")
        by_service.setdefault(svc, []).append(s)
    for svc_name, svc_scripts in by_service.items():
        lines.append(f"# ── {svc_name} ({len(svc_scripts)} scripts) {'─'*40}")
        lines.append("")
        for s in svc_scripts:
            enabled = s.get("enabled",True)
            lines += [
                f"## [{s['tipo']}] {s['path']}",
                f"## Lines: {s.get('lineCount','?')} | {'ENABLED' if enabled else 'DISABLED'}",
                "```lua",
                s.get("source","-- (empty)"),
                "```", "",
            ]
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return filename


# ── Resumen con IA (Groq) ─────────────────────────────────

def generate_ai_summary(data, base_dir, ai_config):
    api_key = ai_config.get("api_key","").strip()
    model   = ai_config.get("model","llama-3.3-70b-versatile")

    if not api_key or api_key in ("gsk_...",""):
        print("  ⚠  AI Summary: sin API key, saltando")
        return None

    scripts = data.get("scripts",[])
    if not scripts:
        return None

    # Construir contexto resumido para la IA
    script_list = []
    total_lines = 0
    for s in scripts:
        script_list.append(f"[{s['tipo']}] {s['path']} ({s.get('lineCount',0)} líneas)")
        total_lines += s.get("lineCount",0) or 0

    # Incluir los primeros scripts completos (hasta ~8000 chars para no exceder tokens)
    sample_code = ""
    chars_used  = 0
    for s in scripts:
        src = s.get("source","")
        if chars_used + len(src) < 8000:
            sample_code += f"\n-- [{s['tipo']}] {s['path']}\n{src}\n"
            chars_used += len(src)
        else:
            break

    prompt = f"""Analiza este juego de Roblox y proporciona un resumen detallado en español.

INFORMACIÓN DEL JUEGO:
- Nombre: {data.get('game_name')}
- Total scripts: {len(scripts)}
- Total líneas de código: {total_lines}
- Objetos en el juego: {data.get('total_objs','?')}

LISTA COMPLETA DE SCRIPTS:
{chr(10).join(script_list)}

MUESTRA DE CÓDIGO:
{sample_code}

Por favor proporciona:

1. **DESCRIPCIÓN GENERAL** - ¿Qué tipo de juego es? ¿Qué hace?
2. **ARQUITECTURA** - Cómo está organizado el código (cliente/servidor/módulos)
3. **SISTEMAS PRINCIPALES** - Lista los sistemas más importantes detectados
4. **SCRIPTS CLAVE** - Los scripts más importantes y qué hacen
5. **OBSERVACIONES** - Cosas interesantes, patrones o posibles mejoras que notes
6. **RESUMEN EN 2 LÍNEAS** - Un resumen muy corto para referencia rápida

Sé específico y técnico."""

    payload = json.dumps({
        "model": model,
        "messages": [{"role":"user","content":prompt}],
        "max_tokens": 1500,
        "temperature": 0.3,
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result   = json.loads(resp.read())
            summary  = result["choices"][0]["message"]["content"]
            filename = os.path.join(base_dir, "AI_SUMMARY.txt")
            content  = "\n".join([
                SEP,
                "  RESUMEN DEL JUEGO  —  Generado por IA (Groq)",
                SEP,
                f"  Juego   : {data.get('game_name')}",
                f"  Modelo  : {model}",
                f"  Fecha   : {now_str()}",
                f"  Scripts : {len(scripts)}",
                SEP, "",
                summary,
                "", SEP,
            ])
            with open(filename, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"  ✦  AI Summary generado → {filename}")
            return filename
    except urllib.error.HTTPError as e:
        print(f"  ✗  Groq API error: {e.code} {e.reason}")
        return None
    except Exception as e:
        print(f"  ✗  AI Summary error: {e}")
        return None


# ── Proceso principal ─────────────────────────────────────

def process_export(data):
    game_name = safe_name(data.get("game_name","UnknownGame"))
    base_dir  = os.path.join(OUTPUT_DIR, f"{game_name}_{ts()}")
    os.makedirs(base_dir, exist_ok=True)

    formats  = data.get("formats",{})
    ai_cfg   = data.get("ai",{})
    created  = []
    ai_done  = False

    if formats.get("hierarchy",True):   created.append(export_hierarchy(data,base_dir))
    if formats.get("ai_context",True):  created.append(export_ai_context(data,base_dir))
    if formats.get("txt_all",True):     created.append(export_txt_all(data,base_dir))
    if formats.get("txt_service",True): created.extend(export_txt_by_service(data,base_dir))
    if formats.get("txt_single",True):  created.extend(export_txt_single(data,base_dir))
    if formats.get("json",True):        created.append(export_json(data,base_dir))

    if ai_cfg.get("enabled",False):
        print("  ✦  Generando resumen con IA...")
        summary_file = generate_ai_summary(data, base_dir, ai_cfg)
        if summary_file:
            created.append(summary_file)
            ai_done = True

    return {"base_dir":base_dir,"files_created":len(created),"ai_summary":ai_done}


# ── Servidor ─────────────────────────────────────────────

class Handler(BaseHTTPRequestHandler):

    def do_POST(self):
        if self.path == "/save":
            length = int(self.headers.get("Content-Length",0))
            body   = self.rfile.read(length)
            try:
                data   = json.loads(body)
                result = process_export(data)
                print(f"\n{'='*52}")
                print(f"  ✨  EXPORTACION COMPLETADA")
                print(f"  Juego   : {data.get('game_name')}")
                print(f"  Scripts : {data.get('total')}")
                print(f"  Objetos : {data.get('total_objs')}")
                print(f"  Archivos: {result['files_created']}")
                print(f"  IA      : {'✓' if result['ai_summary'] else '—'}")
                print(f"  Carpeta : {result['base_dir']}")
                print(f"{'='*52}\n")
                resp = json.dumps({"status":"ok","base_dir":result["base_dir"],"files":result["files_created"],"ai_summary":result["ai_summary"]})
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.end_headers()
                self.wfile.write(resp.encode())
            except Exception as e:
                import traceback; traceback.print_exc()
                self.send_response(500); self.end_headers()
                self.wfile.write(str(e).encode())
        else:
            self.send_response(404); self.end_headers()

    def do_GET(self):
        if self.path == "/ping":
            self.send_response(200); self.end_headers()
            self.wfile.write(b"pong")
        else:
            self.send_response(200)
            self.send_header("Content-Type","text/plain"); self.end_headers()
            self.wfile.write(b"Script Exporter PRO v3.2 OK")

    def log_message(self, fmt, *args): pass


if __name__ == "__main__":
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    server = HTTPServer(("localhost",PORT),Handler)
    print("="*52)
    print("  ✨ SCRIPT EXPORTER PRO - Servidor v3.2")
    print("="*52)
    print(f"  Puerto   : {PORT}")
    print(f"  Output   : ./{OUTPUT_DIR}/")
    print(f"  Nuevo    : Objetos agrupados (Part x1000)")
    print(f"             Resumen IA con Groq")
    print(f"  Estado   : Esperando exportaciones...")
    print("="*52)
    print("  Ctrl+C para detener\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Server] Detenido.")