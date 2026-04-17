import sys
from datetime import datetime, timedelta
sys.path.append('/Users/felix/clawd')
from astrology_app.engine.ephemeris_reader import EphemerisReader

def find_best_business_election():
    eph = EphemerisReader()
    planets = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn"]
    
    start_date = datetime(2026, 4, 10, 12, 0, 0)
    end_date = datetime(2026, 12, 31, 12, 0, 0)
    
    best_days = []
    
    curr = start_date
    while curr <= end_date:
        curr_str = curr.isoformat()
        pos = {}
        for p in planets:
            p_data = eph.get_position(p, curr_str)
            if p_data:
                pos[p] = p_data
        
        # Criteria 1: Jupiter in Cancer (Exalted) - Highly auspicious for wealth/growth
        if pos.get('Jupiter') and pos['Jupiter']['sign'] == 'Cancer':
            # Criteria 2: Moon waxing (Sun longitude < Moon longitude by 0-180 degrees)
            sun_lon = pos['Sun']['longitude']
            moon_lon = pos['Moon']['longitude']
            moon_phase = (moon_lon - sun_lon) % 360
            
            if 15 <= moon_phase <= 165: # Waxing, not combust, not full
                # Criteria 3: Moon in domicile/exaltation or friendly sign (Taurus, Cancer, Leo, Sagittarius, Pisces)
                if pos['Moon']['sign'] in ['Taurus', 'Cancer', 'Leo', 'Sagittarius', 'Pisces']:
                    # Criteria 4: Moon not too close to Saturn or Mars
                    mars_dist = min((moon_lon - pos['Mars']['longitude']) % 360, (pos['Mars']['longitude'] - moon_lon) % 360)
                    sat_dist = min((moon_lon - pos['Saturn']['longitude']) % 360, (pos['Saturn']['longitude'] - moon_lon) % 360)
                    
                    if mars_dist > 10 and sat_dist > 10:
                        # Good candidate
                        best_days.append({
                            'date': curr.strftime('%Y-%m-%d'),
                            'moon_sign': pos['Moon']['sign'],
                            'moon_deg': pos['Moon']['degree'],
                            'sun_sign': pos['Sun']['sign'],
                            'merc_sign': pos['Mercury']['sign'],
                            'ven_sign': pos['Venus']['sign'],
                            'mars_sign': pos['Mars']['sign'],
                            'jup_sign': pos['Jupiter']['sign'],
                            'sat_sign': pos['Saturn']['sign']
                        })
        
        curr += timedelta(days=1)
        
    print(f"Found {len(best_days)} rough candidate days.")
    for d in best_days:
        print(f"{d['date']}: Moon in {d['moon_sign']} {d['moon_deg']}° | Sun: {d['sun_sign']} | Merc: {d['merc_sign']} | Ven: {d['ven_sign']} | Mars: {d['mars_sign']} | Jup: {d['jup_sign']} | Sat: {d['sat_sign']}")

if __name__ == '__main__':
    find_best_business_election()