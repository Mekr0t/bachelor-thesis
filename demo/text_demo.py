"""
Text Demo - ovládanie Dobota cez textové príkazy.
Funguje s reálnym robotom aj simulátorom (mock).
"""

import sys
import os
import logging
# Pridaj root do path
current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Importy z projektu
from hardware import create_dobot_interface
from core.llm_client import LMStudioClient
from core.command_parser import CommandParser


class TextDemo:
    def __init__(self, use_mock=None):
        self.dobot = create_dobot_interface(use_mock)
        self.llm = LMStudioClient()
        self.parser = None
        self.running = False

    def initialize(self):
        print("=" * 60)
        print("Dobot LLM Controller - Textový režim")
        print("=" * 60)
        status, msg = self.dobot.connect()
        if status != 0:
            print(f"⚠️  {msg}")
        else:
            print(f"✅ {msg}")
        self.parser = CommandParser(self.dobot)
        print("\nPríklady príkazov:")
        print("- 'posuň sa o 50mm dopredu'")
        print("- 'zdvihni sa o 30mm'")
        print("- 'choď na pozíciu x=100, y=50, z=200'")
        print("- 'kde si teraz?'")
        print("- 'choď domov'")
        print("- 'natiahni sa'")
        print("- 'quit' na ukončenie\n")
        return True

    def run(self):
        self.running = True
        while self.running:
            try:
                user_input = input("\n📝 Tvoj príkaz: ").strip()
                if not user_input:
                    continue
                if user_input.lower() in ["quit", "exit", "koniec", "q"]:
                    print("👋 Ukončujem...")
                    break
                self._process_command(user_input)
            except KeyboardInterrupt:
                print("\n\n👋 Prerušené používateľom")
                break
            except Exception as e:
                logger.error(f"Chyba: {e}")
                print(f"❌ Chyba: {e}")
        self.shutdown()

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

    def _process_command(self, user_input: str):
        print(f"\n[TY] {user_input}")

        if not self._check_alarm():
            print("❌ Príkaz zrušený – aktívny alarm.")
            return

        response, tool_calls = self.llm.chat(user_input, use_tools=True)

        if tool_calls:
            for tool in tool_calls:
                func_name = tool["name"]
                args      = tool["arguments"]
                tool_id   = tool["id"]
                print(f"🤖 Volám funkciu: {func_name}({args})")
                result         = self.parser.execute(func_name, args)
                final_response = self.llm.send_tool_result(tool_id, result)
                print(f"🤖 {final_response}")
        else:
            print(f"🤖 {response}")

        self._check_alarm()

    def shutdown(self):
        print("\n🔌 Odpájam sa od Dobota...")
        self.dobot.disconnect()
        print("✅ Hotovo")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Dobot Text Demo")
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args()
    demo = TextDemo(use_mock=args.mock)
    if demo.initialize():
        demo.run()
    else:
        print("❌ Nepodarilo sa inicializovať")
        sys.exit(1)

if __name__ == "__main__":
    main()