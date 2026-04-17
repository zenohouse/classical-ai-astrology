import swisseph as swe
from datetime import datetime
from typing import Dict, Any, Optional

class EphemerisReader:
    def __init__(self, ayanamsa=swe.SIDM_FAGAN_BRADLEY):
        self.ayanamsa = ayanamsa
        swe.set_sid_mode(self.ayanamsa)
        # Using built-in swisseph ephemeris AND sidereal flags
        self.flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL

    def get_position(self, planet: str, date_str: str) -> Optional[Dict[str, Any]]:
        planet_map = {
            "Sun": swe.SUN,
            "Moon": swe.MOON,
            "Mercury": swe.MERCURY,
            "Venus": swe.VENUS,
            "Mars": swe.MARS,
            "Jupiter": swe.JUPITER,
            "Saturn": swe.SATURN,
            "Uranus": swe.URANUS,
            "Neptune": swe.NEPTUNE,
            "Pluto": swe.PLUTO,
            "North Node": swe.TRUE_NODE,
            "South Node": swe.TRUE_NODE # We'll calculate North and flip it 180
        }

        if planet not in planet_map:
            return None

        try:
            # Handle ISO formats, e.g., "2026-03-15T12:00:00"
            if 'T' in date_str:
                dt = datetime.fromisoformat(date_str)
            else:
                dt = datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            return None

        time_decimal = dt.hour + (dt.minute / 60.0) + (dt.second / 3600.0)
        
        # Calculate Julian Day in Universal Time
        julday = swe.julday(dt.year, dt.month, dt.day, time_decimal)

        try:
            # Actually calculate the planet position
            res, _ = swe.calc_ut(julday, planet_map[planet], self.flags)
        except Exception as e:
            print(f"Error calculating {planet}: {e}")
            return None

        lon = res[0] # Sidereal Longitude

        # The True Node in swisseph is the North Node. South Node is exactly opposite.
        if planet == "South Node":
            lon = (lon + 180.0) % 360.0

        signs = [
            "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
            "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"
        ]
        
        sign_idx = int(lon // 30)
        degree = lon % 30

        return {
            "sign": signs[sign_idx],
            "degree": round(degree, 2),
            "longitude": round(lon, 4)
        }

if __name__ == '__main__':
    # Simple self-test
    eph = EphemerisReader()
    print("Testing March 15th 2026 sidereal positions:")
    for p in ["Sun", "Moon", "Jupiter", "Saturn"]:
        pos = eph.get_position(p, "2026-03-15T12:00:00")
        print(f"{p}: {pos}")