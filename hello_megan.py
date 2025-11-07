#!/usr/bin/env python3
import struct
import sys
import os
import pyaudio
import numpy as np
from scipy.signal import resample
import pvporcupine
import pvleopard
import wave

os.environ["PYTHONWARNINGS"] = "ignore"
os.environ["ALSA_CARD"] = "2"  # forza la scheda corretta

def record_audio(filename, duration, rate, channels, device_index):
    # Registra un breve audio dal microfono
    pa = pyaudio.PyAudio()
    
    try:
        stream = pa.open(
            rate=rate,
            channels=channels,
            format=pyaudio.paInt16,
            input=True,
            input_device_index=device_index,
            frames_per_buffer=1024,
        )
    except OSError:
        print(f"Dispositivo {device_index} non disponibile, uso quello predefinito.")
        stream = pa.open(
            rate=rate,
            channels=channels,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=1024,
        )


    print(f"Registrazione per {duration:.1f} secondi...")
    frames = []
    for _ in range(int(rate / 1024 * duration)):
        data = stream.read(1024, exception_on_overflow=False)
        frames.append(data)

    stream.stop_stream()
    stream.close()
    pa.terminate()

    wf = wave.open(filename, "wb")
    wf.setnchannels(channels)
    wf.setsampwidth(2)
    wf.setframerate(rate)
    wf.writeframes(b"".join(frames))
    wf.close()


def main():
    # Inserisci qui la tua access key Picovoice
    access_key = "1vqcdRPMzf/AG0797wAWzhDLAeXD3HmHN70+n4qylhz5az3diS1gZA=="
    if access_key.startswith("YOUR_"):
        print("Errore: imposta la tua AccessKey nel codice.")
        sys.exit(1)

    # === Percorsi locali Porcupine ===
    keyword_paths = [
        "./Megan_it_raspberry-pi_v3_0_0.ppn",
        # "/mnt/data/Ciao_it_raspberry-pi_v3_0_0.ppn",
    ]
    model_path_porcupine = "./porcupine_params_it.pv"

    # === Percorsi locali Leopard ===
    leopard_model_path = "./leopard_params_it.pv"
    # (eventuale file modello completo se l’hai)
    # leopard_model_file = "/mnt/data/leopard_it.pv"

    # Crea istanze
    porcupine = pvporcupine.create(
        access_key=access_key,
        keyword_paths=keyword_paths,
        model_path=model_path_porcupine
    )

    leopard = pvleopard.create(
        access_key=access_key,
        model_path=leopard_model_path
    )

    # Parametri microfono
    device_index = 1
    mic_rate = 44100
    channels = 1
    pa = pyaudio.PyAudio()

    audio_stream = pa.open(
        rate=mic_rate,
        channels=channels,
        format=pyaudio.paInt16,
        input=True,
        input_device_index=device_index,
        frames_per_buffer=int(porcupine.frame_length * mic_rate / porcupine.sample_rate),
    )

    keywords = [os.path.splitext(os.path.basename(p))[0] for p in keyword_paths]
    print("In ascolto... Pronuncia una delle parole chiave:")
    for k in keywords:
        print(f"  - {k}")

    try:
        while True:
            pcm = audio_stream.read(
                int(porcupine.frame_length * mic_rate / porcupine.sample_rate),
                exception_on_overflow=False
            )
            pcm = np.frombuffer(pcm, dtype=np.int16)

            # Resampling da 44100 → 16000 Hz
            pcm_16k = resample(pcm, porcupine.frame_length).astype(np.int16)
            pcm_unpacked = struct.unpack_from("h" * porcupine.frame_length, pcm_16k)
            result = porcupine.process(pcm_unpacked)

            if result >= 0:
                wakeword = keywords[result]
                print(f"Parola chiave rilevata: {wakeword}")

                # Registra audio dopo il wakeword
                filename = "./input_audio.wav"
                record_audio(filename, duration=5.0, rate=mic_rate, channels=channels, device_index=device_index)

                # Trascrizione con Leopard
                print("Elaborazione con Leopard...")
                transcript, words = leopard.process_file(filename)
                print(f"Testo riconosciuto: {transcript.strip()}")

    except KeyboardInterrupt:
        print("\nUscita…")

    finally:
        audio_stream.stop_stream()
        audio_stream.close()
        pa.terminate()
        porcupine.delete()
        leopard.delete()


if __name__ == "__main__":
    main()
