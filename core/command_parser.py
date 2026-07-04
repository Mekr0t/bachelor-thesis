"""
Command Parser - spracovanie LLM príkazov a ich vykonávanie na Dobotovi.
"""

import json
import logging
import os
import sys
import time
from typing import Dict, Any, Tuple

from hardware.base_interface import DobotInterface
from config.settings import dobot_config


logger = logging.getLogger(__name__)


class CommandParser:
    """
    Parsuje a vykonáva príkazy od LLM.
    Kontroluje bezpečnosť a limity pohybov.
    """

    def __init__(self, dobot: DobotInterface):
        self.dobot = dobot
        self.limits = {
            "x": dobot_config.x_limits,
            "y": dobot_config.y_limits,
            "z": dobot_config.z_limits,
            "max_move": dobot_config.max_move_per_step
        }
        self._spell_controller = None
        self._image_controller = None

    def check_safety(self, x: float, y: float, z: float) -> Tuple[bool, str]:
        """
        Kontrola bezpečnostných limitov.

        Returns:
            Tuple[bool, str]: (je_bezpečné, správa)
        """
        if not (self.limits["x"][0] <= x <= self.limits["x"][1]):
            return False, f"X={x} mimo limitov {self.limits['x']}"
        if not (self.limits["y"][0] <= y <= self.limits["y"][1]):
            return False, f"Y={y} mimo limitov {self.limits['y']}"
        if not (self.limits["z"][0] <= z <= self.limits["z"][1]):
            return False, f"Z={z} mimo limitov {self.limits['z']}"
        return True, "OK"

    def execute(self, function_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        Vykoná funkciu volanú LLM.

        Args:
            function_name: Názov funkcie
            arguments: Argumenty funkcie

        Returns:
            Dict s výsledkom operácie
        """
        try:
            if function_name == "move_relative":
                return self._move_relative(
                    float(arguments["dx"]),
                    float(arguments["dy"]),
                    float(arguments["dz"])
                )
            elif function_name == "move_absolute":
                return self._move_absolute(
                    float(arguments["x"]),
                    float(arguments["y"]),
                    float(arguments["z"])
                )
            elif function_name == "get_position":
                return self._get_position()
            elif function_name == "go_home":
                return self._go_home()
            elif function_name == "set_home":
                return self._set_home()
            elif function_name == "natiahni_sa":
                return self._natiahni_sa()
            elif function_name == "zapni_nasavanie":
                return self._zapni_nasavanie(float(arguments["sekundy"]))
            elif function_name == "spell_word":
                return self._spell_word(str(arguments["word"]))
            elif function_name == "calibrate":
                return self._calibrate()
            elif function_name == "najdi_pismeno":
                return self._najdi_pismeno(str(arguments["pismeno"]))
            elif function_name == "opisat_obraz":
                return self._opisat_obraz()
            else:
                return {"success": False, "message": f"Neznáma funkcia: {function_name}"}

        except (ValueError, KeyError) as e:
            logger.error(f"Chyba v argumentoch: {e}")
            return {"success": False, "message": f"Chyba v argumentoch: {e}"}
        except Exception as e:
            logger.error(f"Neočakávaná chyba: {e}")
            return {"success": False, "message": f"Chyba: {e}"}

    def _move_relative(self, dx: float, dy: float, dz: float) -> Dict[str, Any]:
        """Relatívny pohyb."""
        current = self.dobot.get_position()
        new_x = current["x"] + dx
        new_y = current["y"] + dy
        new_z = current["z"] + dz

        # Bezpečnostná kontrola
        safe, msg = self.check_safety(new_x, new_y, new_z)
        if not safe:
            return {"success": False, "message": msg}

        # Kontrola veľkosti pohybu
        move_distance = (dx**2 + dy**2 + dz**2)**0.5
        if move_distance > self.limits["max_move"]:
            return {
                "success": False,
                "message": f"Pohyb {move_distance:.1f}mm je príliš veľký (max {self.limits['max_move']}mm)"
            }

        success = self.dobot.move_to(new_x, new_y, new_z)

        if success:
            return {
                "success": True,
                "message": f"Pohyb dokončený: {dx:+.1f}, {dy:+.1f}, {dz:+.1f}mm",
                "new_position": {"x": new_x, "y": new_y, "z": new_z}
            }
        else:
            return {"success": False, "message": "Pohyb zlyhal"}

    def _move_absolute(self, x: float, y: float, z: float) -> Dict[str, Any]:
        """Absolútny pohyb."""
        safe, msg = self.check_safety(x, y, z)
        if not safe:
            return {"success": False, "message": msg}

        success = self.dobot.move_to(x, y, z)

        if success:
            return {
                "success": True,
                "message": f"Pohyb na pozíciu: x={x}, y={y}, z={z}",
                "new_position": {"x": x, "y": y, "z": z}
            }
        else:
            return {"success": False, "message": "Pohyb zlyhal"}

    def _get_position(self) -> Dict[str, Any]:
        """Získa aktuálnu pozíciu."""
        pos = self.dobot.get_position()
        return {
            "success": True,
            "position": pos,
            "message": f"Aktuálna pozícia: x={pos['x']:.1f}, y={pos['y']:.1f}, z={pos['z']:.1f}mm"
        }

    def _go_home(self) -> Dict[str, Any]:
        """Návrat domov."""
        home = self.dobot.get_home_position()
        return self._move_absolute(home["x"], home["y"], home["z"])

    def _set_home(self) -> Dict[str, Any]:
        """Nastaví aktuálnu pozíciu ako domovskú."""
        pos = self.dobot.get_position()
        self.dobot.set_home_position(pos["x"], pos["y"], pos["z"])
        return {
            "success": True,
            "message": f"Nová domovská pozícia: x={pos['x']:.1f}, y={pos['y']:.1f}, z={pos['z']:.1f}mm",
            "home_position": pos
        }

    def _natiahni_sa(self) -> Dict[str, Any]:
        """Vykoná sekvenciu 'natiahni sa'."""
        waypoints = [
            {"x": 300, "y": 18, "z": -64},
            {"x": 202, "y": 24, "z": 159},
            {"x": -20, "y": 300, "z": -75},
            {"x": 220, "y": 0, "z": 50},
        ]

        results = []
        for i, p in enumerate(waypoints, start=1):
            logger.info(f"[NATIAHNI_SA] Krok {i}/{len(waypoints)}: {p}")
            res = self._move_absolute(p["x"], p["y"], p["z"])
            results.append(res)

            if not res.get("success"):
                return {
                    "success": False,
                    "message": f"Prerušené na kroku {i}: {res.get('message')}",
                    "results": results
                }

        return {
            "success": True,
            "message": "Sekvencia 'natiahni sa' dokončená",
            "results": results
        }

    def _zapni_nasavanie(self, sekundy: float) -> Dict[str, Any]:
        """Zapne suction cup na zadaný čas."""
        try:
            self.dobot.set_suction_cup(True)
            logger.info(f"[SUCTION] Zapnuté na {sekundy}s")
            time.sleep(sekundy)
            self.dobot.set_suction_cup(False)
            logger.info("[SUCTION] Vypnuté")

            return {
                "success": True,
                "message": f"Nasávanie zapnuté na {sekundy}s",
                "duration": sekundy
            }
        except Exception as e:
            return {"success": False, "message": f"Chyba: {e}"}

    def _calibrate(self) -> Dict[str, Any]:
        """Spustí kalibráciu."""
        success = self.dobot.calibrate()
        return {
            "success": success,
            "message": "Kalibrácia dokončená" if success else "Kalibrácia zlyhala"
        }
    
    def _spell_word(self, word: str):
        """Vyskladá slovo pomocou kamery a robotického ramena."""
        from core.spell_controller import SpellController

        # SpellController potrebuje DobotReal (nie mock) kvôli .api
        if not hasattr(self.dobot, 'api'):
            return {
                "success": False,
                "message": "Skladanie slov vyžaduje reálny robot (nie simulátor)."
            }

        if self._spell_controller is None:
            self._spell_controller = SpellController(self.dobot)

        result = self._spell_controller.run(word)
        return result

    def _najdi_pismeno(self, letter: str) -> Dict[str, Any]:
        """Nájde všetky pozície daného písmena na ploche a presunie rameno nad každú z nich."""
        letter = letter.upper().strip()
        if len(letter) != 1 or not letter.isalpha():
            return {"success": False, "message": f"Neplatné písmeno: '{letter}'"}

        core_dir = os.path.dirname(os.path.abspath(__file__))
        tiles_json_path = os.path.join(core_dir, "capture_cropped_tiles.json")
        cropped_img_path = os.path.join(core_dir, "capture_cropped.png")

        if core_dir not in sys.path:
            sys.path.insert(0, core_dir)

        FRESHNESS_SECONDS = 30 * 60  # 30 minút

        json_exists = os.path.exists(tiles_json_path)
        img_exists = os.path.exists(cropped_img_path)
        json_fresh = (
            json_exists and img_exists and
            (time.time() - os.path.getmtime(tiles_json_path)) < FRESHNESS_SECONDS
        )

        tiles = None

        if json_fresh:
            try:
                with open(tiles_json_path) as f:
                    tiles = json.load(f)
                import calibration as _cal
                _cal.calibrate(cropped_img_path, debug=False)
                logger.info("[NAJDI] Použitý existujúci JSON + kalibrácia.")
            except Exception as e:
                return {"success": False, "message": f"Chyba pri načítaní uložených dát: {e}"}
        else:
            if not hasattr(self.dobot, 'api'):
                # Simulátor: použi existujúce súbory aj keď sú staré
                if json_exists and img_exists:
                    try:
                        with open(tiles_json_path) as f:
                            tiles = json.load(f)
                        import calibration as _cal
                        _cal.calibrate(cropped_img_path, debug=False)
                        logger.info("[NAJDI] Simulátor: použitý starý JSON.")
                    except Exception as e:
                        return {"success": False, "message": f"Chyba: {e}"}
                else:
                    return {
                        "success": False,
                        "message": "Vyžaduje sa reálny robot alebo existujúci JSON súbor s obrázkom."
                    }
            else:
                # Reálny robot: odfot, kalibruj, detekuj
                from core.spell_controller import SpellController
                if self._spell_controller is None:
                    self._spell_controller = SpellController(self.dobot)
                try:
                    logger.info("[NAJDI] Fotím pracovnú plochu...")
                    self._spell_controller._move_to_photo_position()
                    if not self._spell_controller._capture():
                        return {"success": False, "message": "Fotenie zlyhalo."}
                    self._spell_controller._return_from_photo_position()

                    import calibration as _cal
                    _cal.calibrate(cropped_img_path, debug=False)

                    from detect_tiles import detect_tiles
                    tiles = detect_tiles(cropped_img_path)
                    logger.info(f"[NAJDI] Detekovaných {len(tiles)} dlaždíc.")
                except Exception as e:
                    logger.exception("[NAJDI] Chyba pri skenovaní")
                    return {"success": False, "message": f"Chyba pri skenovaní: {e}"}

        if not tiles:
            return {"success": False, "message": "Žiadne dlaždice neboli nájdené."}

        import calibration as _cal

        matching = [t for t in tiles if t.get("class", "").upper() == letter]

        if not matching:
            available = sorted(set(
                t["class"] for t in tiles if t.get("class") and t["class"] != "?"
            ))
            return {
                "success": False,
                "message": f"Písmeno '{letter}' nebolo nájdené. Dostupné: {', '.join(available)}"
            }

        Z_HOVER = -30.0
        positions_data = []
        positions_info = []

        for i, t in enumerate(matching, 1):
            rx, ry, _ = _cal.pixel_to_robot(t["x"], t["y"])
            positions_data.append({"x": rx, "y": ry})
            positions_info.append(f"x={rx:.1f}, y={ry:.1f}")

            safe, msg = self.check_safety(rx, ry, Z_HOVER)
            if not safe:
                logger.warning(f"[NAJDI] Pozícia {i} '{letter}' mimo limitov: {msg}")
                continue

            logger.info(f"[NAJDI] Pohyb nad '{letter}' #{i}: x={rx:.1f}, y={ry:.1f}, z={Z_HOVER}")
            self.dobot.move_to(rx, ry, Z_HOVER)
            time.sleep(1.0)

        home = self.dobot.get_home_position()
        self.dobot.move_to(home["x"], home["y"], home["z"])

        return {
            "success": True,
            "message": (
                f"Písmeno '{letter}' nájdené na {len(matching)} miestach: "
                + ", ".join(positions_info)
                + ". Rameno sa vrátilo do domovskej polohy."
            ),
            "letter": letter,
            "count": len(matching),
            "positions": positions_data,
        }

    def _opisat_obraz(self) -> Dict[str, Any]:
        """Odfotí plochu a vráti popis od VL modelu."""
        from core.image_controller import ImageController

        if not hasattr(self.dobot, 'api'):
            return {
                "success": False,
                "message": "Opis obrazku vyžaduje reálny robot (nie simulátor)."
            }

        if self._image_controller is None:
            self._image_controller = ImageController(self.dobot)

        return self._image_controller.run()