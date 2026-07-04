"""
Voice Demo - hlasové ovládanie Dobota.
"""

import sys
import logging
from typing import Optional

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

from hardware import create_dobot_interface
from core.llm_client import LMStudioClient
from core.command_parser import CommandParser
from core.voice_processor import VoiceProcessor


class VoiceDemo:
    """
    Demo aplikácia pre hlasové ovládanie Dobota.
    """

    def __init__(self, use_mock: Optional[bool] = None):
        self.dobot = create_dobot_interface(use_mock)
        self.llm = LMStudioClient()
        self.parser: Optional[CommandParser] = None
        self.voice = VoiceProcessor()

        self.running = False

    def initialize(self) -> bool:
        """Inicializuje všetky komponenty."""
        print("=" * 60)
        print("Dobot LLM Controller - Hlasový režim")
        print("=" * 60)

        # Pripojenie k Dobotovi
        status, msg = self.dobot.connect()
        if status != 0:
            print(f"⚠️  {msg}")
        else:
            print(f"✅ {msg}")

        # Inicializácia
        self.parser = CommandParser(self.dobot)

        print("\n🎙 Načítavam ASR model...")
        if not self.voice.load_asr_model():
            print("❌ Nepodarilo sa načítať ASR model")
            print("Pokračujem v textovom režime...")
        else:
            print("✅ ASR pripravený")

        print("\nInštrukcie:")
        print("- Stlač ENTER pre hlasový príkaz")
        print("- Napíš text a stlač ENTER pre textový príkaz")
        print("- 'q' + ENTER pre ukončenie\n")

        return True

    def run(self):
        """Hlavná slučka."""
        self.running = True

        while self.running:
            try:
                user_input = input(
                    "\n[ENTER = 🎙 hlas, text = ⌨️  písať, q = ukončiť]\n"
                    "Tvoj vstup: "
                ).strip()

                # Ukončenie
                if user_input.lower() == "q":
                    print("👋 Ukončujem...")
                    break

                # Textový príkaz
                if user_input:
                    self._process_text(user_input)
                else:
                    # Hlasový príkaz
                    self._process_voice()

            except KeyboardInterrupt:
                print("\n\n👋 Prerušené")
                break
            except Exception as e:
                logger.error(f"Chyba: {e}")
                print(f"❌ Chyba: {e}")

        self.shutdown()

    def _process_text(self, text: str):
        """Spracuje textový príkaz."""
        print(f"\n[TY] {text}")
        self._execute_with_llm(text)

    def _process_voice(self):
        """Spracuje hlasový príkaz."""
        print("\n🎙 Počúvam...")

        # Nahrávaj a prepisuj
        transcribed = self.voice.listen_and_transcribe()

        if not transcribed:
            print("⚠️ Nerozpoznané, skús znovu")
            return

        print(f"📝 Rozpoznané: '{transcribed}'")
        self._execute_with_llm(transcribed)

    def _check_alarm(self) -> bool:
        """
        Skontroluje alarmy robota. Ak je aktívny alarm, opýta sa používateľa.
        Vráti True ak je bezpečné pokračovať (žiadny alarm alebo alarm vymazaný).
        """
        if not self.dobot.get_alarms_state():
            return True

        print("\n⚠️  ALARM: Robot hlási chybu!")
        try:
            answer = input("Odstrániť alarm a vrátiť rameno domov? (a/n): ").strip().lower()
        except EOFError:
            answer = "n"

        if answer in ("a", "y", "ano", "yes"):
            self.dobot.clear_alarms()
            self.dobot.set_suction_cup(False)
            home = self.dobot.get_home_position()
            self.dobot.move_to(home["x"], home["y"], home["z"])
            print("✅ Alarm vymazaný, prisávka vypnutá, rameno v domovskej polohe.")
            return True
        else:
            print("⚠️  Alarm ponechaný.")
            return False

    def _execute_with_llm(self, text: str):
        """Odošle text do LLM a vykoná príkazy."""
        if not self._check_alarm():
            print("❌ Príkaz zrušený – aktívny alarm.")
            return

        response, tool_calls = self.llm.chat(text, use_tools=True)

        if tool_calls:
            for tool in tool_calls:
                func_name = tool["name"]
                args = tool["arguments"]
                tool_id = tool["id"]

                print(f"🤖 Vykonávam: {func_name}({args})")

                result = self.parser.execute(func_name, args)
                final_response = self.llm.send_tool_result(tool_id, result)

                print(f"🤖 {final_response}")
        else:
            print(f"🤖 {response}")

        self._check_alarm()

    def shutdown(self):
        """Ukončí aplikáciu."""
        print("\n🔌 Odpájam sa...")
        self.dobot.disconnect()
        print("✅ Hotovo")


def main():
    """Entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="Dobot Voice Demo")
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Použiť simulátor"
    )
    args = parser.parse_args()

    demo = VoiceDemo(use_mock=args.mock)

    if demo.initialize():
        demo.run()
    else:
        print("❌ Inicializácia zlyhala")
        sys.exit(1)


if __name__ == "__main__":
    main()