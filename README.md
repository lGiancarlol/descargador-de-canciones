# Descargador de canciones

Una ventanita para Windows que descarga canciones en **MP3**. Escribes el artista y el nombre
de la canción (o pegas un enlace de YouTube), una por línea, y pulsas **Descargar**.

- Busca primero la versión de **solo audio** (YouTube Music), no el videoclip.
- Evita remixes, versiones en vivo, covers, etc., a menos que tú los pidas.
- Descarga 3 canciones a la vez y te dice cuáles salieron bien y cuáles revisar.
- Por defecto guarda en `Música\Canciones` (puedes cambiar la carpeta).

## Cómo instalarlo

1. Arriba en esta página pulsa el botón verde **Code → Download ZIP**.
2. Descomprime el ZIP en una carpeta que no vayas a mover (por ejemplo `Documentos`).
3. Entra en la carpeta y haz doble clic en **`Instalar.bat`**.
   Instala solo lo que te falte: Python, FFmpeg, Node.js y yt-dlp.
   Si Windows muestra un aviso de seguridad, pulsa *Más información → Ejecutar de todas formas*.
4. Si al final dice que reinicies, reinicia el PC.

Listo: tendrás un acceso directo **Descargador de canciones** en el escritorio.

## Cómo usarlo

1. Abre **Descargador de canciones**.
2. Escribe una canción por línea, por ejemplo:
   ```
   Avicii - Wake Me Up
   Alejandro Sanz Amiga mía
   https://www.youtube.com/watch?v=...
   ```
3. Pulsa **Descargar**. Las que fallen se quedan en el cuadro para reintentarlas con un clic.

## Si deja de funcionar

YouTube cambia a menudo. Vuelve a ejecutar **`Instalar.bat`**: actualiza yt-dlp a la última versión.

---

Hecho con [yt-dlp](https://github.com/yt-dlp/yt-dlp). Úsalo solo con música que tengas derecho a descargar.
