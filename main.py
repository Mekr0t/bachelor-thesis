#!/usr/bin/env python3
"""
Dobot LLM Controller - Hlavný entry point.

Použitie:
    python main.py --mode text [--mock]
    python main.py --mode voice [--mock]

Režimy:
    text  - Textové ovládanie cez konzolu
    voice - Hlasové ovládanie (ASR)

Možnosti:
    --mock - Použiť simulátor bez reálneho hardvéru
"""

import sys
import os

script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)

import argparse
import logging

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(
        description="Dobot Magician LLM Controller",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Príklady použitia:
  # Textový režim s reálnym robotom
  python main.py --mode text

  # Textový režim so simulátorom (bez hardvéru)
  python main.py --mode text --mock

  # Hlasový režim
  python main.py --mode voice

  # Hlasový režim so simulátorom
  python main.py --mode voice --mock
        """
    )

    parser.add_argument(
        "--mode", "-m",
        choices=["text", "voice"],
        default="text",
        help="Režim ovládania (default: text)"
    )

    parser.add_argument(
        "--mock",
        action="store_true",
        help="Použiť simulátor namiesto reálneho robota"
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Debug režim s detailnými logmi"
    )

    args = parser.parse_args()

    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    print("=" * 60)
    print("🤖 Dobot Magician LLM Controller")
    print("=" * 60)
    print(f"Režim: {args.mode}")
    print(f"Hardvér: {'Simulátor' if args.mock else 'Reálny robot'}")
    print("=" * 60)

    try:
        # Import až po nastavení path
        if args.mode == "text":
            from demo.text_demo import TextDemo
            demo = TextDemo(use_mock=args.mock)
        else:
            from demo.voice_demo import VoiceDemo
            demo = VoiceDemo(use_mock=args.mock)

        if demo.initialize():
            demo.run()
        else:
            logger.error("Inicializácia zlyhala")
            sys.exit(1)

    except KeyboardInterrupt:
        print("\n\n👋 Ukončené používateľom")
        sys.exit(0)
    except Exception as e:
        logger.exception("Neočakávaná chyba")
        print(f"\n❌ Chyba: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()