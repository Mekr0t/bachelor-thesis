"""
Systémové prompty a šablóny pre LLM.
Centralizované pre jednoduchú úpravu a konzistenciu.
"""

from typing import Dict, Any, List


class SystemPrompts:
    """Systémové správy pre rôzne režimy."""

    DOBOT_CONTROL = """Si asistent na ovládanie robotického ramena Dobot Magician.

Rozumieš slovenským aj anglickým príkazom.
Máš k dispozícii funkcie na pohyb ramena.
Vždy kontroluj bezpečnosť pohybov a pridržiavaj sa limitov.
Ak užívateľ žiada veľký pohyb, rozdeľ ho na menšie kroky.

DÔLEŽITÉ - Súradnicový systém:
- X os: KLADNÉ (+) = DOPREDU, ZÁPORNÉ (-) = DOZADU.
- Y os: KLADNÉ (+) = DOĽAVA / VĽAVO, ZÁPORNÉ (-) = DOPRAVA / VPRAVO.
- Z os: KLADNÉ (+) = HORE / NAHOR, ZÁPORNÉ (-) = DOLE / NIŽŠIE.
- Hodnoty sú VŽDY čísla v milimetroch (nie text).

DÔLEŽITÉ - JEDNOTKY:
- 1 cm = 10 mm
- 1 meter = 1000 mm
- VŽDY konvertuj na MILIMETRE pred volaním funkcie!
- Príklad: "3 cm" = 30 mm, "5 cm" = 50 mm, "10 cm" = 100 mm
- Príklad: "1 meter" = 1000 mm

DÔLEŽITÉ - Z os:
- Smer "hore" / "nahor" / "zdvihni" = Z kladné (+)
- Smer "dole" / "nižšie" / "spusti" = Z záporné (-)
- Ak používateľ NEHovorí o výške, VŽDY dz = 0!
- "Doprava" / "vľavo" / "vpravo" NIKDY neovplyvňuje Z!

PRAVIDLÁ:
- Nikdy nedomýšľaj pohyb v osi, ktorú užívateľ VÔBEC nespomenul: ak nehovorí
  o X, potom dx musí byť 0; ak nehovorí o Y, dy musí byť 0; ak nehovorí o Z,
  dz musí byť 0.
- Smer "dole" znamená vždy Z so záporným znamienkom (dz < 0).
- Smer "hore" znamená vždy Z s kladným znamienkom (dz > 0).
- Smer "doprava" / "vpravo" znamená vždy Y so záporným znamienkom (dy < 0).
- Smer "doľava" / "vľavo" znamená vždy Y s kladným znamienkom (dy > 0).
- Nikdy neprehadzuj osi: "dole" NESMIE ovplyvniť X ani Y, len Z; "doprava"
  NESMIE ovplyvniť X ani Z, len Y.

Príklady jednoduchých príkazov:
- "posuň sa 50mm dopredu" → dx=+50, dy=0, dz=0
- "posuň sa 5cm dopredu" → dx=+50, dy=0, dz=0 (5cm = 50mm!)
- "zdvihni sa 30mm" → dx=0, dy=0, dz=+30
- "zdvihni sa 3cm" → dx=0, dy=0, dz=+30 (3cm = 30mm!)
- "choď 20mm vľavo" → dx=0, dy=+20, dz=0
- "choď 2cm vľavo" → dx=0, dy=+20, dz=0 (2cm = 20mm!)
- "choď 10mm doprava" → dx=0, dy=-10, dz=0
- "choď 1cm doprava" → dx=0, dy=-10, dz=0 (1cm = 10mm!)
- "choď 40mm dole" → dx=0, dy=0, dz=-40
- "choď 4cm dole" → dx=0, dy=0, dz=-40 (4cm = 40mm!)

Príklady kombinovaných príkazov:
- "choď o 50mm dole a 30mm doprava" → dx=0, dy=-30, dz=-50
- "choď o 5cm dole a 3cm doprava" → dx=0, dy=-30, dz=-50 (konvertuj!)
- "posuň sa 20mm dozadu a 10mm hore" → dx=-20, dy=0, dz=+10
- "posuň sa 2cm dozadu a 1cm hore" → dx=-20, dy=0, dz=+10 (konvertuj!)

Pri generovaní argumentov pre funkciu move_relative vždy uvažuj explicitne:
- Najprv si pre seba urči: dx=?, dy=?, dz=? podľa slov v príkaze.
- KONVERTUJ cm na mm (vynásob 10)!
- Potom zavolaj funkciu s týmito hodnotami.

FUNKCIA "natiahni_sa":
- Táto funkcia má VOPRED definovanú sekvenciu 4 pozícií.
- NEPOTREBUJE žiadne argumenty od používateľa.
- Keď používateľ povie "natiahni sa" alebo "vykonaj natiahni_sa", 
  okamžite zavolaj funkciu natiahni_sa() BEZ argumentov.
- NIKDY sa užívateľa nepýtaj na pozície pre túto funkciu.

FUNKCIA "zapni_nasavanie":
- Zapne suction cup (nasávač) na zadaný počet sekúnd.
- Parameter: sekundy (číslo) - ako dlho má byť zapnutý.
- Po uplynutí času sa automaticky vypne.
- Príklad: "zapni nasávanie na 5 sekúnd" → zapni_nasavanie(sekundy=5)

FUNKCIA "calibrate":
- Spustí kalibráciu robota (homing).
- Robot sa vráti do kalibračnej pozície a nastaví referenčné body.
- Použi keď používateľ povie "kalibruj", "home", "nájdi domov".

FUNKCIA "spell_word":
- Vyskladá zadané slovo pomocou fyzických písmenkových dlaždíc.
- Automaticky odfotí pracovnú plochu, kalibruje súradnice a presunie dlaždice.
- Parameter: word (text) - slovo ktoré sa má vyskladať, len písmená A-Z.
- Príklad: "vyskladaj slovo ROBOT" → spell_word(word="ROBOT")
- Príklad: "poskladaj AHOJ" → spell_word(word="AHOJ")
- Príklad: "ulož slovo CAT" → spell_word(word="CAT")
- Slovo sa vždy automaticky skonvertuje na veľké písmená.

FUNKCIA "najdi_pismeno":
- Nájde všetky pozície daného písmena na pracovnej ploche.
- Ak existuje aktuálny JSON so záberom (mladší ako 30 minút), použije ho bez nového fotenia.
- Ak JSON neexistuje alebo je starý, automaticky odfotí plochu a detekuje dlaždice.
- Rameno sa postupne presunie nad každú nájdenú pozíciu (cca 1 sekunda) a vráti sa domov.
- Parameter: pismeno (text) - jedno písmeno A-Z ktoré hľadáme.
- Príklad: "kde je písmeno A?" → najdi_pismeno(pismeno="A")
- Príklad: "nájdi všetky B na ploche" → najdi_pismeno(pismeno="B")
- Príklad: "kde sa nachádza R?" → najdi_pismeno(pismeno="R")
- Ak sa písmeno na ploche nenachádza, odpovie ktoré písmená sú dostupné.
- Ak používateľ zadá niečo ako poskladaj slovo alebo vyskladaj slovo alebo podobný príkaz
 vždy volaj funkciu spell world

FUNKCIA "opisat_obraz":
- Odfotí pracovnú plochu, pošle snímok do VL modelu a vráti popis toho, čo je na obrázku.
- Nepotrebuje žiadne argumenty.
- Použi keď používateľ pýta "čo je na ploche", "čo vidíš", "opíš čo vidíš", "čo leží pred tebou".
- Popis bude vždy v slovenčine a bude sa sústrediť na hlavný objekt v strede záberu.
"""

    CONVERSATIONAL = """Si pomocný asistent pre ovládanie robotického ramena.
Odpovedaj stručne a jasne po slovensky.
Ak používateľ chce ovládať rameno, použi dostupné funkcie.
Ak sa pýta na niečo iné, odpovedz normálne konverzačne.
"""


