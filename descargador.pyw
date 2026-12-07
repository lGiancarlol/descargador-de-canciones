"""Ventana sencilla para descargar canciones en MP3 usando yt-dlp."""
import ctypes
import difflib
import json
import os
import queue
import re
import shutil
import importlib.util
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import unicodedata
import urllib.parse
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

# yt-dlp se instala en la misma Python que abre esta ventana (la .venv que crea Instalar.bat).
# Se usa python.exe (no pythonw.exe) para poder leer lo que va imprimiendo.
PYTHON = Path(sys.executable).with_name("python.exe")
CARPETA_INICIAL = Path.home() / "Music" / "Canciones"
A_LA_VEZ = 3
SIN_VENTANA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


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
RELLENO = {"de", "del", "la", "el", "los", "las", "y", "and", "the", "feat", "ft", "con", "x", "official",
           "oficial", "audio", "video", "letra", "lyrics"}


def palabras(texto):
    sin_acentos = unicodedata.normalize("NFKD", texto.lower())
    return re.findall(r"\w+", "".join(c for c in sin_acentos if not unicodedata.combining(c)))


def versiones(texto):
    return {VERSIONES[p] for p in palabras(texto) if p in VERSIONES}


def esta(palabra, lista):
    """Tolera pequeñas erratas en palabras largas (olvidas / olvides)."""
    return palabra in lista or (len(palabra) > 3 and bool(difflib.get_close_matches(palabra, lista, 1, 0.8)))


def titulo_coincide(pedido, titulo):
    pedidas, todas = palabras(pedido), palabras(titulo)
    base = palabras(re.sub(r"\(.*?\)|\[.*?\]", " ", titulo)) or todas
    return (bool(base) and all(esta(p, pedidas) for p in base)
            and versiones(titulo) == versiones(pedido))


def artista_coincide(pedido, titulo, artistas):
    del_titulo = palabras(titulo)
    resto = [p for p in palabras(pedido)
             if p not in RELLENO and p not in VERSIONES and not esta(p, del_titulo)]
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
        return (-sum(esta(p, todo) for p in pedidas), (r.get("duration") or 0) > 900,
                "video" in titulo, not INVITADOS.isdisjoint(titulo) and INVITADOS.isdisjoint(palabras(pedido)),
                "audio" not in titulo)
    return min(validos, key=orden)


def base_comando():
    return [str(PYTHON), "-m", "yt_dlp", "--ignore-config", "--js-runtimes", "node", "--color", "never"]


def comando_canciones(pedido):
    url = f"https://music.youtube.com/search?q={urllib.parse.quote(pedido, safe='')}#songs"
    return [*base_comando(), "--flat-playlist", "--playlist-items", "1-5", "--no-warnings",
            "--print", "DATO|%(.{id,title})j", "--", url]


def comando_datos(video):
    return [*base_comando(), "--simulate", "--no-warnings", "--print",
            "DATO|%(.{title,artists,artist,channel,album})j", "--", f"https://www.youtube.com/watch?v={video}"]


def comando_respaldo(pedido):
    return [*base_comando(), "--flat-playlist", "--no-warnings",
            "--print", "DATO|%(.{id,title,channel,duration})j", "--", "ytsearch15:" + pedido]


def construir_comando(linea, carpeta, temporal, cancion=None, respaldo=None):
    if cancion:
        # Las canciones de YouTube Music no llevan el artista en el título.
        nombre = ["-o", "%(artists.0,artist,channel)s - %(title)s [%(id)s].%(ext)s"]
        titulo = "%(artists.0,artist,channel)s - %(title)s"
        objetivo = f"https://www.youtube.com/watch?v={cancion}"
    else:
        nombre, titulo = [], "%(title)s"
        objetivo = f"https://www.youtube.com/watch?v={respaldo}" if respaldo else a_objetivo(linea)
    return [
        *base_comando(), *nombre,
        "-f", "ba/b", "-x", "--audio-format", "mp3", "--audio-quality", "0",
        "--embed-metadata", "--no-playlist", "--trim-filenames", "150",
        "-P", f"home:{carpeta}", "-P", f"temp:{temporal}",
        "--no-simulate", "--newline", "--progress",
        "--progress-template", "download:PROG|%(progress._percent_str)s",
        "--print", f"before_dl:TITULO|{titulo}",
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
        (("unsupported url",),"Ese enlace no es compatible"),
        (("getaddrinfo", "timed out", "connection", "resolve"), "Problema de conexión"),
        (("ffmpeg", "postprocessing"), "No se pudo convertir a MP3"),
        (("no space",), "No hay espacio en el disco"),
    ]
    for claves, mensaje in casos:
        if any(clave in t for clave in claves):
            return mensaje
    return re.sub(r"^ERROR:\s*", "", texto)[:120] or "Error desconocido"


