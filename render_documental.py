import json
import os
import subprocess

from playwright.sync_api import sync_playwright

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GUION_PATH = os.path.join(BASE_DIR, "guion_documental.json")
TIEMPOS_PATH = os.path.join(BASE_DIR, "assets", "tiempos_documental.json")
HTML_PATH = os.path.join(BASE_DIR, "documental_16_9.html")
SALIDA_DIR = os.path.join(BASE_DIR, "salida")
TEMP_DIR = os.path.join(BASE_DIR, "salida", "_tmp")
FPS = 30
WIDTH = 1920
HEIGHT = 1080


def cargar_tiempos():
    with open(TIEMPOS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def cargar_guion():
    with open(GUION_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def render_acto(acto_num, parrafos, tiempos_acto):
    os.makedirs(TEMP_DIR, exist_ok=True)
    video_path = os.path.join(TEMP_DIR, f"acto{acto_num}.mp4")

    # Build audio concat list for this acto
    audio_list = os.path.join(TEMP_DIR, f"acto{acto_num}_audio.txt")
    with open(audio_list, "w", encoding="utf-8") as f:
        for t in tiempos_acto:
            ruta = os.path.join(BASE_DIR, t["ruta"])
            f.write(f"file '{ruta}'\n")

    audio_path = os.path.join(TEMP_DIR, f"acto{acto_num}.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", audio_list,
         "-c", "copy", audio_path],
        check=True,
    )

    duracion_total = sum(t["duracion_segundos"] for t in tiempos_acto)

    # Render frames via Playwright, pipe raw video to ffmpeg
    ffmpeg_proc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s",
         f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "pipe:0",
         "-i", audio_path, "-c:v", "libx264", "-preset", "fast", "-crf", "18",
         "-c:a", "aac", "-shortest", video_path],
        stdin=subprocess.PIPE,
    )

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.goto(f"file:///{HTML_PATH.replace(os.sep, '/')}")
        page.wait_for_timeout(500)

        frame_interval = 1.0 / FPS
        elapsed = 0.0
        # advance through paragraphs
        cursor_tiempo = 0.0
        idx_parrafo = 0
        parrafo_actual = tiempos_acto[0] if tiempos_acto else None

        while elapsed < duracion_total:
            # determine current paragraph
            while idx_parrafo < len(tiempos_acto) and elapsed >= cursor_tiempo + tiempos_acto[idx_parrafo]["duracion_segundos"]:
                cursor_tiempo += tiempos_acto[idx_parrafo]["duracion_segundos"]
                idx_parrafo += 1
            if idx_parrafo < len(tiempos_acto):
                parrafo_actual = tiempos_acto[idx_parrafo]
                parrafo_guion = parrafos[idx_parrafo]
                seg_en_parrafo = elapsed - cursor_tiempo
                page.evaluate(
                    "window.irATiempo(%d, %f)" % (acto_num, seg_en_parrafo)
                )
                page.evaluate("window.escena(%r)" % parrafo_guion["escena"])
                page.evaluate(
                    "window.lowerThird(%r, %r)" % (parrafo_guion["titulo_pantalla"], parrafo_guion["dato_clave"])
                )
                page.evaluate("window.subs(%r)" % parrafo_guion["texto"][:120])

            screenshot = page.screenshot(type="png")
            # convert png bytes to raw rgba via ffmpeg? Use playwright's screenshot raw instead
            # Playwright screenshot returns PNG; decode with PIL
            from PIL import Image
            import io
            img = Image.open(io.BytesIO(screenshot)).convert("RGBA")
            ffmpeg_proc.stdin.write(img.tobytes())

            elapsed += frame_interval
            page.wait_for_timeout(int(frame_interval * 1000))

        browser.close()

    ffmpeg_proc.stdin.close()
    ffmpeg_proc.wait()
    return video_path


def unir_videos(videos):
    os.makedirs(SALIDA_DIR, exist_ok=True)
    lista = os.path.join(TEMP_DIR, "concat.txt")
    with open(lista, "w", encoding="utf-8") as f:
        for v in videos:
            f.write(f"file '{v}'\n")
    salida = os.path.join(SALIDA_DIR, "documental_cuba_eeuu.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista,
         "-c", "copy", salida],
        check=True,
    )
    return salida


def main():
    guion = cargar_guion()
    tiempos = cargar_tiempos()

    videos = []
    for acto in guion["actos"]:
        acto_num = acto["acto"]
        tiempos_acto = [t for t in tiempos if t["acto"] == acto_num]
        video = render_acto(acto_num, acto["parrafos"], tiempos_acto)
        videos.append(video)

    salida = unir_videos(videos)
    print(f"Video final: {salida}")


if __name__ == "__main__":
    main()
