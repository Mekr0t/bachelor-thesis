import time
import os

import DobotDllType as dType

import cv2

from core.calibration import calibrate
from detect_tiles import detect_tiles
from spell_word   import spell_word

# ──────────────────────────────────────────────
# KONFIGURÁCIA
# ──────────────────────────────────────────────
from config.settings import app_config, dobot_config

PORT       = dobot_config.port
BAUDRATE   = dobot_config.baudrate
OUTPUT_IMG = "capture.png"
# ──────────────────────────────────────────────


def connect(api):
    state = dType.ConnectDobot(api, PORT, BAUDRATE)
    code = state[0]
    if code == dType.DobotConnect.DobotConnect_NoError:
        print(f"Pripojeny | FW: {state[3]} {state[4]}")
    elif code == dType.DobotConnect.DobotConnect_NotFound:
        raise ConnectionError("Dobot nebol najdeny.")
    elif code == dType.DobotConnect.DobotConnect_Occupied:
        raise ConnectionError("Port je obsadeny. Zavri Magician Studio.")
    else:
        raise ConnectionError(f"Chyba pripojenia, kod: {code}")


def movj(api, x, y, z, r, label=""):
    print(f"  [{label}] MOVJ -> x={x}, y={y}, z={z}, r={r}")

    lastIndex = dType.SetPTPCmd(
        api,
        dType.PTPMode.PTPMOVJXYZMode,
        x, y, z, r
    )[0]

    # Čakaj kým robot fyzicky dokončí pohyb
    while lastIndex > dType.GetQueuedCmdCurrentIndex(api)[0]:
        dType.dSleep(100)

    print(f"  [{label}] hotovo")


def capture_image(camera_idx, output_path):
    cap = cv2.VideoCapture(camera_idx, cv2.CAP_DSHOW)
    if not cap.isOpened():
        raise RuntimeError(f"Nepodarilo sa otvorit kameru {camera_idx}.")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
    cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
    cap.set(cv2.CAP_PROP_FOCUS, 10)
    for _ in range(30):
        cap.read()

    ret, frame = cap.read()
    cap.release()
 
    if not ret:
        raise RuntimeError("Snimok sa nepodarilo nacitat.")
    
    cv2.imwrite(output_path, frame)
    print(f"Snimok ulozeny: {os.path.abspath(output_path)}, velkost: {frame.shape}")

    cropped = frame[:, 100:1300]
    base, ext = os.path.splitext(output_path)
    cropped_path = f"{base}_cropped{ext}"
    cv2.imwrite(cropped_path, cropped)
    print(f"Orezany snimok ulozeny: {os.path.abspath(cropped_path)}, velkost: {cropped.shape}")


def main():
    api = dType.load()

    try:
        connect(api)

        dType.SetPTPCommonParams(api, velocityRatio=25, accelerationRatio=25, isQueued=0)
        dType.SetQueuedCmdStartExec(api)

        movj(api, 250,    0, 50, -100, label="1")

        movj(api, 150, -200, 50, -100, label="2")

        movj(api,  -50, -250, 50, -100, label="3")

        print("\nSekvencia dokoncena, fotim...")
        time.sleep(0.5)
        capture_image(app_config.camera_index, OUTPUT_IMG)

        movj(api, 150, -200, 50, -100, label="2")

        movj(api, 250,    0, 50, -100, label="1")

        calibrate("capture_cropped.png")

        tiles = detect_tiles("capture_cropped.png")

        spell_word(api, tiles, "AUTO")

    finally:
        dType.DisconnectDobot(api)
        print("Odpojeny.")


if __name__ == "__main__":
    main()