class Descargador:
    """Descarga las canciones en segundo plano y avisa por una cola."""

    def __init__(self, avisos):
        self.avisos = avisos
        self.candado = threading.Lock()
        self.procesos = set()
        self.detenido = False
        self.solo_audio = True

    def iniciar(self, canciones, carpeta, solo_audio=True):
        self.detenido = False
        self.solo_audio = solo_audio
        pendientes = queue.Queue()
        for item in canciones:
            pendientes.put(item)
        hilos = [threading.Thread(target=self._trabajar, args=(pendientes, carpeta), daemon=True)
                 for _ in range(min(A_LA_VEZ, len(canciones)))]
        for hilo in hilos:
            hilo.start()
        threading.Thread(target=self._esperar, args=(hilos,), daemon=True).start()

    def _esperar(self, hilos):
        for hilo in hilos:
            hilo.join()
        self.avisos.put(("fin",))

    def _trabajar(self, pendientes, carpeta):
        while True:
            try:
                fila, linea = pendientes.get_nowait()
            except queue.Empty:
                return
            if self.detenido:
                estado = ("cancelado", "Cancelada")
            else:
                try:
                    estado = self._descargar(fila, linea, carpeta)
                except Exception as error:
                    estado = ("error", f"Error: {error}")
            self.avisos.put(("final", fila, *estado))

    def _abrir(self, comando, temporal):
        """Abre yt-dlp, o devuelve None si ya se pulsó Detener."""
        with self.candado:
            if self.detenido:
                return None
            proceso = subprocess.Popen(
                comando, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                encoding="utf-8", errors="replace", cwd=temporal,
                env={**os.environ, "PYTHONUTF8": "1"}, creationflags=SIN_VENTANA)
            self.procesos.add(proceso)
            return proceso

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
        if not resultados:  # a veces la búsqueda falla; se intenta una vez más
            resultados, _ = self._consultar(comando_canciones(pedido), temporal)
        candidatas = [c for c in resultados if c.get("id") and titulo_coincide(pedido, c.get("title") or "")]
        # Primero la versión sin invitados, salvo que los hayas pedido.
        if INVITADOS.isdisjoint(palabras(pedido)):
            candidatas.sort(key=lambda c: not INVITADOS.isdisjoint(palabras(c["title"])))
        for candidata in candidatas[:3]:
            for datos in self._consultar(comando_datos(candidata["id"]), temporal)[0]:
                artistas = " ".join([*(datos.get("artists") or []), datos.get("artist") or "",
                                     datos.get("channel") or ""])
                # Un disco de remixes o en vivo puede no decirlo en el título de cada canción.
                if (artista_coincide(pedido, datos.get("title") or "", artistas)
                        and versiones(datos.get("album") or "") <= versiones(pedido)):
                    return candidata["id"]
        return None

    def _descargar(self, fila, linea, carpeta):
        # Cada descarga usa su propia carpeta temporal para no chocar con las demás.
        temporal = tempfile.mkdtemp(prefix="canciones-")
        listas, error, cancion, respaldo = 0, "", None, None
        por_nombre = a_objetivo(linea).startswith("ytsearch1:")
        buscar = self.solo_audio and por_nombre
        try:
            if buscar:
                self.avisos.put(("estado", fila, "Buscando versión de audio…"))
                cancion = self._buscar_cancion(linea, temporal)
            if por_nombre and not cancion:
                self.avisos.put(("estado", fila, "Buscando…"))
                resultados, fallo = self._consultar(comando_respaldo(linea), temporal)
                if self.detenido:
                    return "cancelado", "Cancelada"
                elegido = elegir_respaldo(linea, resultados, self.solo_audio)
                if not elegido:
                    if resultados:
                        return "error", "Solo hay remixes u otras versiones"
                    return "error", explicar_error(fallo) if fallo else "No se encontró"
                respaldo = elegido["id"]
            proceso = self._abrir(construir_comando(linea, carpeta, temporal, cancion, respaldo), temporal)
            if not proceso:
                return "cancelado", "Cancelada"
            self.avisos.put(("estado", fila, "Buscando…"))
            try:
                for salida in proceso.stdout:
                    salida = salida.strip()
                    if salida.startswith("TITULO|"):
                        self.avisos.put(("titulo", fila, salida[7:]))
                        self.avisos.put(("estado", fila, "Descargando…"))
                    elif salida.startswith("PROG|"):
                        avance = salida[5:].strip()
                        self.avisos.put(("estado", fila, "Convirtiendo a MP3…" if avance.startswith("100")
                                         else f"Descargando {avance}"))
                    elif salida.startswith("LISTO|"):
                        listas += 1
                    elif salida.startswith("ERROR:"):
                        error = salida
                codigo = proceso.wait()
            finally:
                with self.candado:
                    self.procesos.discard(proceso)
        finally:
            shutil.rmtree(temporal, ignore_errors=True)

        if self.detenido and codigo != 0:
            return "cancelado", "Cancelada"
        if codigo != 0:
            motivo = explicar_error(error)
            return "error", f"{motivo} ({listas} sí se descargaron)" if listas else motivo
        if not listas:
            return "error", "No se encontró"
        if listas > 1:
            return "listo", f"Listas {listas} canciones"
        if buscar:
            return ("listo", "Lista (solo audio)") if cancion else ("revisar", "Lista, pero revisa la versión")
        return "listo", "Lista"

    def detener(self):
        with self.candado:
            self.detenido = True
            procesos = list(self.procesos)
        for proceso in procesos:
            if proceso.poll() is None:
                # /T cierra también los programas que abrió (por ejemplo, FFmpeg).
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proceso.pid)],
                               capture_output=True, creationflags=SIN_VENTANA)


