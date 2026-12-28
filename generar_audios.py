import asyncio
import json
import os
import subprocess

import edge_tts

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GUION_PATH = os.path.join(BASE_DIR, "guion_documental.json")
AUDIO_DIR = os.path.join(BASE_DIR, "assets", "audio")
TIEMPOS_PATH = os.path.join(BASE_DIR, "assets", "tiempos_documental.json")

VOZ = "es-MX-JorgeNeural"
RATE = "-6%"
PITCH = "-2Hz"


def medir_duracion(ruta):
    resultado = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", ruta],
        capture_output=True, text=True, check=True,
    )
    return float(resultado.stdout.strip())


async def generar_audio(texto, ruta):
    comunicador = edge_tts.Communicate(texto, VOZ, rate=RATE, pitch=PITCH)
    await comunicador.save(ruta)


async def main():
    with open(GUION_PATH, "r", encoding="utf-8") as f:
        guion = json.load(f)

    os.makedirs(AUDIO_DIR, exist_ok=True)

    tiempos = []

    for acto in guion["actos"]:
        acto_num = acto["acto"]
        for i, parrafo in enumerate(acto["parrafos"], start=1):
            nombre = f"acto{acto_num}_parrafo{i}.mp3"
            ruta = os.path.join(AUDIO_DIR, nombre)
            ruta_relativa = f"assets/audio/{nombre}"

            print(f"Generando {ruta_relativa}...")
            await generar_audio(parrafo["texto"], ruta)

            duracion = medir_duracion(ruta)
            tiempos.append({
                "id": parrafo["id"],
                "acto": acto_num,
                "parrafo": i,
                "ruta": ruta_relativa,
                "duracion_segundos": duracion,
            })
            print(f"  -> {duracion:.3f} s")

    with open(TIEMPOS_PATH, "w", encoding="utf-8") as f:
        json.dump(tiempos, f, ensure_ascii=False, indent=2)

    print(f"\nTiempos guardados en {TIEMPOS_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
