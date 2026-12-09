# Descargador de canciones

Aplicación de escritorio para Windows con interfaz oscura moderna para descargar canciones, álbumes y playlists en **MP3** o **M4A** desde **YouTube Music**, **YouTube** y **Spotify**.

![Vista previa de Descargador de canciones](docs/preview.png)

## Características

- **YouTube Music primero (solo audio):** prioriza pistas oficiales de audio y evita remixes, covers, versiones en vivo o karaoke salvo que los escribas explícitamente.
- **Soporte para Spotify y playlists/álbumes:** pega enlaces públicos de canciones, álbumes o playlists de Spotify (`open.spotify.com/...`, `spotify.link/...`) o playlists/álbumes de YouTube y los expande canción por canción.
- **Cola dinámica en paralelo (3 a la vez):** agrega más canciones o playlists mientras descarga sin esperar a que termine el lote actual, cancela temas puntuales en espera y reintenta todos los fallidos con un clic.
- **Nombres limpios y detección automática de duplicados:** guarda archivos con nombres limpios (`Artista - Canción.mp3`) sin `[id]` en el nombre, mientras lleva un índice local (`descargados.json`) y escanea carpeta y subcarpetas para omitir canciones que ya tienes.
- **Historial persistente y mini-reproductor integrado:** cada tema completado pasa automáticamente a la pestaña **Historial** (`historial.json`), dejando limpia la vista principal. Incluye buscador, filtros, reproductor integrado con línea de tiempo y volumen, selección exacta del archivo en el Explorador de Windows y limpieza de archivos movidos.
- **Formatos, portada y organización:** elige entre `MP3 V0`, `MP3 320k` o `M4A rápido`, incrusta metadatos y carátula del álbum (`--embed-thumbnail`) y organiza álbumes/playlists automáticamente en su propia subcarpeta.
- **Personalización, avisos y mantenimiento automático:** selector de color de acento libre en tiempo real con contraste automático, aviso sonoro suave + notificación de Windows al terminar, icono nativo `.ico`, configuración guardada (`config.json`), arrastrar y soltar listas `.txt`, atajo `Ctrl + Enter` y actualización silenciosa en segundo plano de `yt-dlp`.
- **Cero dependencias extra de interfaz:** usa Edge en modo ventana de escritorio (`--app`) respaldado por Python estándar + `yt-dlp`.

## Instalación (Windows)

1. Descarga el repositorio (**Code → Download ZIP**) o clónalo con Git en una carpeta fija (por ejemplo `Documentos`).
2. Haz doble clic en **`Instalar.bat`**.
   - Instala automáticamente solo lo que falte: **Python 3.12**, entorno `.venv` con **yt-dlp**, **FFmpeg** y **Node.js**.
   - Crea el acceso directo **Descargador de canciones** en el Escritorio.
   - Si Windows muestra SmartScreen, pulsa *Más información → Ejecutar de todas formas*.
3. Si el instalador indica que instaló programas nuevos (FFmpeg o Node.js), reinicia el PC antes de usarlo.

## Uso

1. Abre el acceso directo **Descargador de canciones** (o ejecuta **`Abrir descargador.bat`**).
2. Escribe una canción por línea, pega enlaces o arrastra un archivo `.txt`:
   ```text
   Avicii - Wake Me Up
   Alejandro Sanz Amiga mía
   https://www.youtube.com/watch?v=...
   https://www.youtube.com/playlist?list=...
   https://open.spotify.com/album/...
   ```
3. Ajusta tus opciones si quieres (`Solo audio`, formato `MP3 V0 / 320k / M4A`, `Portada`, `Subcarpeta álbum`, `Playlists` o el color en el botón **Color**).
4. Pulsa **Descargar** (o `Ctrl + Enter`). Puedes seguir pegando y pulsando **Agregar a la cola** mientras descarga.

## Si YouTube deja de descargar

La aplicación actualiza `yt-dlp` automáticamente en segundo plano cada 24 horas. Si necesitas forzar la actualización enseguida, vuelve a ejecutar **`Instalar.bat`**.

## Estructura del proyecto

- `descargador.pyw`: servidor local HTTP/SSE, motor `yt-dlp`, extractor público de Spotify, cola concurrente y lanzador de ventana Edge `--app`.
- `ui/`: interfaz web local (`index.html`, `styles.css`, `app.js`, `favicon.svg` y fuentes locales `Sora`, `Manrope` y `JetBrains Mono`).
- `Instalar.bat` / `Abrir descargador.bat`: instalador y lanzador para Windows.
- `requirements.txt`: dependencia única `yt-dlp[default]`.

## Créditos y licencia de uso

Basado originalmente en [Yeison788/descargador-de-canciones](https://github.com/Yeison788/descargador-de-canciones) y construido con [yt-dlp](https://github.com/yt-dlp/yt-dlp) y [FFmpeg](https://ffmpeg.org/). Úsalo únicamente con música que tengas derecho a descargar.
