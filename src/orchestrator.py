import sqlite3
import os
import sys
from typing import Dict, List, Any
from google import genai
from google.genai import types

DB_PATH = 'astrology_app/database/astrology.db'

# --- CLASSICAL MAPPINGS ---
TRADITIONAL_RULERS = {
    'aries': 'Mars', 'taurus': 'Venus', 'gemini': 'Mercury', 'cancer': 'Moon',
    'leo': 'Sun', 'virgo': 'Mercury', 'libra': 'Venus', 'scorpio': 'Mars',
    'sagittarius': 'Jupiter', 'capricorn': 'Saturn', 'aquarius': 'Saturn', 'pisces': 'Jupiter'
}

ZODIAC_DEGREES = {
    'aries': 0, 'taurus': 30, 'gemini': 60, 'cancer': 90, 'leo': 120, 'virgo': 150,
    'libra': 180, 'scorpio': 210, 'sagittarius': 240, 'capricorn': 270, 'aquarius': 300, 'pisces': 330
}

def get_absolute_longitude(sign: str, degree: float) -> float:
    return ZODIAC_DEGREES[sign.lower()] + degree

class HellenisticOrchestrator:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY")
        self.db_conn = sqlite3.connect(DB_PATH)
        self.db_conn.row_factory = sqlite3.Row

    def close(self):
        self.db_conn.close()

    # --- ANATOMY CALCULATIONS ---
    
    def calculate_sect(self, sun_house: int) -> str:
        if 7 <= sun_house <= 12:
            return 'Day'
        else:
            return 'Night'

    def get_dispositor(self, sign: str) -> str:
        return TRADITIONAL_RULERS.get(sign.lower(), "Unknown")
        
    def calculate_dispositor_chain(self, planet: str, placements: Dict[str, str]) -> List[str]:
        chain = [planet]
        current_planet = planet
        visited = set([planet])
        
        while True:
            current_sign = placements.get(current_planet)
            if not current_sign:
                break
                
            dispositor = self.get_dispositor(current_sign)
            
            if dispositor == current_planet:
                chain.append(f"-> {dispositor} (Domicile)")
                break
                
            if dispositor in visited:
                chain.append(f"-> {dispositor} (Mutual Reception/Loop)")
                break
                
            chain.append(f"-> {dispositor}")
            visited.add(dispositor)
            current_planet = dispositor
            
        return chain

    def calculate_lots(self, asc_sign: str, asc_deg: float, sun_sign: str, sun_deg: float, moon_sign: str, moon_deg: float, sect: str) -> Dict[str, Any]:
        asc_abs = get_absolute_longitude(asc_sign, asc_deg)
        sun_abs = get_absolute_longitude(sun_sign, sun_deg)
        moon_abs = get_absolute_longitude(moon_sign, moon_deg)
        
        if sect == 'Day':
            fortune_abs = (asc_abs + moon_abs - sun_abs) % 360
            spirit_abs = (asc_abs + sun_abs - moon_abs) % 360
        else:
            fortune_abs = (asc_abs + sun_abs - moon_abs) % 360
            spirit_abs = (asc_abs + moon_abs - sun_abs) % 360
            
        def abs_to_zodiac(longitude: float) -> str:
            signs = list(ZODIAC_DEGREES.keys())
            sign_idx = int(longitude // 30)
            deg = longitude % 30
            return f"{signs[sign_idx].capitalize()} {round(deg, 2)}°"
            
        return {
            'Lot of Fortune': abs_to_zodiac(fortune_abs),
            'Lot of Spirit': abs_to_zodiac(spirit_abs)
        }

    def calculate_phase(self, planet_deg: float, sun_deg: float) -> str:
        """
        Determines if a planet is Oriental (Morning Star), Occidental (Evening Star),
        Under the Beams, or Cazimi based on its distance from the Sun.
        """
        dist = (sun_deg - planet_deg) % 360
        if dist <= 1 or dist >= 359:
            return "Cazimi (In the Heart of the Sun - Supreme Power)"
        elif dist <= 15 or dist >= 345:
            return "Under the Beams (Combust - Weakened/Hidden)"
        elif dist < 180:
            return "Oriental (Morning Rising - Active/Dominant)"
        else:
            return "Occidental (Evening Setting - Passive/Internalized)"

    def calculate_overcoming(self, planet_a_sign: str, planet_b_sign: str) -> str:
        """
        Hellenistic Elevation (Epidekateia): Checks if Planet A overcomes Planet B via a right-sided aspect.
        """
        signs = list(ZODIAC_DEGREES.keys())
        try:
            idx_a = signs.index(planet_a_sign.lower())
            idx_b = signs.index(planet_b_sign.lower())
        except ValueError:
            return "None"
            
        dist = (idx_b - idx_a) % 12
        if dist == 3:
            return "Superior Square (Dominating)"
        elif dist == 4:
            return "Superior Trine (Supportive Dominance)"
        elif dist == 2:
            return "Superior Sextile (Guiding)"
        return "None"

    # --- DATABASE QUERIES ---

    def get_rules_for_placement(self, planet: str, sign: str) -> List[Dict[str, Any]]:
        cursor = self.db_conn.cursor()
        query = """
        SELECT r.title, r.statement, r.normalized_meaning, r.rule_family, r.authority
        FROM rules r
        JOIN rule_entities re1 ON r.id = re1.rule_id
        JOIN rule_entities re2 ON r.id = re2.rule_id
        JOIN entities e1 ON re1.entity_id = e1.id
        JOIN entities e2 ON re2.entity_id = e2.id
        WHERE LOWER(e1.name) = ? AND LOWER(e2.name) = ?
        LIMIT 20
        """
        cursor.execute(query, (planet.lower(), sign.lower()))
        return [dict(row) for row in cursor.fetchall()]

    def synthesize_reading(self, chart_data: Dict[str, Any], calculated_anatomy: Dict[str, Any], rules_context: str) -> str:
        prompt = f"""
        You are a master of Classical, Hellenistic, and Medieval astrology.
        You are performing an advanced, deeply integrated chart delineation based on the exact
        astronomical conditions dictated by Claudius Ptolemy and Vettius Valens.
        
        CHART DATA (Raw):
        {chart_data}
        
        CALCULATED CHART ANATOMY (Sect, Dispositors, Lots, Phases, Elevation):
        {calculated_anatomy}

        EXTRACTED CLASSICAL RULES (From our Database):
        {rules_context}

        INSTRUCTIONS FOR SYNTHESIS:
        1. DO NOT simply list the rules or use vague "cookbook" phrases.
        2. SYNTHESIZE the underlying mechanics. Heavily weigh the new Ptolemaic calculations: 
           Is the planet Oriental (dominant/active) or Occidental? Is it Under the Beams (weakened)? 
           Is a Malefic 'Overcoming' a Benefic via a Superior Square?
        3. WEIGH THE CONTRADICTIONS: If a benefic rule contradicts a malefic rule, determine which planet has more dignity, is elevated, or is in sect, and explain how the contradiction resolves.
        4. Focus on the 'Why': Explain the structural dominance before giving the psychological/predictive outcome.
        5. Write a cohesive, penetrating analysis.
        """
        
        try:
            response = self.client.models.generate_content(
                model='gemini-3.1-pro-preview',
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.3
                )
            )
            return response.text
        except Exception as e:
            return f"Synthesis Failed: {e}"
