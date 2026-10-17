#!/usr/bin/env python3
"""
STT Dictation via Groq — Modo Bandeja (Windows)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Microfone só abre durante F2. Não degrada áudio do headset.
Anti key-repeat. Retry automático em rate limit.
"""

import sys, threading, time, queue, os, io, wave, logging
from pathlib import Path

LOG_FILE = Path.home() / ".cache" / "stt_dictation" / "stt.log"
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
logging.basicConfig(filename=str(LOG_FILE), level=logging.INFO,
                    format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
_log = lambda m: logging.info(m)

missing = []
try:
    import sounddevice as sd
except ImportError:
    missing.append("sounddevice")
try:
    import numpy as np
except ImportError:
    missing.append("numpy")
try:
    import keyboard
except ImportError:
    missing.append("keyboard")
try:
    import pyperclip
except ImportError:
    missing.append("pyperclip")
try:
    import groq
except ImportError:
    missing.append("groq")
try:
    import pystray
    from PIL import Image, ImageDraw
except ImportError:
    missing.append("pystray pillow")
if missing:
    _log(f"ERRO: {missing}")
    sys.exit(1)

if not os.getenv("GROQ_API_KEY"):
    kf = Path(__file__).parent / "groq_key.txt"
    if kf.exists():
        k = kf.read_text().strip()
        if k:
            os.environ["GROQ_API_KEY"] = k
if not os.getenv("GROQ_API_KEY"):
    _log("ERRO: GROQ_API_KEY")
    sys.exit(1)

HOTKEY = "f4"
SR = 16000
ENVIAR_AUTOMATICO = False   # ← True = cola + ENTER automatico
                           #   False = so cola (voce aperta Enter)
client = groq.Groq()

# ── Estado ────────────────────────────────────────────────────────────────
_stop = threading.Event()
_gravando = False          # ← trava anti key-repeat
_status = "Pronto"
_tray = None

# ── Groq ──────────────────────────────────────────────────────────────────
def transcrever(audio):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())
    buf.seek(0)
    while True:
        try:
            r = client.audio.transcriptions.create(
                file=("a.wav", buf), model="whisper-large-v3-turbo",
                language="pt", response_format="text")
            return r.strip()
        except Exception as e:
            if "429" in str(e):
                _log(f"Rate limit, aguardando 5s...")
                if _stop.wait(5):
                    return ""
                continue
            raise

# ── Gravação (uma por vez) ──────────────────────────────────────────────
def gravar():
    buf = []
    rec = threading.Event(); rec.set()
    def monitor():
        while rec.is_set() and not _stop.is_set():
            if not keyboard.is_pressed(HOTKEY):
                rec.clear()
            time.sleep(0.02)
    threading.Thread(target=monitor, daemon=True).start()
    try:
        with sd.InputStream(samplerate=SR, channels=1,
                            dtype="float32", blocksize=1024) as stream:
            while rec.is_set() and not _stop.is_set():
                chunk, _ = stream.read(1024)
                buf.append(chunk.copy())
    except Exception as e:
        _log(f"Erro audio: {e}")
        return np.array([], dtype=np.float32)
    if not buf:
        return np.array([], dtype=np.float32)
    return np.concatenate(buf, axis=0).flatten()

# ── Processar (com trava anti-duplicacao) ──────────────────────────────
def processar():
    global _gravando, _status
    if _gravando:
        return
    _gravando = True
    _status = "🎤 Gravando..."
    _atualizar()
    _log("Gravando...")
    audio = gravar()
    if _stop.is_set():
        _gravando = False; return
    dur = len(audio) / SR
    if dur < 0.3:
        _log(f"Curto {dur:.1f}s")
        _gravando = False; return
    _status = "⏳ Transcrevendo..."
    _atualizar()
    _log(f"Enviando {dur:.1f}s...")
    try:
        texto = transcrever(audio)
    except Exception as e:
        _log(f"Erro: {e}")
        _status = "Erro"; _atualizar()
        _gravando = False; return
    if not texto:
        _log("Silencio")
        _gravando = False; return
    _log(f"OK: {texto}")
    try:
        old = pyperclip.paste()
        pyperclip.copy(texto)
        time.sleep(0.05)
        keyboard.send("ctrl+v")
        if ENVIAR_AUTOMATICO:
            time.sleep(0.15)
            keyboard.send("enter")
        time.sleep(0.05)
        pyperclip.copy(old)
        _status = "✅ Enviado!"
        _log("✅ Enviado!")
    except Exception as e:
        _log(f"Erro colar: {e}")
        _status = "Erro"
    _atualizar()
    _gravando = False
    time.sleep(2)
    _status = "Pronto"
    _atualizar()

# ── Teclado (so um down por vez) ──────────────────────────────────────
def on_key(e):
    if e.name == HOTKEY and e.event_type == "down" and not _gravando:
        threading.Thread(target=processar, daemon=True).start()

# ── Bandeja ──────────────────────────────────────────────────────────────
def _criar_icone():
    i = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(i)
    d.ellipse([18, 8, 46, 40], fill=(100, 180, 255))
    d.rectangle([26, 40, 38, 50], fill=(100, 180, 255))
    d.rectangle([22, 48, 42, 54], fill=(100, 180, 255))
    return i

def _atualizar(_=None):
    if _tray:
        _tray.title = f"STT — {_status}"

def _sair(_, __):
    _log("Desligando...")
    _stop.set()
    if _tray: _tray.stop()

def _setup_tray():
    global _tray
    _tray = pystray.Icon("stt", _criar_icone(), "STT — Pronto (F4)",
        pystray.Menu(
            pystray.MenuItem("STT Dictation (F4)", None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Sair", _sair)))
    threading.Thread(target=_tray.run, daemon=True).start()

# ── Main ─────────────────────────────────────────────────────────────────
def main():
    _log(f"STT iniciado | log: {LOG_FILE}")
    keyboard.hook(on_key)
    keyboard.add_hotkey("ctrl+shift+q", _stop.set)
    _setup_tray()
    while not _stop.is_set():
        time.sleep(0.5)
    keyboard.unhook_all()
    if _tray: _tray.stop()
    _log("Finalizado.")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        _log(f"Fatal: {e}")
    finally:
        _stop.set()
