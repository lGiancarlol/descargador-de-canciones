"""Descargador de canciones en MP3/M4A usando yt-dlp con interfaz moderna en ventana de escritorio."""
import argparse
import difflib
import importlib.util
import json
import mimetypes
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
import unicodedata
import zipfile
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
UI_DIR = BASE_DIR / "ui"
HISTORIAL_PATH = BASE_DIR / "historial.json"
INDICE_IDS_PATH = BASE_DIR / "descargados.json"
CONFIG_PATH = BASE_DIR / "config.json"
VERSION_PATH = BASE_DIR / "VERSION"
COMMIT_PATH = BASE_DIR / ".app_commit"
GITHUB_REPO = "lGiancarlol/descargador-de-canciones"
GITHUB_BRANCH = "main"
MAX_HISTORIAL = 200
FORMATOS_VALIDOS = {"mp3_v0", "mp3_320", "m4a"}
EXTENSIONES_AUDIO = (".mp3", ".m4a")
_INDICE_IDS_LOCK = threading.Lock()

mimetypes.add_type("audio/mpeg", ".mp3")
mimetypes.add_type("audio/mp4", ".m4a")

# yt-dlp se instala en la misma Python que abre esta ventana (la .venv que crea Instalar.bat).
# Se usa python.exe (no pythonw.exe) para poder leer lo que va imprimiendo.
PYTHON = Path(sys.executable).with_name("python.exe")
CARPETA_INICIAL = Path.home() / "Music" / "Canciones"
A_LA_VEZ = 3
SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("image/svg+xml", ".svg")


def leer_lista(texto):
    """Una canción por línea, sin líneas vacías ni repetidas."""
    lineas = (linea.strip() for linea in texto.splitlines())
    return list(dict.fromkeys(linea for linea in lineas if linea))


def a_objetivo(linea):
    """Un enlace se usa tal cual; cualquier otro texto se busca en YouTube."""
    if re.match(r"https?://\S+$", linea, re.I):
        return linea
    if re.match(r"((www|m|music)\.)?(youtube\.com|youtu\.be)/\S+$", linea, re.I):
        return "https://" + linea
    return "ytsearch1:" + linea


def es_url_playlist(linea, expandir_playlists=True):
    """Detecta enlaces de álbumes o playlists de YouTube / YouTube Music para expandir canción por canción."""
    objetivo = a_objetivo(linea)
    if objetivo.startswith("ytsearch1:"):
        return False
    parsed = urllib.parse.urlsplit(objetivo)
    host = (parsed.hostname or "").lower()
    if not (host.endswith("youtube.com") or host == "youtu.be"):
        return False
    path = (parsed.path or "").lower()
    qs = urllib.parse.parse_qs(parsed.query)
    lista_id = (qs.get("list") or [""])[0]
    if path.startswith("/playlist") and lista_id:
        return True
    if host == "music.youtube.com" and path.startswith("/browse/"):
        return True
    if expandir_playlists and lista_id and (lista_id.startswith("OLAK") or lista_id.startswith("PL")):
        return True
    return False


SPOTIFY_RE = re.compile(
    r"^(?:https?://)?open\.spotify\.com/(?:intl-[a-z-]+/)?(?:embed/)?(track|album|playlist)/([A-Za-z0-9]+)",
    re.I,
)
SPOTIFY_URI_RE = re.compile(r"^spotify:(track|album|playlist):([A-Za-z0-9]+)$", re.I)
SPOTIFY_SHORT_RE = re.compile(r"^https?://spotify\.link/\S+$", re.I)


def analizar_url_spotify(linea):
    """Devuelve (tipo, id) si la línea es un enlace/URI de Spotify, o None."""
    texto = (linea or "").strip()
    m = SPOTIFY_RE.match(texto) or SPOTIFY_URI_RE.match(texto)
    if m:
        return m.group(1).lower(), m.group(2)
    if SPOTIFY_SHORT_RE.match(texto):
        return "short", texto
    return None


def es_url_spotify(linea):
    return analizar_url_spotify(linea) is not None


def _limpiar_texto_spotify(texto):
    return re.sub(r"\s+", " ", (texto or "").replace("\xa0", " ")).strip()


def extraer_spotify(linea):
    """Extrae pistas (Artista - Canción) desde el embed público de Spotify sin API keys."""
    info = analizar_url_spotify(linea)
    if not info:
        return [], "Enlace de Spotify no reconocido"
    tipo, sid = info
    if tipo == "short":
        try:
            req = urllib.request.Request(sid, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=12) as resp:
                info = analizar_url_spotify(resp.geturl())
        except Exception as error:
            return [], f"No se pudo abrir el enlace corto de Spotify: {error}"
        if not info or info[0] == "short":
            return [], "El enlace corto de Spotify no apunta a una canción, álbum o playlist"
        tipo, sid = info

    url = f"https://open.spotify.com/embed/{tipo}/{sid}"
    try:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
            },
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", "replace")
    except Exception as error:
        return [], f"No se pudo leer Spotify (verifica tu conexión y que sea público): {error}"

    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return [], "No se pudo leer el contenido público de Spotify"
    try:
        datos = json.loads(m.group(1))
    except json.JSONDecodeError:
        return [], "Respuesta de Spotify no válida"

    entidad = (
        datos.get("props", {})
        .get("pageProps", {})
        .get("state", {})
        .get("data", {})
        .get("entity", {})
    )
    if not isinstance(entidad, dict) or not entidad:
        return [], "Spotify no devolvió pistas (verifica que el enlace sea público)"

    pistas = []
    if tipo == "track":
        titulo = _limpiar_texto_spotify(entidad.get("name") or entidad.get("title") or "")
        artistas = [
            _limpiar_texto_spotify(a.get("name") or "")
            for a in (entidad.get("artists") or [])
            if isinstance(a, dict) and a.get("name")
        ]
        artista_str = ", ".join(artistas) or _limpiar_texto_spotify(entidad.get("subtitle") or "")
        if not titulo:
            return [], "No se encontró el nombre de la canción en Spotify"
        primero = artistas[0] if artistas else artista_str.split(",")[0].strip()
        pedido = f"{primero} - {titulo}" if primero else titulo
        visible = f"{artista_str} - {titulo}" if artista_str else titulo
        pistas.append({"pedido": pedido, "titulo": visible, "album": ""})
        return pistas, ""

    coleccion = _limpiar_texto_spotify(entidad.get("name") or entidad.get("title") or "")
    for item in entidad.get("trackList") or []:
        if not isinstance(item, dict):
            continue
        titulo = _limpiar_texto_spotify(item.get("title") or item.get("name") or "")
        if not titulo:
            continue
        subtitulo = _limpiar_texto_spotify(item.get("subtitle") or "")
        primero = subtitulo.split(",")[0].strip() if subtitulo else ""
        pedido = f"{primero} - {titulo}" if primero else titulo
        visible = f"{subtitulo} - {titulo}" if subtitulo else titulo
        pistas.append({"pedido": pedido, "titulo": visible, "album": coleccion})

    if not pistas:
        return [], "La playlist o álbum de Spotify está vacío o es privado"
    return pistas, ""


def extraer_video_id(linea):
    """Extrae el ID de 11 caracteres de un enlace de YouTube/YouTube Music, o None."""
    objetivo = a_objetivo(linea)
    if objetivo.startswith("ytsearch1:"):
        return None
    parsed = urllib.parse.urlsplit(objetivo)
    host = (parsed.hostname or "").lower()
    if host == "youtu.be":
        vid = parsed.path.strip("/").split("/")[0]
        return vid if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) else None
    if host.endswith("youtube.com"):
        qs = urllib.parse.parse_qs(parsed.query)
        vid = (qs.get("v") or [""])[0]
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
            return vid
        m = re.match(r"^/(?:shorts|embed)/([A-Za-z0-9_-]{11})(?:/|$)", parsed.path)
        if m:
            return m.group(1)
    return None


