# Descargador de canciones

## What it is
A Windows desktop application that downloads batches of songs as high-quality MP3 files from YouTube Music (audio-only first) and YouTube via `yt-dlp`, `ffmpeg`, and `node`.

## Who uses it & real scene
Everyday Windows desktop users building offline MP3 collections in low-light or dark-mode desktop environments. They paste or type a list of 1 to 30+ songs (artist + title or YouTube URLs), kick off up to 3 concurrent downloads, watch progress at a glance, and retry any misses in one click.

## Core mechanism
1. Input a list of song names or URLs (one per line, deduplicated).
2. Prefer official audio-only YouTube Music tracks (`solo_audio`), filtering out unrequested remixes, live recordings, covers, karaoke, and featured variants via fuzzy title/artist/album matching.
3. Fall back to ranked YouTube search (`ytsearch15:`) when needed, explicitly flagging fallback downloads as `revisar`.
4. Download 3 songs concurrently in isolated temp directories, convert to V0 MP3 with embedded metadata, and stream real-time per-track progress, overall progress, and live equalizer/activity feedback.
5. Keep failed/cancelled lines ready in the input box on completion for one-click retry.

## Platform & technical constraints
- Platform: Windows 10/11 desktop app launched via `Abrir descargador.bat` / `descargador.pyw`.
- UI shell: Edge `--app` native-style chromeless desktop window backed by Python stdlib `ThreadingHTTPServer` + SSE (`text/event-stream`) + native Windows folder picker (`tkinter.filedialog`) + `os.startfile`.
- Zero new pip dependencies (`requirements.txt` remains `yt-dlp[default]`). Works across Python 3.9–3.15+.
- Language: Spanish UI copy matching the original product.
- Respect `prefers-reduced-motion` and full keyboard accessibility.