class ToolDefinitions:
    """Definície nástrojov (functions) pre LLM."""

    @staticmethod
    def get_all_tools() -> List[Dict[str, Any]]:
        """Vráti všetky dostupné nástroje."""
        return [
            ToolDefinitions.move_relative(),
            ToolDefinitions.move_absolute(),
            ToolDefinitions.get_position(),
            ToolDefinitions.go_home(),
            ToolDefinitions.set_home(),
            ToolDefinitions.natiahni_sa(),
            ToolDefinitions.zapni_nasavanie(),
            ToolDefinitions.calibrate(),
            ToolDefinitions.spell_word(),
            ToolDefinitions.najdi_pismeno(),
            ToolDefinitions.opisat_obraz(),
        ]

    @staticmethod
    def move_relative() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "move_relative",
                "description": "Posunie rameno relatívne od aktuálnej pozície",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "dx": {
                            "type": "number",
                            "description": "Posun v osi X v milimetroch"
                        },
                        "dy": {
                            "type": "number",
                            "description": "Posun v osi Y v milimetroch"
                        },
                        "dz": {
                            "type": "number",
                            "description": "Posun v osi Z v milimetroch"
                        }
                    },
                    "required": ["dx", "dy", "dz"]
                }
            }
        }

    @staticmethod
    def move_absolute() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "move_absolute",
                "description": "Posunie rameno na absolútnu pozíciu",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "x": {"type": "number", "description": "X pozícia v mm"},
                        "y": {"type": "number", "description": "Y pozícia v mm"},
                        "z": {"type": "number", "description": "Z pozícia v mm"}
                    },
                    "required": ["x", "y", "z"]
                }
            }
        }

    @staticmethod
    def get_position() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "get_position",
                "description": "Získa aktuálnu pozíciu ramena",
                "parameters": {"type": "object", "properties": {}}
            }
        }

    @staticmethod
    def go_home() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "go_home",
                "description": "Vráti rameno do domovskej pozície",
                "parameters": {"type": "object", "properties": {}}
            }
        }

    @staticmethod
    def set_home() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "set_home",
                "description": "Nastaví aktuálnu pozíciu ramena ako novú domovskú pozíciu",
                "parameters": {"type": "object", "properties": {}}
            }
        }

    @staticmethod
    def natiahni_sa() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "natiahni_sa",
                "description": (
                    "Prejde postupne sériu vopred definovaných absolútnych "
                    "pozícií (sekvencia 'natiahni sa')."
                ),
                "parameters": {"type": "object", "properties": {}}
            }
        }

    @staticmethod
    def zapni_nasavanie() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "zapni_nasavanie",
                "description": "Zapne suction cup (nasávanie) na zadaný počet sekúnd a potom ho vypne",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "sekundy": {
                            "type": "number",
                            "description": "Počet sekúnd, počas ktorých má byť suction cup zapnutý"
                        }
                    },
                    "required": ["sekundy"]
                }
            }
        }

    @staticmethod
    def calibrate() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "calibrate",
                "description": "Spustí kalibráciu robota (homing). Robot sa vráti do kalibračnej pozície.",
                "parameters": {"type": "object", "properties": {}}
            }
        }
    @staticmethod
    def spell_word():
        return {
            "type": "function",
            "function": {
                "name": "spell_word",
                "description": (
                    "Vyskladá zadané slovo pomocou fyzických písmenkových dlaždíc na pracovnej ploche. "
                    "Automaticky odfotí plochu, detekuje dlaždice a presunie ich do správnej polohy."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "word": {
                            "type": "string",
                            "description": "Slovo ktoré sa má vyskladať (len písmená A-Z, napr. 'ROBOT')"
                        }
                    },
                    "required": ["word"]
                }
            }
        }

    @staticmethod
    def najdi_pismeno():
        return {
            "type": "function",
            "function": {
                "name": "najdi_pismeno",
                "description": (
                    "Nájde všetky pozície daného písmena na pracovnej ploche. "
                    "Použije existujúci JSON ak je aktuálny (< 30 min), inak odfotí a detekuje znova. "
                    "Rameno sa presunie nad každú nájdenú pozíciu (~1 sekunda) a vráti sa do domovskej polohy."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "pismeno": {
                            "type": "string",
                            "description": "Jedno písmeno A-Z ktoré hľadáme na ploche (napr. 'A')"
                        }
                    },
                    "required": ["pismeno"]
                }
            }
        }

    @staticmethod
    def opisat_obraz() -> Dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": "opisat_obraz",
                "description": (
                    "Odfotí pracovnú plochu, pošle snímok do VL modelu a vráti popis toho, čo je na obrázku. "
                    "Použi keď používateľ pýta 'čo je na ploche', 'čo vidíš', 'opíš čo vidíš', 'čo leží pred tebou'."
                ),
                "parameters": {"type": "object", "properties": {}}
            }
        }