class Ventana:
    def __init__(self, raiz):
        self.raiz = raiz
        self.avisos = queue.Queue()
        self.descargador = Descargador(self.avisos)
        self.carpeta = tk.StringVar(value=str(CARPETA_INICIAL))
        self.resumen = tk.StringVar(value="Escribe tus canciones y pulsa Descargar.")
        self.solo_audio = tk.BooleanVar(value=True)
        self.lineas, self.resultados = {}, {}
        self.trabajando = False
        self._construir()
        raiz.protocol("WM_DELETE_WINDOW", self.cerrar)
        self._revisar_avisos()

    def _construir(self):
        self.raiz.title("Descargador de canciones")
        escala = self.raiz.winfo_fpixels("1i") / 96
        self.raiz.geometry(f"{int(780 * escala)}x{int(600 * escala)}")
        self.raiz.minsize(int(600 * escala), int(460 * escala))
        estilo = ttk.Style()
        estilo.configure("Treeview", rowheight=int(26 * escala))
        estilo.configure("Titulo.TLabel", font=("Segoe UI", 16, "bold"))
        estilo.configure("Grande.TButton", font=("Segoe UI", 11, "bold"), padding=8)

        marco = ttk.Frame(self.raiz, padding=16)
        marco.pack(fill="both", expand=True)
        marco.columnconfigure(0, weight=1)
        marco.rowconfigure(2, weight=1)
        marco.rowconfigure(5, weight=1)

        ttk.Label(marco, text="Descargador de canciones", style="Titulo.TLabel").grid(sticky="w")
        ttk.Label(marco, text="Una canción por línea: pega el enlace o escribe el artista y el nombre."
                  ).grid(row=1, sticky="w", pady=(2, 6))

        zona = ttk.Frame(marco)
        zona.grid(row=2, sticky="nsew")
        zona.columnconfigure(0, weight=1)
        zona.rowconfigure(0, weight=1)
        self.texto = tk.Text(zona, height=6, font=("Segoe UI", 10), wrap="none", undo=True,
                             relief="solid", borderwidth=1, padx=8, pady=6)
        self.texto.grid(sticky="nsew")
        barra = ttk.Scrollbar(zona, command=self.texto.yview)
        barra.grid(row=0, column=1, sticky="ns")
        self.texto.configure(yscrollcommand=barra.set)
        self.texto.bind("<Button-3>", self._menu_pegar)

        destino = ttk.Frame(marco)
        destino.grid(row=3, sticky="ew", pady=10)
        destino.columnconfigure(1, weight=1)
        ttk.Label(destino, text="Guardar en:").grid(row=0, column=0, padx=(0, 6))
        ttk.Entry(destino, textvariable=self.carpeta, state="readonly").grid(row=0, column=1, sticky="ew")
        self.boton_cambiar = ttk.Button(destino, text="Cambiar…", command=self.elegir_carpeta)
        self.boton_cambiar.grid(row=0, column=2, padx=6)
        ttk.Button(destino, text="Abrir carpeta", command=self.abrir_carpeta).grid(row=0, column=3)

        botones = ttk.Frame(marco)
        botones.grid(row=4, sticky="ew", pady=(0, 10))
        self.boton_descargar = ttk.Button(botones, text="Descargar", style="Grande.TButton",
                                          command=self.descargar)
        self.boton_descargar.pack(side="left")
        self.boton_detener = ttk.Button(botones, text="Detener", style="Grande.TButton",
                                        command=self.detener, state="disabled")
        self.boton_detener.pack(side="left", padx=8)

        self.casilla = ttk.Checkbutton(botones, variable=self.solo_audio,
                                       text="Preferir solo audio (evita videos oficiales)")
        self.casilla.pack(side="left", padx=8)

        tabla = ttk.Frame(marco)
        tabla.grid(row=5, sticky="nsew")
        tabla.columnconfigure(0, weight=1)
        tabla.rowconfigure(0, weight=1)
        self.tabla = ttk.Treeview(tabla, columns=("pedido", "titulo", "estado"), show="headings", height=6)
        for columna, nombre, ancho in (("pedido", "Lo que pediste", 210), ("titulo", "Encontrado", 290),
                                       ("estado", "Estado", 220)):
            self.tabla.heading(columna, text=nombre, anchor="w")
            self.tabla.column(columna, width=int(ancho * escala), anchor="w")
        self.tabla.tag_configure("listo", foreground="#14752f")
        self.tabla.tag_configure("revisar", foreground="#9a5b00")
        self.tabla.tag_configure("error", foreground="#b3261e")
        self.tabla.tag_configure("cancelado", foreground="#6b6b6b")
        self.tabla.grid(sticky="nsew")
        barra2 = ttk.Scrollbar(tabla, command=self.tabla.yview)
        barra2.grid(row=0, column=1, sticky="ns")
        self.tabla.configure(yscrollcommand=barra2.set)

        ttk.Label(marco, textvariable=self.resumen).grid(row=6, sticky="w", pady=(8, 0))
        self.texto.focus_set()

    def _menu_pegar(self, evento):
        menu = tk.Menu(self.raiz, tearoff=False)
        for nombre, accion in (("Cortar", "<<Cut>>"), ("Copiar", "<<Copy>>"), ("Pegar", "<<Paste>>")):
            menu.add_command(label=nombre, command=lambda a=accion: self.texto.event_generate(a))
        menu.tk_popup(evento.x_root, evento.y_root)

    def elegir_carpeta(self):
        elegida = filedialog.askdirectory(title="¿Dónde guardo las canciones?", initialdir=self.carpeta.get())
        if elegida:
            self.carpeta.set(str(Path(elegida)))

    def abrir_carpeta(self):
        try:
            Path(self.carpeta.get()).mkdir(parents=True, exist_ok=True)
            os.startfile(self.carpeta.get())
        except OSError as error:
            messagebox.showerror("Carpeta", f"No se pudo abrir la carpeta:\n{error}")

    def descargar(self):
        lista = leer_lista(self.texto.get("1.0", "end"))
        if not lista:
            messagebox.showinfo("Sin canciones", "Escribe al menos una canción o pega un enlace.")
            return
        try:
            Path(self.carpeta.get()).mkdir(parents=True, exist_ok=True)
        except OSError as error:
            messagebox.showerror("Carpeta", f"No se puede usar esa carpeta:\n{error}")
            return
        self.tabla.delete(*self.tabla.get_children())
        self.lineas = {self.tabla.insert("", "end", values=(linea, "", "En espera")): linea for linea in lista}
        self.resultados = {}
        self._modo(True)
        self._actualizar_resumen()
        self.descargador.iniciar(list(self.lineas.items()), self.carpeta.get(),
                                self.solo_audio.get())

    def detener(self):
        self.boton_detener.configure(state="disabled")
        self.resumen.set("Deteniendo…")
        threading.Thread(target=self.descargador.detener, daemon=True).start()

    def cerrar(self):
        if self.trabajando:
            if not messagebox.askyesno("Salir", "Hay descargas en curso. ¿Detenerlas y salir?"):
                return
            self.descargador.detener()
        self.raiz.destroy()

    def _modo(self, trabajando):
        self.trabajando = trabajando
        libre = "disabled" if trabajando else "normal"
        self.texto.configure(state=libre)
        self.boton_descargar.configure(state=libre)
        self.boton_cambiar.configure(state=libre)
        self.casilla.configure(state=libre)
        self.boton_detener.configure(state="normal" if trabajando else "disabled")

    def _actualizar_resumen(self):
        estados = list(self.resultados.values())
        partes = [f"{len(estados)} de {len(self.lineas)} terminadas"]
        for clave, nombre in (("listo", "correctas"), ("revisar", "por revisar"), ("error", "con error"), ("cancelado", "canceladas")):
            if clave in estados:
                partes.append(f"{estados.count(clave)} {nombre}")
        self.resumen.set(" · ".join(partes))

    def _revisar_avisos(self):
        try:
            while True:
                self._atender(*self.avisos.get_nowait())
        except queue.Empty:
            pass
        self.raiz.after(100, self._revisar_avisos)

    def _atender(self, tipo, *datos):
        if tipo == "fin":
            self._terminar()
        elif tipo == "final":
            fila, resultado, mensaje = datos
            self.resultados[fila] = resultado
            self.tabla.set(fila, "estado", mensaje)
            self.tabla.item(fila, tags=(resultado,))
            self._actualizar_resumen()
        else:
            fila, valor = datos
            self.tabla.set(fila, tipo, valor)

    def _terminar(self):
        self._modo(False)
        self._actualizar_resumen()
        # En el cuadro solo quedan las que faltan, para reintentarlas con un clic.
        faltan = [linea for fila, linea in self.lineas.items() if self.resultados.get(fila) not in ("listo", "revisar")]
        self.texto.delete("1.0", "end")
        self.texto.insert("1.0", "\n".join(faltan))


def comprobar():
    if not PYTHON.exists() or importlib.util.find_spec("yt_dlp") is None:
        return "Falta yt-dlp.\n\nEjecuta primero «Instalar.bat» (doble clic) y vuelve a abrir el descargador."
    for programa in ("ffmpeg", "node"):
        if not shutil.which(programa):
            return (f"No encuentro {programa}, que hace falta para descargar las canciones.\n\n"
                    "Ejecuta «Instalar.bat» y, cuando termine, reinicia el PC.")
    return ""


def principal():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    raiz = tk.Tk()
    problema = comprobar()
    if problema:
        raiz.withdraw()
        messagebox.showerror("Descargador de canciones", problema)
        return
    Ventana(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    principal()