def limpiar_nombre_carpeta(nombre):
    """Limpia un nombre de álbum/playlist para usarlo como subcarpeta segura en Windows."""
    limpio = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', " ", (nombre or "")).strip(" .")
    limpio = re.sub(r"\s+", " ", limpio)[:80].strip(" .")
    if not limpio or limpio.upper() in {
        "CON", "PRN", "AUX", "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }:
        return ""
    return limpio


# Palabras que indican otra versión: solo valen si tú también las escribiste.
VERSIONES = {
    "remix": "remix", "remixes": "remix", "remixed": "remix", "rmx": "remix", "remezcla": "remix",
    "bootleg": "remix", "mashup": "remix", "nightcore": "remix", "reverb": "remix", "8d": "remix",
    "slowed": "remix", "sped": "remix", "reels": "remix",
    "vivo": "vivo", "live": "vivo", "directo": "vivo", "concierto": "vivo", "unplugged": "vivo",
    "sinfonico": "sinfonico", "acustico": "acustico", "acustica": "acustico", "acoustic": "acustico",
    "cover": "cover", "tributo": "cover", "tribute": "cover", "karaoke": "karaoke",
    "instrumental": "instrumental",
}
INVITADOS = {"feat", "ft", "featuring"}
RELLENO = {
    "de", "del", "la", "el", "los", "las", "y", "and", "the", "feat", "ft", "con", "x", "official",
    "oficial", "audio", "video", "letra", "lyrics",
}


def palabras(texto):
    sin_acentos = unicodedata.normalize("NFKD", texto.lower())
    return re.findall(r"\w+", "".join(c for c in sin_acentos if not unicodedata.combining(c)))


def cargar_indice_ids():
    """Carga el mapa {video_id: ruta} de canciones ya descargadas cuyos archivos aun existen."""
    with _INDICE_IDS_LOCK:
        if not INDICE_IDS_PATH.is_file():
            return {}
        try:
            crudo = json.loads(INDICE_IDS_PATH.read_text(encoding="utf-8"))
            if not isinstance(crudo, dict):
                return {}
        except (OSError, json.JSONDecodeError):
            return {}
        return {
            str(k): str(v)
            for k, v in crudo.items()
            if isinstance(k, str) and isinstance(v, str) and v
        }


def registrar_id_descargado(video_id, archivo):
    """Guarda el par video_id -> ruta para detectar duplicados sin ensuciar el nombre del MP3."""
    if not video_id or not archivo:
        return
    with _INDICE_IDS_LOCK:
        mapa = {}
        if INDICE_IDS_PATH.is_file():
            try:
                crudo = json.loads(INDICE_IDS_PATH.read_text(encoding="utf-8"))
                if isinstance(crudo, dict):
                    mapa = crudo
            except (OSError, json.JSONDecodeError):
                mapa = {}
        mapa[str(video_id)] = str(os.path.abspath(archivo))
        try:
            INDICE_IDS_PATH.write_text(json.dumps(mapa, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass


def indexar_descargados(carpeta):
    """Indexa MP3/M4A existentes en descargados.json, carpeta y subcarpetas por ID y nombre."""
    por_id = {}
    por_nombre = {}

    for vid, ruta in cargar_indice_ids().items():
        if Path(ruta).is_file():
            por_id[vid] = ruta

    base = Path(carpeta)
    if not base.is_dir():
        return por_id, por_nombre

    def escanear_dir(directorio, profundidad):
        try:
            for entrada in os.scandir(directorio):
                if entrada.is_file() and entrada.name.lower().endswith(EXTENSIONES_AUDIO):
                    stem = Path(entrada.name).stem
                    m = re.search(r"\[([A-Za-z0-9_-]{11})\]$", stem)
                    if m:
                        por_id.setdefault(m.group(1), entrada.path)
                        limpio = stem[:m.start()].strip()
                    else:
                        limpio = stem
                    clave = tuple(palabras(limpio))
                    if len(clave) >= 2:
                        por_nombre.setdefault(clave, entrada.path)
                elif entrada.is_dir(follow_symlinks=False) and profundidad < 1:
                    escanear_dir(entrada.path, profundidad + 1)
        except OSError:
            pass

    escanear_dir(base, 0)
    return por_id, por_nombre


def buscar_ya_descargada(carpeta, video_id=None, titulo="", pedido=""):
    """Devuelve la ruta del archivo de audio si ya existe en carpeta o subcarpetas, o ''."""
    por_id, por_nombre = indexar_descargados(carpeta)
    if video_id and video_id in por_id:
        return por_id[video_id]
    for texto in (titulo, pedido):
        if not texto or texto.startswith("http"):
            continue
        clave = tuple(palabras(texto))
        if len(clave) >= 2 and clave in por_nombre:
            return por_nombre[clave]
    return ""


def versiones(texto):
    return {VERSIONES[p] for p in palabras(texto) if p in VERSIONES}


def esta(palabra, lista):
    """Tolera pequeñas erratas en palabras largas (olvidas / olvides)."""
    return palabra in lista or (len(palabra) > 3 and bool(difflib.get_close_matches(palabra, lista, 1, 0.8)))


def titulo_coincide(pedido, titulo):
    pedidas, todas = palabras(pedido), palabras(titulo)
    base = palabras(re.sub(r"\(.*?\)|\[.*?\]", " ", titulo)) or todas
    return (
        bool(base)
        and all(esta(p, pedidas) for p in base)
        and versiones(titulo) == versiones(pedido)
    )


def artista_coincide(pedido, titulo, artistas):
    del_titulo = palabras(titulo)
    resto = [
        p for p in palabras(pedido)
        if p not in RELLENO and p not in VERSIONES and not esta(p, del_titulo)
    ]
    return not resto or any(esta(p, palabras(artistas)) for p in resto)


def elegir_respaldo(pedido, resultados, solo_audio):
    """El mejor resultado de YouTube que no sea otra versión (remix, en vivo...) sin haberla pedido."""
    validos = [r for r in resultados if r.get("id") and versiones(r.get("title") or "") == versiones(pedido)]
    if not validos or not solo_audio:
        return validos[0] if validos else None
    pedidas = [p for p in palabras(pedido) if p not in RELLENO]

    def orden(r):
        titulo = palabras(r.get("title") or "")
        todo = titulo + palabras(r.get("channel") or "")
        return (
            -sum(esta(p, todo) for p in pedidas),
            (r.get("duration") or 0) > 900,
            "video" in titulo,
            not INVITADOS.isdisjoint(titulo) and INVITADOS.isdisjoint(palabras(pedido)),
            "audio" not in titulo,
        )

    return min(validos, key=orden)


def base_comando():
    return [str(PYTHON), "-m", "yt_dlp", "--ignore-config", "--js-runtimes", "node", "--color", "never"]


def comando_canciones(pedido):
    url = f"https://music.youtube.com/search?q={urllib.parse.quote(pedido, safe='')}#songs"
    return [
        *base_comando(), "--flat-playlist", "--playlist-items", "1-5", "--no-warnings",
        "--print", "DATO|%(.{id,title})j", "--", url,
    ]


def comando_datos(video):
    return [
        *base_comando(), "--simulate", "--no-warnings", "--print",
        "DATO|%(.{title,artists,artist,channel,album})j", "--", f"https://www.youtube.com/watch?v={video}",
    ]


def comando_respaldo(pedido):
    return [
        *base_comando(), "--flat-playlist", "--no-warnings",
        "--print", "DATO|%(.{id,title,channel,duration})j", "--", "ytsearch15:" + pedido,
    ]


def comando_playlist(url):
    return [
        *base_comando(), "--flat-playlist", "--yes-playlist", "--no-warnings",
        "--print", "DATO|%(.{id,url,title,uploader,channel,playlist_title})j", "--", url,
    ]


def flags_formato(formato):
    if formato == "mp3_320":
        return ["-f", "ba/b", "-x", "--audio-format", "mp3", "--audio-quality", "320K"]
    if formato == "m4a":
        return ["-f", "ba[ext=m4a]/ba/b", "-x", "--audio-format", "m4a", "--audio-quality", "0"]
    return ["-f", "ba/b", "-x", "--audio-format", "mp3", "--audio-quality", "0"]


def construir_comando(linea, carpeta, temporal, cancion=None, respaldo=None, formato="mp3_v0", incrustar_portada=True):
    if cancion:
        # Las canciones de YouTube Music no llevan el artista en el título; nombre limpio sin [id].
        nombre = ["-o", "%(artists.0,artist,channel)s - %(title)s.%(ext)s"]
        titulo = "%(artists.0,artist,channel)s - %(title)s"
        objetivo = f"https://www.youtube.com/watch?v={cancion}"
    else:
        nombre = ["-o", "%(title)s.%(ext)s"]
        titulo = "%(title)s"
        objetivo = f"https://www.youtube.com/watch?v={respaldo}" if respaldo else a_objetivo(linea)
    portada = ["--embed-thumbnail", "--convert-thumbnails", "jpg"] if incrustar_portada else []
    return [
        *base_comando(), *nombre,
        *flags_formato(formato),
        "--embed-metadata", *portada,
        "--no-playlist", "--trim-filenames", "150",
        "-P", f"home:{carpeta}", "-P", f"temp:{temporal}",
        "--no-simulate", "--newline", "--progress", "--progress-delta", "0.15",
        "--progress-template", "download:PROG|%(progress._percent_str)s|%(progress._speed_str)s",
        "--print", f"before_dl:TITULO|{titulo}",
        "--print", "after_move:VID|%(id)s",
        "--print", "after_move:LISTO|%(filepath)s",
        "--", objetivo,
    ]


def explicar_error(texto):
    t = texto.lower()
    casos = [
        (("private video",), "El video es privado"),
        (("confirm your age", "age-restricted"), "Tiene restricción de edad"),
        (("not a bot", "429"), "YouTube limitó las descargas; prueba más tarde"),
        (("country", "region"), "No está disponible en tu país"),
        (("unavailable", "not available", "removed"), "El video no está disponible"),
        (("http error 404",), "El enlace no existe"),
        (("unsupported url",), "Ese enlace no es compatible"),
        (("getaddrinfo", "timed out", "connection", "resolve"), "Problema de conexión"),
        (("ffmpeg", "postprocessing"), "No se pudo convertir el audio"),
        (("no space",), "No hay espacio en el disco"),
    ]
    for claves, mensaje in casos:
        if any(clave in t for clave in claves):
            return mensaje
    return re.sub(r"^ERROR:\s*", "", texto)[:120] or "Error desconocido"


def parsear_porcentaje(texto):
    coincidencia = re.search(r"(\d+(?:\.\d+)?)", texto or "")
    if not coincidencia:
        return None
    return max(0.0, min(100.0, float(coincidencia.group(1))))


def _enriquecer_path():
    """Agrega rutas comunes de winget/FFmpeg/Node al PATH para funcionar sin reiniciar el PC."""
    actual = os.environ.get("PATH", "")
    existentes = {os.path.normcase(p.strip()) for p in actual.split(os.pathsep) if p.strip()}
    candidatas = []

    local = os.environ.get("LOCALAPPDATA", "")
    prog = os.environ.get("PROGRAMFILES", "")
    prog86 = os.environ.get("PROGRAMFILES(X86)", "")

    for base in (
        os.path.join(local, "Microsoft", "WinGet", "Links"),
        os.path.join(prog, "nodejs"),
        os.path.join(prog86, "nodejs"),
        os.path.join(local, "Programs", "nodejs"),
        os.path.join(prog, "FFmpeg", "bin"),
        r"C:\ffmpeg\bin",
    ):
        if base and Path(base).is_dir():
            candidatas.append(base)

    # Paquetes winget de Gyan.FFmpeg cuando aun no se refresca el PATH del sistema.
    paquetes = Path(local) / "Microsoft" / "WinGet" / "Packages" if local else None
    if paquetes and paquetes.is_dir():
        try:
            for carpeta in paquetes.glob("Gyan.FFmpeg*"):
                for ff in carpeta.rglob("ffmpeg.exe"):
                    candidatas.append(str(ff.parent))
                    break
        except OSError:
            pass

    nuevas = [c for c in candidatas if os.path.normcase(c) not in existentes]
    if nuevas:
        os.environ["PATH"] = os.pathsep.join(nuevas + ([actual] if actual else []))


def comprobar():
    _enriquecer_path()
    faltantes = []
    if not PYTHON.exists() or importlib.util.find_spec("yt_dlp") is None:
        faltantes.append("yt-dlp")
    for programa in ("ffmpeg", "node"):
        if not shutil.which(programa):
            faltantes.append(programa)
    if not faltantes:
        return ""
    if "yt-dlp" in faltantes:
        return "Falta yt-dlp. Ejecuta primero Instalar.bat y vuelve a abrir el descargador."
    lista = " y ".join(faltantes)
    return f"No encuentro {lista}. Ejecuta Instalar.bat y vuelve a intentarlo."


class BusEventos:
    """Distribuye eventos SSE en vivo hacia cualquier ventana conectada."""

    def __init__(self):
        self._lock = threading.Lock()
        self._clientes = set()

    def suscribir(self):
        cola = queue.Queue(maxsize=256)
        with self._lock:
            self._clientes.add(cola)
        return cola

    def desuscribir(self, cola):
        with self._lock:
            self._clientes.discard(cola)

    def publicar(self, tipo, datos):
        payload = f"event: {tipo}\ndata: {json.dumps(datos, ensure_ascii=False)}\n\n".encode("utf-8")
        with self._lock:
            clientes = list(self._clientes)
        for cola in clientes:
            try:
                cola.put_nowait(payload)
            except queue.Full:
                try:
                    cola.get_nowait()
                    cola.put_nowait(payload)
                except queue.Empty:
                    pass


class Descargador:
    """Descarga canciones en segundo plano (hasta 3 en paralelo) con cola dinámica."""

    def __init__(self, al_evento):
        self.al_evento = al_evento
        self.candado = threading.Lock()
        self.procesos = set()
        self.detenido = False
        self._pendientes = queue.Queue()
        self._omitidas = set()
        self._trabajadores_activos = 0
        self._expandiendo = 0

    def iniciar(self, canciones, carpeta, solo_audio=True, formato="mp3_v0", incrustar_portada=True):
        tareas = [
            (fila, linea, carpeta, carpeta, solo_audio, formato, incrustar_portada)
            for fila, linea in canciones
        ]
        self.agregar(tareas)

    def iniciar_expansion(self):
        with self.candado:
            self.detenido = False
            self._expandiendo += 1

    def terminar_expansion(self):
        disparar_fin = False
        with self.candado:
            self._expandiendo = max(0, self._expandiendo - 1)
            if self._expandiendo == 0 and self._trabajadores_activos == 0 and self._pendientes.empty():
                disparar_fin = True
        if disparar_fin:
            self.al_evento("fin")

    def omitir(self, fila):
        with self.candado:
            self._omitidas.add(fila)

    def agregar(self, tareas):
        """Agrega tuplas (fila, linea, carpeta_destino, carpeta_raiz, solo_audio, formato, incrustar_portada)."""
        hilos_nuevos = []
        disparar_fin = False
        with self.candado:
            self.detenido = False
            for item in tareas:
                self._omitidas.discard(item[0])
                self._pendientes.put(item)
            faltan = min(A_LA_VEZ, self._pendientes.qsize() + self._trabajadores_activos) - self._trabajadores_activos
            for _ in range(max(0, faltan)):
                self._trabajadores_activos += 1
                hilo = threading.Thread(target=self._trabajar, daemon=True)
                hilos_nuevos.append(hilo)
            if self._trabajadores_activos == 0 and self._expandiendo == 0 and self._pendientes.empty():
                disparar_fin = True
        for hilo in hilos_nuevos:
            hilo.start()
        if disparar_fin:
            self.al_evento("fin")

    def _trabajar(self):
        while True:
            try:
                fila, linea, carpeta_destino, carpeta_raiz, solo_audio, formato, incrustar_portada = self._pendientes.get_nowait()
            except queue.Empty:
                disparar_fin = False
                with self.candado:
                    if not self._pendientes.empty():
                        continue
                    self._trabajadores_activos = max(0, self._trabajadores_activos - 1)
                    if self._trabajadores_activos == 0 and self._expandiendo == 0:
                        disparar_fin = True
                if disparar_fin:
                    self.al_evento("fin")
                return

            with self.candado:
                if fila in self._omitidas:
                    self._omitidas.discard(fila)
                    continue

            if self.detenido:
                resultado, mensaje, archivo = "cancelado", "Cancelada", ""
            else:
                try:
                    resultado, mensaje, archivo = self._descargar(
                        fila, linea, carpeta_destino, carpeta_raiz, solo_audio, formato, incrustar_portada
                    )
                except Exception as error:
                    resultado, mensaje, archivo = "error", f"Error: {error}", ""
            self.al_evento("final", fila, resultado, mensaje, archivo)

    def _abrir(self, comando, temporal):
        """Abre yt-dlp sin buffering de stdout, o devuelve None si ya se pulsó Detener."""
        with self.candado:
            if self.detenido:
                return None
            proceso = subprocess.Popen(
                comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                encoding="utf-8", errors="replace", bufsize=1, cwd=temporal,
                env={**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"},
                creationflags=SIN_VENTANA,
            )
            self.procesos.add(proceso)
            return proceso

    def extraer_playlist(self, url):
        """Devuelve la lista de pistas individuales de un álbum o playlist de YouTube."""
        temporal = tempfile.mkdtemp(prefix="canciones-pl-")
        try:
            entradas, error = self._consultar(comando_playlist(url), temporal)
        finally:
            shutil.rmtree(temporal, ignore_errors=True)
        pistas = []
        vistos = set()
        for item in entradas:
            vid = (item.get("id") or "").strip()
            item_url = (item.get("url") or "").strip()
            if vid and not item_url.startswith("http"):
                item_url = f"https://www.youtube.com/watch?v={vid}"
            if not item_url or item_url in vistos:
                continue
            vistos.add(item_url)
            titulo = (item.get("title") or "").strip()
            if titulo.lower() in ("[deleted video]", "[private video]"):
                continue
            autor = (item.get("uploader") or item.get("channel") or "").strip()
            if autor.endswith(" - Topic"):
                autor = autor[:-8].strip()
            nombre = f"{autor} - {titulo}" if autor and titulo and autor.lower() not in titulo.lower() else (titulo or item_url)
            pistas.append({
                "pedido": item_url,
                "titulo": nombre,
                "album": (item.get("playlist_title") or "").strip(),
            })
        return pistas, error

    def _consultar(self, comando, temporal):
        """Devuelve los datos que imprime yt-dlp y el último error, si lo hubo."""
        proceso = self._abrir(comando, temporal)
        datos, error = [], ""
        if not proceso:
            return datos, error
        try:
            for salida in proceso.stdout:
                if salida.startswith("DATO|"):
                    datos.append(json.loads(salida.strip()[5:]))
                elif salida.startswith("ERROR:"):
                    error = salida.strip()
            proceso.wait()
        except ValueError:
            pass
        finally:
            with self.candado:
                self.procesos.discard(proceso)
        return datos, error

    def _buscar_cancion(self, pedido, temporal):
        """Id de la versión de solo audio, o None si ninguna coincide con claridad."""
        resultados, _ = self._consultar(comando_canciones(pedido), temporal)
        if not resultados:
            resultados, _ = self._consultar(comando_canciones(pedido), temporal)
        candidatas = [c for c in resultados if c.get("id") and titulo_coincide(pedido, c.get("title") or "")]
        if INVITADOS.isdisjoint(palabras(pedido)):
            candidatas.sort(key=lambda c: not INVITADOS.isdisjoint(palabras(c["title"])))
        for candidata in candidatas[:3]:
            for datos in self._consultar(comando_datos(candidata["id"]), temporal)[0]:
                artistas = " ".join([
                    *(datos.get("artists") or []),
                    datos.get("artist") or "",
                    datos.get("channel") or "",
                ])
                if (
                    artista_coincide(pedido, datos.get("title") or "", artistas)
                    and versiones(datos.get("album") or "") <= versiones(pedido)
                ):
                    return candidata["id"]
        return None

    def _descargar(self, fila, linea, carpeta_destino, carpeta_raiz, solo_audio, formato, incrustar_portada):
        vid_directo = extraer_video_id(linea)
        existente = buscar_ya_descargada(carpeta_raiz, video_id=vid_directo, pedido=linea)
        if existente:
            return "duplicada", "Ya descargada", existente

        Path(carpeta_destino).mkdir(parents=True, exist_ok=True)
        temporal = tempfile.mkdtemp(prefix="canciones-")
        listas, error, cancion, respaldo, archivo, vid_final = 0, "", None, None, "", ""
        por_nombre = a_objetivo(linea).startswith("ytsearch1:")
        buscar = solo_audio and por_nombre
        modo = "url" if not por_nombre else ("audio" if buscar else "youtube")
        etiqueta_conv = "Guardando M4A…" if formato == "m4a" else "Convirtiendo a MP3…"
        try:
            if buscar:
                self.al_evento("estado", fila, "buscando_audio", "Buscando solo audio…", 10.0, "")
                cancion = self._buscar_cancion(linea, temporal)
            if por_nombre and not cancion:
                modo = "respaldo" if buscar else "youtube"
                self.al_evento("estado", fila, "buscando", "Buscando en YouTube…", 14.0, "")
                resultados, fallo = self._consultar(comando_respaldo(linea), temporal)
                if self.detenido:
                    return "cancelado", "Cancelada", ""
                elegido = elegir_respaldo(linea, resultados, solo_audio)
                if not elegido:
                    if resultados:
                        return "error", "Solo hay remixes u otras versiones", ""
                    return "error", explicar_error(fallo) if fallo else "No se encontró", ""
                respaldo = elegido["id"]

            vid_resuelto = cancion or respaldo or vid_directo
            if vid_resuelto:
                existente = buscar_ya_descargada(carpeta_raiz, video_id=vid_resuelto)
                if existente:
                    return "duplicada", "Ya descargada", existente

            comando = construir_comando(
                linea, carpeta_destino, temporal, cancion, respaldo,
                formato=formato, incrustar_portada=incrustar_portada,
            )
            proceso = self._abrir(comando, temporal)
            if not proceso:
                return "cancelado", "Cancelada", ""
            self.al_evento("estado", fila, "preparando", "Conectando…", 16.0, "")
            try:
                for salida in proceso.stdout:
                    salida = salida.strip()
                    if salida.startswith("TITULO|"):
                        self.al_evento("titulo", fila, salida[7:], modo)
                        self.al_evento("estado", fila, "descargando", "Descargando…", 18.0, "")
                    elif salida.startswith("PROG|"):
                        partes = salida.split("|")
                        avance_txt = partes[1].strip() if len(partes) > 1 else ""
                        velocidad = partes[2].strip() if len(partes) > 2 else ""
                        if velocidad.lower() in ("unknown", "n/a", "none"):
                            velocidad = ""
                        pct = parsear_porcentaje(avance_txt)
                        if avance_txt.startswith("100") or (pct is not None and pct >= 99.9):
                            self.al_evento("estado", fila, "convirtiendo", etiqueta_conv, 94.0, "")
                        else:
                            progreso = 18.0 + (pct * 0.72) if pct is not None else 25.0
                            etiqueta = f"Descargando {avance_txt}"
                            self.al_evento("estado", fila, "descargando", etiqueta, round(progreso, 1), velocidad)
                    elif salida.startswith("VID|"):
                        vid_final = salida[4:].strip()
                    elif salida.startswith("LISTO|"):
                        listas += 1
                        archivo = salida[6:].strip()
                        vid_guardar = vid_final or cancion or respaldo or vid_directo
                        if vid_guardar and archivo:
                            registrar_id_descargado(vid_guardar, archivo)
                    elif salida.startswith("ERROR:"):
                        error = salida
                codigo = proceso.wait()
            finally:
                with self.candado:
                    self.procesos.discard(proceso)
        finally:
            shutil.rmtree(temporal, ignore_errors=True)

        if self.detenido and codigo != 0:
            return "cancelado", "Cancelada", ""
        if codigo != 0:
            motivo = explicar_error(error)
            return "error", f"{motivo} ({listas} sí se descargaron)" if listas else motivo, archivo
        if not listas:
            return "error", "No se encontró", ""
        if listas > 1:
            return "listo", f"Listas {listas} canciones", archivo
        if buscar:
            if cancion:
                return "listo", "Lista (solo audio)", archivo
            return "revisar", "Lista, revisa la versión", archivo
        return "listo", "Lista", archivo

    def detener(self):
        with self.candado:
            self.detenido = True
            procesos = list(self.procesos)
        for proceso in procesos:
            if proceso.poll() is None:
                subprocess.run(
                    ["taskkill", "/T", "/F", "/PID", str(proceso.pid)],
                    capture_output=True, creationflags=SIN_VENTANA,
                )


class ControladorApp:
    """Coordina estado, configuración persistente, historial, diálogos nativos y eventos SSE."""

    def __init__(self, al_cerrar=None):
        self.bus = BusEventos()
        self._lock = threading.Lock()
        self._dialog_lock = threading.Lock()
        self.al_cerrar = al_cerrar

        cfg = self._cargar_config()
        self.carpeta = cfg["carpeta"]
        self.solo_audio = cfg["solo_audio"]
        self.expandir_playlists = cfg["expandir_playlists"]
        self.subcarpeta_album = cfg["subcarpeta_album"]
        self.incrustar_portada = cfg["incrustar_portada"]
        self.formato = cfg["formato"]
        self.color_acento = cfg["color_acento"]
        self.sonido_fin = cfg["sonido_fin"]
        self.ultima_actualizacion_ytdlp = cfg["ultima_actualizacion_ytdlp"]

        self.trabajando = False
        self.preparando = False
        self.mensaje_preparando = ""
        self.deteniendo = False
        self.actualizando_ytdlp = False
        self.actualizando_app = False
        self.actualizacion_app = {"disponible": False, "version": "", "sha": "", "nota": ""}
        self.ultima_completada = None
        self.canciones = []
        self._indice = {}
        self._lote = {"total": 0, "listo": 0, "revisar": 0, "duplicada": 0}
        self._archivos_validos = set()
        self.historial = self._cargar_historial()
        self._contador_id = 0
        self.problema_entorno = comprobar()
        self.descargador = Descargador(self._recibir_evento)
        self._programar_actualizacion_silenciosa()
        self._programar_revision_update_app()

    def _cargar_config(self):
        defecto = {
            "carpeta": str(CARPETA_INICIAL),
            "solo_audio": True,
            "expandir_playlists": True,
            "subcarpeta_album": True,
            "incrustar_portada": True,
            "formato": "mp3_v0",
            "color_acento": "#22c55e",
            "sonido_fin": True,
            "ultima_actualizacion_ytdlp": 0,
        }
        if not CONFIG_PATH.is_file():
            return defecto
        try:
            crudo = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if not isinstance(crudo, dict):
                return defecto
        except (OSError, json.JSONDecodeError):
            return defecto
        carpeta = str(crudo.get("carpeta") or "").strip() or defecto["carpeta"]
        formato = str(crudo.get("formato") or "mp3_v0")
        if formato not in FORMATOS_VALIDOS:
            formato = "mp3_v0"
        color = str(crudo.get("color_acento") or "#22c55e").strip().lower()
        if not re.fullmatch(r"#[0-9a-f]{6}", color):
            color = "#22c55e"
        try:
            ultima_act = int(crudo.get("ultima_actualizacion_ytdlp") or 0)
        except (TypeError, ValueError):
            ultima_act = 0
        return {
            "carpeta": carpeta,
            "solo_audio": bool(crudo.get("solo_audio", True)),
            "expandir_playlists": bool(crudo.get("expandir_playlists", True)),
            "subcarpeta_album": bool(crudo.get("subcarpeta_album", True)),
            "incrustar_portada": bool(crudo.get("incrustar_portada", True)),
            "formato": formato,
            "color_acento": color,
            "sonido_fin": bool(crudo.get("sonido_fin", True)),
            "ultima_actualizacion_ytdlp": ultima_act,
        }

    def _guardar_config(self, cfg):
        try:
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass

    def _config_actual_bloqueado(self):
        return {
            "carpeta": self.carpeta,
            "solo_audio": self.solo_audio,
            "expandir_playlists": self.expandir_playlists,
            "subcarpeta_album": self.subcarpeta_album,
            "incrustar_portada": self.incrustar_portada,
            "formato": self.formato,
            "color_acento": self.color_acento,
            "sonido_fin": self.sonido_fin,
            "ultima_actualizacion_ytdlp": self.ultima_actualizacion_ytdlp,
        }

    def _programar_actualizacion_silenciosa(self):
        """Actualiza yt-dlp en segundo plano sin mostrar avisos, como maximo una vez cada 24 h."""
        if self.problema_entorno or not PYTHON.exists():
            return
        if time.time() - self.ultima_actualizacion_ytdlp < 86400:
            return

        def _correr():
            time.sleep(4)
            with self._lock:
                if self.trabajando or self.actualizando_ytdlp:
                    return
                self.actualizando_ytdlp = True
            try:
                proc = subprocess.run(
                    [str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-U", "yt-dlp[default]"],
                    capture_output=True, creationflags=SIN_VENTANA, timeout=120,
                )
                if proc.returncode == 0:
                    with self._lock:
                        self.ultima_actualizacion_ytdlp = int(time.time())
                        cfg = self._config_actual_bloqueado()
                    self._guardar_config(cfg)
            except Exception:
                pass
            finally:
                with self._lock:
                    self.actualizando_ytdlp = False

        threading.Thread(target=_correr, daemon=True).start()

    def actualizar_config(self, datos):
        with self._lock:
            if "carpeta" in datos and str(datos["carpeta"]).strip():
                self.carpeta = str(Path(str(datos["carpeta"]).strip()))
            if "solo_audio" in datos:
                self.solo_audio = bool(datos["solo_audio"])
            if "expandir_playlists" in datos:
                self.expandir_playlists = bool(datos["expandir_playlists"])
            if "subcarpeta_album" in datos:
                self.subcarpeta_album = bool(datos["subcarpeta_album"])
            if "incrustar_portada" in datos:
                self.incrustar_portada = bool(datos["incrustar_portada"])
            if "formato" in datos and datos["formato"] in FORMATOS_VALIDOS:
                self.formato = datos["formato"]
            if "color_acento" in datos:
                c = str(datos["color_acento"] or "").strip().lower()
                if re.fullmatch(r"#[0-9a-f]{6}", c):
                    self.color_acento = c
            if "sonido_fin" in datos:
                self.sonido_fin = bool(datos["sonido_fin"])
            cfg = self._config_actual_bloqueado()
        self._guardar_config(cfg)
        self.bus.publicar("config", cfg)
        return True, cfg

    def _cargar_historial(self):
        if not HISTORIAL_PATH.is_file():
            return []
        try:
            crudo = json.loads(HISTORIAL_PATH.read_text(encoding="utf-8"))
            if not isinstance(crudo, list):
                return []
        except (OSError, json.JSONDecodeError):
            return []
        valido = []
        for item in crudo[:MAX_HISTORIAL]:
            if not isinstance(item, dict) or not item.get("titulo"):
                continue
            archivo = (item.get("archivo") or "").strip()
            if archivo:
                self._archivos_validos.add(os.path.normcase(os.path.abspath(archivo)))
            valido.append({
                "id": str(item.get("id") or f"h{len(valido) + 1}"),
                "pedido": str(item.get("pedido") or ""),
                "titulo": str(item.get("titulo") or ""),
                "album": str(item.get("album") or ""),
                "estado": str(item.get("estado") or "Lista"),
                "resultado": "revisar" if item.get("resultado") == "revisar" else "listo",
                "archivo": archivo,
                "modo": str(item.get("modo") or "audio"),
                "hora": str(item.get("hora") or ""),
            })
        return valido

    def _guardar_historial(self, items):
        limpio = [{k: v for k, v in h.items() if k != "existe"} for h in items[:MAX_HISTORIAL]]
        try:
            HISTORIAL_PATH.write_text(
                json.dumps(limpio, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except OSError:
            pass

    def _historial_con_estado_bloqueado(self):
        salida = []
        for h in self.historial:
            copia = dict(h)
            ruta = copia.get("archivo") or ""
            copia["existe"] = bool(ruta and Path(ruta).is_file())
            salida.append(copia)
        return salida

    def _calcular_resumen_bloqueado(self):
        listo_mov = self._lote["listo"]
        revisar_mov = self._lote["revisar"]
        dup_mov = self._lote.get("duplicada", 0)
        movidas = listo_mov + revisar_mov + dup_mov
        restantes = len(self.canciones)
        total = max(self._lote["total"], movidas + restantes)
        error = sum(1 for c in self.canciones if c["resultado"] == "error")
        cancelado = sum(1 for c in self.canciones if c["resultado"] == "cancelado")
        listo_en_cola = sum(1 for c in self.canciones if c["resultado"] == "listo")
        revisar_en_cola = sum(1 for c in self.canciones if c["resultado"] == "revisar")
        dup_en_cola = sum(1 for c in self.canciones if c["resultado"] == "duplicada")
        listo = listo_mov + listo_en_cola
        revisar = revisar_mov + revisar_en_cola
        duplicada = dup_mov + dup_en_cola
        terminadas = listo + revisar + duplicada + error + cancelado
        activas = sum(
            1 for c in self.canciones
            if c["resultado"] is None and c["fase"] not in ("en_espera",)
        )
        suma_prog = (movidas * 100.0) + sum(c["progreso"] for c in self.canciones)
        progreso_global = round(suma_prog / total, 1) if total else 0.0
        return {
            "total": total,
            "terminadas": terminadas,
            "activas": activas,
            "listo": listo,
            "revisar": revisar,
            "duplicada": duplicada,
            "error": error,
            "cancelado": cancelado,
            "progreso": progreso_global,
        }

    def snapshot(self):
        with self._lock:
            return self._snapshot_bloqueado()

    def _snapshot_bloqueado(self):
        return {
            **self._config_actual_bloqueado(),
            "trabajando": self.trabajando,
            "preparando": self.preparando,
            "mensaje_preparando": self.mensaje_preparando,
            "deteniendo": self.deteniendo,
            "actualizando_ytdlp": self.actualizando_ytdlp,
            "actualizando_app": self.actualizando_app,
            "actualizacion_app": dict(self.actualizacion_app),
            "ultima_completada": dict(self.ultima_completada) if self.ultima_completada else None,
            "problema_entorno": self.problema_entorno,
            "canciones": [dict(c) for c in self.canciones],
            "historial": self._historial_con_estado_bloqueado(),
            "resumen": self._calcular_resumen_bloqueado(),
        }

    def _recibir_evento(self, tipo, *datos):
        if tipo == "fin":
            with self._lock:
                self.trabajando = False
                self.preparando = False
                self.mensaje_preparando = ""
                self.deteniendo = False
                faltantes = [
                    c["pedido"] for c in self.canciones
                    if c["resultado"] not in ("listo", "revisar", "duplicada")
                ]
                resumen_lote = self._calcular_resumen_bloqueado()
                if not self.canciones:
                    self._lote = {"total": 0, "listo": 0, "revisar": 0, "duplicada": 0}
                    self.ultima_completada = None
                resumen_actual = self._calcular_resumen_bloqueado()
            self.bus.publicar("fin", {
                "faltantes": faltantes,
                "resumen": resumen_actual,
                "resumen_lote": resumen_lote,
                "limpio": len(faltantes) == 0,
            })
            return

        if tipo == "estado":
            fila, fase, mensaje, progreso, velocidad = datos
            with self._lock:
                item = self._indice.get(fila)
                if not item:
                    return
                item["fase"] = fase
                item["estado"] = mensaje
                item["progreso"] = progreso
                item["velocidad"] = velocidad
                copia = dict(item)
                resumen = self._calcular_resumen_bloqueado()
            self.bus.publicar("track", {"track": copia, "resumen": resumen})
            return

        if tipo == "titulo":
            fila, titulo, modo = datos
            with self._lock:
                item = self._indice.get(fila)
                if not item:
                    return
                item["titulo"] = titulo
                if item.get("modo") not in ("playlist", "spotify"):
                    item["modo"] = modo
                copia = dict(item)
                resumen = self._calcular_resumen_bloqueado()
            self.bus.publicar("track", {"track": copia, "resumen": resumen})
            return

        if tipo == "final":
            fila, resultado, mensaje, archivo = datos
            guardar = None
            with self._lock:
                item = self._indice.get(fila)
                if not item:
                    return
                item["resultado"] = resultado
                item["fase"] = resultado
                item["estado"] = mensaje
                item["velocidad"] = ""
                item["progreso"] = 100.0 if resultado in ("listo", "revisar", "duplicada") else item["progreso"]
                if archivo:
                    item["archivo"] = archivo
                    self._archivos_validos.add(os.path.normcase(os.path.abspath(archivo)))
                copia = dict(item)
                if resultado == "duplicada":
                    self._lote["duplicada"] += 1
                    self.canciones = [c for c in self.canciones if c["id"] != fila]
                    self._indice.pop(fila, None)
                    ultima = dict(self.ultima_completada) if self.ultima_completada else None
                    resumen = self._calcular_resumen_bloqueado()
                    entrada_hist = None
                elif resultado in ("listo", "revisar"):
                    self._lote[resultado] += 1
                    self.canciones = [c for c in self.canciones if c["id"] != fila]
                    self._indice.pop(fila, None)
                    entrada_hist = {
                        "id": f"h{int(time.time() * 1000)}-{fila}",
                        "pedido": item["pedido"],
                        "titulo": item["titulo"] or item["pedido"],
                        "album": item.get("album") or "",
                        "estado": mensaje,
                        "resultado": resultado,
                        "archivo": item["archivo"],
                        "modo": item.get("modo") or "audio",
                        "hora": time.strftime("%H:%M"),
                        "existe": bool(item["archivo"] and Path(item["archivo"]).is_file()),
                    }
                    self.historial.insert(0, {k: v for k, v in entrada_hist.items() if k != "existe"})
                    if len(self.historial) > MAX_HISTORIAL:
                        self.historial = self.historial[:MAX_HISTORIAL]
                    guardar = [dict(h) for h in self.historial]
                    self.ultima_completada = {
                        "id": entrada_hist["id"],
                        "titulo": entrada_hist["titulo"],
                        "resultado": resultado,
                    }
                    ultima = dict(self.ultima_completada)
                    resumen = self._calcular_resumen_bloqueado()
                else:
                    entrada_hist = None
                    ultima = dict(self.ultima_completada) if self.ultima_completada else None
                    resumen = self._calcular_resumen_bloqueado()
            if resultado == "duplicada":
                self.bus.publicar("skipped", {
                    "track": copia,
                    "resumen": resumen,
                })
            elif guardar is not None:
                self._guardar_historial(guardar)
                self.bus.publicar("completed", {
                    "track": copia,
                    "historyItem": entrada_hist,
                    "resumen": resumen,
                    "ultima_completada": ultima,
                })
            else:
                self.bus.publicar("track", {"track": copia, "resumen": resumen, "ultima_completada": ultima})

    def _crear_item_bloqueado(self, pedido, titulo="", modo=None, album="", destino=""):
        self._contador_id += 1
        tid = f"t{self._contador_id}"
        if modo is None:
            modo = "url" if not a_objetivo(pedido).startswith("ytsearch1:") else ("audio" if self.solo_audio else "youtube")
        item = {
            "id": tid,
            "pedido": pedido,
            "titulo": titulo,
            "album": album,
            "destino": destino or self.carpeta,
            "estado": "En espera",
            "fase": "en_espera",
            "progreso": 0.0,
            "velocidad": "",
            "resultado": None,
            "archivo": "",
            "modo": modo,
        }
        self.canciones.append(item)
        self._indice[tid] = item
        return tid

    def _filtrar_y_encolar_bloqueado(self, entradas, cfg):
        """Agrega entradas nuevas a la cola evitando duplicados en disco o ya en cola."""
        carpeta = cfg["carpeta"]
        por_id, por_nombre = indexar_descargados(carpeta)
        en_cola_ids = set()
        en_cola_pedidos = set()
        for existente in self.canciones:
            en_cola_pedidos.add(existente["pedido"].strip().lower())
            vid_c = extraer_video_id(existente["pedido"])
            if vid_c:
                en_cola_ids.add(vid_c)

        tareas = []
        ya_en_disco = 0
        ya_en_cola = 0

        for pedido, titulo, modo, album in entradas:
            clave_ped = pedido.strip().lower()
            vid = extraer_video_id(pedido)
            if clave_ped in en_cola_pedidos or (vid and vid in en_cola_ids):
                ya_en_cola += 1
                continue
            if vid and vid in por_id:
                ya_en_disco += 1
                continue
            if not vid:
                candidato = titulo or pedido
                clave_nom = tuple(palabras(candidato)) if not candidato.startswith("http") else ()
                if len(clave_nom) >= 2 and clave_nom in por_nombre:
                    ya_en_disco += 1
                    continue

            en_cola_pedidos.add(clave_ped)
            if vid:
                en_cola_ids.add(vid)

            carpeta_destino = carpeta
            if cfg["subcarpeta_album"] and album:
                sub = limpiar_nombre_carpeta(album)
                if sub:
                    carpeta_destino = str(Path(carpeta) / sub)

            tid = self._crear_item_bloqueado(
                pedido, titulo=titulo, modo=modo, album=album, destino=carpeta_destino
            )
            tareas.append((
                tid, pedido, carpeta_destino, carpeta,
                cfg["solo_audio"], cfg["formato"], cfg["incrustar_portada"],
            ))

        self._lote["total"] += len(tareas)
        return tareas, ya_en_disco, ya_en_cola

    def _expandir_y_encolar(self, lista, cfg):
        try:
            expandidas = []
            errores_lectura = []
            for linea in lista:
                if self.descargador.detenido:
                    break
                if es_url_spotify(linea):
                    pistas, err_sp = extraer_spotify(linea)
                    if pistas:
                        for pista in pistas:
                            expandidas.append((pista["pedido"], pista["titulo"], "spotify", pista["album"]))
                    elif err_sp:
                        errores_lectura.append(err_sp)
                    continue
                if es_url_playlist(linea, cfg["expandir_playlists"]):
                    pistas, _ = self.descargador.extraer_playlist(a_objetivo(linea))
                    if pistas:
                        for pista in pistas:
                            expandidas.append((pista["pedido"], pista["titulo"], "playlist", pista["album"]))
                        continue
                expandidas.append((linea, "", None, ""))

            if self.descargador.detenido:
                return

            with self._lock:
                self.preparando = False
                self.mensaje_preparando = ""
                tareas, ya_en_disco, ya_en_cola = self._filtrar_y_encolar_bloqueado(expandidas, cfg)
                self._lote["duplicada"] += ya_en_disco
                snap = self._snapshot_bloqueado()
            self.bus.publicar("snapshot", snap)
            if errores_lectura:
                self.bus.publicar("notice", {"error": errores_lectura[0]})
            if ya_en_disco or ya_en_cola or (len(tareas) > 0 and any(es_url_spotify(l) for l in lista)):
                self.bus.publicar("notice", {
                    "agregadas": len(tareas),
                    "ya_en_disco": ya_en_disco,
                    "ya_en_cola": ya_en_cola,
                })
            if tareas:
                self.descargador.agregar(tareas)
        finally:
            with self._lock:
                self.preparando = False
                self.mensaje_preparando = ""
            self.descargador.terminar_expansion()

    def iniciar_descarga(self, texto, datos=None):
        datos = datos or {}
        problema = comprobar()
        with self._lock:
            self.problema_entorno = problema
            if problema:
                return False, problema
            en_curso = self.trabajando
        lista = leer_lista(texto or "")
        if not lista:
            return False, "Escribe al menos una canción o pega un enlace."
        ruta = (datos.get("carpeta") or self.carpeta).strip() or str(CARPETA_INICIAL)
        try:
            Path(ruta).mkdir(parents=True, exist_ok=True)
        except OSError as error:
            return False, f"No se puede usar esa carpeta: {error}"

        with self._lock:
            if not en_curso:
                self.carpeta = str(Path(ruta))
                if "solo_audio" in datos:
                    self.solo_audio = bool(datos["solo_audio"])
                if "expandir_playlists" in datos:
                    self.expandir_playlists = bool(datos["expandir_playlists"])
                if "subcarpeta_album" in datos:
                    self.subcarpeta_album = bool(datos["subcarpeta_album"])
                if "incrustar_portada" in datos:
                    self.incrustar_portada = bool(datos["incrustar_portada"])
                if datos.get("formato") in FORMATOS_VALIDOS:
                    self.formato = datos["formato"]
            cfg = self._config_actual_bloqueado()
        self._guardar_config(cfg)

        tiene_spotify = any(es_url_spotify(linea) for linea in lista)
        tiene_playlist = any(es_url_playlist(linea, cfg["expandir_playlists"]) for linea in lista)
        if tiene_playlist or tiene_spotify:
            with self._lock:
                if not en_curso:
                    self.trabajando = True
                    self.deteniendo = False
                    self.ultima_completada = None
                    self.canciones = []
                    self._indice = {}
                    self._lote = {"total": 0, "listo": 0, "revisar": 0, "duplicada": 0}
                self.preparando = True
                if tiene_spotify and not tiene_playlist:
                    self.mensaje_preparando = (
                        "Leyendo canciones de Spotify para agregarlas…"
                        if en_curso else "Leyendo enlace de Spotify…"
                    )
                else:
                    self.mensaje_preparando = (
                        "Agregando canciones del álbum o playlist a la cola…"
                        if en_curso else "Leyendo canciones del álbum o playlist…"
                    )
                snap = self._snapshot_bloqueado()
            self.descargador.iniciar_expansion()
            self.bus.publicar("snapshot", snap)
            threading.Thread(
                target=self._expandir_y_encolar,
                args=(lista, cfg),
                daemon=True,
            ).start()
            return True, {
                "state": snap,
                "enqueued": en_curso,
                "agregadas": 0,
                "ya_en_disco": 0,
                "ya_en_cola": 0,
                "expandiendo": True,
            }

        entradas = [(linea, "", None, "") for linea in lista]
        with self._lock:
            if not en_curso:
                self.deteniendo = False
                self.ultima_completada = None
                self.canciones = []
                self._indice = {}
                self._lote = {"total": 0, "listo": 0, "revisar": 0, "duplicada": 0}
            tareas, ya_en_disco, ya_en_cola = self._filtrar_y_encolar_bloqueado(entradas, cfg)
            if tareas:
                self.trabajando = True
            snap = self._snapshot_bloqueado()

        self.bus.publicar("snapshot", snap)
        if tareas:
            self.descargador.agregar(tareas)
        return True, {
            "state": snap,
            "enqueued": en_curso,
            "agregadas": len(tareas),
            "ya_en_disco": ya_en_disco,
            "ya_en_cola": ya_en_cola,
            "expandiendo": False,
        }

    def quitar_de_cola(self, track_id):
        with self._lock:
            item = self._indice.get(track_id)
            if not item:
                return False, "Canción no encontrada en la cola."
            if item["resultado"] is None and item["fase"] != "en_espera":
                return False, "Esta canción ya se está descargando."
            self.canciones = [c for c in self.canciones if c["id"] != track_id]
            self._indice.pop(track_id, None)
            if item["fase"] == "en_espera" and self._lote["total"] > 0:
                self._lote["total"] -= 1
            snap = self._snapshot_bloqueado()
        self.descargador.omitir(track_id)
        self.bus.publicar("snapshot", snap)
        return True, snap

    def reintentar_una(self, track_id):
        problema = comprobar()
        with self._lock:
            self.problema_entorno = problema
            if problema:
                return False, problema
            if self.trabajando:
                return False, "Espera a que termine la descarga actual."
            item = self._indice.get(track_id)
            if not item:
                return False, "Canción no encontrada."
            item["estado"] = "En espera"
            item["fase"] = "en_espera"
            item["progreso"] = 0.0
            item["velocidad"] = ""
            item["resultado"] = None
            item["archivo"] = ""
            self.trabajando = True
            self.deteniendo = False
            cfg = self._config_actual_bloqueado()
            destino = item.get("destino") or cfg["carpeta"]
            linea = item["pedido"]
            copia = dict(item)
            resumen = self._calcular_resumen_bloqueado()
        self.bus.publicar("track", {"track": copia, "resumen": resumen, "trabajando": True})
        self.descargador.agregar([(
            track_id, linea, destino, cfg["carpeta"],
            cfg["solo_audio"], cfg["formato"], cfg["incrustar_portada"],
        )])
        return True, {"track": copia, "resumen": resumen}

    def reintentar_fallidos(self):
        problema = comprobar()
        with self._lock:
            self.problema_entorno = problema
            if problema:
                return False, problema
            if self.trabajando:
                return False, "Espera a que terminen las descargas actuales."
            fallidos = [c for c in self.canciones if c["resultado"] in ("error", "cancelado")]
            if not fallidos:
                return False, "No hay canciones fallidas para reintentar."
            cfg = self._config_actual_bloqueado()
            tareas = []
            for item in fallidos:
                item["estado"] = "En espera"
                item["fase"] = "en_espera"
                item["progreso"] = 0.0
                item["velocidad"] = ""
                item["resultado"] = None
                item["archivo"] = ""
                destino = item.get("destino") or cfg["carpeta"]
                tareas.append((
                    item["id"], item["pedido"], destino, cfg["carpeta"],
                    cfg["solo_audio"], cfg["formato"], cfg["incrustar_portada"],
                ))
            self.trabajando = True
            self.deteniendo = False
            snap = self._snapshot_bloqueado()
        self.bus.publicar("snapshot", snap)
        self.descargador.agregar(tareas)
        return True, {"state": snap, "reintentadas": len(tareas)}

    def buscar_audio_historial(self, hist_id):
        with self._lock:
            for h in self.historial:
                if h.get("id") == hist_id:
                    ruta = h.get("archivo") or ""
                    break
            else:
                return None, "Canción no encontrada en el historial."
        return self._validar_archivo_conocido(ruta)

    def detener(self):
        with self._lock:
            if not self.trabajando:
                return False
            self.deteniendo = True
        self.bus.publicar("deteniendo", {"deteniendo": True})
        threading.Thread(target=self.descargador.detener, daemon=True).start()
        return True

    def elegir_carpeta(self):
        with self._dialog_lock:
            inicial = self.carpeta
            try:
                import tkinter as tk
                from tkinter import filedialog
                raiz = tk.Tk()
                raiz.withdraw()
                raiz.attributes("-topmost", True)
                elegida = filedialog.askdirectory(
                    parent=raiz,
                    title="¿Dónde guardo las canciones?",
                    initialdir=inicial if Path(inicial).exists() else str(Path.home()),
                )
                raiz.destroy()
            except Exception as error:
                return False, f"No se pudo abrir el selector: {error}"
        if elegida:
            nueva = str(Path(elegida))
            with self._lock:
                self.carpeta = nueva
                cfg = self._config_actual_bloqueado()
            self._guardar_config(cfg)
            self.bus.publicar("carpeta", {"carpeta": nueva})
            return True, nueva
        return True, None

    def abrir_carpeta(self, ruta=None):
        destino = (ruta or self.carpeta).strip() or str(CARPETA_INICIAL)
        try:
            Path(destino).mkdir(parents=True, exist_ok=True)
            os.startfile(destino)
            return True, ""
        except OSError as error:
            return False, f"No se pudo abrir la carpeta: {error}"

    def _validar_archivo_conocido(self, ruta):
        if not ruta:
            return None, "No hay archivo asociado."
        ruta_abs = os.path.abspath(ruta)
        normalizado = os.path.normcase(ruta_abs)
        with self._lock:
            permitido = normalizado in self._archivos_validos
        if not permitido or not Path(ruta_abs).is_file():
            return None, "El archivo fue movido o borrado del disco."
        return ruta_abs, ""

    def revelar_archivo(self, ruta):
        ruta_abs, err = self._validar_archivo_conocido(ruta)
        if err:
            return False, err
        try:
            if not _mostrar_en_explorador(ruta_abs):
                subprocess.Popen(f'explorer.exe /select,"{ruta_abs}"', creationflags=SIN_VENTANA)
            return True, ""
        except OSError as error:
            return False, f"No se pudo mostrar el archivo: {error}"

    def reproducir_archivo(self, ruta):
        ruta_abs, err = self._validar_archivo_conocido(ruta)
        if err:
            return False, err
        try:
            os.startfile(ruta_abs)
            return True, ""
        except OSError as error:
            return False, f"No se pudo reproducir el archivo: {error}"

    def limpiar_cola(self):
        with self._lock:
            if self.trabajando:
                return False, "Detén las descargas primero."
            self.canciones = []
            self._indice = {}
            self._lote = {"total": 0, "listo": 0, "revisar": 0, "duplicada": 0}
            self.ultima_completada = None
            snap = self._snapshot_bloqueado()
        self.bus.publicar("snapshot", snap)
        return True, snap

    def limpiar_historial(self):
        with self._lock:
            self.historial = []
            snap = self._snapshot_bloqueado()
        self._guardar_historial([])
        self.bus.publicar("snapshot", snap)
        return True, snap

    def limpiar_historial_rotos(self):
        with self._lock:
            antes = len(self.historial)
            self.historial = [
                h for h in self.historial
                if h.get("archivo") and Path(h["archivo"]).is_file()
            ]
            eliminados = antes - len(self.historial)
            guardar = [dict(h) for h in self.historial]
            snap = self._snapshot_bloqueado()
        self._guardar_historial(guardar)
        self.bus.publicar("snapshot", snap)
        return True, {"state": snap, "eliminados": eliminados}

    def actualizar_ytdlp(self):
        with self._lock:
            if self.trabajando:
                return False, "Espera a que terminen las descargas activas."
            if self.actualizando_ytdlp:
                return False, "Ya se está actualizando yt-dlp."
            if not PYTHON.exists():
                return False, "No se encontró el entorno de Python."
            self.actualizando_ytdlp = True
        self.bus.publicar("ytdlp_update", {"actualizando": True})

        def _correr():
            ok = False
            version = ""
            mensaje = ""
            try:
                proc = subprocess.run(
                    [str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-U", "yt-dlp[default]"],
                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                    creationflags=SIN_VENTANA, timeout=180,
                )
                if proc.returncode == 0:
                    ver = subprocess.run(
                        [str(PYTHON), "-m", "yt_dlp", "--version"],
                        capture_output=True, text=True, encoding="utf-8", errors="replace",
                        creationflags=SIN_VENTANA, timeout=20,
                    )
                    version = (ver.stdout or "").strip()
                    ok = True
                    mensaje = f"yt-dlp actualizado ({version})" if version else "yt-dlp actualizado"
                else:
                    err = (proc.stderr or proc.stdout or "").strip().splitlines()
                    mensaje = err[-1][:120] if err else "No se pudo actualizar yt-dlp"
            except Exception as error:
                mensaje = f"Error al actualizar: {error}"
            finally:
                problema = comprobar()
                with self._lock:
                    self.actualizando_ytdlp = False
                    self.problema_entorno = problema
                self.bus.publicar("ytdlp_update", {
                    "actualizando": False,
                    "ok": ok,
                    "version": version,
                    "mensaje": mensaje,
                    "problema_entorno": problema,
                })

        threading.Thread(target=_correr, daemon=True).start()
        return True, {"actualizando": True}

    def _leer_version_local(self):
        try:
            return VERSION_PATH.read_text(encoding="utf-8").strip() if VERSION_PATH.is_file() else ""
        except OSError:
            return ""

    def _leer_commit_local(self):
        if COMMIT_PATH.is_file():
            try:
                val = COMMIT_PATH.read_text(encoding="utf-8").strip()
                if val:
                    return val
            except OSError:
                pass
        if (BASE_DIR / ".git").exists():
            try:
                proc = subprocess.run(
                    ["git", "rev-parse", "HEAD"],
                    cwd=str(BASE_DIR), capture_output=True, text=True,
                    creationflags=SIN_VENTANA, timeout=5,
                )
                if proc.returncode == 0 and proc.stdout.strip():
                    return proc.stdout.strip()
            except Exception:
                pass
        return ""

    def _guardar_commit_local(self, sha):
        if not sha:
            return
        try:
            COMMIT_PATH.write_text(sha.strip() + "\n", encoding="utf-8")
        except OSError:
            pass

    def _programar_revision_update_app(self):
        def _revisar():
            time.sleep(2)
            info = consultar_update_github(
                self._leer_version_local(),
                self._leer_commit_local(),
            )
            if not info:
                return
            # Si venia de ZIP sin .app_commit y la version coincide, registra el SHA actual como base.
            if not info["disponible"] and info.get("sha") and not self._leer_commit_local():
                self._guardar_commit_local(info["sha"])
                return
            if info["disponible"]:
                with self._lock:
                    self.actualizacion_app = info
                self.bus.publicar("app_update", {"actualizacion_app": info, "actualizando_app": False})

        threading.Thread(target=_revisar, daemon=True).start()

    def aplicar_actualizacion_app(self):
        with self._lock:
            if self.trabajando:
                return False, "Espera a que terminen las descargas activas."
            if self.actualizando_app:
                return False, "Ya se está descargando la actualización."
            if not self.actualizacion_app.get("disponible"):
                return False, "Ya tienes la última versión."
            self.actualizando_app = True
            sha_objetivo = self.actualizacion_app.get("sha") or ""
            info_actual = dict(self.actualizacion_app)

        self.bus.publicar("app_update", {"actualizacion_app": info_actual, "actualizando_app": True})

        def _instalar():
            ok, msg = descargar_y_aplicar_update(BASE_DIR, sha_objetivo)
            if not ok:
                with self._lock:
                    self.actualizando_app = False
                self.bus.publicar("app_update", {
                    "actualizacion_app": info_actual,
                    "actualizando_app": False,
                    "error": msg,
                })
                return

            if sha_objetivo:
                self._guardar_commit_local(sha_objetivo)
            self.bus.publicar("app_update", {
                "actualizacion_app": {"disponible": False, "version": "", "sha": "", "nota": ""},
                "actualizando_app": False,
                "reiniciando": True,
                "mensaje": "Actualizado. Reiniciando aplicación…",
            })
            time.sleep(0.9)
            relanzar_app(BASE_DIR)
            if self.al_cerrar:
                self.al_cerrar()

        threading.Thread(target=_instalar, daemon=True).start()
        return True, {"actualizando_app": True}


def _tupla_version(v):
    nums = [int(x) for x in re.findall(r"\d+", v or "")]
    return tuple(nums) if nums else (0,)


def consultar_update_github(version_local, commit_local):
    """Consulta el ultimo commit y VERSION de GitHub sin requerir Git ni credenciales."""
    headers = {
        "User-Agent": "DescargadorDeCanciones-Updater",
        "Accept": "application/vnd.github+json",
    }
    try:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{GITHUB_REPO}/commits/{GITHUB_BRANCH}",
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except Exception:
        return None

    remote_sha = str(data.get("sha") or "").strip()
    if not remote_sha:
        return None
    nota = str((data.get("commit") or {}).get("message") or "").splitlines()[0][:90]

    remote_version = ""
    try:
        req_v = urllib.request.Request(
            f"https://raw.githubusercontent.com/{GITHUB_REPO}/{GITHUB_BRANCH}/VERSION",
            headers={"User-Agent": "DescargadorDeCanciones-Updater"},
        )
        with urllib.request.urlopen(req_v, timeout=6) as resp_v:
            remote_version = resp_v.read().decode("utf-8", "replace").strip()
    except Exception:
        pass

    version_mayor = bool(
        remote_version and version_local and _tupla_version(remote_version) > _tupla_version(version_local)
    )
    commit_distinto = bool(commit_local and remote_sha.lower() != commit_local.lower())
    disponible = version_mayor or commit_distinto
    return {
        "disponible": disponible,
        "version": remote_version if version_mayor else "",
        "sha": remote_sha,
        "nota": nota,
    }


def descargar_y_aplicar_update(destino_base, sha_objetivo=""):
    """Descarga el ZIP de main y actualiza solo archivos de la app, preservando datos del usuario."""
    zip_url = f"https://github.com/{GITHUB_REPO}/archive/refs/heads/{GITHUB_BRANCH}.zip"
    temporal = Path(tempfile.mkdtemp(prefix="canciones-upd-"))
    archivos_raiz = {"descargador.pyw", "Instalar.bat", "Abrir descargador.bat", "requirements.txt", "VERSION", "README.md", ".gitignore"}
    try:
        req = urllib.request.Request(zip_url, headers={"User-Agent": "DescargadorDeCanciones-Updater"})
        zip_path = temporal / "update.zip"
        with urllib.request.urlopen(req, timeout=45) as resp:
            zip_path.write_bytes(resp.read())

        extraido = temporal / "src"
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extraido)

        carpetas = [p for p in extraido.iterdir() if p.is_dir()]
        if not carpetas:
            return False, "El paquete de actualización está vacío."
        origen = carpetas[0]
        if not (origen / "descargador.pyw").is_file() or not (origen / "ui" / "index.html").is_file():
            return False, "Paquete de actualización incompleto."

        req_antes = (destino_base / "requirements.txt").read_text(encoding="utf-8") if (destino_base / "requirements.txt").is_file() else ""

        for nombre in archivos_raiz:
            src_f = origen / nombre
            if src_f.is_file():
                shutil.copy2(src_f, destino_base / nombre)

        ui_src = origen / "ui"
        ui_dst = destino_base / "ui"
        if ui_src.is_dir():
            shutil.copytree(ui_src, ui_dst, dirs_exist_ok=True)

        req_despues = (destino_base / "requirements.txt").read_text(encoding="utf-8") if (destino_base / "requirements.txt").is_file() else ""
        if req_despues != req_antes and PYTHON.exists():
            subprocess.run(
                [str(PYTHON), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-U", "-r", str(destino_base / "requirements.txt")],
                capture_output=True, creationflags=SIN_VENTANA, timeout=180,
            )

        # Si existe repo git local, sincroniza la referencia si es posible sin romper trabajo local.
        if (destino_base / ".git").exists():
            subprocess.run(
                ["git", "fetch", "origin", GITHUB_BRANCH],
                cwd=str(destino_base), capture_output=True, creationflags=SIN_VENTANA, timeout=15,
            )
        return True, ""
    except Exception as error:
        return False, f"No se pudo descargar la actualización: {error}"
    finally:
        shutil.rmtree(temporal, ignore_errors=True)


def relanzar_app(destino_base):
    """Inicia una nueva instancia limpia tras aplicar una actualización."""
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    ejecutable = pythonw if pythonw.is_file() else PYTHON
    script = destino_base / "descargador.pyw"
    try:
        subprocess.Popen(
            [str(ejecutable), str(script)],
            cwd=str(destino_base),
            creationflags=SIN_VENTANA | getattr(subprocess, "DETACHED_PROCESS", 0),
        )
    except OSError:
        pass


def _mostrar_en_explorador(ruta_abs):
    """Abre el Explorador de Windows con el archivo exacto seleccionado."""
    try:
        import ctypes
        from ctypes import wintypes

        shell32 = ctypes.windll.shell32
        ole32 = ctypes.windll.ole32

        shell32.ILCreateFromPathW.argtypes = [wintypes.LPCWSTR]
        shell32.ILCreateFromPathW.restype = ctypes.c_void_p
        shell32.SHOpenFolderAndSelectItems.argtypes = [
            ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p, wintypes.DWORD,
        ]
        shell32.SHOpenFolderAndSelectItems.restype = ctypes.c_long
        shell32.ILFree.argtypes = [ctypes.c_void_p]
        shell32.ILFree.restype = None

        hr_com = ole32.CoInitialize(None)
        pidl = shell32.ILCreateFromPathW(ruta_abs)
        if not pidl:
            if hr_com in (0, 1):
                ole32.CoUninitialize()
            return False
        try:
            return shell32.SHOpenFolderAndSelectItems(pidl, 0, None, 0) >= 0
        finally:
            shell32.ILFree(pidl)
            if hr_com in (0, 1):
                ole32.CoUninitialize()
    except Exception:
        return False


def crear_handler(controlador):
    ui_raiz = UI_DIR.resolve()

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format, *args):
            # Silenciado: en pythonw.exe sys.stderr es None.
            return

        def _enviar_json(self, datos, codigo=HTTPStatus.OK):
            cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)

        def _leer_json(self):
            largo = int(self.headers.get("Content-Length") or 0)
            if largo <= 0 or largo > 2_000_000:
                return {}
            crudo = self.rfile.read(largo)
            try:
                return json.loads(crudo.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return {}

        def _servir_archivo(self, ruta):
            try:
                resuelto = ruta.resolve()
                resuelto.relative_to(ui_raiz)
            except (OSError, ValueError):
                self.send_error(HTTPStatus.FORBIDDEN)
                return
            if not resuelto.is_file():
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            tipo, _ = mimetypes.guess_type(str(resuelto))
            tipo = tipo or "application/octet-stream"
            if tipo.startswith(("text/", "application/javascript")):
                tipo = f"{tipo}; charset=utf-8"
            contenido = resuelto.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", tipo)
            if resuelto.suffix == ".woff2":
                self.send_header("Cache-Control", "public, max-age=31536000, immutable")
            else:
                self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(contenido)))
            self.end_headers()
            self.wfile.write(contenido)

        def _servir_sse(self):
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()

            cola = controlador.bus.suscribir()
            try:
                inicial = controlador.snapshot()
                self.wfile.write(
                    f"event: snapshot\ndata: {json.dumps(inicial, ensure_ascii=False)}\n\n".encode("utf-8")
                )
                self.wfile.flush()
                while True:
                    try:
                        mensaje = cola.get(timeout=15)
                        self.wfile.write(mensaje)
                        self.wfile.flush()
                    except queue.Empty:
                        self.wfile.write(b": ping\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                controlador.bus.desuscribir(cola)

        def _servir_audio(self, hist_id):
            ruta_abs, err = controlador.buscar_audio_historial(hist_id)
            if err or not ruta_abs:
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            path = Path(ruta_abs)
            tamano = path.stat().st_size
            tipo, _ = mimetypes.guess_type(str(path))
            tipo = tipo or "audio/mpeg"

            inicio, fin = 0, tamano - 1
            rango = self.headers.get("Range")
            es_parcial = False
            if rango and rango.startswith("bytes="):
                m = re.match(r"bytes=(\d*)-(\d*)", rango.strip())
                if m:
                    s_txt, e_txt = m.group(1), m.group(2)
                    if s_txt:
                        inicio = int(s_txt)
                    if e_txt:
                        fin = min(tamano - 1, int(e_txt))
                    elif not s_txt and e_txt:
                        inicio = max(0, tamano - int(e_txt))
                    if inicio >= tamano or inicio > fin:
                        self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                        self.send_header("Content-Range", f"bytes */{tamano}")
                        self.end_headers()
                        return
                    es_parcial = True

            largo = fin - inicio + 1
            self.send_response(HTTPStatus.PARTIAL_CONTENT if es_parcial else HTTPStatus.OK)
            self.send_header("Content-Type", tipo)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(largo))
            if es_parcial:
                self.send_header("Content-Range", f"bytes {inicio}-{fin}/{tamano}")
            self.end_headers()

            try:
                with path.open("rb") as f:
                    f.seek(inicio)
                    restante = largo
                    while restante > 0:
                        bloque = f.read(min(65536, restante))
                        if not bloque:
                            break
                        self.wfile.write(bloque)
                        restante -= len(bloque)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass

        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            ruta = parsed.path
            if ruta == "/" or ruta == "/index.html":
                self._servir_archivo(ui_raiz / "index.html")
            elif ruta.startswith("/ui/"):
                relativo = urllib.parse.unquote(ruta[4:])
                self._servir_archivo(ui_raiz / relativo)
            elif ruta == "/api/state":
                self._enviar_json(controlador.snapshot())
            elif ruta == "/api/events":
                self._servir_sse()
            elif ruta == "/api/audio":
                qs = urllib.parse.parse_qs(parsed.query)
                self._servir_audio((qs.get("id") or [""])[0])
            else:
                self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self):
            parsed = urllib.parse.urlsplit(self.path)
            ruta = parsed.path
            datos = self._leer_json()
            if ruta == "/api/download":
                ok, res = controlador.iniciar_descarga(datos.get("texto", ""), datos)
                self._enviar_json(
                    {"ok": True, **res} if ok else {"ok": False, "error": res},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/settings":
                ok, cfg = controlador.actualizar_config(datos)
                self._enviar_json({"ok": ok, "config": cfg})
            elif ruta == "/api/stop":
                controlador.detener()
                self._enviar_json({"ok": True})
            elif ruta == "/api/remove-queued":
                ok, res = controlador.quitar_de_cola(datos.get("id", ""))
                self._enviar_json(
                    {"ok": True, "state": res} if ok else {"ok": False, "error": res},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/retry-one":
                ok, res = controlador.reintentar_una(datos.get("id", ""))
                self._enviar_json(
                    {"ok": True, **res} if ok else {"ok": False, "error": res},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/retry-failed":
                ok, res = controlador.reintentar_fallidos()
                self._enviar_json(
                    {"ok": True, **res} if ok else {"ok": False, "error": res},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/clear":
                ok, res = controlador.limpiar_cola()
                self._enviar_json(
                    {"ok": True, "state": res} if ok else {"ok": False, "error": res},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/clear-history":
                ok, res = controlador.limpiar_historial()
                self._enviar_json(
                    {"ok": True, "state": res} if ok else {"ok": False, "error": res},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/prune-history":
                ok, res = controlador.limpiar_historial_rotos()
                self._enviar_json({"ok": ok, **res})
            elif ruta == "/api/choose-folder":
                ok, res = controlador.elegir_carpeta()
                self._enviar_json(
                    {"ok": True, "carpeta": res} if ok else {"ok": False, "error": res},
                    HTTPStatus.OK if ok else HTTPStatus.INTERNAL_SERVER_ERROR,
                )
            elif ruta == "/api/open-folder":
                ok, err = controlador.abrir_carpeta(datos.get("carpeta"))
                self._enviar_json(
                    {"ok": True} if ok else {"ok": False, "error": err},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/reveal-file":
                ok, err = controlador.revelar_archivo(datos.get("archivo", ""))
                self._enviar_json(
                    {"ok": True} if ok else {"ok": False, "error": err},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/play-file":
                ok, err = controlador.reproducir_archivo(datos.get("archivo", ""))
                self._enviar_json(
                    {"ok": True} if ok else {"ok": False, "error": err},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/update-ytdlp":
                ok, res = controlador.actualizar_ytdlp()
                self._enviar_json(
                    {"ok": True, **res} if ok else {"ok": False, "error": res},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/app-update":
                ok, res = controlador.aplicar_actualizacion_app()
                self._enviar_json(
                    {"ok": True, **res} if ok else {"ok": False, "error": res},
                    HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
                )
            elif ruta == "/api/shutdown":
                self._enviar_json({"ok": True})
                if controlador.al_cerrar:
                    threading.Thread(target=controlador.al_cerrar, daemon=True).start()
            else:
                self.send_error(HTTPStatus.NOT_FOUND)

    return Handler


def encontrar_navegador_app():
    candidatos = [
        shutil.which("msedge"),
        os.path.join(os.environ.get("PROGRAMFILES(X86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        shutil.which("chrome"),
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Google", "Chrome", "Application", "chrome.exe"),
        os.path.join(os.environ.get("PROGRAMFILES(X86)", ""), "Google", "Chrome", "Application", "chrome.exe"),
    ]
    for ruta in candidatos:
        if ruta and Path(ruta).is_file():
            return ruta
    return None


def principal():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--no-browser", action="store_true")
    args, _ = parser.parse_known_args()

    cierre = threading.Event()
    servidor_ref = []

    def pedir_cierre():
        cierre.set()
        if servidor_ref:
            servidor_ref[0].shutdown()

    controlador = ControladorApp(al_cerrar=pedir_cierre)
    servidor = ThreadingHTTPServer(("127.0.0.1", args.port), crear_handler(controlador))
    servidor.daemon_threads = True
    servidor_ref.append(servidor)
    puerto = servidor.server_address[1]
    url = f"http://127.0.0.1:{puerto}/"

    hilo_http = threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.25}, daemon=True)
    hilo_http.start()

    if args.no_browser:
        print(url, flush=True)
        try:
            while not cierre.is_set():
                time.sleep(0.3)
        except KeyboardInterrupt:
            pass
        controlador.descargador.detener()
        servidor.shutdown()
        return

    navegador = encontrar_navegador_app()
    perfil_temporal = None
    try:
        if navegador:
            perfil_temporal = tempfile.mkdtemp(prefix="canciones-ventana-")
            proceso = subprocess.Popen(
                [
                    navegador,
                    f"--app={url}",
                    "--window-size=1140,780",
                    f"--user-data-dir={perfil_temporal}",
                    "--no-first-run",
                    "--no-default-browser-check",
                    "--disable-extensions",
                ],
                creationflags=SIN_VENTANA,
            )
            while proceso.poll() is None and not cierre.is_set():
                time.sleep(0.25)
        else:
            webbrowser.open(url)
            while not cierre.is_set():
                time.sleep(0.4)
    except KeyboardInterrupt:
        pass
    finally:
        controlador.descargador.detener()
        servidor.shutdown()
        servidor.server_close()
        if perfil_temporal:
            shutil.rmtree(perfil_temporal, ignore_errors=True)


if __name__ == "__main__":
    principal()
